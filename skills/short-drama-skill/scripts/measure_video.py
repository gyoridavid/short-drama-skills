#!/usr/bin/env python3
"""Measure videos on one yardstick: reference dramas you study, and your own cuts.

Prints measurements, never verdicts (qc flags things to look at, not failures).

  measure  duration, size, cut points, shot lengths, first-cut time, contact sheet
  audio    voiced intervals (silence detection) and integrated loudness
  transcript  attach an SRT/VTT to a measurement: words per second, speech share,
              time of the first spoken line
  profile  aggregate several measurements: medians, opening episodes vs the rest
  shots    export first/middle/last frame of every measured shot (reconstruction)
  qc       a finished episode against the skill's rules: black flashes, frozen
           ending, silent holes, loudness and true peak vs target, pacing targets

  python3 measure_video.py measure ref/ep1.mp4 ref/ep2.mp4 --out study/measure
  python3 measure_video.py transcript study/measure/ep1.measure.json ref/ep1.srt
  python3 measure_video.py profile study/measure/*.measure.json
  python3 measure_video.py qc ep01/out/ep01.mp4 --target-lufs -14

Only study material you are allowed to use. Measurements and the techniques you
learn go into your notes; another show's names, lines and unique scenes do not
go into your project.

Ported from drama-skills' breakdown_tool.py (MIT), reduced to what this skill
uses; burned-subtitle detection was not ported. Python 3.9+, stdlib + ffmpeg.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

MINIMUM_PYTHON = (3, 9)
if sys.version_info < MINIMUM_PYTHON:
    raise SystemExit("measure_video.py requires Python 3.9 or newer")


def fail(message: str) -> None:
    print("error: " + message, file=sys.stderr)
    raise SystemExit(1)


def binary(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    for base in ("/opt/homebrew/bin", "/usr/local/bin", os.path.expanduser("~/.local/bin")):
        if os.path.isfile(os.path.join(base, name)):
            return os.path.join(base, name)
    fail(f"{name} not found; install FFmpeg")
    return name


def ffmpeg_stderr(args: List[str]) -> str:
    proc = subprocess.run([binary("ffmpeg"), "-hide_banner", "-nostats"] + args,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    return proc.stderr


def probe(path: str) -> Dict[str, Any]:
    proc = subprocess.run([binary("ffprobe"), "-v", "error", "-print_format", "json",
                           "-show_format", "-show_streams", path],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    if proc.returncode:
        fail(f"cannot read {path}: {proc.stderr.strip()}")
    data = json.loads(proc.stdout)
    video = next((s for s in data["streams"] if s.get("codec_type") == "video"), {})
    audio = next((s for s in data["streams"] if s.get("codec_type") == "audio"), None)
    rate = video.get("avg_frame_rate") or "0/1"
    num, den = (rate.split("/") + ["1"])[:2]
    fps = float(num) / float(den) if float(den or 0) else 0.0
    return {"file": path, "duration": float(data["format"].get("duration") or 0),
            "width": int(video.get("width") or 0), "height": int(video.get("height") or 0),
            "fps": round(fps, 3), "has_audio": audio is not None}


def detect_cuts(path: str, threshold: float) -> List[float]:
    err = ffmpeg_stderr(["-i", path, "-an", "-filter:v",
                         f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"])
    return sorted({round(float(m), 3) for m in re.findall(r"pts_time:([0-9.]+)", err)})


def shots_from_cuts(cuts: List[float], duration: float, min_len: float) -> List[Tuple[float, float]]:
    points = [0.0] + [c for c in cuts if 0 < c < duration] + [duration]
    merged = [points[0]]
    for p in points[1:]:
        if p - merged[-1] >= min_len or p == duration:
            merged.append(p)
    if len(merged) >= 2 and merged[-1] - merged[-2] < min_len and len(merged) > 2:
        merged.pop(-2)
    return [(round(a, 3), round(b, 3)) for a, b in zip(merged, merged[1:])]


def loudness(path: str) -> Optional[Dict[str, float]]:
    err = ffmpeg_stderr(["-i", path, "-vn", "-af", "loudnorm=print_format=json", "-f", "null", "-"])
    found = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", err, re.S)
    if not found:
        return None
    data = json.loads(found[-1])
    try:
        values = {"lufs": float(data["input_i"]), "true_peak": float(data["input_tp"]),
                  "lra": float(data["input_lra"])}
    except ValueError:
        return None
    return values if all(math.isfinite(v) for v in values.values()) else None


def silences(path: str, noise_db: float, min_len: float) -> List[Tuple[float, float]]:
    err = ffmpeg_stderr(["-i", path, "-vn", "-af", f"silencedetect=n={noise_db}dB:d={min_len}", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", err)]
    out = []
    for i, s in enumerate(starts):
        out.append((round(s, 2), round(ends[i], 2) if i < len(ends) else None))
    return out


def contact_sheet(path: str, shots: List[Tuple[float, float]], out: str, width: int) -> None:
    """One frame from the middle of every shot, tiled."""
    if not shots:
        return
    cols = 6
    rows = max(1, math.ceil(len(shots) / cols))
    expr = "+".join(f"between(t,{(a + b) / 2:.3f},{(a + b) / 2 + 0.04:.3f})" for a, b in shots[:120])
    subprocess.run([binary("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-i", path,
                    "-vf", f"select='{expr}',scale={width}:-2,tile={cols}x{rows}:padding=4:margin=4",
                    "-frames:v", "1", "-vsync", "vfr", out], check=False)


def stats(values: List[float]) -> Dict[str, float]:
    if not values:
        return {}
    return {"count": len(values), "mean": round(statistics.mean(values), 2),
            "median": round(statistics.median(values), 2),
            "min": round(min(values), 2), "max": round(max(values), 2)}


# --------------------------------------------------------------------------------------

def cmd_measure(args: argparse.Namespace) -> int:
    os.makedirs(args.out, exist_ok=True)
    for path in args.videos:
        info = probe(path)
        cuts = detect_cuts(path, args.threshold)
        shots = shots_from_cuts(cuts, info["duration"], args.min_shot)
        lengths = [b - a for a, b in shots]
        stem = os.path.splitext(os.path.basename(path))[0]
        record = dict(info)
        record.update({
            "threshold": args.threshold,
            "shots": [{"n": i + 1, "start": a, "end": b, "length": round(b - a, 2)} for i, (a, b) in enumerate(shots)],
            "shot_length": stats(lengths),
            "first_cut": shots[0][1] if len(shots) > 1 else None,
            "cuts_in_first_5s": sum(1 for a, _ in shots[1:] if a < 5.0),
        })
        if info["has_audio"]:
            record["loudness"] = loudness(path)
        sheet = os.path.join(args.out, stem + ".sheet.jpg")
        contact_sheet(path, shots, sheet, args.sheet_width)
        record["contact_sheet"] = sheet if os.path.isfile(sheet) else None
        out = os.path.join(args.out, stem + ".measure.json")
        with open(out, "w", encoding="utf-8") as handle:
            json.dump(record, handle, indent=2)
        sl = record["shot_length"]
        print(f"{stem}: {info['duration']:.1f}s {info['width']}x{info['height']} @ {info['fps']}fps · "
              f"{len(shots)} shots · ASL {sl.get('mean', 0)}s (median {sl.get('median', 0)}s) · "
              f"first cut {record['first_cut']}s · {record['cuts_in_first_5s']} cuts in first 5s")
        print(f"  -> {out}" + (f", {sheet}" if record["contact_sheet"] else ""))
    print("Cut detection misses dissolves and over-counts flashes; check the contact sheet before trusting a number.")
    return 0


def parse_subs(path: str) -> List[Dict[str, Any]]:
    text = open(path, encoding="utf-8-sig").read()
    cues = []
    for m in re.finditer(r"(\d+:)?(\d{1,2}):(\d{2})[.,](\d{3})\s*-->\s*(\d+:)?(\d{1,2}):(\d{2})[.,](\d{3})[^\n]*\n(.*?)(?:\n\s*\n|\Z)",
                         text, re.S):
        def secs(h, mi, s, ms):
            return (int(h[:-1]) if h else 0) * 3600 + int(mi) * 60 + int(s) + int(ms) / 1000
        body = re.sub(r"<[^>]+>|\{[^}]+\}", "", m.group(9)).strip()
        if body:
            cues.append({"start": secs(*m.group(1, 2, 3, 4)), "end": secs(*m.group(5, 6, 7, 8)), "text": body})
    return cues


def cmd_transcript(args: argparse.Namespace) -> int:
    record = json.load(open(args.measure, encoding="utf-8"))
    cues = parse_subs(args.subtitles)
    if not cues:
        fail("no cues found; SRT or WebVTT expected")
    words = sum(len(c["text"].split()) for c in cues)
    cjk = sum(1 for c in cues for ch in c["text"] if "一" <= ch <= "鿿" or "぀" <= ch <= "ヿ" or "가" <= ch <= "힯")
    speech = sum(c["end"] - c["start"] for c in cues)
    record["transcript"] = {
        "file": args.subtitles, "cues": len(cues), "words": words, "cjk_chars": cjk,
        "speech_seconds": round(speech, 2),
        "speech_share": round(speech / record["duration"], 3) if record["duration"] else None,
        "words_per_speech_second": round(words / speech, 2) if speech and not cjk else None,
        "chars_per_speech_second": round(cjk / speech, 2) if speech and cjk else None,
        "first_line_at": round(cues[0]["start"], 2),
        "lines_per_minute": round(len(cues) / (record["duration"] / 60), 1) if record["duration"] else None,
    }
    with open(args.measure, "w", encoding="utf-8") as handle:
        json.dump(record, handle, indent=2)
    t = record["transcript"]
    print(f"{os.path.basename(args.measure)}: {t['cues']} lines, speech {t['speech_share']:.0%} of runtime, "
          f"first line at {t['first_line_at']}s, {t['words_per_speech_second'] or t['chars_per_speech_second']} "
          f"{'words' if t['words_per_speech_second'] else 'chars'}/s while speaking")
    return 0


def cmd_audio(args: argparse.Namespace) -> int:
    info = probe(args.video)
    if not info["has_audio"]:
        fail("no audio stream")
    sil = silences(args.video, args.noise_db, args.min_silence)
    total_sil = sum((e or info["duration"]) - s for s, e in sil)
    lo = loudness(args.video)
    print(f"{args.video}: {info['duration']:.1f}s, silence {total_sil:.1f}s ({total_sil / info['duration']:.0%})")
    if lo:
        print(f"  loudness {lo['lufs']:.1f} LUFS, true peak {lo['true_peak']:.1f} dBTP, LRA {lo['lra']:.1f}")
    for s, e in sil:
        print(f"  silent {s:6.2f} - {e if e is not None else 'end'}")
    return 0


def cmd_profile(args: argparse.Namespace) -> int:
    records = [json.load(open(p, encoding="utf-8")) for p in args.measures]
    records.sort(key=lambda r: r["file"])
    opening = records[:args.opening]
    rest = records[args.opening:]

    def summary(group: List[Dict[str, Any]]) -> Dict[str, Any]:
        lengths = [s["length"] for r in group for s in r["shots"]]
        return {
            "episodes": len(group),
            "episode_seconds": stats([r["duration"] for r in group]),
            "shot_length": stats(lengths),
            "first_cut": stats([r["first_cut"] for r in group if r.get("first_cut")]),
            "first_line_at": stats([r["transcript"]["first_line_at"] for r in group if r.get("transcript")]),
            "speech_share": stats([r["transcript"]["speech_share"] for r in group if r.get("transcript")]),
            "lufs": stats([r["loudness"]["lufs"] for r in group if r.get("loudness")]),
        }
    result = {"all": summary(records), "opening": summary(opening) if opening else None,
              "rest": summary(rest) if rest else None}
    print(json.dumps(result, indent=2))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(result, handle, indent=2)
    return 0


def cmd_shots(args: argparse.Namespace) -> int:
    record = json.load(open(args.measure, encoding="utf-8"))
    os.makedirs(args.out, exist_ok=True)
    for shot in record["shots"]:
        a, b = shot["start"], shot["end"]
        for tag, t in (("first", a + 0.05), ("mid", (a + b) / 2), ("last", max(a, b - 0.08))):
            out = os.path.join(args.out, f"shot{shot['n']:03d}_{tag}.jpg")
            subprocess.run([binary("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}",
                            "-i", record["file"], "-frames:v", "1", "-vf", f"scale={args.width}:-2", out], check=False)
    print(f"{len(record['shots'])} shots -> {args.out}/shotNNN_{{first,mid,last}}.jpg")
    return 0


def cmd_qc(args: argparse.Namespace) -> int:
    info = probe(args.video)
    notes: List[str] = []
    dur = info["duration"]
    print(f"{args.video}: {dur:.2f}s {info['width']}x{info['height']} @ {info['fps']}fps")
    if args.expect and abs(dur - args.expect) > max(0.5, args.expect * 0.1):
        notes.append(f"duration {dur:.1f}s differs from the planned {args.expect:.1f}s by more than 10%")

    err = ffmpeg_stderr(["-i", args.video, "-an", "-vf", "blackdetect=d=0.03:pix_th=0.06", "-f", "null", "-"])
    for s, e in re.findall(r"black_start:([0-9.]+) black_end:([0-9.]+)", err):
        s, e = float(s), float(e)
        if e <= args.fade_in + 0.1 and s < 0.05:  # an intended opening fade
            continue
        if e < dur - 0.6:  # the closing fade is intended
            notes.append(f"black frames {s:.2f}-{e:.2f}s (a gap or flash at a join?)")

    tail = max(0.0, dur - 2.5)
    err = ffmpeg_stderr(["-ss", f"{tail:.2f}", "-i", args.video, "-an", "-vf", "freezedetect=n=0.003:d=1.0", "-f", "null", "-"])
    if "freeze_start" in err:
        notes.append("the last seconds freeze; the skill wants the episode to end on movement")

    cuts = detect_cuts(args.video, args.threshold)
    shots = shots_from_cuts(cuts, dur, 0.4)
    lengths = [b - a for a, b in shots]
    if lengths:
        asl = statistics.mean(lengths)
        print(f"  shots {len(shots)}, average {asl:.2f}s, longest {max(lengths):.2f}s, first cut at {shots[0][1]:.2f}s")
        if args.target_asl and asl > args.target_asl * 1.5:
            notes.append(f"average shot {asl:.1f}s is well above the {args.target_asl}s target")
        long_ones = [f"{a:.1f}s" for a, b in shots if b - a > args.max_shot]
        if long_ones:
            notes.append(f"shots longer than {args.max_shot}s start at {', '.join(long_ones[:8])}")

    if info["has_audio"]:
        lo = loudness(args.video)
        if lo:
            print(f"  loudness {lo['lufs']:.1f} LUFS, true peak {lo['true_peak']:.1f} dBTP")
            if abs(lo["lufs"] - args.target_lufs) > 1.0:
                notes.append(f"loudness {lo['lufs']:.1f} LUFS is off the {args.target_lufs} target by more than 1 LU")
            if lo["true_peak"] > args.true_peak + 0.1:
                notes.append(f"true peak {lo['true_peak']:.1f} dBTP above {args.true_peak}")
        for s, e in silences(args.video, -50, args.max_silence):
            notes.append(f"near-silence {s:.2f}-{e if e is not None else dur:.2f}s (dropout at a join, or intended?)")
    else:
        notes.append("no audio stream")

    if notes:
        print("look at:")
        for n in notes:
            print("  - " + n)
    else:
        print("nothing flagged. Still watch it on a phone: first 3s, every cut, last 2s, subtitles vs faces.")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("measure")
    p.add_argument("videos", nargs="+")
    p.add_argument("--out", default="measure")
    p.add_argument("--threshold", type=float, default=0.3, help="scene-change threshold (0.2-0.4)")
    p.add_argument("--min-shot", type=float, default=0.3)
    p.add_argument("--sheet-width", type=int, default=200)
    p.set_defaults(func=cmd_measure)

    p = sub.add_parser("transcript")
    p.add_argument("measure")
    p.add_argument("subtitles")
    p.set_defaults(func=cmd_transcript)

    p = sub.add_parser("audio")
    p.add_argument("video")
    p.add_argument("--noise-db", type=float, default=-35)
    p.add_argument("--min-silence", type=float, default=0.4)
    p.set_defaults(func=cmd_audio)

    p = sub.add_parser("profile")
    p.add_argument("measures", nargs="+")
    p.add_argument("--opening", type=int, default=3, help="how many first episodes to report apart")
    p.add_argument("--out")
    p.set_defaults(func=cmd_profile)

    p = sub.add_parser("shots")
    p.add_argument("measure")
    p.add_argument("--out", default="shots")
    p.add_argument("--width", type=int, default=360)
    p.set_defaults(func=cmd_shots)

    p = sub.add_parser("qc")
    p.add_argument("video")
    p.add_argument("--expect", type=float, help="planned duration in seconds")
    p.add_argument("--fade-in", type=float, default=0.0, help="opening fade length; black inside it is intended")
    p.add_argument("--target-lufs", type=float, default=-14.0)
    p.add_argument("--true-peak", type=float, default=-1.5)
    p.add_argument("--target-asl", type=float, default=2.5, help="target average shot length")
    p.add_argument("--max-shot", type=float, default=6.0)
    p.add_argument("--max-silence", type=float, default=1.5)
    p.add_argument("--threshold", type=float, default=0.3)
    p.set_defaults(func=cmd_qc)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
