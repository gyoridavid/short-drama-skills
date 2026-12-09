#!/usr/bin/env python3
"""Project lifecycle: create, add episodes, see progress, export a handover.

  init         create a project from assets/project-template
  new-episode  add ep02, ep03 ... from the episode template (never overwrites)
  status       one row per episode: which stage files are filled in, clips, final cut
  export       copy the documents (and optionally media) to a folder with a
               manifest and SHA-256 checksums
  verify       check an exported folder against its checksums

  python3 project_tool.py init ../my-show --title "The Roof" --ratio 9:16 --length 75 --episodes 8 --language English
  python3 project_tool.py new-episode --project ../my-show --episode ep02
  python3 project_tool.py status --project ../my-show
  python3 project_tool.py export --project ../my-show --out ../my-show-handover --no-media
  python3 project_tool.py verify ../my-show-handover

Brief values passed to init are recorded as confirmed only because the creator
gave them; anything left out stays a <placeholder> for the brief questions.
Ported from drama-skills' project_tool.py (MIT), reduced. Python 3.9+, stdlib only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from typing import Any, Dict, List, Optional, Sequence

MINIMUM_PYTHON = (3, 9)
if sys.version_info < MINIMUM_PYTHON:
    raise SystemExit("project_tool.py requires Python 3.9 or newer")

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
TEMPLATE = os.path.join(SKILL_DIR, "assets", "project-template")
STAGES = [
    ("script", "script.md"), ("scenes", "scenes.md"), ("refs", "image-prompts.md"),
    ("prompts", "video-prompts.md"), ("audio", "audio.md"), ("subs", "subtitles.json"), ("edit", "edit.json"),
]
DOC_EXT = {".md", ".json", ".ass", ".srt", ".txt"}
MEDIA_EXT = {".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mov", ".webm", ".wav", ".mp3", ".m4a"}


def fail(message: str) -> None:
    print("error: " + message, file=sys.stderr)
    raise SystemExit(1)


def filled(path: str) -> Optional[bool]:
    """None if missing; False if still the template (has <placeholders>); True otherwise."""
    if not os.path.isfile(path):
        return None
    text = open(path, encoding="utf-8").read()
    body = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    body = re.sub(r"^(VOICE ID|VOICE REF|Generators|Platform)\s*[:|].*$", "", body, flags=re.M)  # optional fields
    placeholders = re.findall(r"<[a-zA-Z][^<>\n]{0,60}>", body)
    if path.endswith(".json"):
        return "Replace this" not in text and '"NAME"' not in text and "<slug>" not in text
    return len(placeholders) < 3


def episodes(project: str) -> List[str]:
    return sorted(d for d in os.listdir(project) if re.fullmatch(r"ep\d{2,3}", d) and os.path.isdir(os.path.join(project, d)))


def cmd_init(args: argparse.Namespace) -> int:
    target = os.path.abspath(args.path)
    if os.path.exists(target) and os.listdir(target):
        fail(f"{target} exists and is not empty; choose another folder or continue the existing project")
    shutil.copytree(TEMPLATE, target, dirs_exist_ok=True)
    for sub in ("assets", "audio", "ep01/clips", "ep01/frames", "ep01/audio", "ep01/out"):
        os.makedirs(os.path.join(target, sub), exist_ok=True)
    series = os.path.join(target, "series.md")
    text = open(series, encoding="utf-8").read()
    if args.title:
        text = text.replace("# <Title>", f"# {args.title}", 1)
    fields = {
        "Format": args.format, "Ratio": args.ratio,
        "Episode length": f"{args.length:g} s" if args.length else None,
        "Episodes": str(args.episodes) if args.episodes else None,
        "Dialogue": args.language, "Look": args.look,
    }
    for key, value in fields.items():
        if value:
            text = re.sub(rf"^\|\s*{re.escape(key)}\s*\|.*\|$", f"| {key} | {value} |", text, count=1, flags=re.M)
    if args.request:
        text = text.replace("Original request: <the creator's words, verbatim>", f"Original request: {args.request}")
    open(series, "w", encoding="utf-8").write(text)
    if args.ratio:
        w, h = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080), "4:5": (1080, 1350)}.get(args.ratio, (1080, 1920))
        edit_path = os.path.join(target, "ep01", "edit.json")
        edit = json.load(open(edit_path, encoding="utf-8"))
        edit["width"], edit["height"] = w, h
        json.dump(edit, open(edit_path, "w", encoding="utf-8"), indent=2)
        subs_path = os.path.join(target, "ep01", "subtitles.json")
        subs = json.load(open(subs_path, encoding="utf-8"))
        subs["style"]["margin_v_pct"] = 9 if w > h else 22
        json.dump(subs, open(subs_path, "w", encoding="utf-8"), indent=2)
    print(f"created {target}")
    missing = [k for k, v in fields.items() if not v]
    if missing:
        print("still to ask the creator: " + ", ".join(missing))
    return 0


def cmd_new_episode(args: argparse.Namespace) -> int:
    project = os.path.abspath(args.project)
    if not re.fullmatch(r"ep\d{2,3}", args.episode):
        fail("episode must look like ep02")
    target = os.path.join(project, args.episode)
    if os.path.exists(target):
        fail(f"{args.episode} already exists")
    shutil.copytree(os.path.join(TEMPLATE, "ep01"), target)
    for sub in ("clips", "frames", "audio", "out"):
        os.makedirs(os.path.join(target, sub), exist_ok=True)
    label = args.episode.upper()
    for name in os.listdir(target):
        path = os.path.join(target, name)
        if os.path.isfile(path):
            text = open(path, encoding="utf-8").read().replace("EP01", label).replace("ep01", args.episode)
            open(path, "w", encoding="utf-8").write(text)
    prev = episodes(project)
    prev = [e for e in prev if e < args.episode]
    if prev:
        old_edit = os.path.join(project, prev[-1], "edit.json")
        if os.path.isfile(old_edit):
            # Same delivery settings for the whole season.
            old = json.load(open(old_edit, encoding="utf-8"))
            new_path = os.path.join(target, "edit.json")
            new = json.load(open(new_path, encoding="utf-8"))
            for key in ("width", "height", "fps", "crf", "preset", "loudness", "fade_out", "music"):
                if key in old:
                    new[key] = old[key]
            json.dump(new, open(new_path, "w", encoding="utf-8"), indent=2)
        old_subs = os.path.join(project, prev[-1], "subtitles.json")
        if os.path.isfile(old_subs):
            style = json.load(open(old_subs, encoding="utf-8")).get("style")
            new_path = os.path.join(target, "subtitles.json")
            new = json.load(open(new_path, encoding="utf-8"))
            if style:
                new["style"] = style
            json.dump(new, open(new_path, "w", encoding="utf-8"), indent=2)
    print(f"created {args.episode}; delivery and subtitle style copied from {prev[-1] if prev else 'the template'}")
    print("start from the previous episode's Handoff row in series.md")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    project = os.path.abspath(args.project)
    if not os.path.isfile(os.path.join(project, "series.md")):
        fail("no series.md here; is this a project root?")
    bible = []
    for name in ("cast.md", "world.md", "look.md"):
        state = filled(os.path.join(project, "bible", name))
        bible.append(f"{name}:{'-' if state is None else ('ok' if state else 'template')}")
    series_state = filled(os.path.join(project, "series.md"))
    print(f"series.md: {'ok' if series_state else 'template'}   bible: {'  '.join(bible)}")
    assets = os.path.join(project, "assets")
    if os.path.isdir(assets):
        imgs = [f for f in os.listdir(assets) if os.path.splitext(f)[1].lower() in MEDIA_EXT]
        print(f"assets/: {len(imgs)} reference file(s)")
    print("")
    head = "episode  " + "  ".join(f"{s:7}" for s, _ in STAGES) + "  clips  final"
    print(head)
    for ep in episodes(project):
        row = []
        for _, name in STAGES:
            state = filled(os.path.join(project, ep, name))
            row.append(f"{'-' if state is None else ('ok' if state else 'tmpl'):7}")
        clips_dir = os.path.join(project, ep, "clips")
        clips = len([f for f in os.listdir(clips_dir) if f.endswith((".mp4", ".mov", ".webm", ".png", ".jpg"))]) if os.path.isdir(clips_dir) else 0
        out_dir = os.path.join(project, ep, "out")
        final = next((f for f in sorted(os.listdir(out_dir)) if f.endswith(".mp4")), "-") if os.path.isdir(out_dir) else "-"
        print(f"{ep:8} " + "  ".join(row) + f"  {clips:5}  {final}")
    batches = os.path.join(project, ".short-drama", "production", "batches")
    if os.path.isdir(batches):
        pending = 0
        for name in os.listdir(batches):
            record = json.load(open(os.path.join(batches, name), encoding="utf-8"))
            results = record.get("results", {})
            pending += sum(1 for j in record["jobs"] if results.get(j["job_id"], {}).get("status") != "done")
        print(f"\ngeneration: {len(os.listdir(batches))} batch(es), {pending} job(s) not done (produce.py status)")
    return 0


def sha(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cmd_export(args: argparse.Namespace) -> int:
    project = os.path.abspath(args.project)
    out = os.path.abspath(args.out)
    if out == project or out.startswith(project + os.sep):
        fail("export to a folder outside the project")
    if os.path.exists(out) and os.listdir(out) and not args.overwrite:
        fail(f"{out} is not empty (use --overwrite)")
    files = []
    for root, dirs, names in os.walk(project):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("jobs", "__pycache__")]
        rel_root = os.path.relpath(root, project)
        if args.episode and rel_root != "." and rel_root.split(os.sep)[0].startswith("ep") and rel_root.split(os.sep)[0] != args.episode:
            continue
        for name in names:
            full = os.path.join(root, name)
            ext = os.path.splitext(name)[1].lower()
            if os.path.islink(full) or name.startswith("."):
                continue
            if ext in DOC_EXT or (ext in MEDIA_EXT and not args.no_media):
                files.append(os.path.relpath(full, project))
    manifest = {"project": os.path.basename(project), "files": []}
    for rel in sorted(files):
        dest = os.path.join(out, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copy2(os.path.join(project, rel), dest)
        manifest["files"].append({"path": rel, "bytes": os.path.getsize(dest), "sha256": sha(dest)})
    json.dump(manifest, open(os.path.join(out, "manifest.json"), "w", encoding="utf-8"), indent=2)
    with open(os.path.join(out, "checksums.sha256"), "w", encoding="utf-8") as handle:
        for item in manifest["files"]:
            handle.write(f"{item['sha256']}  {item['path']}\n")
    total = sum(i["bytes"] for i in manifest["files"]) / (1024 * 1024)
    print(f"exported {len(manifest['files'])} file(s), {total:.1f} MB -> {out}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    folder = os.path.abspath(args.folder)
    manifest_path = os.path.join(folder, "manifest.json")
    if not os.path.isfile(manifest_path):
        fail("no manifest.json in that folder")
    manifest = json.load(open(manifest_path, encoding="utf-8"))
    bad = 0
    for item in manifest["files"]:
        path = os.path.join(folder, item["path"])
        if not os.path.isfile(path):
            print(f"MISSING  {item['path']}")
            bad += 1
        elif sha(path) != item["sha256"]:
            print(f"CHANGED  {item['path']}")
            bad += 1
    print(f"{len(manifest['files']) - bad}/{len(manifest['files'])} file(s) verified")
    return 1 if bad else 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init")
    p.add_argument("path")
    p.add_argument("--title")
    p.add_argument("--format", help="vertical microdrama series / single short film / one scene")
    p.add_argument("--ratio", choices=["9:16", "16:9", "1:1", "4:5"])
    p.add_argument("--length", type=float, help="seconds per episode")
    p.add_argument("--episodes", type=int)
    p.add_argument("--language")
    p.add_argument("--look")
    p.add_argument("--request", help="the creator's original words")
    p.set_defaults(func=cmd_init)
    p = sub.add_parser("new-episode")
    p.add_argument("--project", default=".")
    p.add_argument("--episode", required=True)
    p.set_defaults(func=cmd_new_episode)
    p = sub.add_parser("status")
    p.add_argument("--project", default=".")
    p.set_defaults(func=cmd_status)
    p = sub.add_parser("export")
    p.add_argument("--project", default=".")
    p.add_argument("--out", required=True)
    p.add_argument("--episode", help="only this episode (plus series and bible)")
    p.add_argument("--no-media", action="store_true")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=cmd_export)
    p = sub.add_parser("verify")
    p.add_argument("folder")
    p.set_defaults(func=cmd_verify)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
