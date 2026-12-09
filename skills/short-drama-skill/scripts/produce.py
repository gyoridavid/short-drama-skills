#!/usr/bin/env python3
"""Plan, confirm and log media generation for a short-drama-skill project.

Generation itself happens through the generation tools in the session (the
Higgsfield MCP, or any other image/video/voice/music tool). This script makes
that disciplined: it turns the prompt documents into jobs, shows a cost
preview, refuses to release a job until the creator has typed the confirmation
phrase, hands over each prompt exactly as written, and saves every output under
its planned name without ever overwriting an earlier take.

  plan     write job files from the project's prompt documents
  prepare  validate jobs, print the preview and a CONFIRM phrase (nothing generated)
  confirm  record the creator's confirmation for a prepared batch
  next     print the next confirmed job: the exact prompt, references, target file
  record   save the generated file (path or URL) as the job's output and log the take
  skip     mark a confirmed job as not to be generated
  status   show what a batch has done
  audit    confirmed jobs never recorded, missing or edited outputs, spent attempts

Typical session (from the project root):

  python3 produce.py plan --episode ep01 --kind refs --model "<image model>"
  python3 produce.py prepare --jobs ep01/jobs/ep01-ref-*.json
  # add the credit cost from the generation tool, show the preview; the creator replies with the phrase
  python3 produce.py confirm --batch <id> --confirmation "CONFIRM <id> <code>"
  python3 produce.py next --batch <id>
  # call the generation tool with exactly that prompt and those references, then:
  python3 produce.py record --batch <id> --job <job_id> --file <downloaded file or https URL> --job-ref <generation id>

The phrase is bound to a fingerprint of every input (prompt text, reference
bytes, parameters, model), so editing a prompt after confirming blocks it.
Confirm-before-spend design from drama-skills' production_tool.py (MIT),
rewritten for this skill. Python 3.9+, stdlib only.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import glob
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Sequence, Tuple

MINIMUM_PYTHON = (3, 9)
if sys.version_info < MINIMUM_PYTHON:
    raise SystemExit("produce.py requires Python 3.9 or newer")

STATE_DIR = ".short-drama/production"
MODALITY_EXT = {
    "image": {".png", ".jpg", ".jpeg", ".webp"},
    "video": {".mp4", ".mov", ".webm"},
    "tts": {".mp3", ".wav", ".m4a"},
    "music": {".mp3", ".wav", ".m4a"},
}
SECRET_KEY_RE = re.compile(r"(api[_-]?key|token|secret|password|authorization|bearer)", re.I)

# What each kind of reference may and may not decide. Written into the job so a
# generation tool can be told; see references/generation.md.
ROLE_CONTROL = {
    "sheet": (["face", "hair", "build", "wardrobe"],
              ["pose", "camera angle", "background", "lighting of the scene"]),
    "plate": (["room layout", "entrances", "fixed furniture", "materials"],
              ["people", "camera angle of each shot", "objects brought in by characters"]),
    "prop": (["object shape", "material", "colour", "damage"],
             ["position in the scene", "people", "printed text"]),
    "keyframe": (["opening composition", "positions at frame one", "light"],
                 ["action after frame one", "how the clip ends"]),
    "voice": (["timbre", "perceived age"],
              ["emotion of the sample", "room sound", "pace"]),
}


# --------------------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------------------

def fail(message: str) -> None:
    print("error: " + message, file=sys.stderr)
    raise SystemExit(1)


def now() -> str:
    return _dt.datetime.now().replace(microsecond=0).isoformat()


def read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def write_json(path: str, data: Any) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(tmp, path)


def load_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def slug(text: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return value[:32] or "x"


def inside(root: str, rel: str) -> str:
    """Resolve a project-relative path and refuse anything that escapes the root."""
    if os.path.isabs(rel):
        fail(f"path must be relative to the project: {rel}")
    full = os.path.realpath(os.path.join(root, rel))
    if not (full == root or full.startswith(root + os.sep)):
        fail(f"path escapes the project: {rel}")
    return full


def sha_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def code_blocks(text: str) -> List[str]:
    return [m.group(1).strip("\n") for m in re.finditer(r"```[a-zA-Z]*\n(.*?)```", text, re.S)]


def sections(text: str, pattern: str) -> List[Tuple[re.Match, str]]:
    heads = list(re.finditer(pattern, text, re.M))
    out = []
    for i, head in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        out.append((head, text[head.end():end]))
    return out


# --------------------------------------------------------------------------------------
# reading the project's prompt documents
# --------------------------------------------------------------------------------------

def image_entries(text: str) -> List[Dict[str, Any]]:
    """`## Character sheet · MARA` + `Save as: \`mara_sheet.png\`` + one code block."""
    entries = []
    for head, body in sections(text, r"^##\s+(.+)$"):
        save = re.search(r"Save as:\s*`?([A-Za-z0-9_.\-]+\.(?:png|jpg|jpeg|webp))`?", body)
        blocks = code_blocks(body)
        if not save or not blocks:
            continue
        name = head.group(1).strip()
        kind = "sheet" if "sheet" in name.lower() else ("prop" if "prop" in name.lower() else "plate")
        entries.append({"entry": name, "file": save.group(1), "prompt": blocks[0], "kind": kind})
    return entries


def scene_entries(text: str) -> List[Dict[str, Any]]:
    """`## Scene 1 · Rooftop · 13.0s`, an Attach line, **Keyframe** and **Video** blocks."""
    entries = []
    for head, body in sections(text, r"^##\s+Scene\s+(\d+)\s*(.*)$"):
        number = int(head.group(1))
        rest = [p.strip() for p in re.split(r"\s*·\s*", head.group(2) or "") if p.strip()]
        duration = None
        if rest and re.fullmatch(r"[0-9.]+\s*s", rest[-1]):
            duration = float(rest.pop().rstrip("s "))
        title = rest[0] if rest else f"scene{number}"
        attach_m = re.search(r"^Attach:\s*(.+)$", body, re.M)
        attach = re.findall(r"([A-Za-z0-9_.\-]+\.(?:png|jpg|jpeg|webp))", attach_m.group(1)) if attach_m else []
        keyframe = video = None
        for label, block in re.findall(r"\*\*(\w[\w ]*?)\*\*\s*\n```[a-zA-Z]*\n(.*?)```", body, re.S):
            low = label.lower()
            if low.startswith("keyframe") or low.startswith("first frame"):
                keyframe = block.strip("\n")
            elif low.startswith("video"):
                video = block.strip("\n")
        lines = []
        if video:
            lines_at = video.find("\nLINES")
            if lines_at >= 0:
                for m in re.finditer(
                    r"^S(\d+)\s*\(([0-9.]+)-([0-9.]+)s\)\s*([A-Z][A-Z0-9 .'\-]*?)\b.*?\"([^\"]+)\"",
                    video[lines_at:], re.M | re.S,
                ):
                    lines.append({
                        "shot": int(m.group(1)), "start": float(m.group(2)), "end": float(m.group(3)),
                        "speaker": m.group(4).split(" to ")[0].split("(")[0].strip(), "text": m.group(5),
                    })
        entries.append({
            "number": number, "title": title, "duration": duration, "attach": attach,
            "keyframe": keyframe, "video": video, "lines": lines,
            "entry": f"Scene {number}",
        })
    return entries


def audio_entries(text: str) -> List[Dict[str, Any]]:
    """`## Music · Bed` / `## SFX · Hinge` in audio.md, with Save as + one block."""
    entries = []
    for head, body in sections(text, r"^##\s+(Music|Score|SFX|Sound)\s*·\s*(.+)$"):
        save = re.search(r"Save as:\s*`?([A-Za-z0-9_./\-]+\.(?:mp3|wav|m4a))`?", body)
        blocks = code_blocks(body)
        if save and blocks:
            entries.append({"entry": f"{head.group(1)} · {head.group(2).strip()}",
                            "file": save.group(1), "prompt": blocks[0],
                            "kind": "music" if head.group(1) in ("Music", "Score") else "sfx"})
    return entries


def cast_voices(project: str) -> Dict[str, Dict[str, str]]:
    """NAME -> {voice_id, voice_ref} from optional VOICE ID / VOICE REF fields in cast.md."""
    path = os.path.join(project, "bible", "cast.md")
    if not os.path.isfile(path):
        return {}
    out: Dict[str, Dict[str, str]] = {}
    for head, body in sections(read_text(path), r"^##\s+(.+)$"):
        name = head.group(1).strip().upper()
        vid = re.search(r"^VOICE ID:\s*(\S.*)$", body, re.M)
        ref = re.search(r"^VOICE REF(?:ERENCE)?:\s*`?([^\s`]+)`?", body, re.M)
        voice_id = vid.group(1).strip() if vid else ""
        voice_ref = ref.group(1).strip() if ref else ""
        # Template placeholders such as <provider voice id ...> mean "not set yet".
        out[name] = {"voice_id": "" if voice_id.startswith("<") else voice_id,
                     "voice_ref": "" if voice_ref.startswith("<") else voice_ref}
    return out


def entry_text(project: str, source: str, entry: str) -> str:
    """The exact section of the source document a job was built from (for fingerprints)."""
    text = read_text(inside(project, source))
    for head, body in sections(text, r"^##\s+(.+)$"):
        title = head.group(1).strip()
        if title == entry or title.startswith(entry + " ") or title.startswith(entry + "·"):
            return title + "\n" + body
    fail(f"{source}: no section headed '{entry}'")
    return ""


# --------------------------------------------------------------------------------------
# plan
# --------------------------------------------------------------------------------------

def binding(order: int, path: str, label: str, kind: str, role: str, character: str = "") -> Dict[str, Any]:
    may, must = ROLE_CONTROL[kind]
    item = {"slot_id": f"REF-{order}", "order": order, "path": path, "label": label,
            "role": role, "may_control": list(may), "must_not_control": list(must)}
    if character:
        item["character"] = character
    return item


def plan(args: argparse.Namespace) -> int:
    project = os.path.realpath(args.project)
    ep = args.episode
    ep_dir = inside(project, ep)
    params = json.loads(args.params) if args.params else {}
    jobs: List[Dict[str, Any]] = []
    assets_dir = args.assets

    if args.kind in ("refs", "keyframes", "video", "tts"):
        pass
    if args.kind == "refs":
        source = f"{ep}/image-prompts.md"
        for e in image_entries(read_text(inside(project, source))):
            jobs.append({"job_id": f"{ep}-ref-{slug(os.path.splitext(e['file'])[0])}", "modality": "image",
                         "source": source, "source_entry": e["entry"],
                         "outputs": [f"{assets_dir}/{e['file']}"]})
    elif args.kind in ("keyframes", "video", "tts"):
        source = f"{ep}/video-prompts.md"
        scenes = scene_entries(read_text(inside(project, source)))
        voices = cast_voices(project)
        for s in scenes:
            if args.scenes and s["number"] not in args.scenes:
                continue
            tag = f"s{s['number']:02d}_{slug(s['title'])}"
            if args.kind == "keyframes":
                if not s["keyframe"]:
                    print(f"skip: Scene {s['number']} has no **Keyframe** block")
                    continue
                refs = [f"{assets_dir}/{f}" for f in s["attach"]]
                jobs.append({"job_id": f"{ep}-kf-{tag}", "modality": "image", "source": source,
                             "source_entry": s["entry"], "block": "keyframe",
                             "outputs": [f"{ep}/frames/{tag}_first.png"], "_refs": refs})
            elif args.kind == "video":
                if not s["video"]:
                    print(f"skip: Scene {s['number']} has no **Video** block")
                    continue
                refs = [f"{assets_dir}/{f}" for f in s["attach"]]
                kf = f"{ep}/frames/{tag}_first.png"
                if args.with_keyframe:
                    refs = [kf] + ([] if args.keyframe_only else refs)
                p = dict(params)
                if s["duration"] and "duration" not in p:
                    p["duration"] = int(round(s["duration"])) if args.integer_duration else s["duration"]
                jobs.append({"job_id": f"{ep}-vid-{tag}", "modality": "video", "source": source,
                             "source_entry": s["entry"], "block": "video",
                             "outputs": [f"{ep}/clips/{tag}.mp4"], "parameters": p, "_refs": refs,
                             "_keyframe": kf if args.with_keyframe else ""})
            else:  # tts: one job per spoken line, text only
                for i, line in enumerate(s["lines"], 1):
                    voice = voices.get(line["speaker"].upper(), {})
                    p = dict(params)
                    if voice.get("voice_id") and "voice_id" not in p:
                        p["voice_id"] = voice["voice_id"]
                    job = {"job_id": f"{ep}-tts-{tag}-l{i:02d}", "modality": "tts", "source": source,
                           "source_entry": s["entry"], "prompt": line["text"],
                           "outputs": [f"{ep}/audio/{tag}_l{i:02d}_{slug(line['speaker'])}.{args.audio_format}"],
                           "parameters": p,
                           "meta": {"speaker": line["speaker"], "scene": s["number"], "shot": line["shot"],
                                    "start": line["start"], "end": line["end"]}}
                    if voice.get("voice_ref"):
                        ref = voice["voice_ref"]
                        job["_refs"] = [ref if "/" in ref else f"assets/{ref}"]
                        job["_voice_of"] = line["speaker"]
                    jobs.append(job)
    elif args.kind == "music":
        source = f"{ep}/audio.md"
        for e in audio_entries(read_text(inside(project, source))):
            out = e["file"] if "/" in e["file"] else f"{ep}/audio/{e['file']}"
            jobs.append({"job_id": f"{ep}-mus-{slug(os.path.splitext(os.path.basename(e['file']))[0])}",
                         "modality": "music", "source": source, "source_entry": e["entry"],
                         "outputs": [out], "parameters": dict(params)})

    if not jobs:
        fail("nothing to plan; check the source document and --kind")
    out_dir = inside(project, args.out or f"{ep}/jobs")
    # Prop plates are the files under "## Prop plate · X" headings in any episode's image-prompts.md.
    prop_files = set()
    for name in os.listdir(project):
        doc = os.path.join(project, name, "image-prompts.md")
        if re.fullmatch(r"ep\d{2,3}", name) and os.path.isfile(doc):
            for entry in image_entries(read_text(doc)):
                if entry["entry"].lower().startswith("prop plate"):
                    prop_files.add(entry["file"])
    written = []
    for job in jobs:
        refs = job.pop("_refs", [])
        keyframe = job.pop("_keyframe", "")
        voice_of = job.pop("_voice_of", "")
        job.setdefault("parameters", dict(params))
        job["model"] = args.model
        job["overwrite"] = False
        bindings = []
        for order, ref in enumerate(refs, 1):
            name = os.path.basename(ref)
            if voice_of:
                bindings.append(binding(order, ref, f"{voice_of} voice", "voice", "reference_audio", voice_of))
            elif keyframe and ref == keyframe:
                bindings.append(binding(order, ref, "opening frame", "keyframe", "first_frame"))
            else:
                kind = "sheet" if "_sheet" in name else (
                    "prop" if name in prop_files or name.split("_")[0] in args.props else "plate")
                bindings.append(binding(order, ref, os.path.splitext(name)[0].replace("_", " "), kind, "reference_image"))
        job["references"] = refs
        job["reference_bindings"] = bindings
        path = os.path.join(out_dir, f"{job['job_id']}.json")
        write_json(path, job)
        written.append(os.path.relpath(path, project))
    print(f"planned {len(written)} job(s) in {os.path.relpath(out_dir, project)}/")
    for item in written:
        print("  " + item)
    print("next: produce.py prepare --jobs " + os.path.relpath(out_dir, project) + "/*.json")
    return 0


# --------------------------------------------------------------------------------------
# prepare / confirm
# --------------------------------------------------------------------------------------

def resolve_prompt(project: str, job: Dict[str, Any]) -> str:
    if isinstance(job.get("prompt"), str) and job["prompt"].strip():
        return job["prompt"]
    source, entry = job.get("source"), job.get("source_entry")
    if not source or not entry:
        fail(f"{job.get('job_id')}: needs either 'prompt' or 'source' + 'source_entry'")
    text = read_text(inside(project, source))
    if source.endswith("video-prompts.md"):
        for s in scene_entries(text):
            if s["entry"] == entry:
                block = s["keyframe"] if job.get("block") == "keyframe" else s["video"]
                if not block:
                    fail(f"{job['job_id']}: {entry} has no {job.get('block', 'video')} block")
                return block
    elif source.endswith("audio.md"):
        for e in audio_entries(text):
            if e["entry"] == entry:
                return e["prompt"]
    else:
        for e in image_entries(text):
            if e["entry"] == entry:
                return e["prompt"]
    fail(f"{job['job_id']}: entry '{entry}' not found in {source}")
    return ""


def validate_job(project: str, job: Dict[str, Any], warnings: List[str]) -> None:
    jid = job.get("job_id")
    if not isinstance(jid, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.\-]{0,95}", jid):
        fail(f"invalid job_id: {jid!r}")
    modality = job.get("modality")
    if modality not in MODALITY_EXT:
        fail(f"{jid}: modality must be one of {sorted(MODALITY_EXT)}")
    if not isinstance(job.get("model", ""), str):
        fail(f"{jid}: model must be a string")
    outputs = job.get("outputs")
    if not isinstance(outputs, list) or not outputs or len(outputs) > 16:
        fail(f"{jid}: outputs must list 1-16 paths")
    for out in outputs:
        inside(project, out)
        if os.path.splitext(out)[1].lower() not in MODALITY_EXT[modality]:
            fail(f"{jid}: output {out} does not match modality {modality}")
        if os.path.exists(os.path.join(project, out)):
            warnings.append(f"{jid}: {out} exists; the new take will be saved beside it, never over it")
    params = job.get("parameters") or {}
    if not isinstance(params, dict):
        fail(f"{jid}: parameters must be an object")
    for key in params:
        if SECRET_KEY_RE.search(key):
            fail(f"{jid}: parameter '{key}' looks like a credential; keys live in environment variables only")
    refs = job.get("references") or []
    bindings = job.get("reference_bindings") or []
    if len(refs) != len(bindings):
        fail(f"{jid}: references and reference_bindings must have the same length")
    for i, (ref, b) in enumerate(zip(refs, bindings), 1):
        full = inside(project, ref)
        if b.get("order") != i or b.get("path") != ref:
            fail(f"{jid}: reference_bindings[{i}] order/path does not match references")
        if not os.path.isfile(full) or os.path.islink(full):
            fail(f"{jid}: reference not found (generate it first): {ref}")


def fingerprint(project: str, job: Dict[str, Any], prompt: str) -> str:
    digest = hashlib.sha256()
    stable = {k: v for k, v in job.items() if not k.startswith("_")}
    digest.update(json.dumps(stable, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    digest.update(prompt.encode("utf-8"))
    for ref in job.get("references") or []:
        digest.update(sha_file(os.path.join(project, ref)).encode())
    return digest.hexdigest()


def batch_path(project: str, batch_id: str) -> str:
    if not re.fullmatch(r"[a-z0-9]{6,16}", batch_id or ""):
        fail(f"invalid batch id: {batch_id!r}")
    return os.path.join(project, STATE_DIR, "batches", batch_id + ".json")


def prepare(args: argparse.Namespace) -> int:
    project = os.path.realpath(args.project)
    files: List[str] = []
    for pattern in args.jobs:
        matched = sorted(glob.glob(pattern)) or [pattern]
        files.extend(matched)
    jobs, warnings = [], []
    seen = set()
    for path in files:
        if not os.path.isfile(path):
            fail(f"job file not found: {path}")
        job = load_json(path)
        validate_job(project, job, warnings)
        if job["job_id"] in seen:
            fail(f"duplicate job_id {job['job_id']}")
        seen.add(job["job_id"])
        prompt = resolve_prompt(project, job)
        jobs.append({"file": os.path.relpath(os.path.realpath(path), project), "job": job,
                     "prompt": prompt, "fingerprint": fingerprint(project, job, prompt)})
    batch_id = args.batch or secrets.token_hex(4)
    code = secrets.token_hex(3)
    record = {"batch_id": batch_id, "created": now(), "code_hash": hashlib.sha256(code.encode()).hexdigest(),
              "confirmed": None, "jobs": [{"file": j["file"], "job_id": j["job"]["job_id"],
                                           "fingerprint": j["fingerprint"]} for j in jobs]}
    write_json(batch_path(project, batch_id), record)

    print(f"BATCH {batch_id}: {len(jobs)} job(s). Nothing has been sent anywhere yet.\n")
    by_model: Dict[str, int] = {}
    for j in jobs:
        job = j["job"]
        label = f"{job['modality']} on {job.get('model') or 'model not chosen'}"
        by_model[label] = by_model.get(label, 0) + 1
        params = ", ".join(f"{k}={v}" for k, v in sorted((job.get("parameters") or {}).items())) or "-"
        refs = ", ".join(os.path.basename(r) for r in job.get("references") or []) or "none"
        print(f"  {job['job_id']}")
        print(f"    {job['modality']} · {job.get('model') or 'model not chosen'} · {params}")
        print(f"    refs: {refs}")
        print(f"    -> {', '.join(job['outputs'])}")
        first = j["prompt"].strip().splitlines()[0][:90] if j["prompt"].strip() else ""
        print(f"    prompt: {first}{'...' if len(j['prompt']) > 90 else ''} ({len(j['prompt'])} chars)")
    print("\n  totals: " + ", ".join(f"{n} x {a}" for a, n in sorted(by_model.items())))
    for w in warnings:
        print("  warn: " + w)
    print("\nCheck the credit balance and per-generation cost in the generation tool, add them to this preview,")
    print("and show it to the creator. Generation costs credits. To approve, they reply with:")
    print(f"\n  CONFIRM {batch_id} {code}\n")
    print(f"then: produce.py confirm --batch {batch_id} --confirmation \"CONFIRM {batch_id} {code}\"")
    print(f"      produce.py next --batch {batch_id}   (one job at a time)")
    return 0


def confirm(args: argparse.Namespace) -> int:
    project = os.path.realpath(args.project)
    path = batch_path(project, args.batch)
    if not os.path.isfile(path):
        fail(f"no prepared batch {args.batch}")
    record = load_json(path)
    m = re.fullmatch(r"\s*CONFIRM\s+([a-z0-9]+)\s+([a-f0-9]+)\s*", args.confirmation or "")
    if not m or m.group(1) != args.batch or hashlib.sha256(m.group(2).encode()).hexdigest() != record["code_hash"]:
        fail("confirmation phrase does not match this batch; run prepare again if in doubt")
    for item in record["jobs"]:
        job = load_json(os.path.join(project, item["file"]))
        if fingerprint(project, job, resolve_prompt(project, job)) != item["fingerprint"]:
            fail(f"{item['job_id']} changed after prepare; prepare again and show the new preview")
    record["confirmed"] = now()
    write_json(path, record)
    print(f"batch {args.batch} confirmed for {len(record['jobs'])} job(s)")
    return 0


# --------------------------------------------------------------------------------------
# next / record  (generation itself happens through the MCP tools in the session)
# --------------------------------------------------------------------------------------

def next_take(path: str) -> str:
    if not os.path.exists(path):
        return path
    stem, ext = os.path.splitext(path)
    n = 2
    while os.path.exists(f"{stem}_t{n}{ext}"):
        n += 1
    return f"{stem}_t{n}{ext}"


def log_run(project: str, entry: Dict[str, Any]) -> None:
    path = os.path.join(project, STATE_DIR, "runs.jsonl")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def log_take(project: str, job: Dict[str, Any], saved: List[str], status: str, provider_id: str, credits: str) -> None:
    ep = job["outputs"][0].split("/")[0]
    path = os.path.join(project, ep, "takes.md") if os.path.isdir(os.path.join(project, ep)) \
        else os.path.join(project, "takes.md")
    new = not os.path.isfile(path)
    with open(path, "a", encoding="utf-8") as handle:
        if new:
            handle.write("# Takes\n\nEvery generation, in order. Mark the verdict after watching: "
                         "keep / reject (reason) / pickup.\n\n")
            handle.write("| When | Job | Output | Model | Status | Job id | Credits | Verdict |\n"
                         "|---|---|---|---|---|---|---|---|\n")
        outs = "<br>".join(saved) or "-"
        handle.write(f"| {now()} | {job['job_id']} | {outs} | {job.get('model') or '-'} | {status} | "
                     f"{provider_id or '-'} | {credits or '-'} | |\n")


def confirmed_batch(project: str, batch_id: str) -> Tuple[str, Dict[str, Any]]:
    path = batch_path(project, batch_id)
    if not os.path.isfile(path):
        fail(f"no prepared batch {batch_id}")
    record = load_json(path)
    if not record.get("confirmed"):
        fail("this batch has not been confirmed; show the preview and get the CONFIRM phrase first")
    record.setdefault("results", {})
    return path, record


def checked_job(project: str, item: Dict[str, Any]) -> Tuple[Dict[str, Any], str]:
    job = load_json(os.path.join(project, item["file"]))
    prompt = resolve_prompt(project, job)
    if fingerprint(project, job, prompt) != item["fingerprint"]:
        fail(f"{item['job_id']} changed after confirmation; prepare again and show the new preview")
    return job, prompt


def next_job(args: argparse.Namespace) -> int:
    """Print everything needed for one MCP generation call."""
    project = os.path.realpath(args.project)
    _, record = confirmed_batch(project, args.batch)
    for item in record["jobs"]:
        if record["results"].get(item["job_id"], {}).get("status") in ("done", "spent", "skipped"):
            continue
        if args.job and item["job_id"] != args.job:
            continue
        job, prompt = checked_job(project, item)
        refs = [{"order": b["order"], "path": os.path.join(project, b["path"]), "role": b["role"],
                 "label": b["label"], "may_control": b.get("may_control", []),
                 "must_not_control": b.get("must_not_control", [])} for b in job.get("reference_bindings") or []]
        info = {"batch": args.batch, "job_id": job["job_id"], "modality": job["modality"],
                "model": job.get("model") or "", "parameters": job.get("parameters") or {},
                "references": refs, "save_to": job["outputs"], "meta": job.get("meta") or {}, "prompt": prompt}
        if args.json:
            print(json.dumps(info, indent=2, ensure_ascii=False))
            return 0
        print(f"JOB {job['job_id']}  ({job['modality']}, model: {info['model'] or 'choose with the creator'})")
        if info["parameters"]:
            print("parameters: " + ", ".join(f"{k}={v}" for k, v in sorted(info["parameters"].items())))
        for r in refs:
            print(f"reference {r['order']} [{r['role']}] {r['path']}")
            print(f"    controls: {', '.join(r['may_control']) or '-'}; must not control: {', '.join(r['must_not_control']) or '-'}")
        print(f"save to: {', '.join(job['outputs'])}")
        print("---- prompt (send exactly this) ----")
        print(prompt)
        print("---- end prompt ----")
        print(f"after generating: produce.py record --batch {args.batch} --job {job['job_id']} --file <path or URL> "
              "[--job-ref <generation id>] [--credits <n>]")
        return 0
    print(f"batch {args.batch}: nothing left to generate" + (f" for {args.job}" if args.job else ""))
    return 0


def fetch(source: str, dest_dir: str) -> str:
    """Local path or https URL -> a local file inside dest_dir."""
    if re.match(r"https?://", source):
        if not source.startswith("https://"):
            fail("only https URLs are accepted")
        name = os.path.basename(urllib.parse.urlparse(source).path) or "download"
        local = os.path.join(dest_dir, name)
        request = urllib.request.Request(source, headers={"User-Agent": "short-drama-skill"})
        with urllib.request.urlopen(request, timeout=300) as response, open(local, "wb") as handle:
            shutil.copyfileobj(response, handle)
        return local
    if not os.path.isfile(source):
        fail(f"file not found: {source}")
    return source


def conform(src: str, target: str) -> None:
    """Copy src to target; convert with ffmpeg when the container differs (webp -> png, wav -> mp3...)."""
    os.makedirs(os.path.dirname(target), exist_ok=True)
    if os.path.splitext(src)[1].lower() == os.path.splitext(target)[1].lower() or not os.path.splitext(src)[1]:
        shutil.copy2(src, target)
        return
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        fail(f"{os.path.basename(src)} must be converted to {os.path.splitext(target)[1]} but ffmpeg is not installed")
    subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", src, target], check=True)


def record_output(args: argparse.Namespace) -> int:
    project = os.path.realpath(args.project)
    path, record = confirmed_batch(project, args.batch)
    item = next((i for i in record["jobs"] if i["job_id"] == args.job), None)
    if item is None:
        fail(f"{args.job} is not in batch {args.batch}")
    job, _ = checked_job(project, item)
    previous = record["results"].get(job["job_id"], {}).get("status")
    if previous in ("done", "spent", "skipped"):
        fail(f"{job['job_id']} is already {previous} in this batch; a new take needs its own preview and "
             "confirmation (prepare the job again)")
    entry = {"time": now(), "batch": args.batch, "job_id": job["job_id"], "model": job.get("model") or "",
             "provider_job_id": args.job_ref or "", "credits": args.credits or ""}
    if args.failed:
        # A generation the service accepted is billed even if nothing usable came back.
        status = "spent" if not args.not_submitted else "failed"
        entry.update(status=status, error=args.failed)
        log_run(project, entry)
        log_take(project, job, [], f"{status}: {args.failed}", args.job_ref or "", args.credits or "")
        record["results"][job["job_id"]] = {"status": status, "error": args.failed, "time": now()}
        write_json(path, record)
        print(f"{job['job_id']}: recorded as {status}" + ("; prepare it again to retry" if status == "spent" else ""))
        return 0
    if not args.file:
        fail("give --file (path or https URL of the generated output) or --failed REASON")
    if len(args.file) != len(job["outputs"]):
        fail(f"{job['job_id']} expects {len(job['outputs'])} output(s): {', '.join(job['outputs'])}")
    tmp = tempfile.mkdtemp(prefix="sds-rec-")
    saved = []
    try:
        for source, target_rel in zip(args.file, job["outputs"]):
            local = fetch(source, tmp)
            target = next_take(inside(project, target_rel))
            conform(local, target)
            saved.append(os.path.relpath(target, project))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    entry.update(status="done", outputs=saved, sha256=[sha_file(os.path.join(project, s)) for s in saved])
    log_run(project, entry)
    log_take(project, job, saved, "done", args.job_ref or "", args.credits or "")
    record["results"][job["job_id"]] = {"status": "done", "outputs": ", ".join(saved), "time": now()}
    write_json(path, record)
    print(f"{job['job_id']}: saved {', '.join(saved)}")
    print("Inspect it before the next job (references/qa-and-repair.md) and write the verdict in takes.md.")
    left = [i["job_id"] for i in record["jobs"] if record["results"].get(i["job_id"], {}).get("status") not in ("done", "spent", "skipped")]
    print(f"{len(left)} job(s) left in batch {args.batch}" + (f"; next: produce.py next --batch {args.batch}" if left else ""))
    return 0


def skip(args: argparse.Namespace) -> int:
    project = os.path.realpath(args.project)
    path, record = confirmed_batch(project, args.batch)
    if args.job not in {i["job_id"] for i in record["jobs"]}:
        fail(f"{args.job} is not in batch {args.batch}")
    record["results"][args.job] = {"status": "skipped", "error": args.reason or "", "time": now()}
    write_json(path, record)
    print(f"{args.job}: skipped (nothing generated)")
    return 0


def status(args: argparse.Namespace) -> int:
    project = os.path.realpath(args.project)
    folder = os.path.join(project, STATE_DIR, "batches")
    batches = [args.batch] if args.batch else (
        [os.path.splitext(f)[0] for f in sorted(os.listdir(folder))] if os.path.isdir(folder) else [])
    if not batches:
        print("no batches")
        return 0
    for b in batches:
        record = load_json(batch_path(project, b))
        results = record.get("results", {})
        print(f"batch {b}  created {record['created']}  confirmed {record.get('confirmed') or 'NO'}")
        for item in record["jobs"]:
            r = results.get(item["job_id"], {})
            print(f"  {r.get('status', 'pending'):8} {item['job_id']}  {r.get('outputs') or r.get('error') or ''}")
    return 0


def audit(args: argparse.Namespace) -> int:
    project = os.path.realpath(args.project)
    issues = 0
    folder = os.path.join(project, STATE_DIR, "batches")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        record = load_json(os.path.join(folder, name))
        if not record.get("confirmed"):
            print(f"UNCONFIRMED batch {record['batch_id']} ({len(record['jobs'])} job(s)) - nothing may be generated from it")
            continue
        for item in record["jobs"]:
            if item["job_id"] not in record.get("results", {}):
                issues += 1
                print(f"PENDING  {item['job_id']} in confirmed batch {record['batch_id']}: generated but not recorded? "
                      "Check the generation history before generating again")
    runs = os.path.join(project, STATE_DIR, "runs.jsonl")
    if os.path.isfile(runs):
        with open(runs, encoding="utf-8") as handle:
            for raw in handle:
                entry = json.loads(raw)
                if entry.get("status") == "done":
                    for out, digest in zip(entry.get("outputs", []), entry.get("sha256", [])):
                        full = os.path.join(project, out)
                        if not os.path.isfile(full):
                            issues += 1
                            print(f"MISSING  {out} (from {entry['job_id']})")
                        elif sha_file(full) != digest:
                            print(f"EDITED   {out} changed since generation (fine if intentional)")
                elif entry.get("status") in ("spent", "failed"):
                    print(f"{entry['status'].upper():8} {entry['job_id']} at {entry['time']}: {entry.get('error')}")
    print(f"\n{issues} issue(s). Quality is not assessed here; watch the outputs.")
    return 1 if issues else 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", default=".", help="project root (default: current directory)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("plan", help="write job files from the prompt documents")
    p.add_argument("--episode", required=True)
    p.add_argument("--kind", required=True, choices=["refs", "keyframes", "video", "tts", "music"])
    p.add_argument("--model", default="", help="model to use in the generation tool, e.g. the Higgsfield model name (shown in the preview)")
    p.add_argument("--params", help='JSON object of provider parameters, e.g. \'{"ratio":"9:16"}\'')
    p.add_argument("--scenes", type=int, nargs="*", help="only these scene numbers")
    p.add_argument("--with-keyframe", action="store_true", help="attach the scene keyframe as first_frame")
    p.add_argument("--keyframe-only", action="store_true", help="with --with-keyframe: drop the sheets/plates (for models where first frame and references are exclusive)")
    p.add_argument("--integer-duration", action="store_true", help="round scene durations to whole seconds")
    p.add_argument("--audio-format", default="mp3", choices=["mp3", "wav"])
    p.add_argument("--assets", default="assets", help="folder holding reference images (default assets)")
    p.add_argument("--props", nargs="*", default=[], help="file prefixes that are prop plates, e.g. parcel")
    p.add_argument("--out", help="where to write job files (default <episode>/jobs)")
    p.set_defaults(func=plan)

    p = sub.add_parser("prepare", help="validate jobs and print the preview + CONFIRM phrase")
    p.add_argument("--jobs", nargs="+", required=True)
    p.add_argument("--batch", help="batch id to use (default random)")
    p.set_defaults(func=prepare)

    p = sub.add_parser("confirm", help="record the creator's confirmation")
    p.add_argument("--batch", required=True)
    p.add_argument("--confirmation", required=True)
    p.set_defaults(func=confirm)

    p = sub.add_parser("next", help="print the next confirmed job: prompt, references, target")
    p.add_argument("--batch", required=True)
    p.add_argument("--job", help="a specific job instead of the next pending one")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=next_job)

    p = sub.add_parser("record", help="save a generated output under its target name and log the take")
    p.add_argument("--batch", required=True)
    p.add_argument("--job", required=True)
    p.add_argument("--file", nargs="+", help="local path(s) or https URL(s) of the generated output")
    p.add_argument("--job-ref", help="the generation id the MCP tool returned")
    p.add_argument("--credits", help="credits the generation cost, if the tool reported it")
    p.add_argument("--failed", metavar="REASON", help="the generation failed or was refused")
    p.add_argument("--not-submitted", action="store_true", help="with --failed: the service never accepted it (not billed)")
    p.set_defaults(func=record_output)

    p = sub.add_parser("skip", help="mark a confirmed job as not to be generated")
    p.add_argument("--batch", required=True)
    p.add_argument("--job", required=True)
    p.add_argument("--reason")
    p.set_defaults(func=skip)

    p = sub.add_parser("status", help="show batches and their results")
    p.add_argument("--batch")
    p.set_defaults(func=status)

    p = sub.add_parser("audit", help="confirmed jobs never recorded, missing or edited outputs, spent attempts")
    p.set_defaults(func=audit)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
