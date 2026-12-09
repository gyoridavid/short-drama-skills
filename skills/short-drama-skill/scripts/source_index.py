#!/usr/bin/env python3
"""Index a long source text once, then read it one unit at a time.

For adaptation (references/adaptation.md): a novel, web serial or multi-episode
screenplay is split at its chapter or episode headings, and every later step
reads the same slices. The index records line ranges, sizes and a hash of the
source, so a stale index is caught instead of silently misaligning chapters.

  index     detect units and write the index (JSON)
  verify    confirm an index still matches its source file
  slice     print one unit (or a range) to stdout
  sample    pick N evenly spaced units for a quick adaptation triage
  coverage  check that an extract file exists for every unit in a range

  python3 source_index.py index source/novel.txt --out adaptation/index.json
  python3 source_index.py slice adaptation/index.json 12
  python3 source_index.py sample adaptation/index.json --count 12
  python3 source_index.py coverage adaptation/index.json adaptation/chapters --start 1 --end 40

Recognised headings: "Chapter 12", "CHAPTER XII", "Chapter Twelve", "Part 3",
"Episode 4", "EP04", "Ep. 4", Markdown headings that carry one of these, and
CJK headings such as 第十二章 / 第3集 / 第五回. Use --unit to force one kind and
--pattern for anything else. Only index text you have the right to adapt.

Merges drama-skills' novel_index.py and episode_intake.py (MIT). Python 3.9+.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Sequence

MINIMUM_PYTHON = (3, 9)
if sys.version_info < MINIMUM_PYTHON:
    raise SystemExit("source_index.py requires Python 3.9 or newer")

WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen twenty".split())}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
CN_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
CN_UNITS = {"十": 10, "百": 100, "千": 1000, "万": 10000}
UNIT_WORDS = {
    "chapter": r"chapter|chap\.?|ch\.",
    "part": r"part|book|volume|vol\.?",
    "episode": r"episode|ep\.?|ep(?=\d)",
}
CJK_UNITS = {"chapter": "章回节話话", "part": "卷部", "episode": "集幕"}


def roman(value: str) -> Optional[int]:
    table = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}
    value = value.lower()
    if not value or any(c not in table for c in value):
        return None
    total = 0
    for i, c in enumerate(value):
        n = table[c]
        total += -n if i + 1 < len(value) and table[value[i + 1]] > n else n
    return total


def english_number(value: str) -> Optional[int]:
    value = value.lower().replace("-", " ").strip()
    if value.isdigit():
        return int(value)
    if value in WORDS:
        return WORDS[value]
    parts = value.split()
    if len(parts) == 2 and parts[0] in TENS and parts[1] in WORDS and WORDS[parts[1]] < 10:
        return TENS[parts[0]] + WORDS[parts[1]]
    if value in TENS:
        return TENS[value]
    return roman(value)


def cn_number(value: str) -> Optional[int]:
    if value.isdigit():
        return int(value)
    total = section = number = 0
    for ch in value:
        if ch in CN_DIGITS:
            number = CN_DIGITS[ch]
        elif ch in CN_UNITS:
            unit = CN_UNITS[ch]
            if unit == 10000:
                total += (section + number) * unit
                section = number = 0
            else:
                section += (number or 1) * unit
                number = 0
        else:
            return None
    return total + section + number


def heading_regex(unit: str) -> re.Pattern:
    words = UNIT_WORDS[unit]
    num = r"(\d+|[ivxlcdm]+|[a-z]+(?:[ -][a-z]+)?)"
    return re.compile(
        rf"^\s*(?:#{{1,6}}\s*)?(?:\*\*)?(?:{words})\s*{num}\b[\s:.\-–—]*(.{{0,80}}?)(?:\*\*)?\s*$"
        rf"|^\s*(?:#{{1,6}}\s*)?第\s*([0-9零〇一二两三四五六七八九十百千万]+)\s*[{CJK_UNITS[unit]}]\s*(.{{0,40}})$",
        re.I,
    )


def detect(lines: List[str], unit: str, pattern: Optional[str]) -> List[Dict[str, Any]]:
    rx = re.compile(pattern, re.I) if pattern else heading_regex(unit)
    found = []
    for i, line in enumerate(lines):
        if len(line) > 120:
            continue
        m = rx.match(line)
        if not m:
            continue
        if pattern:
            number = english_number(m.group(1)) if m.groups() else len(found) + 1
            title = m.group(2).strip() if m.lastindex and m.lastindex >= 2 and m.group(2) else ""
        elif m.group(1):
            number = english_number(m.group(1))
            title = (m.group(2) or "").strip()
        else:
            number = cn_number(m.group(3))
            title = (m.group(4) or "").strip()
        if number is None:
            continue
        found.append({"number": number, "title": title, "heading": line.strip(), "line_start": i + 1})
    return found


def build(path: str, unit: str, pattern: Optional[str]) -> Dict[str, Any]:
    raw = open(path, "rb").read()
    text = raw.decode("utf-8-sig", errors="replace")
    lines = text.splitlines()
    if unit == "auto":
        best = max(("chapter", "episode", "part"), key=lambda u: len(detect(lines, u, None)))
        unit = best
    units = detect(lines, unit, pattern)
    warnings: List[str] = []
    if not units:
        raise SystemExit(f"no {unit} headings found; try --unit or --pattern")
    for i, u in enumerate(units):
        u["line_end"] = units[i + 1]["line_start"] - 1 if i + 1 < len(units) else len(lines)
        body = "\n".join(lines[u["line_start"]:u["line_end"]])
        u["chars"] = len(body)
        u["words"] = len(body.split())
        u["sequence"] = i + 1
        if i and u["number"] != units[i - 1]["number"] + 1:
            warnings.append(f"numbering jumps from {units[i - 1]['number']} to {u['number']} at line {u['line_start']}")
        if u["chars"] < 200:
            warnings.append(f"{unit} {u['number']} is very short ({u['chars']} chars) - a table of contents entry?")
    preamble = units[0]["line_start"] - 1
    if preamble > 40:
        warnings.append(f"{preamble} lines before the first heading (title page, blurb or a prologue?) are not indexed")
    return {"source": os.path.abspath(path), "sha256": hashlib.sha256(raw).hexdigest(), "unit": unit,
            "lines": len(lines), "units": units, "warnings": warnings}


def load(index_path: str) -> Dict[str, Any]:
    return json.load(open(index_path, encoding="utf-8"))


def check_fresh(index: Dict[str, Any]) -> List[str]:
    if not os.path.isfile(index["source"]):
        return [f"source missing: {index['source']}"]
    digest = hashlib.sha256(open(index["source"], "rb").read()).hexdigest()
    return [] if digest == index["sha256"] else ["source changed since indexing; run index again"]


def unit_text(index: Dict[str, Any], seq: int) -> str:
    lines = open(index["source"], encoding="utf-8-sig", errors="replace").read().splitlines()
    u = index["units"][seq - 1]
    return "\n".join(lines[u["line_start"] - 1:u["line_end"]])


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("index")
    p.add_argument("source")
    p.add_argument("--out", required=True)
    p.add_argument("--unit", default="auto", choices=["auto", "chapter", "episode", "part"])
    p.add_argument("--pattern", help="custom heading regex; group 1 = number, group 2 = title")
    p = sub.add_parser("verify")
    p.add_argument("index")
    p = sub.add_parser("slice")
    p.add_argument("index")
    p.add_argument("first", type=int, help="sequence number (1-based, as listed by index)")
    p.add_argument("last", type=int, nargs="?")
    p = sub.add_parser("sample")
    p.add_argument("index")
    p.add_argument("--count", type=int, default=12)
    p = sub.add_parser("coverage")
    p.add_argument("index")
    p.add_argument("folder", help="folder with extract files named ch-<N>-extract.md (or ep-<N>-...)")
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--end", type=int)
    args = parser.parse_args(argv)

    if args.cmd == "index":
        index = build(args.source, args.unit, args.pattern)
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        json.dump(index, open(args.out, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        sizes = [u["words"] for u in index["units"]]
        print(f"{len(index['units'])} {index['unit']}s, {sum(sizes)} words "
              f"(median {sorted(sizes)[len(sizes) // 2]} per {index['unit']}) -> {args.out}")
        for w in index["warnings"]:
            print("warn: " + w)
        return 0
    index = load(args.index)
    stale = check_fresh(index)
    if args.cmd == "verify":
        for s in stale:
            print("error: " + s)
        if not stale:
            print(f"ok: {len(index['units'])} {index['unit']}s match {index['source']}")
        return 1 if stale else 0
    if stale:
        print("error: " + "; ".join(stale), file=sys.stderr)
        return 1
    n = len(index["units"])
    if args.cmd == "slice":
        last = args.last or args.first
        if not (1 <= args.first <= last <= n):
            print(f"error: choose between 1 and {n}", file=sys.stderr)
            return 1
        for seq in range(args.first, last + 1):
            print(unit_text(index, seq))
            print()
        return 0
    if args.cmd == "sample":
        count = min(args.count, n)
        picks = sorted({round(i * (n - 1) / max(1, count - 1)) + 1 for i in range(count)})
        print(f"read these {len(picks)} of {n} {index['unit']}s for triage (first, last and evenly between):")
        for seq in picks:
            u = index["units"][seq - 1]
            print(f"  #{seq:<4} {index['unit']} {u['number']:<5} lines {u['line_start']}-{u['line_end']}  {u['words']} words / {u['chars']} chars  {u['title'][:40]}")
        return 0
    if args.cmd == "coverage":
        end = args.end or n
        have = set()
        for name in os.listdir(args.folder) if os.path.isdir(args.folder) else []:
            m = re.match(r"(?:ch|ep|part)-(\d+)-extract\.md$", name)
            if m:
                have.add(int(m.group(1)))
        missing = [s for s in range(args.start, end + 1) if s not in have]
        print(json.dumps({"range": [args.start, end], "complete": not missing, "missing": missing}))
        return 0 if not missing else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
