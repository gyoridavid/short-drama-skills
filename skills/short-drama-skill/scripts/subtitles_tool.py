#!/usr/bin/env python3
"""Build, align and export the karaoke subtitle source for an episode.

  from-prompts  write subtitles.json from the LINES sections of video-prompts.md,
                mapped onto the clips in edit.json (clip-local times, trims applied)
  setup-aligner install Cohere Transcribe 2 Nano (open, Apache 2.0) in an isolated
                environment, once per machine (Mac, Linux, Windows; GPU optional)
  align         replace planned timings with real word timings: transcribe each
                clip, compare with the script, then force-align the script's own
                words where they were spoken as written (Cohere); Whisper or
                word-timestamp JSON from any speech-to-text service also work
  export        write SRT and/or WebVTT on the episode timeline (for platforms
                that take sidecar captions, or for an external editor)

  python3 subtitles_tool.py from-prompts --episode ep01
  python3 subtitles_tool.py setup-aligner                              # once per machine
  python3 subtitles_tool.py align --episode ep01 --language en
  python3 subtitles_tool.py align --episode ep01 --words s01=asr/s01.json
  python3 subtitles_tool.py export --episode ep01 --srt --vtt

The script is the source of truth for the words: alignment only moves timings,
it never replaces the written text with what was heard. Lines the clip changed,
dropped or added are reported, because they are performance problems to fix in
the clip, not in the subtitles.

Python 3.9+, stdlib only; the aligner runs in its own environment (cohere_align_worker.py). Uses assemble_episode.py beside it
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
# speech engines -> per clip: heard words and (Cohere) the script force-aligned
# times are clip-local seconds after trimming, like subtitles.json
# --------------------------------------------------------------------------------------

COHERE_MODEL = "CohereLabs/cohere-transcribe-2.0-nano"
Word = Tuple[str, float, float]


def aligner_home() -> str:
    """Per-user cache folder for the aligner environment (macOS, Linux, Windows)."""
    if os.environ.get("SHORT_DRAMA_ALIGNER_HOME"):
        return os.environ["SHORT_DRAMA_ALIGNER_HOME"]
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~\\AppData\\Local")
        return os.path.join(base, "short-drama-skill", "cohere-asr")
    base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(base, "short-drama-skill", "cohere-asr")


def aligner_python() -> Optional[str]:
    home = aligner_home()
    path = os.path.join(home, "Scripts", "python.exe") if os.name == "nt" else os.path.join(home, "bin", "python")
    return path if os.path.isfile(path) else None


def cmd_setup_aligner(args: argparse.Namespace) -> int:
    """Create an isolated environment with torch + transformers for Cohere Transcribe 2 Nano."""
    home = aligner_home()
    uv = shutil.which("uv")
    spec = "transformers[torch,audio] @ git+https://github.com/huggingface/transformers"
    print(f"aligner environment: {home}")
    print("downloads PyTorch and transformers (a few GB); the model (~1 GB) downloads on first use")
    if uv:
        subprocess.run([uv, "venv", "--python", "3.11", home], check=True)
        env = dict(os.environ, VIRTUAL_ENV=home)
        if args.cuda:
            subprocess.run([uv, "pip", "install", "torch", "--index-url",
                            f"https://download.pytorch.org/whl/{args.cuda}"], check=True, env=env)
        subprocess.run([uv, "pip", "install", spec], check=True, env=env)
    else:
        if sys.version_info < (3, 11):
            fail("install uv (https://docs.astral.sh/uv/) or run this with Python 3.11+")
        subprocess.run([sys.executable, "-m", "venv", home], check=True)
        py = aligner_python()
        if args.cuda:
            subprocess.run([py, "-m", "pip", "install", "torch", "--index-url",
                            f"https://download.pytorch.org/whl/{args.cuda}"], check=True)
        subprocess.run([py, "-m", "pip", "install", spec], check=True)
    py = aligner_python()
    probe = ("import torch;print('cuda' if torch.cuda.is_available() else "
             "('mps' if torch.backends.mps.is_available() else 'cpu'))")
    device = subprocess.run([py, "-c", probe], capture_output=True, text=True).stdout.strip()
    print(f"ready; will run on: {device or 'cpu'}")
    if device == "cpu" and os.name == "nt" and not args.cuda:
        print("NVIDIA GPU on Windows? Run again with --cuda cu126 (match your CUDA version) for GPU speed.")
    return 0


def extract_wav(src: str, start: float, end: Optional[float], dest: str) -> None:
    cmd = [asm.find_binary("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{start:.3f}", "-i", src]
    if end is not None:
        cmd += ["-t", f"{float(end) - start:.3f}"]
    subprocess.run(cmd + ["-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", dest], check=True)


def run_cohere(items: List[Dict[str, Any]], language: Optional[str], device: str) -> Dict[str, Dict[str, Any]]:
    py = aligner_python()
    worker = os.path.join(os.path.dirname(os.path.realpath(__file__)), "cohere_align_worker.py")
    job = {"model": COHERE_MODEL, "language": language, "device": device, "items": items}
    proc = subprocess.run([py, worker], input=json.dumps(job), capture_output=True, text=True)
    for line in proc.stderr.splitlines():
        if line.startswith("aligner:"):
            print("  " + line)
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.strip().splitlines()[-8:])
        fail(f"the aligner failed:\n{tail}")
    data = json.loads(proc.stdout)
    print(f"  ran on {data.get('device')}")
    return {item["id"]: item for item in data["items"]}


def whisper_words(wav: str, language: Optional[str], model: str) -> Optional[List[Word]]:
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
        return None


def load_words_json(path: str) -> List[Word]:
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


ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS_W = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def number_words(n: int) -> Optional[List[str]]:
    """English words for 0-9999, as a script would spell them ("35" -> thirty five)."""
    if n < 20:
        return [ONES[n]]
    if n < 100:
        return [TENS_W[n // 10]] + ([ONES[n % 10]] if n % 10 else [])
    if n < 1000:
        rest = number_words(n % 100) if n % 100 else []
        return [ONES[n // 100], "hundred"] + rest
    if n < 10000:
        rest = number_words(n % 1000) if n % 1000 else []
        return number_words(n // 1000) + ["thousand"] + rest
    return None


def as_words(items: Optional[List[Dict[str, Any]]], language: Optional[str] = None) -> List[Word]:
    """Heard words; in English, digits become words so "30" matches a scripted "Thirty"."""
    out: List[Word] = []
    for w in items or []:
        text, start, end = w["w"], float(w["s"]), float(w["e"])
        digits = re.fullmatch(r"\W*(\d{1,4})\W*", text)
        spelled = number_words(int(digits.group(1))) if digits and (language or "en").startswith("en") else None
        if spelled:
            step = (end - start) / len(spelled)
            out.extend((word, start + i * step, start + (i + 1) * step) for i, word in enumerate(spelled))
        else:
            out.append((text, start, end))
    return out


def align_sequence(lines: List[List[str]], heard: List[Word]) -> Tuple[List[Optional[List[Dict[str, Any]]]], List[float], List[int]]:
    """Map every line's written tokens onto the clip's words in one pass.

    Matching the whole clip at once (not each line inside its planned window)
    finds a line even when the model spoke it seconds away from where the prompt
    put it. Returns per line: word timings or None (not found), the share of its
    words that were heard, and the indexes of heard words no line accounts for."""
    flat = [(li, tok) for li, toks in enumerate(lines) for tok in toks]
    a = [norm(tok) for _, tok in flat]
    b = [norm(h[0]) for h in heard]
    times: List[Optional[Tuple[float, float]]] = [None] * len(flat)
    used = set()
    matcher = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    for block in matcher.get_matching_blocks():
        for k in range(block.size):
            h = heard[block.b + k]
            times[block.a + k] = (h[1], h[2])
            used.add(block.b + k)
    results: List[Optional[List[Dict[str, Any]]]] = []
    shares: List[float] = []
    pos = 0
    for toks in lines:
        idx = list(range(pos, pos + len(toks)))
        pos += len(toks)
        known = [i for i in idx if times[i]]
        shares.append(len(known) / max(1, len(toks)))
        if len(known) < max(1, len(toks) // 2):
            results.append(None)
            continue
        line_times: List[Tuple[float, float]] = []
        for i in idx:
            if times[i]:
                line_times.append(times[i])
                continue
            prev = max((k for k in known if k < i), default=None)
            nxt = min((k for k in known if k > i), default=None)
            if prev is not None and nxt is not None:
                lo, hi = times[prev][1], times[nxt][0]
                step = (hi - lo) / max(1, nxt - prev - 1) if hi > lo else 0.12
                s0 = lo + step * (i - prev - 1)
                line_times.append((s0, s0 + max(step, 0.08)))
            elif prev is not None:
                s0 = times[prev][1]
                line_times.append((s0, s0 + 0.25))
            else:
                e0 = times[nxt][0]
                line_times.append((max(0.0, e0 - 0.25), e0))
        results.append([{"w": tok, "s": round(t[0], 2), "e": round(max(t[1], t[0] + 0.05), 2)}
                        for tok, t in zip(toks, line_times)])
    extra = [i for i in range(len(heard)) if i not in used]
    return results, shares, extra


def similarity(script: List[str], heard: List[Word]) -> float:
    a = [norm(t) for t in script]
    b = [norm(h[0]) for h in heard]
    return difflib.SequenceMatcher(a=a, b=b, autojunk=False).ratio() if a and b else 0.0


def cmd_align(args: argparse.Namespace) -> int:
    ep = episode_dir(args.project, args.episode)
    edit = json.load(open(os.path.join(ep, "edit.json"), encoding="utf-8"))
    subs_path = os.path.join(ep, "subtitles.json")
    subs = json.load(open(subs_path, encoding="utf-8"))
    clips = {c.get("id"): c for c in edit.get("clips", []) if c.get("id")}
    by_clip: Dict[str, List[Dict[str, Any]]] = {}
    for line in subs["lines"]:
        if line.get("clip"):
            by_clip.setdefault(line["clip"], []).append(line)
    if not by_clip:
        fail("subtitles.json lines need a 'clip' id to be aligned (run from-prompts first)")

    supplied = {}
    for item in args.words or []:
        if "=" not in item:
            fail("--words expects clipid=path.json")
        cid, path = item.split("=", 1)
        supplied[cid] = load_words_json(path)

    engine = args.engine
    if engine == "auto":
        if supplied and set(by_clip) <= set(supplied):
            engine = "words"
        elif aligner_python():
            engine = "cohere"
        elif _has_whisper():
            engine = "whisper"
        else:
            print("No aligner is set up. Recommended (once, any OS):\n"
                  "  python3 subtitles_tool.py setup-aligner            # Mac, Linux, Windows CPU\n"
                  "  python3 subtitles_tool.py setup-aligner --cuda cu126   # Windows/Linux with an NVIDIA GPU\n"
                  "Or pass --words clipid=words.json from any speech-to-text service.")
            return 2
    print(f"engine: {engine}")

    tmp = tempfile.mkdtemp(prefix="sds-align-")
    heard: Dict[str, List[Word]] = dict(supplied)
    forced: Dict[str, List[Word]] = {}
    unaligned: Dict[str, List[str]] = {}
    try:
        wavs = {}
        for cid in by_clip:
            if cid in heard:
                continue
            clip = clips.get(cid)
            src = os.path.join(ep, clip["file"]) if clip else ""
            if not clip or not os.path.isfile(src):
                print(f"warn: {cid}: clip not found; keeping planned timings")
                continue
            wav = os.path.join(tmp, f"{cid}.wav")
            extract_wav(src, float(clip.get("in") or 0.0), clip.get("out"), wav)
            wavs[cid] = wav
        if engine == "cohere" and wavs:
            items = [{"id": cid, "wav": wav, "script": " ".join(l["text"] for l in by_clip[cid])}
                     for cid, wav in wavs.items()]
            for cid, res in run_cohere(items, args.language, args.device).items():
                if res.get("error"):
                    print(f"warn: {cid}: {res['error']}")
                    continue
                heard[cid] = as_words(res.get("heard"), args.language)
                if res.get("aligned"):
                    forced[cid] = as_words(res["aligned"])
                unaligned[cid] = res.get("unaligned") or []
        elif engine == "whisper":
            for cid, wav in wavs.items():
                words = whisper_words(wav, args.language, args.model)
                if words is None:
                    fail("Whisper is not installed; use setup-aligner instead")
                heard[cid] = words
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    aligned_n = missed = 0
    report: List[str] = []
    for cid, lines in by_clip.items():
        if cid not in heard:
            continue
        tokens = [asm.tokenize(l["text"]) for l in lines]
        script_tokens = [t for toks in tokens for t in toks]
        heard_results, shares, extra = align_sequence(tokens, heard[cid])
        match = similarity(script_tokens, heard[cid])
        # Use the forced alignment of the script where the clip said the lines as written.
        use_forced = cid in forced and not unaligned.get(cid) and match >= 0.85
        if use_forced:
            results, _, _ = align_sequence(tokens, forced[cid])
        else:
            results = heard_results
        source = "forced alignment of the script" if use_forced else "recognised words"
        report.append(f"{cid}: {len(lines)} line(s), heard {match:.0%} as written -> timings from {source}")
        for line, result, share in zip(lines, results, shares):
            if result is None:
                missed += 1
                report.append(f"  NOT HEARD  '{line['text'][:50]}' - planned timing kept; the clip may have dropped or changed it")
                continue
            if share < 0.9:
                window = [h[0] for h in heard[cid] if result[0]["s"] - 0.3 <= h[1] <= result[-1]["e"] + 0.3]
                report.append(f"  CHANGED    '{line['text'][:50]}' heard as '{' '.join(window)[:60]}'")
            line["words"] = result
            line["start"], line["end"] = result[0]["s"], result[-1]["e"]
            aligned_n += 1
        if extra:
            spoken = " ".join(heard[cid][i][0] for i in extra)
            if len(extra) >= 3:
                report.append(f"  UNSCRIPTED speech heard: '{spoken[:80]}'")
        if unaligned.get(cid) and cid in forced:
            report.append(f"  forced alignment left out: {' '.join(unaligned[cid])[:80]}")
    json.dump(subs, open(subs_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    for r in report:
        print(r)
    print(f"aligned {aligned_n} line(s), {missed} not heard -> {os.path.relpath(subs_path)}")
    if missed or any("CHANGED" in r or "UNSCRIPTED" in r for r in report):
        print("Lines marked CHANGED/NOT HEARD/UNSCRIPTED are performance problems in the clip, not subtitle problems: "
              "decide with the creator whether to keep the take (and update the script) or regenerate.")
    return 0


def _has_whisper() -> bool:
    for name in ("faster_whisper", "whisper"):
        try:
            __import__(name)
            return True
        except ImportError:
            continue
    return False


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
    p = sub.add_parser("setup-aligner", help="install the Cohere Transcribe 2 Nano aligner in an isolated environment")
    p.add_argument("--cuda", metavar="TAG", help="NVIDIA GPU: PyTorch CUDA build tag, e.g. cu126")
    p.set_defaults(func=cmd_setup_aligner)
    p = sub.add_parser("align")
    p.add_argument("--episode", required=True)
    p.add_argument("--engine", default="auto", choices=["auto", "cohere", "whisper", "words"],
                   help="auto: supplied --words, else Cohere if set up, else Whisper if installed")
    p.add_argument("--words", nargs="*", help="clipid=words.json from any speech-to-text service")
    p.add_argument("--language", help="language code, e.g. en (recommended for clips under 4 s)")
    p.add_argument("--device", default="auto", help="cohere: auto (cuda > mps > cpu), cuda, mps or cpu")
    p.add_argument("--model", default="small", help="Whisper model size (whisper engine only)")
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
