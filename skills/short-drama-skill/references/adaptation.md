# Adapting a novel, serial or existing script

When the story comes from a source text - a novel, a web serial, the creator's own long screenplay - the job is selection, not transcription. A 300-chapter web novel becomes 60-100 episodes of one minute; most of the book is cut. Adapt only material the creator has the right to adapt, and say so if that is unclear.

## 1. Index once, read in slices

Never paste a whole book into the conversation and never rely on memory of it. Index it, then read the units you need.

```bash
S=<skill>/scripts
python3 $S/source_index.py index source/novel.txt --out adaptation/index.json   # finds chapter/episode headings
python3 $S/source_index.py sample adaptation/index.json --count 12               # which chapters to read for triage
python3 $S/source_index.py slice adaptation/index.json 1 3                       # print chapters 1-3
python3 $S/source_index.py verify adaptation/index.json                          # source unchanged since indexing?
```

It recognises "Chapter 12", "CHAPTER XII", "Chapter Twelve", "Part 3", "Episode 4", "EP04", Markdown headings and CJK headings (第十二章, 第3集). Use `--unit chapter|episode|part` to force one, or `--pattern` for anything else. Read its warnings: numbering jumps, very short units (a table of contents), long preambles.

## 2. Triage before planning

Read the sampled chapters (first, last and evenly between) and write `adaptation/triage.md`:

- **The engine**: what pressure repeats every few chapters (`series-planning.md` §4). If none, the source is a slow novel and needs a manufactured engine.
- **The lead's want and wound**, and the one trait that will carry a 60-second episode.
- **The best ten moments**: reveals, reversals, humiliations, payoffs. These become episode endings.
- **What cannot be filmed**: interior monologue, long time jumps, large battles, text-heavy beats. Each gets a visible substitute or is cut.
- **Cast pressure**: how many named characters matter. Merge minor ones; a microdrama season rarely holds more than six recurring faces.

Then propose the season length and confirm it with the creator.

## 3. Extract per chapter

For every chapter that feeds the season, write `adaptation/chapters/ch-<N>-extract.md` (the number is the sequence from the index):

```markdown
# ch-12 · The Collector

Events: <three to six lines, visible actions only>
Turn: <what changes>
Usable lines: "<line worth keeping, verbatim>"
Plants / payoffs: <setup that pays later, with the chapter it pays in>
Episode: <which episode this feeds, or "cut">
```

Check coverage before writing the episode map:

```bash
python3 $S/source_index.py coverage adaptation/index.json adaptation/chapters --start 1 --end 40
```

## 4. Compress into episodes

- One episode = one turn. Two chapters with one turn between them are one episode; one chapter with three turns may be three.
- Move the strongest reveal of a span to the end of its episode; move explanation after the hook.
- Replace narration and inner thought with something visible: an object, a reaction, a line said to someone with a reason to hear it.
- Keep the source's memorable lines when they work spoken aloud; rewrite the rest for the mouth (`script-craft.md` §5).
- Record every change that affects canon (a merged character, a moved reveal) in `series.md` under Open questions for the creator.

Then continue with the normal pipeline from Stage 1, with the episode map built from the extracts.
