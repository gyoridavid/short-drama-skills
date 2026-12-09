#!/usr/bin/env python3
"""Speech worker for subtitles_tool.py: transcribe and force-align clips with
Cohere Transcribe 2 Nano (Apache 2.0, https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano).

Runs inside the aligner environment created by `subtitles_tool.py setup-aligner`
(it needs torch and transformers); the rest of the skill stays standard-library
only. Not meant to be called by hand.

stdin:  {"model": "...", "language": "en" | null, "device": "auto",
         "items": [{"id": "s01", "wav": "/abs/s01.wav", "script": "the clip's lines as written"}]}
stdout: {"device": "mps", "items": [{"id": "s01",
         "heard": [{"w": "Then", "s": 0.98, "e": 1.14}, ...], "heard_text": "...",
         "aligned": [{"w": ..., "s": ..., "e": ...}] | null, "unaligned": [...], "error": null}]}

Device order: CUDA, then Apple Metal (MPS), then CPU; any failure on a GPU is
retried on the CPU, so the worst case is slower, never broken.
"""

from __future__ import annotations

import json
import os
import sys
import wave

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import numpy as np  # noqa: E402
import torch  # noqa: E402
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor  # noqa: E402


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def load_wav(path: str) -> np.ndarray:
    """16 kHz mono 16-bit PCM (subtitles_tool.py extracts it that way) -> float32 array."""
    with wave.open(path, "rb") as handle:
        if handle.getframerate() != 16000 or handle.getnchannels() != 1 or handle.getsampwidth() != 2:
            raise ValueError(f"{path}: expected 16 kHz mono 16-bit PCM")
        data = handle.readframes(handle.getnframes())
    return np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0


def pick_device(requested: str) -> str:
    if requested and requested != "auto":
        return requested
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def words(chunks) -> list:
    out = []
    for chunk in chunks or []:
        start, end = chunk["timestamp"]
        if start is None or end is None:
            continue
        out.append({"w": chunk["text"].strip(), "s": round(float(start), 3), "e": round(float(end), 3)})
    return out


def process(model, processor, device: str, dtype, item: dict, language) -> dict:
    audio = load_wav(item["wav"])
    inputs = processor.apply_transcription_request(audio, language=language).to(device, dtype=dtype)
    with torch.inference_mode():
        # 1. Hear it: transcript with word timings (catches paraphrased or dropped lines).
        outputs = model.generate(**inputs, return_alignment_logits=True)
        heard_text = processor.decode(outputs.sequences, skip_special_tokens=True)
        heard = processor.align_word_timestamps(
            heard_text, outputs.alignment_logits, inputs["attention_mask"],
            language=language, audio_chunk_index=inputs.get("audio_chunk_index"),
        )
        heard = heard[0] if isinstance(heard, list) else heard
        result = {"id": item["id"], "heard": words(heard.get("chunks")),
                  "heard_text": (heard_text[0] if isinstance(heard_text, list) else heard_text) or "",
                  "aligned": None, "unaligned": [], "error": None}
        # 2. Force-align the script's own words on the same audio.
        script = (item.get("script") or "").strip()
        if script:
            encoder_outputs = model.model.encoder(
                inputs["input_features"], attention_mask=inputs["attention_mask"], output_hidden_states=True)
            logits = model.get_alignment_logits(encoder_outputs, inputs["input_features"], inputs["attention_mask"])
            forced = processor.align_word_timestamps(
                script, logits, inputs["attention_mask"],
                language=language, audio_chunk_index=inputs.get("audio_chunk_index"),
            )
            forced = forced[0] if isinstance(forced, list) else forced
            result["aligned"] = words(forced.get("chunks"))
            result["unaligned"] = [str(w) for w in (forced.get("unaligned_words") or [])]
    return result


def load(model_id: str, device: str):
    dtype = torch.bfloat16 if device == "cuda" else torch.float32
    processor = AutoProcessor.from_pretrained(model_id)
    model = AutoModelForSpeechSeq2Seq.from_pretrained(model_id, dtype=dtype).to(device)
    model.eval()
    return model, processor, dtype


def main() -> int:
    job = json.load(sys.stdin)
    model_id = job.get("model") or "CohereLabs/cohere-transcribe-2.0-nano"
    language = job.get("language") or None
    device = pick_device(job.get("device") or "auto")
    log(f"aligner: loading {model_id} on {device}")
    try:
        model, processor, dtype = load(model_id, device)
    except Exception as exc:  # noqa: BLE001
        if device == "cpu":
            raise
        log(f"aligner: {device} failed to load ({exc}); using cpu")
        device = "cpu"
        model, processor, dtype = load(model_id, device)
    results = []
    for item in job["items"]:
        log(f"aligner: {item['id']}")
        try:
            results.append(process(model, processor, device, dtype, item, language))
        except Exception as exc:  # noqa: BLE001
            if device == "cpu":
                results.append({"id": item["id"], "heard": [], "heard_text": "", "aligned": None,
                                "unaligned": [], "error": str(exc)})
                continue
            log(f"aligner: {device} failed on {item['id']} ({exc}); retrying on cpu")
            device = "cpu"
            model, processor, dtype = load(model_id, device)
            try:
                results.append(process(model, processor, device, dtype, item, language))
            except Exception as exc2:  # noqa: BLE001
                results.append({"id": item["id"], "heard": [], "heard_text": "", "aligned": None,
                                "unaligned": [], "error": str(exc2)})
    json.dump({"device": device, "model": model_id, "items": results}, sys.stdout, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
