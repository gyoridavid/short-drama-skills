#!/usr/bin/env python3
"""Structural checker for a short-drama-skill project.

Checks the things that are cheap to verify and expensive to get wrong:
locked blocks, attachments, video-prompt sections, durations, timecodes,
dialogue windows, required living-camera lines, banned text, sheet/plate
requirements and subtitle timing.

  python3 scripts/check_episode.py --project . --episode ep01
  python3 scripts/check_episode.py --project . --episode ep01 --strict

Exit code 1 if there are errors, 0 otherwise. Warnings never block.
Python 3.9+, standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple


REQUIRED_SECTIONS = [
    "VIDEO STYLE & FORMAT",
    "LANGUAGE",
    "OPTICS",
    "CAMERA",
    "LIGHTING",
    "CRITICAL",
    "CHARACTERS",
    "LOCATION",
    "AUDIO",
    "MOVEMENT NOTE",
    "SHOT BREAKDOWN",
]

CLEAN_AUDIO_LINE = "Sound: only the spoken lines and the natural sound of this place. No music, no instruments, no singing, no phone sounds, no added sound effects."
AUDIO_MUSIC_RE = re.compile(
    r"\b(music\w*|score|soundtrack|melod\w*|song|singing|piano|cello|violin|strings|guitar|synth\w*|drums?|"
    r"percussion|orchestra\w*|choir|bass note|note|notes|chord\w*|sting|swell\w*|tune)\b", re.I)
AUDIO_STORY_RE = re.compile(
    r"\b(phones?|ringtone|ringing|rings|vibrat\w*|buzz\w*|notification|doorbell|chime\w*|beep\w*|alarm|siren|"
    r"gunshot|hum|hums|humming|drone|whine)\b", re.I)

BANNED_WORDS = [
    "9:16", "16:9", "1:1", "vertical", "horizontal",
    "=== ", "====",
    ".png", ".jpg", ".jpeg",
    "8k", "4k", "masterpiece", "award winning", "hyper detailed", "ultra realistic",
    "fps", "resolution", "seed",
    "screenplay",
]

TOKEN_RE = re.compile(r"\[img_([a-z0-9_]+)\]")


class Report:
    def __init__(self) -> None:
        self.items: List[Tuple[str, str, str, str]] = []  # level, file, location, message

    def error(self, file: str, location: str, message: str) -> None:
        self.items.append(("ERROR", file, location, message))

    def warn(self, file: str, location: str, message: str) -> None:
        self.items.append(("WARN", file, location, message))

    def extend(self, other: "Report") -> None:
        self.items.extend(other.items)

    @property
    def errors(self) -> int:
        return sum(1 for item in self.items if item[0] == "ERROR")

    @property
    def warnings(self) -> int:
        return sum(1 for item in self.items if item[0] == "WARN")

    def print(self) -> None:
        order = {"ERROR": 0, "WARN": 1}
        for level, file, location, message in sorted(self.items, key=lambda x: (order[x[0]], x[1], x[2])):
            where = f"{file}:{location}" if location else file
            print(f"{level:5}  {where:48}  {message}")
        print("")
        print(f"{self.errors} error(s), {self.warnings} warning(s)")


def read(path: str) -> Optional[str]:
    if not os.path.isfile(path):
        return None
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def first_after_label(body: str, label: str) -> Optional[str]:
    match = re.search(
        r"^" + re.escape(label) + r"\s*:?\s*$\n+([^\n]+)",
        body,
        re.M | re.I,
    )
    if match:
        return match.group(1).strip()
    match = re.search(r"^" + re.escape(label) + r"\s*:?\s*([^\n]+)", body, re.M | re.I)
    return match.group(1).strip() if match else None


LABEL_RE = r"^[A-Z][A-Z0-9 /()'\-]{1,40}:"


def field(body: str, label: str) -> str:
    """Text of a 'LABEL:' field, on the same line or the following lines, up to the next label."""
    match = re.search(
        r"^" + re.escape(label) + r"\s*:[ \t]*(.*?)(?=" + LABEL_RE + r"|^##|\Z)",
        body, re.M | re.S,
    )
    return match.group(1).strip() if match else ""


def flat(text: str) -> str:
    """Whitespace-insensitive form used to compare locked blocks."""
    return re.sub(r"\s+", " ", text or "").strip().rstrip(".").strip()


def words_only(text: str) -> str:
    return " ".join(re.findall(r"[\w']+", (text or "").lower().replace("\u2019", "'")))


def world_description(body: str) -> str:
    """A location/prop block: the paragraph(s) after TOKEN/PLATE, before ENTRANCES or the next label."""
    lines = []
    for line in body.strip().splitlines():
        if re.match(r"^(TOKEN|PLATE|SHEET)\s*:", line):
            continue
        if re.match(LABEL_RE, line) or line.startswith("|") or line.startswith("<!--"):
            if lines:
                break
            continue
        if not line.strip() and lines and lines[-1] == "":
            break
        lines.append(line.strip())
    return " ".join(l for l in lines if l).strip()


def parse_assets(text: str, kind: str) -> Dict[str, Dict[str, str]]:
    """Return token -> {name, file, short, body, line}."""
    assets: Dict[str, Dict[str, str]] = {}
    if not text:
        return assets
    headings = list(re.finditer(r"^##\s+(.+)$", text, re.M))
    for i, heading in enumerate(headings):
        name = heading.group(1).strip()
        start = heading.end()
        end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
        body = text[start:end]
        token_match = re.search(r"TOKEN:\s*\[img_([a-z0-9_]+)\]", body)
        file_match = re.search(r"(?:SHEET|PLATE):\s*`?([A-Za-z0-9_.\-]+)`?", body)
        if not token_match:
            continue
        short = field(body, "SHORT FORM") or (first_after_label(body, "SHORT FORM") or "")
        assets[token_match.group(1)] = {
            "long": field(body, "LONG FORM"),
            "wardrobe": field(body, "WARDROBE") or field(body, "WARDROBE A"),
            "description": world_description(body) if kind == "world" else "",
            "kind": kind,
            "name": name,
            "file": file_match.group(1) if file_match else "",
            "short": short or "",
            "body": body,
            "line": str(line_of(text, heading.start())),
        }
    return assets


def parse_scenes(text: str) -> List[Dict[str, Any]]:
    scenes: List[Dict[str, Any]] = []
    headings = list(re.finditer(r"^##\s+Scene\s+(\d+)\s*(.*)$", text, re.M | re.I))
    for i, heading in enumerate(headings):
        rest = (heading.group(2) or "").strip()
        parts = [part.strip() for part in re.split(r"\s*[·|]\s*|\s+-\s+", rest) if part.strip()]
        duration = None
        if parts and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?\s*s", parts[-1]):
            duration = float(parts[-1].rstrip("s ").strip())
            parts.pop()
        start = heading.start()
        end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
        scenes.append({
            "number": int(heading.group(1)),
            "title": " · ".join(parts),
            "heading_duration": duration,
            "line": line_of(text, start),
            "body": text[heading.end():end],
        })
    return scenes


def code_blocks(text: str) -> List[Tuple[int, str]]:
    out = []
    for match in re.finditer(r"```[a-zA-Z]*\n(.*?)```", text, re.S):
        out.append((line_of(text, match.start()), match.group(1)))
    return out


def section_positions(block: str) -> Tuple[List[str], Dict[str, int]]:
    found: List[Tuple[str, int]] = []
    for match in re.finditer(r"^([A-Z][A-Z0-9 &]+?)(?:\s*\([^)]*\))?\s*$", block, re.M):
        name = match.group(1).strip()
        if name in REQUIRED_SECTIONS or name == "CONTINUITY":
            found.append((name, match.start()))
    names = [name for name, _ in found]
    positions = {name: pos for name, pos in found}
    return names, positions


def seconds_from_tc(value: str) -> Optional[float]:
    match = re.fullmatch(r"(\d+):(\d{2})\.(\d)", value.strip())
    if match:
        return int(match.group(1)) * 60 + int(match.group(2)) + int(match.group(3)) / 10.0
    match = re.fullmatch(r"(\d+):(\d{2}):(\d{2})\.(\d{1,2})", value.strip())
    if match:
        return (
            int(match.group(1)) * 3600 + int(match.group(2)) * 60
            + int(match.group(3)) + int(match.group(4)) / (10 ** len(match.group(4)))
        )
    try:
        return float(value)
    except ValueError:
        return None


def check_bible(project: str, report: Report) -> Tuple[Dict[str, Dict[str, str]], Dict[str, Dict[str, str]]]:
    cast_path = os.path.join(project, "bible", "cast.md")
    world_path = os.path.join(project, "bible", "world.md")
    cast_text = read(cast_path)
    world_text = read(world_path)
    characters: Dict[str, Dict[str, str]] = {}
    locations: Dict[str, Dict[str, str]] = {}
    if cast_text is None:
        report.error("bible/cast.md", "", "missing; the bible is required before prompts")
    else:
        characters = parse_assets(cast_text, "character")
        if not characters:
            report.error("bible/cast.md", "", "no character cards found (need '## NAME' + 'TOKEN: [img_x]')")
        for token, asset in characters.items():
            label = f"character {asset['name']}"
            if not asset["file"].endswith(".png"):
                report.error("bible/cast.md", asset["line"], f"{label}: SHEET must name a .png file")
            if not asset["short"]:
                report.error("bible/cast.md", asset["line"], f"{label}: SHORT FORM line missing")
            elif token not in asset["short"]:
                report.error("bible/cast.md", asset["line"], f"{label}: SHORT FORM must contain [{('img_' + token)}]")
            if "long form" not in asset["body"].lower():
                report.warn("bible/cast.md", asset["line"], f"{label}: LONG FORM not found")
            if "voice" not in asset["body"].lower():
                report.warn("bible/cast.md", asset["line"], f"{label}: voice card not found")
            marks = re.search(r"\b(scar|mole|tattoo|piercing|freckle)\b", asset["body"], re.I)
            if marks:
                report.warn("bible/cast.md", asset["line"], f"{label}: facial/body mark '{marks.group(1)}' - keep only if it does story work")
    if world_text is None:
        report.error("bible/world.md", "", "missing; location and prop blocks are required before prompts")
    else:
        locations = parse_assets(world_text, "world")
        if not locations:
            report.warn("bible/world.md", "", "no location or prop cards found")
        for token, asset in locations.items():
            if not asset["file"].endswith(".png"):
                report.warn("bible/world.md", asset["line"], f"{asset['name']}: no PLATE .png (fine for text-only props)")
    return characters, locations


def check_image_prompts(
    episode_dir: str,
    report: Report,
    characters: Optional[Dict[str, Dict[str, str]]] = None,
    locations: Optional[Dict[str, Dict[str, str]]] = None,
) -> None:
    ep = os.path.basename(os.path.normpath(episode_dir))
    path = os.path.join(episode_dir, "image-prompts.md")
    text = read(path)
    if text is None:
        report.warn(f"{ep}/image-prompts.md", "", "missing; references cannot be generated")
        return
    headings = list(re.finditer(r"^##\s+(.+)$", text, re.M))
    if not headings:
        if re.search(r"reuse from", text, re.I):
            report.warn("image-prompts.md", "", "no new assets this episode; reuse line only")
        else:
            report.error("image-prompts.md", "", "no asset headings and no reuse line")
        return
    seen_files: Dict[str, str] = {}
    for i, heading in enumerate(headings):
        name = heading.group(1).strip()
        end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
        body = text[heading.end():end]
        where = str(line_of(text, heading.start()))
        save = re.search(r"Save as:\s*`?([A-Za-z0-9_.\-]+\.png)`?", body)
        if not save:
            report.error("image-prompts.md", where, f"{name}: no 'Save as: filename.png' line")
            continue
        filename = save.group(1)
        if filename in seen_files:
            report.error("image-prompts.md", where, f"{name}: filename {filename} already used by {seen_files[filename]}")
        seen_files[filename] = name
        if not code_blocks(body):
            report.error("image-prompts.md", where, f"{name}: no prompt block")
            continue
        lower = re.sub(r"\s+", " ", body.lower())
        flat_body = flat(code_blocks(body)[0][1])
        for asset in list((characters or {}).values()) + list((locations or {}).values()):
            if asset.get("file") != filename:
                continue
            for key, label_text in (("long", "LONG FORM"), ("wardrobe", "WARDROBE"), ("description", "location/prop block")):
                locked = flat(asset.get(key, ""))
                if locked and locked not in flat_body:
                    report.error("image-prompts.md", where,
                                 f"{name}: {label_text} of {asset['name']} is not copied verbatim from the bible")
        if "character sheet" in name.lower():
            for phrase, label in (
                ("left panel", "LEFT PANEL"),
                ("middle panel", "MIDDLE PANEL"),
                ("right panel", "RIGHT PANEL"),
                ("missing head", "Avoid 'missing head'"),
                ("different faces between panels", "Avoid 'different faces between panels'"),
            ):
                if phrase not in lower:
                    report.error("image-prompts.md", where, f"{name}: missing {label}")
            if not re.search(r"label reading\s+[A-Z][A-Z0-9 _\-]*", body):
                report.error("image-prompts.md", where, f"{name}: no printed name label")
            if "photorealistic" not in lower and "character reference" not in lower:
                report.warn("image-prompts.md", where, f"{name}: no photorealistic/character-reference cue")
        elif "plate" in name.lower():
            if "absolutely no people" not in lower:
                report.error("image-prompts.md", where, f"{name}: plate must say 'absolutely no people'")
            if "avoid:" not in lower:
                report.warn("image-prompts.md", where, f"{name}: no Avoid list")
        else:
            report.warn("image-prompts.md", where, f"{name}: unrecognised asset type (sheet/plate); check manually")


def check_video_prompts(
    episode_dir: str,
    characters: Dict[str, Dict[str, str]],
    locations: Dict[str, Dict[str, str]],
    report: Report,
) -> None:
    ep = os.path.basename(os.path.normpath(episode_dir))
    path = os.path.join(episode_dir, "video-prompts.md")
    text = read(path)
    if text is None:
        report.error(f"{ep}/video-prompts.md", "", "missing")
        return
    scenes = parse_scenes(text)
    if not scenes:
        report.error("video-prompts.md", "", "no '## Scene N · title · 12.0s' headings")
        return
    token_files = {}
    for token, asset in {**characters, **locations}.items():
        token_files[token] = asset["file"]

    for scene in scenes:
        number = scene["number"]
        where = str(scene["line"])
        body = scene["body"]
        label = f"Scene {number}"
        heading_duration = scene["heading_duration"]
        if heading_duration is None:
            report.error("video-prompts.md", where, f"{label}: heading must end with a duration, e.g. '· 12.0s'")
            continue
        if not (4.0 <= heading_duration <= 30.0):
            report.error("video-prompts.md", where, f"{label}: duration {heading_duration}s outside 4-30s")

        attach_line = ""
        attach_match = re.search(r"^Attach:\s*(.+)$", body, re.M | re.I)
        if not attach_match:
            report.error("video-prompts.md", where, f"{label}: no 'Attach:' line")
        else:
            attach_line = attach_match.group(1)
        attached = set(re.findall(r"([A-Za-z0-9_.\-]+\.png)", attach_line))

        blocks = code_blocks(body)
        prompt = next((block for _, block in blocks if "VIDEO STYLE & FORMAT" in block), None)
        if prompt is None:
            report.error("video-prompts.md", where, f"{label}: no prompt block starting with VIDEO STYLE & FORMAT")
            continue

        names, positions = section_positions(prompt)
        expected = list(REQUIRED_SECTIONS)
        if "CONTINUITY" in names:
            expected.insert(expected.index("AUDIO"), "CONTINUITY")
        if names != expected:
            report.error(
                "video-prompts.md", where,
                f"{label}: sections are {names}; expected {expected}",
            )
            continue

        lang = prompt[positions["LANGUAGE"]:positions["OPTICS"]]
        lower_lang = re.sub(r"\s+", " ", lang.lower())
        if "no subtitles" not in lower_lang and "no captions" not in lower_lang:
            report.error("video-prompts.md", where, f"{label}: LANGUAGE must forbid subtitles/captions")
        silent = "no spoken dialogue" in lower_lang
        if not silent:
            if "exactly as written" not in lower_lang:
                report.error("video-prompts.md", where, f"{label}: LANGUAGE must say 'speak the lines exactly as written'")
            if "only the words inside double quotation marks" not in lower_lang:
                report.error("video-prompts.md", where, f"{label}: LANGUAGE must say only quoted words are spoken")
        if "do not paraphrase" not in lower_lang and not silent:
            report.warn("video-prompts.md", where, f"{label}: LANGUAGE should forbid paraphrasing")

        camera_end = positions["LIGHTING"]
        camera = prompt[positions["CAMERA"]:camera_end]
        movement = prompt[positions["MOVEMENT NOTE"]:positions["SHOT BREAKDOWN"]]
        shots_text = prompt[positions["SHOT BREAKDOWN"]:]
        flat_prompt = re.sub(r"\s+", " ", prompt.lower())
        checks = [
            ("opens in motion", flat_prompt, "CAMERA/MOVEMENT: 'opens in motion'"),
            ("never two consecutive shots from the same position",
             re.sub(r"\s+", " ", camera.lower()),
             "CAMERA: 'Never two consecutive shots from the same position'"),
            ("not a montage", flat_prompt, "VIDEO STYLE: 'NOT a montage'"),
            ("no freeze frame", re.sub(r"\s+", " ", (movement + shots_text).lower()),
             "SHOT BREAKDOWN: 'no freeze frame'"),
        ]
        for phrase, haystack, label_text in checks:
            if phrase not in haystack.lower():
                report.error("video-prompts.md", where, f"{label}: missing {label_text}")

        audio_text = re.sub(r"\s+", " ", prompt[positions["AUDIO"]:positions["MOVEMENT NOTE"]])
        audio_text = audio_text.replace("AUDIO", "", 1).strip()
        if CLEAN_AUDIO_LINE not in audio_text:
            report.error("video-prompts.md", where, f"{label}: AUDIO must end with the clean-audio line: '{CLEAN_AUDIO_LINE}'")
        audio_rest = audio_text.replace(CLEAN_AUDIO_LINE, " ")
        music = sorted({m.group(0).lower() for m in AUDIO_MUSIC_RE.finditer(audio_rest)})
        if music:
            report.error("video-prompts.md", where,
                         f"{label}: AUDIO mentions music ({', '.join(music)}) - video models hallucinate score; "
                         "add music in the edit, not the prompt")
        story = sorted({m.group(0).lower() for m in AUDIO_STORY_RE.finditer(audio_rest)})
        if story:
            report.error("video-prompts.md", where,
                         f"{label}: AUDIO names story or tonal sounds ({', '.join(story)}) - place them as SFX in the edit")

        flat_movement = re.sub(r"\s+", " ", movement)
        for field in ("In frame only:", "Opening:", "Pace:"):
            if field not in flat_movement:
                report.error("video-prompts.md", where, f"{label}: MOVEMENT NOTE missing '{field}'")
        if "is out to" not in flat_movement:
            report.error("video-prompts.md", where, f"{label}: MOVEMENT NOTE missing a character goal ('is out to ... with ...')")

        critical = prompt[positions["CRITICAL"]:positions["CHARACTERS"]]
        if not re.search(r"\b(ONE|TWO|THREE|FOUR|FIVE|\d+)\s+(speaking\s+)?character", critical, re.I):
            report.warn("video-prompts.md", where, f"{label}: CRITICAL should state how many characters are present")

        characters_block = prompt[positions["CHARACTERS"]:positions["LOCATION"]]
        used_tokens = TOKEN_RE.findall(characters_block + prompt[positions["LOCATION"]:positions.get("CONTINUITY", positions.get("AUDIO", len(prompt)))])
        for token in used_tokens:
            if token not in token_files:
                report.error("video-prompts.md", where, f"{label}: token [img_{token}] is not declared in the bible")
            elif token_files[token] and token_files[token] not in attached:
                report.error("video-prompts.md", where, f"{label}: [img_{token}] file {token_files[token]} is not in Attach:")
        for filename in attached:
            if filename not in token_files.values():
                report.warn("video-prompts.md", where, f"{label}: {filename} is attached but no token maps to it")

        flat_characters = flat(characters_block)
        for token, asset in characters.items():
            short = flat(asset.get("short") or "")
            if token in used_tokens and short and short not in flat_characters:
                report.error(
                    "video-prompts.md", where,
                    f"{label}: CHARACTERS line for {asset['name']} must start with the SHORT FORM from cast.md, "
                    f"copied exactly ('{short[:60]}...')",
                )
        location_end = positions.get("CONTINUITY", positions["AUDIO"])
        flat_location = flat(prompt[positions["LOCATION"]:location_end])
        for token, asset in locations.items():
            desc = flat(asset.get("description") or "")
            if token in used_tokens and desc and desc not in flat_location:
                report.error(
                    "video-prompts.md", where,
                    f"{label}: LOCATION block for {asset['name']} is not copied verbatim from world.md",
                )

        used_character_tokens = {token for token in used_tokens if token in characters}
        if len(used_character_tokens) >= 3 and "synchronis" not in flat_movement.lower():
            report.warn("video-prompts.md", where, f"{label}: 3+ characters but MOVEMENT NOTE does not forbid synchronised extras")

        scene_match = re.search(r"SCENE\s*\[00:00-([0-9:.]+)\]", prompt)
        if not scene_match:
            report.error("video-prompts.md", where, f"{label}: missing 'SCENE [00:00-00:NN] LOCATION'")
            continue
        scene_seconds = seconds_from_tc(scene_match.group(1))
        if scene_seconds is None or abs(scene_seconds - heading_duration) > 0.11:
            report.error("video-prompts.md", where, f"{label}: SCENE timecode does not match the {heading_duration}s heading")

        shot_matches = list(re.finditer(r"^SHOT\s+(\d+)\s*\(([0-9.]+)-([0-9.]+)s\)", prompt, re.M))
        if not shot_matches:
            report.error("video-prompts.md", where, f"{label}: no SHOT lines")
            continue
        shot_windows: Dict[int, Tuple[float, float]] = {}
        last_end = 0.0
        for shot in shot_matches:
            n = int(shot.group(1))
            start = float(shot.group(2))
            end = float(shot.group(3))
            if n in shot_windows:
                report.error("video-prompts.md", where, f"{label}: duplicate SHOT {n}")
            if abs(start - last_end) > 0.051:
                report.error("video-prompts.md", where, f"{label}: SHOT {n} starts at {start}s but previous shot ends at {last_end}s")
            if end <= start:
                report.error("video-prompts.md", where, f"{label}: SHOT {n} has non-positive duration")
            line_text = prompt[shot.start():prompt.find("\n", shot.start())]
            action = line_text.split("·")[-1] if "·" in line_text else line_text
            if re.match(r"\s*(stands|waits|is standing|is waiting)\b", action, re.I):
                report.error("video-prompts.md", where, f"{label}: SHOT {n} opens on a pose; start mid-action")
            shot_windows[n] = (start, end)
            last_end = end
        if abs(last_end - heading_duration) > 0.06:
            report.error("video-prompts.md", where, f"{label}: last shot ends at {last_end}s, scene is {heading_duration}s")
        if len(shot_matches) < 3:
            report.warn("video-prompts.md", where, f"{label}: only {len(shot_matches)} shot(s); a multi-shot scene reads better")

        lines_index = prompt.find("LINES", positions["SHOT BREAKDOWN"])
        if lines_index < 0:
            report.error("video-prompts.md", where, f"{label}: SHOT BREAKDOWN has no LINES section")
            continue
        lines_text = prompt[lines_index:]
        line_matches = list(re.finditer(
            r"^S(\d+)\s*\(([0-9.]+)-([0-9.]+)s\)\s*(.*?)(?=^S\d+\s*\(|^No speech|^The clip ends|\Z)",
            lines_text, re.M | re.S,
        ))
        if not line_matches and not silent and not re.search(r"No speech in (any shot|S)", lines_text):
            report.warn("video-prompts.md", where, f"{label}: no LINES entries and no 'No speech' line")
        if silent and line_matches:
            report.error("video-prompts.md", where, f"{label}: LANGUAGE says silent but LINES contains dialogue")
        prev_end = -1.0
        for line in line_matches:
            n = int(line.group(1))
            start = float(line.group(2))
            end = float(line.group(3))
            entry = re.sub(r"\s+", " ", line.group(4)).strip()
            if n not in shot_windows:
                report.error("video-prompts.md", where, f"{label}: line in S{n} but there is no SHOT {n}")
                continue
            shot_start, shot_end = shot_windows[n]
            if start < shot_start - 0.02 or end > shot_end + 0.02:
                report.error("video-prompts.md", where, f"{label}: line S{n} ({start}-{end}s) falls outside shot window ({shot_start}-{shot_end}s)")
            if start < prev_end - 0.02:
                report.error("video-prompts.md", where, f"{label}: dialogue windows overlap around S{n}")
            prev_end = end
            if '"' not in entry:
                report.error("video-prompts.md", where, f"{label}: line S{n} has no quoted dialogue")
            elif not re.search(r"\b(woman|man|girl|boy|voice)\b", entry):
                report.warn("video-prompts.md", where, f"{label}: first line in S{n} may lack a voice card")

        # Banned text, excluding the LANGUAGE section (where 'subtitle' is a
        # prohibition) and quoted dialogue (where any word may be spoken).
        no_quotes = re.sub(r'"[^"]*"', '""', prompt)
        scan = no_quotes[:positions["LANGUAGE"]] + no_quotes[positions["OPTICS"]:]
        lower_scan = scan.lower()
        for word in BANNED_WORDS:
            if word in lower_scan:
                report.error("video-prompts.md", where, f"{label}: banned text inside prompt: '{word.strip()}'")
        for word in ("subtitle", "caption"):
            if word in lower_scan:
                report.error("video-prompts.md", where, f"{label}: '{word}' outside LANGUAGE")
        if re.search(r"\[[a-z0-9_]+\]_sheet", lower_scan):
            report.error("video-prompts.md", where, f"{label}: filename/token concatenation inside prompt")

        keyframe = next((block for _, block in blocks if block is not prompt and "Avoid:" in block), None)
        if keyframe is None:
            report.warn("video-prompts.md", where, f"{label}: no keyframe prompt block")
        else:
            if "9:16" not in keyframe and "16:9" not in keyframe and "vertical" not in keyframe.lower() and "horizontal" not in keyframe.lower():
                report.warn("video-prompts.md", where, f"{label}: keyframe prompt does not state a frame shape")


def check_subtitles(episode_dir: str, report: Report) -> None:
    ep = os.path.basename(os.path.normpath(episode_dir))
    path = os.path.join(episode_dir, "subtitles.json")
    text = read(path)
    if text is None:
        report.warn(f"{ep}/subtitles.json", "", "missing; the episode will render without karaoke")
        return
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        report.error("subtitles.json", str(exc.lineno), f"invalid JSON: {exc.msg}")
        return
    lines = data.get("lines") if isinstance(data, dict) else None
    if not isinstance(lines, list) or not lines:
        report.error("subtitles.json", "", "no lines")
        return
    prev = None
    prev_clip = None
    for i, line in enumerate(lines, 1):
        if not isinstance(line, dict):
            report.error("subtitles.json", str(i), "line is not an object")
            continue
        if not str(line.get("text") or "").strip():
            report.error("subtitles.json", str(i), "empty text")
        try:
            start = float(line.get("start"))
            end = float(line.get("end"))
        except (TypeError, ValueError):
            report.error("subtitles.json", str(i), "start/end must be numbers")
            continue
        if end <= start:
            report.error("subtitles.json", str(i), f"end ({end}) must be after start ({start})")
        clip_id = line.get("clip") if isinstance(line, dict) else None
        if prev is not None and clip_id == prev_clip and start < prev - 0.001:
            report.warn("subtitles.json", str(i), "line starts before the previous line ends in the same clip")
        prev = end
        prev_clip = clip_id
        words = line.get("words")
        if isinstance(words, list) and words:
            tokens = re.split(r"\s+", str(line.get("text")).strip()) if " " in str(line.get("text")) else list(str(line.get("text")))
            if len(words) != len(tokens):
                report.warn("subtitles.json", str(i), f"{len(words)} word timings for {len(tokens)} tokens; will fall back to distribution")
    edit_path = os.path.join(episode_dir, "edit.json")
    edit_text = read(edit_path)
    if edit_text:
        try:
            edit = json.loads(edit_text)
            ids = {clip.get("id") for clip in edit.get("clips", []) if isinstance(clip, dict)}
            for i, line in enumerate(lines, 1):
                if isinstance(line, dict) and line.get("clip") and line["clip"] not in ids:
                    report.error("subtitles.json", str(i), f"unknown clip id {line['clip']!r} in edit.json")
        except json.JSONDecodeError:
            pass


def check_edit(episode_dir: str, report: Report) -> None:
    ep = os.path.basename(os.path.normpath(episode_dir))
    path = os.path.join(episode_dir, "edit.json")
    text = read(path)
    if text is None:
        report.warn(f"{ep}/edit.json", "", "missing; the episode has no assembly plan")
        return
    try:
        plan = json.loads(text)
    except json.JSONDecodeError as exc:
        report.error("edit.json", str(exc.lineno), f"invalid JSON: {exc.msg}")
        return
    for key in ("width", "height"):
        value = plan.get(key)
        if not isinstance(value, int) or value <= 0 or value % 2:
            report.error("edit.json", "", f"{key} must be a positive even integer")
    clips = plan.get("clips")
    if not isinstance(clips, list) or not clips:
        report.error("edit.json", "", "clips must be a non-empty list")
        return
    ids = set()
    for i, clip in enumerate(clips, 1):
        if not isinstance(clip, dict) or not clip.get("file"):
            report.error("edit.json", "", f"clip {i} needs a file")
            continue
        if clip.get("id"):
            if clip["id"] in ids:
                report.error("edit.json", "", f"duplicate clip id {clip['id']!r}")
            ids.add(clip["id"])
        target = os.path.join(episode_dir, clip["file"])
        if not os.path.isfile(target):
            report.warn("edit.json", "", f"clip not generated yet: {clip['file']}")
        try:
            start = float(clip.get("in") or 0.0)
            out = clip.get("out")
            if out is not None and float(out) <= start:
                report.error("edit.json", "", f"clip {i}: out must be greater than in")
        except (TypeError, ValueError):
            report.error("edit.json", "", f"clip {i}: in/out must be numbers")


def script_lines(episode_dir: str) -> Optional[List[str]]:
    """Spoken lines of script.md, normalised to words (see estimate_runtime.py)."""
    path = os.path.join(episode_dir, "script.md")
    if not os.path.isfile(path):
        return None
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    from estimate_runtime import parse_script  # noqa: E402
    return [d["text"] for sc in parse_script(read(path) or "") for d in sc["dialogue"]]


def sentence_runs(lines: List[str]) -> set:
    """Every whole line and every run of whole consecutive sentences, normalised.

    A LINES quote may split one script line across shots at a sentence boundary,
    but may not drop or change words inside a sentence."""
    runs = set()
    for line in lines:
        sentences = [x for x in re.split(r"(?<=[.!?\u3002\uff01\uff1f])\s*", line) if x.strip()]
        for i in range(len(sentences)):
            for j in range(i + 1, len(sentences) + 1):
                runs.add(words_only(" ".join(sentences[i:j])))
    return runs


def check_dialogue(episode_dir: str, report: Report) -> None:
    """Every quoted line in LINES and every subtitle must exist in script.md, word for word."""
    spoken = script_lines(episode_dir)
    if spoken is None:
        report.warn("script.md", "", "missing; dialogue cannot be checked against the script")
        return
    allowed = sentence_runs(spoken)
    video = read(os.path.join(episode_dir, "video-prompts.md")) or ""
    used = []
    for scene in parse_scenes(video):
        lines_at = scene["body"].find("\nLINES")
        if lines_at < 0:
            continue
        for quote in re.findall(r'"([^"]+)"', scene["body"][lines_at:].split("```")[0]):
            norm = words_only(quote)
            used.append(norm)
            if norm and norm not in allowed:
                report.error("video-prompts.md", str(scene["line"]),
                             f"Scene {scene['number']}: line not in script.md as written: \"{quote[:50]}\" - "
                             "dialogue is written once, in the script, then copied word for word")
    joined_used = " | ".join(used)
    for line in spoken:
        norm = words_only(line)
        if norm and used and norm not in joined_used:
            report.warn("script.md", "", f"line not used in any video prompt yet: \"{line[:50]}\"")
    subs = read(os.path.join(episode_dir, "subtitles.json"))
    if subs:
        try:
            for i, line in enumerate(json.loads(subs).get("lines", []), 1):
                norm = words_only(str(line.get("text", "")))
                if norm and norm not in allowed:
                    report.warn("subtitles.json", str(i), f"text differs from script.md: \"{line.get('text', '')[:50]}\"")
        except (json.JSONDecodeError, AttributeError):
            pass


def check_sources(project: str, episode_dir: str, report: Report) -> None:
    """Every attached file must exist in assets/ or be generated by an image-prompts.md here or earlier."""
    video = read(os.path.join(episode_dir, "video-prompts.md")) or ""
    attached = set()
    for line in re.findall(r"^Attach:\s*(.+)$", video, re.M):
        attached.update(re.findall(r"([A-Za-z0-9_.\-]+\.(?:png|jpg|jpeg|webp))", line))
    if not attached:
        return
    planned = set()
    this_ep = os.path.basename(os.path.normpath(episode_dir))
    for name in sorted(os.listdir(project)):
        if re.fullmatch(r"ep\d{2,3}", name) and name <= this_ep:
            text = read(os.path.join(project, name, "image-prompts.md")) or ""
            planned.update(re.findall(r"Save as:\s*`?([A-Za-z0-9_.\-]+\.(?:png|jpg|jpeg|webp))`?", text))
    assets = os.path.join(project, "assets")
    present = set(os.listdir(assets)) if os.path.isdir(assets) else set()
    for filename in sorted(attached):
        if filename not in planned and filename not in present:
            report.error("video-prompts.md", "", f"{filename} is attached but no image-prompts.md (this or an earlier episode) generates it")
        elif filename not in present:
            report.warn("assets/", "", f"{filename} not generated yet")


def check_runtime(project: str, episode_dir: str, report: Report) -> None:
    """Scene durations against the brief and against scenes.md."""
    video = read(os.path.join(episode_dir, "video-prompts.md")) or ""
    durations = [s["heading_duration"] for s in parse_scenes(video) if s["heading_duration"]]
    if not durations:
        return
    total = sum(durations)
    series = read(os.path.join(project, "series.md")) or ""
    m = re.search(r"\|\s*Episode length\s*\|\s*([0-9]+(?:\.[0-9]+)?)\s*s", series)
    if m:
        target = float(m.group(1))
        if target and abs(total - target) / target > 0.10:
            report.warn("video-prompts.md", "", f"scenes total {total:.1f}s; the brief says {target:.0f}s (more than 10% off)")
    scenes_md = read(os.path.join(episode_dir, "scenes.md")) or ""
    units = re.findall(r"^##\s+U(\d+)\b.*?([0-9]+(?:\.[0-9]+)?)\s*s\s*$", scenes_md, re.M)
    if units and len(units) != len(durations):
        report.warn("scenes.md", "", f"{len(units)} units in scenes.md but {len(durations)} scenes in video-prompts.md")
    for (n, dur), vid in zip(units, durations):
        if abs(float(dur) - vid) > 0.11:
            report.warn("scenes.md", "", f"U{n} is {dur}s in scenes.md but {vid}s in video-prompts.md")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check a short-drama-skill project.")
    parser.add_argument("--project", default=".")
    parser.add_argument("--episode", default="ep01")
    parser.add_argument("--all", action="store_true", help="check every epNN folder")
    parser.add_argument("--strict", action="store_true", help="treat warnings as errors")
    args = parser.parse_args(argv)

    project = os.path.abspath(args.project)
    if args.all:
        targets = sorted(os.path.join(project, d) for d in os.listdir(project)
                         if re.fullmatch(r"ep\d{2,3}", d) and os.path.isdir(os.path.join(project, d)))
    else:
        targets = [args.episode if os.path.isdir(args.episode) else os.path.join(project, args.episode)]
    total_errors = total_warnings = 0
    for episode_dir in targets:
        if not os.path.isdir(episode_dir):
            print(f"error: episode folder not found: {episode_dir}", file=sys.stderr)
            return 1
        report = Report()
        print("short-drama-skill check")
        print(f"  project: {project}")
        print(f"  episode: {os.path.relpath(episode_dir, project)}")
        print("")
        characters, locations = check_bible(project, report)
        check_image_prompts(episode_dir, report, characters, locations)
        check_video_prompts(episode_dir, characters, locations, report)
        check_dialogue(episode_dir, report)
        check_sources(project, episode_dir, report)
        check_runtime(project, episode_dir, report)
        check_subtitles(episode_dir, report)
        check_edit(episode_dir, report)
        report.print()
        print("")
        total_errors += report.errors
        total_warnings += report.warnings
    if total_errors or (args.strict and total_warnings):
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
