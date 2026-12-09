#!/usr/bin/env python3
"""Build, align and export the karaoke subtitle source for an episode.

  from-prompts  write subtitles.json from the LINES sections of video-prompts.md,
                mapped onto the clips in edit.json (clip-local times, trims applied)
  align         replace planned timings with real word timings heard in the clips:
                Whisper (faster-whisper, openai-whisper or whisper.cpp) when
                installed, or word-timestamp JSON from any speech-to-text service
  export        write SRT and/or WebVTT on the episode timeline (for platforms
                that take sidecar captions, or for an external editor)

  python3 subtitles_tool.py from-prompts --episode ep01
  python3 subtitles_tool.py align --episode ep01                       # uses Whisper if available
  python3 subtitles_tool.py align --episode ep01 --words s01=asr/s01.json
  python3 subtitles_tool.py export --episode ep01 --srt --vtt

The script is the source of truth for the words: alignment only moves timings,
it never replaces the written text with what the recogniser heard. Lines the
recogniser could not find keep their planned timing and are reported.

Python 3.9+, stdlib only (Whisper optional). Uses assemble_episode.py beside it
for the timeline.
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional, Sequence, Tuple

MINIMUM_PYTHON = (3, 9)
if sys.version_info < MINIMUM_PYTHON:
    raise SystemExit("subtitles_tool.py requires Python 3.9 or newer")

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import assemble_episode as asm  # noqa: E402
from produce import scene_entries  # noqa: E402

DEFAULT_STYLE = {"font": "Arial", "size_pct": 5.2, "primary": "#FFFFFF", "highlight": "#FFD54A",
                 "outline": "#000000", "outline_px": 4.0, "margin_v_pct": 22, "max_lines": 2, "bold": True}


def fail(message: str) -> None:
    print("error: " + message, file=sys.stderr)
    raise SystemExit(1)


def episode_dir(project: str, episode: str) -> str:
    path = episode if os.path.isdir(episode) else os.path.join(project, episode)
    if not os.path.isdir(path):
        fail(f"episode folder not found: {path}")
    return os.path.abspath(path)


def norm(word: str) -> str:
    return re.sub(r"[^\w']", "", word.lower().replace("’", "'"))


def clip_for_scene(clips: List[Dict[str, Any]], number: int) -> Optional[Dict[str, Any]]:
    for clip in clips:
        if clip.get("scene") == number:
            return clip
    for clip in clips:
        name = os.path.basename(clip.get("file", ""))
        if re.match(rf"s0*{number}(?:[_.\-]|$)", name, re.I) or clip.get("id") in (f"s{number:02d}", f"s{number}"):
            return clip
    return None


def cmd_from_prompts(args: argparse.Namespace) -> int:
    ep = episode_dir(args.project, args.episode)
    edit = json.load(open(os.path.join(ep, "edit.json"), encoding="utf-8"))
    scenes = scene_entries(open(os.path.join(ep, "video-prompts.md"), encoding="utf-8").read())
    out_path = os.path.join(ep, "subtitles.json")
    existing = json.load(open(out_path, encoding="utf-8")) if os.path.isfile(out_path) else {}
    lines: List[Dict[str, Any]] = []
    for scene in scenes:
        clip = clip_for_scene(edit.get("clips", []), scene["number"])
        if clip is None:
            print(f"warn: Scene {scene['number']} has no clip in edit.json (name it clips/s{scene['number']:02d}_... or add \"scene\": {scene['number']})")
            continue
        if not clip.get("id"):
            fail(f"clip {clip['file']} needs an 'id' so subtitles can refer to it")
        cin = float(clip.get("in") or 0.0)
        cout = clip.get("out")
        for line in scene["lines"]:
            start, end = line["start"] - cin, line["end"] - cin
            if start < -0.05 or (cout is not None and line["end"] > float(cout) + 0.05):
                print(f"warn: Scene {scene['number']} line '{line['text'][:30]}' falls outside the trimmed clip; skipped")
                continue
            lines.append({"clip": clip["id"], "speaker": line["speaker"], "start": round(max(0.0, start), 2),
                          "end": round(end, 2), "text": line["text"]})
    if not lines:
        fail("no LINES found in video-prompts.md")
    data = {"style": existing.get("style") or DEFAULT_STYLE, "mode": existing.get("mode") or "word", "lines": lines}
    if edit.get("width", 1080) > edit.get("height", 1920) and "style" not in existing:
        data["style"]["margin_v_pct"] = 9
    json.dump(data, open(out_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"{len(lines)} line(s) -> {os.path.relpath(out_path)}  (planned timings; run 'align' once clips exist)")
    return 0


# --------------------------------------------------------------------------------------
# recognisers -> [(word, start, end)] in clip-local seconds (after trimming)
# --------------------------------------------------------------------------------------

def extract_wav(src: str, start: float, end: Optional[float], dest: str) -> None:
    cmd = [asm.find_binary("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{start:.3f}", "-i", src]
    if end is not None:
        cmd += ["-t", f"{end - start:.3f}"]
    subprocess.run(cmd + ["-vn", "-ac", "1", "-ar", "16000", dest], check=True)


def recognise(wav: str, language: Optional[str], model: str) -> Optional[List[Tuple[str, float, float]]]:
    try:
        from faster_whisper import WhisperModel  # type: ignore
        m = WhisperModel(model, compute_type="int8")
        segments, _ = m.transcribe(wav, word_timestamps=True, language=language)
        return [(w.word.strip(), w.start, w.end) for s in segments for w in (s.words or [])]
    except ImportError:
        pass
    try:
        import whisper  # type: ignore
        m = whisper.load_model(model)
        result = m.transcribe(wav, word_timestamps=True, language=language)
        return [(w["word"].strip(), w["start"], w["end"]) for s in result["segments"] for w in s.get("words", [])]
    except ImportError:
        pass
    cli = shutil.which("whisper-cli") or shutil.which("whisper-cpp")
    model_path = os.environ.get("WHISPER_CPP_MODEL")
    if cli and model_path:
        base = wav[:-4]
        subprocess.run([cli, "-m", model_path, "-f", wav, "-ojf", "-of", base, "-ml", "1"]
                       + (["-l", language] if language else []), check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        data = json.load(open(base + ".json", encoding="utf-8"))
        out = []
        for seg in data.get("transcription", []):
            text = seg.get("text", "").strip()
            if text:
                off = seg["offsets"]
                out.append((text, off["from"] / 1000.0, off["to"] / 1000.0))
        return out
    return None


def load_words_json(path: str) -> List[Tuple[str, float, float]]:
    data = json.load(open(path, encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("words") or [w for s in data.get("segments", []) for w in s.get("words", [])]
    out = []
    for w in data:
        word = w.get("word") or w.get("w") or w.get("text") or ""
        start = w.get("start", w.get("s"))
        end = w.get("end", w.get("e"))
        if word and start is not None and end is not None:
            out.append((str(word).strip(), float(start), float(end)))
    return out


def align_line(tokens: List[str], heard: List[Tuple[str, float, float]], window: Tuple[float, float]) -> Optional[List[Dict[str, Any]]]:
    """Map written tokens onto heard words; unmatched tokens are interpolated."""
    lo, hi = window
    pool = [h for h in heard if h[2] >= lo - 1.5 and h[1] <= hi + 1.5]
    if not pool:
        return None
    a = [norm(t) for t in tokens]
    b = [norm(h[0]) for h in pool]
    matcher = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    times: List[Optional[Tuple[float, float]]] = [None] * len(tokens)
    for block in matcher.get_matching_blocks():
        for k in range(block.size):
            h = pool[block.b + k]
            times[block.a + k] = (h[1], h[2])
    matched = sum(1 for t in times if t)
    if matched < max(1, len(tokens) // 2):
        return None
    # interpolate gaps between known neighbours
    known = [i for i, t in enumerate(times) if t]
    for i, t in enumerate(times):
        if t:
            continue
        prev = max((k for k in known if k < i), default=None)
        nxt = min((k for k in known if k > i), default=None)
        if prev is not None and nxt is not None:
            span_start, span_end = times[prev][1], times[nxt][0]
            gap = nxt - prev
            s = span_start + (span_end - span_start) * (i - prev - 1) / max(1, gap - 1)
            times[i] = (s, s + (span_end - span_start) / max(1, gap - 1))
        elif prev is not None:
            s = times[prev][1]
            times[i] = (s, s + 0.25)
        else:
            e = times[nxt][0]
            times[i] = (max(0.0, e - 0.25), e)
    return [{"w": tok, "s": round(t[0], 2), "e": round(max(t[1], t[0] + 0.05), 2)} for tok, t in zip(tokens, times)]


def cmd_align(args: argparse.Namespace) -> int:
    ep = episode_dir(args.project, args.episode)
    edit = json.load(open(os.path.join(ep, "edit.json"), encoding="utf-8"))
    subs_path = os.path.join(ep, "subtitles.json")
    subs = json.load(open(subs_path, encoding="utf-8"))
    supplied = {}
    for item in args.words or []:
        if "=" not in item:
            fail("--words expects clipid=path.json")
        cid, path = item.split("=", 1)
        supplied[cid] = load_words_json(path)
    clips = {c.get("id"): c for c in edit.get("clips", []) if c.get("id")}
    heard: Dict[str, List[Tuple[str, float, float]]] = dict(supplied)
    needed = sorted({line.get("clip") for line in subs["lines"] if line.get("clip")} - set(heard))
    if needed and not args.only_supplied:
        tmp = tempfile.mkdtemp(prefix="sds-align-")
        for cid in needed:
            clip = clips.get(cid)
            if not clip:
                continue
            src = os.path.join(ep, clip["file"])
            if not os.path.isfile(src):
                print(f"warn: {cid}: {clip['file']} not found; keeping planned timings")
                continue
            wav = os.path.join(tmp, f"{cid}.wav")
            extract_wav(src, float(clip.get("in") or 0.0), clip.get("out"), wav)
            words = recognise(wav, args.language, args.model)
            if words is None:
                print("No speech recogniser found. Install one of: pip install faster-whisper (recommended), "
                      "pip install openai-whisper, or whisper.cpp with WHISPER_CPP_MODEL set. "
                      "Or pass --words clipid=words.json from any speech-to-text service.")
                return 2
            heard[cid] = words
        shutil.rmtree(tmp, ignore_errors=True)
    aligned = missed = 0
    for line in subs["lines"]:
        words = heard.get(line.get("clip"))
        if words is None:
            continue
        tokens = asm.tokenize(line["text"])
        result = align_line(tokens, words, (float(line["start"]), float(line["end"])))
        if result is None:
            missed += 1
            print(f"warn: could not hear '{line['text'][:40]}' in {line.get('clip')}; planned timing kept - check the clip says it")
            continue
        line["words"] = result
        line["start"], line["end"] = result[0]["s"], result[-1]["e"]
        aligned += 1
    json.dump(subs, open(subs_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"aligned {aligned} line(s), {missed} not found -> {os.path.relpath(subs_path)}")
    return 0


# --------------------------------------------------------------------------------------
# export
# --------------------------------------------------------------------------------------

def stamp(seconds: float, sep: str) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def episode_cues(ep: str) -> List[Dict[str, Any]]:
    plan = asm.load_edit(os.path.join(ep, "edit.json"))
    ffprobe = asm.find_binary("ffprobe")
    clips, _ = asm.clip_timeline(plan, ep, ffprobe, allow_missing=True)
    offsets, cursor = {}, 0.0
    for original, prepared in zip(plan["clips"], clips):
        if original.get("id"):
            offsets[original["id"]] = cursor
        cursor += prepared["duration"]
    subs = asm.load_subtitles(str((plan.get("subtitles") or {}).get("file") or "subtitles.json"), ep, offsets)
    _, cues = asm.build_ass(subs, int(plan["width"]), int(plan["height"]))
    return cues


def cmd_export(args: argparse.Namespace) -> int:
    ep = episode_dir(args.project, args.episode)
    cues = episode_cues(ep)
    out_dir = os.path.join(ep, "out")
    os.makedirs(out_dir, exist_ok=True)
    name = os.path.basename(ep)
    if not (args.srt or args.vtt):
        args.srt = True
    if args.srt:
        path = os.path.join(out_dir, f"{name}.srt")
        with open(path, "w", encoding="utf-8") as handle:
            for i, cue in enumerate(cues, 1):
                handle.write(f"{i}\n{stamp(cue['start'], ',')} --> {stamp(cue['end'], ',')}\n{cue['plain']}\n\n")
        print(f"{len(cues)} cue(s) -> {os.path.relpath(path)}")
    if args.vtt:
        path = os.path.join(out_dir, f"{name}.vtt")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("WEBVTT\n\n")
            for cue in cues:
                handle.write(f"{stamp(cue['start'], '.')} --> {stamp(cue['end'], '.')}\n{cue['plain']}\n\n")
        print(f"{len(cues)} cue(s) -> {os.path.relpath(path)}")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", default=".")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("from-prompts")
    p.add_argument("--episode", required=True)
    p.set_defaults(func=cmd_from_prompts)
    p = sub.add_parser("align")
    p.add_argument("--episode", required=True)
    p.add_argument("--words", nargs="*", help="clipid=words.json from any speech-to-text service")
    p.add_argument("--only-supplied", action="store_true", help="do not run a local recogniser")
    p.add_argument("--language", help="language code for the recogniser, e.g. en")
    p.add_argument("--model", default="small", help="Whisper model size (default small)")
    p.set_defaults(func=cmd_align)
    p = sub.add_parser("export")
    p.add_argument("--episode", required=True)
    p.add_argument("--srt", action="store_true")
    p.add_argument("--vtt", action="store_true")
    p.set_defaults(func=cmd_export)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
