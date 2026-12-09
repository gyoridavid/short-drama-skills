#!/usr/bin/env python3
"""Estimate how long a script.md runs, scene by scene.

Counts spoken words (or CJK characters) per speaker, action beats and silent
beats, then converts them with declared rates. Reports numbers; the writer
decides what to cut.

  python3 estimate_runtime.py ep01/script.md
  python3 estimate_runtime.py ep01/script.md --target 75 --wps 2.9
  python3 estimate_runtime.py ep01/script.md --json

Script format (references/script-craft.md):
  ## SC01 · EXT · ROOFTOP · NIGHT     scene heading
  MARA                                speaker line (caps); MARA [VO] / MARA [OS] allowed
  (quiet)                             optional delivery note
  You signed for it.                  dialogue until a blank line
  [SFX] / [ON SCREEN] / [CONTINUITY]  production marks (not timed as action)
  [BEAT 2s] or [SILENCE 3s]           a deliberate silent beat with its duration
  anything else                       an action paragraph

Defaults: 3.0 words/s English, 4.2 chars/s CJK, 2.0 s per action paragraph.
Ported from drama-skills' duration_estimate.py (MIT). Python 3.9+, stdlib only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Sequence

MINIMUM_PYTHON = (3, 9)
if sys.version_info < MINIMUM_PYTHON:
    raise SystemExit("estimate_runtime.py requires Python 3.9 or newer")

SCENE_RE = re.compile(r"^##\s+(SC\d+)\b(.*)$")
SPEAKER_RE = re.compile(r"^([A-Z][A-Z0-9 .'\-]{0,40}?)(?:\s*(\[VO\]|\[OS\]|\(V\.?O\.?\)|\(O\.?S\.?\)|\(CONT'D\)))?\s*$")
MARK_RE = re.compile(r"^\[(SFX|ON SCREEN|CONTINUITY|TRANSITION|MUSIC)\]", re.I)
BEAT_RE = re.compile(r"^\[(?:BEAT|SILENCE|PAUSE)\s*([0-9.]+)\s*s?\]", re.I)
CJK_RE = re.compile(r"[぀-ヿ㐀-鿿가-힯]")
NOT_SPEAKERS = {"INT", "EXT", "CUT TO", "FADE IN", "FADE OUT", "END", "TITLE"}


def spoken_units(text: str) -> Dict[str, int]:
    cjk = len(CJK_RE.findall(text))
    latin = CJK_RE.sub(" ", text)
    words = len(re.findall(r"[A-Za-z0-9À-ɏЀ-ӿ]+(?:['’][A-Za-z]+)?", latin))
    return {"words": words, "cjk": cjk}


def parse_script(text: str) -> List[Dict[str, Any]]:
    """Scene list with dialogue lines, action paragraphs, marks and silent beats."""
    scenes: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None
    lines = text.splitlines()
    i = 0
    in_comment = False
    while i < len(lines):
        raw = lines[i]
        line = raw.strip()
        if "<!--" in line:
            in_comment = "-->" not in line
            i += 1
            continue
        if in_comment:
            in_comment = "-->" not in line
            i += 1
            continue
        m = SCENE_RE.match(line)
        if m:
            current = {"id": m.group(1), "heading": line.lstrip("# ").strip(), "dialogue": [],
                       "action": [], "marks": [], "beats": [], "line": i + 1}
            scenes.append(current)
            i += 1
            continue
        if current is None or not line or line.startswith("#") or line.lower().startswith("estimated runtime"):
            i += 1
            continue
        beat = BEAT_RE.match(line)
        if beat:
            current["beats"].append(float(beat.group(1)))
            i += 1
            continue
        if MARK_RE.match(line):
            current["marks"].append(line)
            i += 1
            continue
        sm = SPEAKER_RE.match(line)
        nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
        if sm and nxt and sm.group(1).strip() not in NOT_SPEAKERS and len(line) <= 48 and not line.endswith("."):
            speaker = sm.group(1).strip()
            kind = "VO" if sm.group(2) and "V" in sm.group(2).upper() else ("OS" if sm.group(2) and "O" in sm.group(2).upper() else "")
            i += 1
            note = ""
            body: List[str] = []
            while i < len(lines) and lines[i].strip():
                part = lines[i].strip()
                if not body and part.startswith("(") and part.endswith(")"):
                    note = part
                else:
                    body.append(part)
                i += 1
            spoken = " ".join(body)
            current["dialogue"].append({"speaker": speaker, "kind": kind, "note": note, "text": spoken,
                                        **spoken_units(spoken)})
            continue
        # action paragraph: gather until blank line
        para = [line]
        i += 1
        while i < len(lines) and lines[i].strip() and not SPEAKER_RE.match(lines[i].strip()) \
                and not MARK_RE.match(lines[i].strip()) and not SCENE_RE.match(lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        current["action"].append(" ".join(para))
    return scenes


def estimate(scenes: List[Dict[str, Any]], wps: float, cps: float, action_s: float) -> Dict[str, Any]:
    out_scenes = []
    total_words = total_cjk = vo_words = 0
    longest: Optional[Dict[str, Any]] = None
    speakers: Dict[str, int] = {}
    total = 0.0
    for sc in scenes:
        words = sum(d["words"] for d in sc["dialogue"])
        cjk = sum(d["cjk"] for d in sc["dialogue"])
        speech = words / wps + cjk / cps
        action = len(sc["action"]) * action_s
        beats = sum(sc["beats"])
        seconds = speech + action + beats
        total += seconds
        total_words += words
        total_cjk += cjk
        for d in sc["dialogue"]:
            speakers[d["speaker"]] = speakers.get(d["speaker"], 0) + d["words"] + d["cjk"]
            if d["kind"] == "VO":
                vo_words += d["words"] + d["cjk"]
            if longest is None or d["words"] > longest["words"]:
                longest = d
        out_scenes.append({"id": sc["id"], "heading": sc["heading"], "lines": len(sc["dialogue"]),
                           "words": words, "cjk_chars": cjk, "action_paragraphs": len(sc["action"]),
                           "silent_beats_s": round(beats, 1), "seconds": round(seconds, 1)})
    units = total_words + total_cjk
    return {"scenes": out_scenes, "seconds": round(total, 1), "words": total_words, "cjk_chars": total_cjk,
            "action_paragraphs": sum(s["action_paragraphs"] for s in out_scenes),
            "vo_share": round(vo_words / units, 2) if units else 0.0,
            "speakers": dict(sorted(speakers.items(), key=lambda kv: -kv[1])),
            "longest_line": {"speaker": longest["speaker"], "words": longest["words"], "text": longest["text"]} if longest else None,
            "rates": {"words_per_second": wps, "cjk_chars_per_second": cps, "seconds_per_action": action_s}}


def target_from_series(script_path: str) -> Optional[float]:
    folder = os.path.dirname(os.path.abspath(script_path))
    for candidate in (os.path.join(folder, "..", "series.md"), os.path.join(folder, "series.md")):
        if os.path.isfile(candidate):
            m = re.search(r"\|\s*Episode length\s*\|\s*([0-9]+(?:\.[0-9]+)?)\s*s", open(candidate, encoding="utf-8").read())
            if m:
                return float(m.group(1))
    return None


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("script")
    parser.add_argument("--wps", type=float, default=3.0, help="spoken words per second (English ~2.8-3.2)")
    parser.add_argument("--cps", type=float, default=4.2, help="spoken CJK characters per second")
    parser.add_argument("--action", type=float, default=2.0, help="seconds per action paragraph")
    parser.add_argument("--target", type=float, help="target seconds (default: series.md Episode length)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    text = open(args.script, encoding="utf-8").read()
    scenes = parse_script(text)
    if not scenes:
        print("no '## SC01 · ...' scene headings found", file=sys.stderr)
        return 1
    result = estimate(scenes, args.wps, args.cps, args.action)
    target = args.target or target_from_series(args.script)
    result["target"] = target
    stated = re.search(r"Estimated runtime:\s*([0-9.]+)\s*s", text)
    result["stated"] = float(stated.group(1)) if stated else None
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    for sc in result["scenes"]:
        print(f"  {sc['id']:6} {sc['seconds']:6.1f}s  {sc['lines']:2} lines {sc['words'] + sc['cjk_chars']:4} spoken units  "
              f"{sc['action_paragraphs']:2} action  {sc['silent_beats_s']}s silent  {sc['heading'][:40]}")
    print(f"\nestimate: {result['seconds']}s ({result['words']} words @ {args.wps} w/s"
          + (f", {result['cjk_chars']} chars @ {args.cps} c/s" if result["cjk_chars"] else "")
          + f" + {result['action_paragraphs']} action x {args.action}s)")
    print(f"speakers: " + ", ".join(f"{k} {v}" for k, v in result["speakers"].items()))
    if result["vo_share"]:
        print(f"voice-over share: {result['vo_share']:.0%}")
    if result["longest_line"] and result["longest_line"]["words"] > 14:
        print(f"longest line: {result['longest_line']['speaker']}, {result['longest_line']['words']} words - long for vertical; consider breaking it")
    if target:
        diff = result["seconds"] - target
        print(f"target: {target:.0f}s -> {'over' if diff > 0 else 'under'} by {abs(diff):.1f}s ({abs(diff) / target:.0%})")
    if result["stated"] is not None and abs(result["stated"] - result["seconds"]) > max(2.0, result["seconds"] * 0.15):
        print(f"note: script.md states {result['stated']:.0f}s; update the 'Estimated runtime' line")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
