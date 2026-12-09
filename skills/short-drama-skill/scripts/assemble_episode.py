#!/usr/bin/env python3
"""Assemble an episode: cut clips and stills, place dialogue/SFX, mix music, burn karaoke subs.

Reads <episode>/edit.json and <episode>/subtitles.json, writes <episode>/subtitles.ass
(and optionally out/<name>.srt) and the finished video. Requires ffmpeg/ffprobe
with libass on PATH (or common install dirs).

What edit.json can hold (references/edit-and-subtitles.md has the full schema):
  clips     video clips (in/out trims, gain_db, mute) and stills (duration, motion:
            push_in, pull_out, pan_left, pan_right, pan_up, pan_down, none)
  audio     placed tracks on the timeline: dialogue lines, VO, SFX, ambience
            ({file, at | clip+at, gain_db, fade_in, fade_out, duration})
  music     one bed: gain_db, duck, loop, start, fade_in, fade_out
  overlays  on-screen text added in the edit: title cards, [ON SCREEN] beats
            ({text, start, end | clip-relative, style: title|card|caption, position})
  subtitles, loudness, width/height/fps, fade_in/fade_out, output

Examples
--------
  python3 scripts/assemble_episode.py --episode ep01 --dry-run
  python3 scripts/assemble_episode.py --episode ep01 --srt --contact-sheet --qc
  python3 scripts/assemble_episode.py --episode ep01 --no-subtitles      # clean master
  python3 scripts/assemble_episode.py --episode ep01 --subtitles-file subtitles.es.json --output out/ep01_es.mp4

Python 3.9+, standard library only. Still/overlay/track features ported from
drama-skills' edit_tool.py (MIT).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

MINIMUM_PYTHON = (3, 9)
if sys.version_info < MINIMUM_PYTHON:
    raise SystemExit("assemble_episode.py requires Python 3.9 or newer")


# --------------------------------------------------------------------------------------
# shell / ffmpeg discovery
# --------------------------------------------------------------------------------------

def find_binary(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    for base in ("~/.local/bin", "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin"):
        candidate = os.path.expanduser(os.path.join(base, name))
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    fail(f"{name} not found. Install FFmpeg and make sure it is on PATH.")


def run(cmd: Sequence[str], cwd: str, dry: bool = False, quiet: bool = True) -> subprocess.CompletedProcess:
    if dry:
        print("  " + " ".join(shell_quote(c) for c in cmd))
        return subprocess.CompletedProcess(cmd, 0, "", "")
    proc = subprocess.run(
        list(cmd),
        cwd=cwd,
        stdout=subprocess.PIPE if quiet else None,
        stderr=subprocess.PIPE if quiet else None,
        universal_newlines=True,
    )
    if proc.returncode != 0:
        if quiet:
            print(proc.stderr or "", file=sys.stderr)
        fail(f"command failed ({proc.returncode}): {' '.join(cmd[:4])} ...")
    return proc


def display_path(path: str, base: str) -> str:
    rel = os.path.relpath(path, base)
    return rel if not rel.startswith("..") else path


def shell_quote(value: str) -> str:
    if re.fullmatch(r"[A-Za-z0-9_./:=+@{}-]+", value or ""):
        return value
    return "'" + value.replace("'", "'\\''") + "'"


def fail(message: str) -> None:
    print("error: " + message, file=sys.stderr)
    raise SystemExit(1)


def warn(message: str) -> None:
    print("warn:  " + message)


# --------------------------------------------------------------------------------------
# media probing
# --------------------------------------------------------------------------------------

def probe(path: str, cwd: str, ffprobe: str) -> Dict[str, Any]:
    if not os.path.isfile(os.path.join(cwd, path)) and not os.path.isfile(path):
        fail(f"clip not found: {path}")
    proc = subprocess.run(
        [
            ffprobe, "-v", "error", "-print_format", "json",
            "-show_format", "-show_streams", path,
        ],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
    )
    if proc.returncode != 0:
        fail(f"ffprobe could not read {path}: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def media_info(path: str, cwd: str, ffprobe: str) -> Dict[str, Any]:
    data = probe(path, cwd, ffprobe)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    try:
        duration = float(data.get("format", {}).get("duration") or 0.0)
    except (TypeError, ValueError):
        duration = 0.0
    if duration <= 0 and video is not None:
        try:
            duration = float(video.get("duration") or 0.0)
        except (TypeError, ValueError):
            duration = 0.0
    return {
        "duration": duration,
        "has_audio": audio is not None,
        "width": int(video.get("width") or 0) if video else 0,
        "height": int(video.get("height") or 0) if video else 0,
    }


# --------------------------------------------------------------------------------------
# subtitles
# --------------------------------------------------------------------------------------

def hex_to_ass_colour(value: str, alpha: str = "00") -> str:
    """#RRGGBB -> &HAABBGGRR."""
    raw = (value or "").strip().lstrip("#")
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    if len(raw) == 8:  # already RRGGBBAA
        raw = raw[:6]
    if not re.fullmatch(r"[0-9a-fA-F]{6}", raw):
        fail(f"invalid colour {value!r}; use #RRGGBB")
    rr, gg, bb = raw[0:2], raw[2:4], raw[4:6]
    return f"&H{alpha}{bb}{gg}{rr}".upper()


def ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    total_cs = int(round(seconds * 100))
    cs = total_cs % 100
    total_s = total_cs // 100
    s = total_s % 60
    m = (total_s // 60) % 60
    h = total_s // 3600
    return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"


def ass_escape(text: str) -> str:
    return (
        (text or "")
        .replace("\\", "\\\\")
        .replace("{", "\\{")
        .replace("}", "\\}")
        .replace("\r", "")
        .replace("\n", " ")
    )


def tokenize(text: str) -> List[str]:
    text = (text or "").strip()
    if not text:
        return []
    if " " in text:
        return [tok for tok in re.split(r"\s+", text) if tok]
    return list(text)


def cjk_ratio(text: str) -> float:
    if not text:
        return 0.0
    cjk = sum(
        1 for ch in text
        if "\u4e00" <= ch <= "\u9fff" or "\u3040" <= ch <= "\u30ff" or "\uac00" <= ch <= "\ud7af"
    )
    return cjk / max(1, len(text))


def joiner_for(tokens: Sequence[str]) -> str:
    if not tokens:
        return ""
    # Latin-like text uses spaces; CJK-like text does not.
    return "" if all(len(t) <= 2 and not t.isascii() for t in tokens) else " "


def balance_lines(tokens: Sequence[str], count: int) -> List[List[str]]:
    """Split tokens into `count` lines with even visual weight, preferring punctuation."""
    if count <= 1 or len(tokens) <= count:
        return [list(tokens)]
    sep = joiner_for(tokens)
    lengths = [len(tok) + (len(sep) if i else 0) for i, tok in enumerate(tokens)]
    total = sum(lengths)
    cumulative: List[float] = []
    running = 0.0
    for value in lengths:
        running += value
        cumulative.append(running)
    cuts = [0]
    for part in range(1, count):
        ideal = total * part / count
        best_index = None
        best_score = None
        min_index = cuts[-1] + 1
        max_index = len(tokens) - (count - part)
        for index in range(min_index, max_index):
            score = abs(cumulative[index - 1] - ideal)
            last_word = tokens[index - 1]
            if last_word.endswith((".", "?", "!", ",", ";", ":")):
                score -= 6.0
            if last_word.lower().strip(".,?!") in {
                "a", "an", "the", "and", "but", "or", "to", "of", "in", "on",
                "at", "for", "with", "you", "i", "he", "she", "it", "we", "they",
            }:
                score += 2.0
            if best_score is None or score < best_score:
                best_score = score
                best_index = index
        cuts.append(best_index if best_index is not None else min_index)
    cuts.append(len(tokens))
    return [list(tokens[cuts[i]:cuts[i + 1]]) for i in range(count)]


def split_for_cues(tokens: Sequence[str], max_chars: int, max_lines: int) -> List[List[str]]:
    """Split a long line into cue-sized chunks, preferring sentence boundaries."""
    if not tokens:
        return []
    sep = joiner_for(tokens)
    budget = max_chars * max_lines

    def width(items: Sequence[str]) -> int:
        return sum(len(tok) + (len(sep) if i else 0) for i, tok in enumerate(items))

    chunks: List[List[str]] = []
    current: List[str] = []
    for tok in tokens:
        extra = len(tok) + (len(sep) if current else 0)
        if current and width(current) + extra > budget:
            cut = len(current)
            for j in range(len(current) - 1, -1, -1):
                if current[j].endswith((".", "?", "!", ",", ";", ":")):
                    cut = j + 1
                    break
            if cut <= 0:
                cut = len(current)
            chunks.append(current[:cut])
            current = current[cut:]
        current.append(tok)
    if current:
        chunks.append(current)
    # No orphans: a cue of one or two short words after a longer one reads as a
    # mistake. Re-split the last two chunks evenly instead.
    if len(chunks) > 1 and (len(chunks[-1]) <= 2 or width(chunks[-1]) < max_chars // 2):
        merged = chunks[-2] + chunks[-1]
        if width(merged) <= budget * 1.15:
            chunks[-2:] = [merged]
        else:
            chunks[-2:] = balance_lines(merged, 2)
    return chunks


def width_of(items: Sequence[str], sep: str) -> int:
    return sum(len(tok) + (len(sep) if i else 0) for i, tok in enumerate(items))


def wrap_tokens(tokens: Sequence[str], max_chars: int, max_lines: int) -> List[List[List[str]]]:
    """Cue -> line -> tokens. Cues break at punctuation; lines break by width."""
    if not tokens:
        return []
    sep = joiner_for(tokens)
    cues: List[List[List[str]]] = []
    for chunk in split_for_cues(tokens, max_chars, max_lines):
        lines: List[List[str]] = [[]]
        length = 0
        for tok in chunk:
            extra = (len(sep) if lines[-1] else 0) + len(tok)
            if lines[-1] and length + extra > max_chars:
                lines.append([tok])
                length = len(tok)
            else:
                lines[-1].append(tok)
                length += extra
        count = min(len(lines), max_lines) if width_of(chunk, sep) <= max_chars * max_lines * 1.15 else len(lines)
        cues.append(balance_lines(chunk, count) if count > 1 else [chunk])
    return cues


def distribute(tokens: Sequence[str], start: float, end: float) -> List[Tuple[str, float, float]]:
    """Split a window across tokens by character weight."""
    if not tokens:
        return []
    weights = [max(1.0, len(t) + (1.0 if t.isascii() else 0.6)) for t in tokens]
    total = sum(weights)
    span = max(0.0, end - start)
    out: List[Tuple[str, float, float]] = []
    cursor = start
    for i, (tok, weight) in enumerate(zip(tokens, weights)):
        if i == len(tokens) - 1:
            token_end = end
        else:
            token_end = cursor + span * (weight / total)
        out.append((tok, cursor, max(cursor + 0.01, token_end)))
        cursor = token_end
    return out


def normalise_words(line: Dict[str, Any], tokens: Sequence[str], start: float, end: float) -> List[Tuple[str, float, float]]:
    raw = line.get("words")
    if not isinstance(raw, list) or not raw:
        return distribute(tokens, start, end)
    words: List[Tuple[str, float, float]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        word = str(item.get("w") or item.get("word") or "")
        try:
            ws = float(item.get("s", item.get("start", 0.0)))
            we = float(item.get("e", item.get("end", ws + 0.05)))
        except (TypeError, ValueError):
            continue
        if word:
            words.append((word, ws, max(ws + 0.01, we)))
    if len(words) != len(tokens):
        warn(f"word timings for {line.get('text','')[:32]!r} do not match the text; distributing instead")
        return distribute(tokens, start, end)
    return words


def build_ass(
    subtitles: Optional[Dict[str, Any]],
    width: int,
    height: int,
    overlays: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[str, List[Dict[str, Any]]]:
    """Subtitle cues (karaoke or plain) plus optional on-screen text overlays, as one ASS file."""
    subtitles = subtitles or {}
    style = subtitles.get("style") or {}
    lines = subtitles.get("lines") or []
    if not isinstance(lines, list):
        fail("subtitles.json 'lines' must be a list")
    font = str(style.get("font") or "Arial")
    size_pct = float(style.get("size_pct") or 5.2)
    font_size = max(12, int(round(height * size_pct / 100.0)))
    primary = hex_to_ass_colour(str(style.get("primary") or "#FFFFFF"))
    highlight = hex_to_ass_colour(str(style.get("highlight") or "#FFD54A"))
    outline = hex_to_ass_colour(str(style.get("outline") or "#000000"))
    outline_px = float(style.get("outline_px") or max(1.8, height * 0.0021))
    shadow_px = float(style.get("shadow_px") or 0.0)
    margin_v_pct = float(style.get("margin_v_pct") or (9.0 if width > height else 22.0))
    margin_v = int(round(height * margin_v_pct / 100.0))
    margin_h = int(round(width * 0.055))
    hold = float(style.get("hold", 0.25))
    sample = " ".join(str(item.get("text") or "") for item in lines if isinstance(item, dict))
    if cjk_ratio(sample) > 0.3:
        default_chars = int((width * 0.86) / max(12.0, float(font_size)))
        if font.strip().lower() in ("", "arial", "helvetica", "helvetica neue", "sans-serif"):
            font = "Noto Sans CJK SC"
    else:
        default_chars = int((width * 0.88) / max(12.0, font_size * 0.52))
    max_chars = int(style.get("max_chars") or max(8, min(40, default_chars)))
    max_lines = int(style.get("max_lines") or 2)
    bold = -1 if style.get("bold", True) else 0
    uppercase = bool(style.get("uppercase", False))
    show_speaker = bool(style.get("show_speaker", False))
    mode = str(subtitles.get("mode") or "word").lower()
    title_size = int(font_size * 1.5)
    card_size = int(font_size * 1.1)

    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,{font},{font_size},{primary},{primary},{outline},&H64000000,{bold},0,0,0,100,100,0,0,1,{outline_px:.2f},{shadow_px:.2f},2,{margin_h},{margin_h},{margin_v},1
Style: Speaker,{font},{max(14, int(font_size * 0.55))},{primary},{primary},{outline},&H64000000,{bold},0,0,0,100,100,0,0,1,{max(1.0, outline_px * 0.7):.2f},0,2,{margin_h},{margin_h},{margin_v + int(font_size * 1.25)},1
Style: Title,{font},{title_size},{primary},{primary},{outline},&H64000000,-1,0,0,0,100,100,2,0,1,{outline_px * 1.2:.2f},0,5,{margin_h},{margin_h},0,1
Style: Card,{font},{card_size},{primary},{primary},&H00000000,&H96000000,-1,0,0,0,100,100,0,0,3,{max(6.0, card_size * 0.35):.2f},0,8,{margin_h},{margin_h},{int(height * 0.12)},1
Style: Caption,{font},{int(font_size * 0.8)},{primary},{primary},{outline},&H64000000,0,0,0,0,100,100,0,0,1,{outline_px * 0.8:.2f},0,8,{margin_h},{margin_h},{int(height * 0.1)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    resolved: List[Dict[str, Any]] = []
    for raw in lines:
        if not isinstance(raw, dict):
            continue
        text = str(raw.get("text") or "").strip()
        if not text:
            continue
        try:
            start = float(raw.get("start", 0.0))
            end = float(raw.get("end", start + 0.1))
        except (TypeError, ValueError):
            fail(f"line has non-numeric start/end: {raw!r}")
        words = raw.get("words")
        if uppercase:
            text = text.upper()
            if isinstance(words, list):
                words = [dict(w, w=str(w.get("w") or w.get("word") or "").upper()) if isinstance(w, dict) else w for w in words]
        resolved.append({
            "speaker": re.sub(r"[,\n]", " ", str(raw.get("speaker") or "")).strip(),
            "start": start,
            "end": max(start + 0.05, end),
            "text": text,
            "words": words,
        })
    resolved.sort(key=lambda item: (item["start"], item["end"]))

    # First pass: cue groups with their timings.
    pending: List[Dict[str, Any]] = []
    for line in resolved:
        tokens = tokenize(line["text"])
        if not tokens:
            continue
        word_times = normalise_words(line, tokens, line["start"], line["end"])
        groups = wrap_tokens([t for t, _, _ in word_times], max_chars, max_lines)
        index = 0
        for group in groups:
            flat = [tok for line_tokens in group for tok in line_tokens]
            chunk = word_times[index:index + len(flat)]
            index += len(flat)
            if chunk:
                pending.append({"group": group, "chunk": chunk, "speaker": line["speaker"]})
    # Let each cue linger a little after its last word, never into the next cue.
    for i, cue in enumerate(pending):
        end = cue["chunk"][-1][2]
        nxt = pending[i + 1]["chunk"][0][1] if i + 1 < len(pending) else end + hold
        cue["end"] = max(end, min(end + hold, nxt - 0.02))

    events: List[str] = []
    cues_out: List[Dict[str, Any]] = []
    for cue in pending:
        group, chunk, speaker = cue["group"], cue["chunk"], cue["speaker"]
        sep = joiner_for([t for t, _, _ in chunk])
        cue_text = "\\N".join(sep.join(ass_escape(tok) for tok in line_tokens) for line_tokens in group)
        plain = "\n".join(sep.join(line_tokens) for line_tokens in group)
        cue_start, cue_end = chunk[0][1], cue["end"]
        cues_out.append({"start": cue_start, "end": cue_end, "text": cue_text, "plain": plain, "speaker": speaker})
        if show_speaker and speaker:
            events.append("Dialogue: 0,{},{},Speaker,{},0,0,0,,{}".format(
                ass_time(cue_start), ass_time(max(cue_end, cue_start + 0.2)), speaker, ass_escape(speaker.upper())))
        if mode == "line":
            events.append("Dialogue: 0,{},{},Main,{},0,0,0,,{}".format(
                ass_time(cue_start), ass_time(cue_end), speaker, cue_text))
            continue
        # Word-by-word karaoke: the whole cue stays visible, the current word is lit.
        for active in range(len(chunk)):
            start = chunk[active][1]
            end = chunk[active + 1][1] if active + 1 < len(chunk) else cue_end
            if end <= start:
                end = start + 0.05
            pieces: List[str] = []
            running = 0
            for line_no, line_tokens in enumerate(group):
                if line_no:
                    pieces.append("\\N")
                for token_index, word in enumerate(line_tokens):
                    if token_index:
                        pieces.append(sep)
                    if running == active:
                        pieces.append("{\\c" + highlight + "\\fscx104\\fscy104}" + ass_escape(word)
                                      + "{\\c" + primary + "\\fscx100\\fscy100}")
                    else:
                        pieces.append(ass_escape(word))
                    running += 1
            events.append("Dialogue: 0,{},{},Main,{},0,0,0,,{}".format(
                ass_time(start), ass_time(max(end, start + 0.02)), speaker, "".join(pieces)))

    for item in overlays or []:
        style_name = {"title": "Title", "card": "Card", "caption": "Caption"}.get(str(item.get("style") or "card").lower(), "Card")
        position = str(item.get("position") or "").lower()
        align = {"top": "\\an8", "center": "\\an5", "middle": "\\an5", "bottom": "\\an2"}.get(position, "")
        fade = int(float(item.get("fade", 0.2)) * 1000)
        text = "\\N".join(ass_escape(part) for part in str(item.get("text") or "").split("\n"))
        tags = "{" + align + (f"\\fad({fade},{fade})" if fade else "") + "}"
        events.append("Dialogue: 1,{},{},{},,0,0,0,,{}".format(
            ass_time(float(item["start"])), ass_time(float(item["end"])), style_name, tags + text))

    return head + "\n".join(events) + "\n", cues_out


def shift_clip_times(item: Dict[str, Any], clip_offsets: Dict[str, float], what: str) -> None:
    """Turn clip-local times ('clip' + start/end or 'at') into episode times, in place."""
    clip = item.get("clip")
    if clip is None:
        return
    if clip not in clip_offsets:
        fail(f"{what} refers to unknown clip id {clip!r}")
    offset = clip_offsets[clip]
    for key in ("start", "end", "at"):
        if key in item and item[key] is not None:
            item[key] = float(item[key]) + offset
    words = item.get("words")
    if isinstance(words, list):
        for word in words:
            if isinstance(word, dict):
                for key in ("s", "e", "start", "end"):
                    if key in word:
                        word[key] = float(word[key]) + offset
    item["clip"] = None


def load_subtitles(path: str, cwd: str, clip_offsets: Dict[str, float]) -> Dict[str, Any]:
    full = path if os.path.isabs(path) else os.path.join(cwd, path)
    if not os.path.isfile(full):
        fail(f"subtitles file not found: {path}")
    with open(full, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        fail("subtitles.json must contain an object")
    lines = data.get("lines") or []
    if not isinstance(lines, list):
        fail("subtitles.json 'lines' must be a list")
    for line in lines:
        if isinstance(line, dict):
            try:
                shift_clip_times(line, clip_offsets, "subtitle line")
            except (TypeError, ValueError):
                fail(f"subtitle line for clip {line.get('clip')!r} needs numeric start and end")
    return data


# --------------------------------------------------------------------------------------
# edit plan
# --------------------------------------------------------------------------------------

DEFAULTS = {
    "width": 1080,
    "height": 1920,
    "fps": 30,
    "crf": 18,
    "preset": "medium",
    "loudness": {"target_lufs": -14.0, "true_peak": -1.5, "lra": 11.0},
    "fade_out": 0.35,
    "fade_in": 0.0,
}
STILL_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
MOTIONS = {"none", "push_in", "pull_out", "pan_left", "pan_right", "pan_up", "pan_down"}


def load_edit(path: str) -> Dict[str, Any]:
    if not os.path.isfile(path):
        fail(f"edit.json not found: {path}")
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        fail("edit.json must contain an object")
    plan = dict(DEFAULTS)
    plan.update(data)
    clips = plan.get("clips")
    if not isinstance(clips, list) or not clips:
        fail("edit.json needs a non-empty 'clips' list")
    for i, clip in enumerate(clips):
        if not isinstance(clip, dict) or not clip.get("file"):
            fail(f"clip {i + 1} needs a 'file'")
        if is_still(clip) and not clip.get("duration"):
            fail(f"still {clip['file']} needs a 'duration' in seconds")
        if str(clip.get("motion") or "none") not in MOTIONS:
            fail(f"clip {clip['file']}: motion must be one of {sorted(MOTIONS)}")
    return plan


def is_still(clip: Dict[str, Any]) -> bool:
    return os.path.splitext(str(clip.get("file") or ""))[1].lower() in STILL_EXT


def clip_timeline(
    plan: Dict[str, Any], cwd: str, ffprobe: str, allow_missing: bool = False,
) -> Tuple[List[Dict[str, Any]], float]:
    prepared: List[Dict[str, Any]] = []
    offsets: Dict[str, float] = {}
    cursor = 0.0
    for i, clip in enumerate(plan["clips"]):
        exists = os.path.isfile(os.path.join(cwd, clip["file"])) or os.path.isfile(clip["file"])
        still = is_still(clip)
        if still:
            if not exists and not allow_missing:
                fail(f"still not found: {clip['file']}")
            start, end = 0.0, float(clip["duration"])
            info = {"duration": end, "has_audio": False, "width": 0, "height": 0}
        else:
            if exists:
                info = media_info(clip["file"], cwd, ffprobe)
            elif allow_missing:
                info = {"duration": 0.0, "has_audio": True, "width": 0, "height": 0}
            else:
                fail(f"clip not found: {clip['file']}")
            start = float(clip.get("in") or 0.0)
            end_value = clip.get("out")
            if end_value is None and not exists:
                fail(f"clip {clip['file']} is missing and has no 'out'; cannot compute the timeline")
            try:
                end = float(end_value) if end_value is not None else info["duration"]
            except (TypeError, ValueError):
                fail(f"clip {clip['file']}: out must be a number of seconds")
            if exists and info["duration"] and end > info["duration"] + 0.05:
                warn(f"{clip['file']}: out {end:.2f}s is past the clip's end ({info['duration']:.2f}s); using the clip's end")
                end = info["duration"]
        if end <= start:
            fail(f"clip {clip['file']}: out ({end}) must be greater than in ({start})")
        duration = end - start
        prepared.append({
            "index": i,
            "file": clip["file"],
            "in": start,
            "out": end,
            "duration": duration,
            "still": still,
            "motion": str(clip.get("motion") or "none"),
            "mute": bool(clip.get("mute", False)),
            "gain_db": float(clip.get("gain_db") or 0.0),
            "has_audio": info["has_audio"],
            "width": info["width"],
            "height": info["height"],
            "offset": cursor,
        })
        clip_id = clip.get("id")
        if clip_id:
            if clip_id in offsets:
                fail(f"duplicate clip id {clip_id!r}")
            offsets[clip_id] = cursor
        cursor += duration
    return prepared, cursor


def still_filter(idx: int, clip: Dict[str, Any], width: int, height: int, fps: Any) -> str:
    """A still held for its duration, with an optional slow camera move (Ken Burns)."""
    frames = max(1, int(round(clip["duration"] * float(fps))))
    motion = clip["motion"]
    base = (f"[{idx}:v]scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,"
            f"crop={width * 2}:{height * 2},setsar=1")
    if motion == "none":
        # the input is looped for exactly the clip duration (see main)
        return (f"{base},scale={width}:{height},fps={fps},trim=end_frame={frames},"
                f"setpts=N/({fps}*TB),format=yuv420p[v{idx}]")
    amount = 0.10
    zoom = {"push_in": f"1+{amount}*on/{frames}", "pull_out": f"{1 + amount}-{amount}*on/{frames}"}.get(motion, f"{1 + amount}")
    x = {"pan_left": f"(iw-iw/zoom)*(1-on/{frames})", "pan_right": f"(iw-iw/zoom)*on/{frames}"}.get(motion, "(iw-iw/zoom)/2")
    y = {"pan_up": f"(ih-ih/zoom)*(1-on/{frames})", "pan_down": f"(ih-ih/zoom)*on/{frames}"}.get(motion, "(ih-ih/zoom)/2")
    return (f"{base},zoompan=z='{zoom}':x='{x}':y='{y}':d={frames}:s={width}x{height}:fps={fps},"
            f"setsar=1,format=yuv420p[v{idx}]")


def build_concat_filter(
    clips: List[Dict[str, Any]],
    plan: Dict[str, Any],
    total: float,
    music_index: Optional[int],
    tracks: List[Dict[str, Any]],
) -> Tuple[str, str, str]:
    width = int(plan["width"])
    height = int(plan["height"])
    if width % 2 or height % 2:
        fail("width and height must be even numbers")
    fps = plan["fps"]
    parts: List[str] = []
    for clip in clips:
        idx = clip["index"]
        if clip["still"]:
            parts.append(still_filter(idx, clip, width, height, fps))
        else:
            parts.append(
                f"[{idx}:v]trim=start={clip['in']:.3f}:end={clip['out']:.3f},"
                f"setpts=PTS-STARTPTS,fps={fps},"
                f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,"
                f"setsar=1,format=yuv420p[v{idx}]"
            )
        if clip["has_audio"] and not clip["mute"]:
            # apad + atrim: a clip whose audio is shorter than its picture must not
            # pull every later clip out of sync.
            parts.append(
                f"[{idx}:a]atrim=start={clip['in']:.3f}:end={clip['out']:.3f},"
                f"asetpts=PTS-STARTPTS,aresample=48000,"
                f"aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"volume={clip['gain_db']:.1f}dB,apad,atrim=0:{clip['duration']:.3f}[a{idx}]"
            )
        else:
            parts.append(
                f"anullsrc=channel_layout=stereo:sample_rate=48000,"
                f"atrim=0:{clip['duration']:.3f},asetpts=PTS-STARTPTS[a{idx}]"
            )
    joined = "".join(f"[v{c['index']}][a{c['index']}]" for c in clips)
    parts.append(f"{joined}concat=n={len(clips)}:v=1:a=1[vc][ac]")

    # Placed tracks: dialogue / VO / SFX / ambience, on the episode timeline.
    dialogue_bus = "[ac]"
    if tracks:
        labels = ["[ac]"]
        for n, track in enumerate(tracks):
            idx = track["input"]
            delay_ms = int(round(track["at"] * 1000))
            chain = f"[{idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
            if track.get("trim") is not None:
                chain += f",atrim=0:{float(track['trim']):.3f},asetpts=PTS-STARTPTS"
            chain += f",volume={float(track.get('gain_db') or 0):.1f}dB"
            if track.get("fade_in"):
                chain += f",afade=t=in:d={float(track['fade_in']):.3f}"
            if track.get("fade_out") and track.get("trim") is not None:
                fo = float(track["fade_out"])
                chain += f",afade=t=out:st={max(0.0, float(track['trim']) - fo):.3f}:d={fo:.3f}"
            chain += f",adelay={delay_ms}|{delay_ms}[t{n}]"
            parts.append(chain)
            labels.append(f"[t{n}]")
        parts.append("".join(labels) + f"amix=inputs={len(labels)}:duration=first:dropout_transition=0:normalize=0[dlgmix]")
        dialogue_bus = "[dlgmix]"

    music = plan.get("music") or {}
    if not (music.get("file") and music_index is not None):
        return ";".join(parts), "[vc]", dialogue_bus

    gain = float(music.get("gain_db", -24.0))
    fade = float(music.get("fade_out", 1.0) or 0.0)
    fade_in = float(music.get("fade_in", 0.0) or 0.0)
    start = float(music.get("start", 0.0) or 0.0)
    length = max(0.0, total - start)
    music_filter = (
        f"[{music_index}:a]atrim=start={float(music.get('in', 0.0) or 0.0):.3f},asetpts=PTS-STARTPTS,"
        f"volume={gain:.1f}dB,atrim=0:{length:.3f},"
        f"aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
    )
    if fade_in > 0:
        music_filter += f",afade=t=in:d={fade_in:.3f}"
    if fade > 0:
        music_filter += f",afade=t=out:st={max(0.0, length - fade):.3f}:d={fade:.3f}"
    if start > 0:
        ms = int(round(start * 1000))
        music_filter += f",adelay={ms}|{ms}"
    parts.append(music_filter + "[mus]")
    if bool(music.get("duck", True)):
        parts.append(f"{dialogue_bus}asplit=2[dlg][sc]")
        parts.append("[mus][sc]sidechaincompress=threshold=0.02:ratio=6:attack=8:release=280[bed]")
        parts.append("[dlg][bed]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]")
    else:
        parts.append(f"{dialogue_bus}[mus]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]")
    return ";".join(parts), "[vc]", "[aout]"


def resolve_tracks(plan: Dict[str, Any], cwd: str, offsets: Dict[str, float], ffprobe: str,
                   allow_missing: bool) -> List[Dict[str, Any]]:
    """edit.json 'audio': [{file, at | clip+at, gain_db, fade_in, fade_out, duration}]."""
    tracks = []
    for i, raw in enumerate(plan.get("audio") or []):
        if not isinstance(raw, dict) or not raw.get("file"):
            fail(f"audio track {i + 1} needs a 'file'")
        item = dict(raw)
        item.setdefault("at", 0.0)
        shift_clip_times(item, offsets, f"audio track {raw['file']}")
        path = item["file"]
        if not (os.path.isfile(os.path.join(cwd, path)) or os.path.isfile(path)):
            if allow_missing:
                warn(f"audio track not found yet: {path}")
                continue
            fail(f"audio track not found: {path}")
        if item.get("duration") is not None:
            item["trim"] = float(item["duration"])
        elif item.get("fade_out"):
            item["trim"] = media_info(path, cwd, ffprobe)["duration"]
        tracks.append(item)
    return tracks


# --------------------------------------------------------------------------------------
# loudness
# --------------------------------------------------------------------------------------

def measure_loudness(ffmpeg: str, path: str, cwd: str, target: Dict[str, Any]) -> Optional[Dict[str, float]]:
    proc = subprocess.run(
        [
            ffmpeg, "-hide_banner", "-nostats", "-i", path,
            "-af", "loudnorm=I={}:TP={}:LRA={}:print_format=json".format(
                target["target_lufs"], target["true_peak"], target["lra"]
            ),
            "-f", "null", "-",
        ],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
    )
    if proc.returncode != 0:
        warn("loudness measurement failed; rendering without normalisation")
        return None
    matches = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", proc.stderr, re.S)
    if not matches:
        warn("loudness measurement returned no data; rendering without normalisation")
        return None
    try:
        data = json.loads(matches[-1])
        values = {
            "i": float(data["input_i"]),
            "tp": float(data["input_tp"]),
            "lra": float(data["input_lra"]),
            "thresh": float(data["input_thresh"]),
            "offset": float(data["target_offset"]),
        }
        if not all(math.isfinite(value) for value in values.values()):
            warn("audio is silent or immeasurable; skipping loudness normalisation")
            return None
        return values
    except (KeyError, ValueError, TypeError, json.JSONDecodeError):
        warn("loudness measurement unreadable; rendering without normalisation")
        return None


def write_srt(cues: List[Dict[str, Any]], path: str) -> None:
    def stamp(seconds: float) -> str:
        ms = int(round(max(0.0, seconds) * 1000))
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    with open(path, "w", encoding="utf-8") as handle:
        for i, cue in enumerate(cues, 1):
            handle.write(f"{i}\n{stamp(cue['start'])} --> {stamp(cue['end'])}\n{cue['plain']}\n\n")


# --------------------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------------------

def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Assemble a short-drama episode with karaoke subtitles.")
    parser.add_argument("--episode", required=True, help="episode folder, e.g. ep01 or an absolute path")
    parser.add_argument("--project", default=".", help="project root (default: current directory)")
    parser.add_argument("--plan", default="edit.json", help="edit plan inside the episode folder")
    parser.add_argument("--subtitles-file", help="use another subtitles JSON, e.g. subtitles.es.json for a dub")
    parser.add_argument("--output", help="override the output path from edit.json")
    parser.add_argument("--dry-run", action="store_true", help="write subtitles.ass and print commands only")
    parser.add_argument("--subs-only", action="store_true", help="write subtitles.ass (and .srt) and stop")
    parser.add_argument("--no-subtitles", action="store_true", help="render without burning subtitles")
    parser.add_argument("--no-overlays", action="store_true", help="render without on-screen text overlays")
    parser.add_argument("--no-music", action="store_true", help="ignore the music bed")
    parser.add_argument("--no-loudnorm", action="store_true", help="skip loudness normalisation")
    parser.add_argument("--srt", action="store_true", help="also write out/<episode>.srt")
    parser.add_argument("--keep-work", action="store_true", help="keep intermediate files in .work/")
    parser.add_argument("--contact-sheet", action="store_true", help="write a contact sheet from the finished file")
    parser.add_argument("--qc", action="store_true", help="run measure_video.py qc on the finished file")
    parser.add_argument("--crf", type=int, default=None, help="override x264 CRF (default 18)")
    parser.add_argument("--preset", default=None, help="override x264 preset")
    args = parser.parse_args(argv)

    project = os.path.abspath(args.project)
    if os.path.isdir(args.episode):
        episode = os.path.abspath(args.episode)
    else:
        episode = os.path.abspath(os.path.join(project, args.episode))
    if not os.path.isdir(episode):
        fail(f"episode folder not found: {episode}")

    ffmpeg = find_binary("ffmpeg")
    ffprobe = find_binary("ffprobe")

    plan = load_edit(os.path.join(episode, args.plan))
    if args.crf is not None:
        plan["crf"] = args.crf
    if args.preset:
        plan["preset"] = args.preset
    if args.no_music:
        plan["music"] = {}
    if args.output:
        plan["output"] = args.output

    dry = args.dry_run or args.subs_only
    clips, total = clip_timeline(plan, episode, ffprobe, allow_missing=dry)
    if total <= 0:
        fail("total timeline is zero; check clip in/out values")
    print(f"timeline: {len(clips)} clips, {total:.2f}s, {plan['width']}x{plan['height']} @ {plan['fps']}fps")
    for clip in clips:
        extra = f"  still/{clip['motion']}" if clip["still"] else ("  muted" if clip["mute"] else "")
        print(f"  {clip['index']:>2}  {clip['offset']:7.2f}s +{clip['duration']:5.2f}s  {clip['file']}{extra}")
    offsets: Dict[str, float] = {}
    for original, prepared in zip(plan["clips"], clips):
        if original.get("id"):
            offsets[original["id"]] = prepared["offset"]

    tracks = resolve_tracks(plan, episode, offsets, ffprobe, allow_missing=dry)
    if tracks:
        print(f"audio: {len(tracks)} placed track(s)")

    # Subtitles and overlays -------------------------------------------------------
    ass_path = os.path.join(episode, "subtitles.ass")
    subs_cfg = plan.get("subtitles") or {}
    subs_enabled = bool(subs_cfg.get("enabled", True)) and not args.no_subtitles
    overlays: List[Dict[str, Any]] = []
    if not args.no_overlays:
        for raw in plan.get("overlays") or []:
            item = dict(raw)
            shift_clip_times(item, offsets, f"overlay {raw.get('text', '')[:20]!r}")
            if "start" not in item or "end" not in item:
                fail(f"overlay {raw!r} needs start and end")
            overlays.append(item)
    cues: List[Dict[str, Any]] = []
    burn = subs_enabled or bool(overlays)
    if burn:
        subtitles = None
        if subs_enabled:
            subs_file = args.subtitles_file or str(subs_cfg.get("file") or "subtitles.json")
            subtitles = load_subtitles(subs_file, episode, offsets)
        ass_text, cues = build_ass(subtitles, int(plan["width"]), int(plan["height"]), overlays)
        with open(ass_path, "w", encoding="utf-8") as handle:
            handle.write(ass_text)
        print(f"subtitles: {len(cues)} cues" + (f", {len(overlays)} overlay(s)" if overlays else "")
              + f" -> {os.path.relpath(ass_path, episode)}")
        overlaps = sum(1 for prev, cur in zip(cues, cues[1:]) if cur["start"] < prev["end"] - 0.01)
        if overlaps:
            warn(f"{overlaps} subtitle cues overlap; check word timings")
        late = [cue for cue in cues if cue["end"] > total + 0.05]
        if late:
            warn(f"{len(late)} subtitle cue(s) end after the {total:.2f}s timeline; check clip-local timings")
        if any(cue["start"] < -0.01 for cue in cues):
            warn("subtitle cue(s) start before 0; check start values")
    else:
        print("subtitles: disabled")

    output = str(plan.get("output") or os.path.join("out", "episode.mp4"))
    out_dir = os.path.dirname(output if os.path.isabs(output) else os.path.join(episode, output))
    if cues and (args.srt or args.subs_only):
        os.makedirs(out_dir, exist_ok=True)
        srt_path = os.path.join(out_dir, os.path.splitext(os.path.basename(output))[0] + ".srt")
        write_srt(cues, srt_path)
        print(f"srt: {display_path(srt_path, project)}")
    if args.subs_only:
        return 0

    # Work paths ------------------------------------------------------------------
    work = os.path.join(episode, ".work")
    os.makedirs(work, exist_ok=True)
    base = os.path.join(work, "base.mp4")
    os.makedirs(out_dir, exist_ok=True)

    music = plan.get("music") or {}
    music_index: Optional[int] = None
    input_cmd: List[str] = []
    for clip in clips:
        if clip["still"] and clip["motion"] == "none":
            input_cmd.extend(["-loop", "1", "-framerate", str(plan["fps"]),
                              "-t", f"{clip['duration']:.3f}", "-i", clip["file"]])
        else:
            input_cmd.extend(["-i", clip["file"]])
    next_index = len(clips)
    for track in tracks:
        track["input"] = next_index
        input_cmd.extend(["-i", track["file"]])
        next_index += 1
    if music.get("file"):
        if not dry and not os.path.isfile(os.path.join(episode, music["file"])) and not os.path.isfile(music["file"]):
            fail(f"music file not found: {music['file']} (use --no-music to render without it)")
        music_index = next_index
        if music.get("loop", True):
            input_cmd.extend(["-stream_loop", "-1"])
        input_cmd.extend(["-i", str(music["file"])])

    filtergraph, vmap, amap = build_concat_filter(clips, plan, total, music_index, tracks)

    # Pass 1: normalise + concat + mix.
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error"] + input_cmd + [
        "-filter_complex", filtergraph,
        "-map", vmap, "-map", amap, "-t", f"{total:.3f}",
        "-c:v", "libx264", "-preset", str(plan["preset"]), "-crf", "17",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", base,
    ]
    print("pass 1/2: normalise, cut, concat" + (", place audio" if tracks else "")
          + (", mix music" if music_index is not None else ""))
    run(cmd, cwd=episode, dry=args.dry_run)

    # Pass 2: subtitles, fades, loudness.
    vf_parts: List[str] = []
    fade_in = float(plan.get("fade_in") or 0.0)
    if fade_in > 0:
        vf_parts.append(f"fade=t=in:st=0:d={fade_in:.3f}")
    fade = float(plan.get("fade_out") or 0.0)
    if fade > 0:
        vf_parts.append(f"fade=t=out:st={max(0.0, total - fade):.3f}:d={fade:.3f}")
    if burn:
        fonts_dir = ((plan.get("subtitles") or {}).get("fonts_dir")) or None
        vf_parts.append("ass=filename=subtitles.ass" + (f":fontsdir={fonts_dir}" if fonts_dir else ""))
    vf = ",".join(vf_parts) if vf_parts else None

    af_parts: List[str] = []
    target = plan.get("loudness") or DEFAULTS["loudness"]
    if not args.no_loudnorm:
        measured = None if args.dry_run else measure_loudness(ffmpeg, base, episode, target)
        if measured:
            af_parts.append(
                "loudnorm=I={}:TP={}:LRA={}:measured_I={}:measured_TP={}:measured_LRA={}:"
                "measured_thresh={}:offset={}:linear=true".format(
                    target["target_lufs"], target["true_peak"], target["lra"],
                    measured["i"], measured["tp"], measured["lra"], measured["thresh"],
                    measured["offset"],
                )
            )
            # loudnorm falls back to dynamic mode when the gain it needs would break the
            # peak ceiling, and the AAC encode adds inter-sample overshoot; a 4x-oversampled
            # limiter 0.5 dB under the target keeps the delivered true peak in spec.
            ceiling = 10 ** ((float(target["true_peak"]) - 0.5) / 20.0)
            af_parts.append("aresample=192000")
            af_parts.append(f"alimiter=limit={ceiling:.4f}:attack=3:release=60:level=false")
            af_parts.append("aresample=48000")
            print(f"loudness: measured {measured['i']:.1f} LUFS, {measured['tp']:.1f} dBTP")
        elif args.dry_run:
            af_parts.append("loudnorm=I={}:TP={}:LRA={}".format(
                target["target_lufs"], target["true_peak"], target["lra"]))
    if fade_in > 0:
        af_parts.append(f"afade=t=in:st=0:d={min(fade_in, 0.2):.3f}")
    if fade > 0:
        af_parts.append(f"afade=t=out:st={max(0.0, total - fade):.3f}:d={fade:.3f}")

    cmd2 = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", base]
    if vf:
        cmd2.extend(["-vf", vf])
    if af_parts:
        cmd2.extend(["-af", ",".join(af_parts)])
    cmd2.extend([
        "-c:v", "libx264", "-preset", str(plan["preset"]), "-crf", str(plan["crf"]),
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-t", f"{total:.3f}", "-movflags", "+faststart", output,
    ])
    print("pass 2/2: subtitles, fades, loudness")
    run(cmd2, cwd=episode, dry=args.dry_run)

    if args.dry_run:
        print("dry run complete; no video rendered")
        return 0

    final_path = output if os.path.isabs(output) else os.path.join(episode, output)
    if not os.path.isfile(final_path):
        fail(f"render finished but output is missing: {final_path}")
    info = media_info(output, episode, ffprobe)

    print("")
    print("done")
    print(f"  output:   {display_path(final_path, project)}")
    print(f"  duration: {info['duration']:.2f}s (timeline {total:.2f}s)")
    print(f"  canvas:   {plan['width']}x{plan['height']} @ {plan['fps']}fps")
    if subs_enabled:
        print(f"  subs:     {len(cues)} cues (mode: {(plan.get('subtitles') or {}).get('mode') or 'see subtitles.json'})")
    if overlays:
        print(f"  overlays: {len(overlays)}")
    if tracks:
        print(f"  audio:    {len(tracks)} placed track(s)")
    if music.get("file"):
        print(f"  music:    {music['file']} at {music.get('gain_db', -24)} dB")
    print(f"  size:     {os.path.getsize(final_path) / (1024 * 1024):.1f} MB")

    if args.contact_sheet:
        sheet = os.path.join(os.path.dirname(final_path), "contact.jpg")
        print("contact sheet: " + display_path(sheet, project))
        run([
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", final_path,
            "-vf", "fps=1/2,scale=270:-1,tile=5x4:padding=4:margin=4",
            "-frames:v", "1", sheet,
        ], cwd=episode)

    if not args.keep_work:
        shutil.rmtree(work, ignore_errors=True)

    if args.qc:
        print("")
        qc = os.path.join(os.path.dirname(os.path.realpath(__file__)), "measure_video.py")
        target_lufs = (plan.get("loudness") or {}).get("target_lufs", -14)
        sys.stdout.flush()
        subprocess.run([sys.executable, qc, "qc", final_path, "--expect", f"{total:.2f}",
                        "--target-lufs", str(target_lufs), "--fade-in", f"{fade_in:.2f}"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
