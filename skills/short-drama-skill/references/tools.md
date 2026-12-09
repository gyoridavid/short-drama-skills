# Scripts

Every script is Python 3.9+, standard library only, and runs from the project root with `python3 <skill>/scripts/<name>.py`. FFmpeg (with libass) is needed for anything that touches media. Each script prints `--help` with examples.

| Script | Stage | What it does |
|---|---|---|
| `project_tool.py` | 0, any | Create a project, add episodes, show progress, export a checksummed handover |
| `source_index.py` | 1 (adaptation) | Index a novel or long script by chapter/episode; slice, sample, coverage |
| `estimate_runtime.py` | 3 | Estimate screen time of `script.md` against the brief |
| `check_episode.py` | 4-8 | Structural checker: locked blocks, prompt shape, dialogue, sources, timings, edit plan |
| `produce.py` | 5-7 | Plan generation jobs, cost preview, confirmation gate, hand each job to the MCP tool, file outputs, takes log |
| `subtitles_tool.py` | 7 | `subtitles.json` from `LINES`; transcribe + force-align to real speech (Cohere Transcribe 2 Nano); SRT/VTT |
| `cohere_align_worker.py` | 7 | Runs inside the aligner environment; called by `subtitles_tool.py align` |
| `assemble_episode.py` | 7 | Cut, place audio, mix music, burn karaoke subtitles and text cards, loudness |
| `measure_video.py` | 7-8, study | Measure cuts, shot lengths, loudness; QC a finished file; profile reference dramas |

## project_tool.py

```bash
python3 $S/project_tool.py init ../the-roof --title "The Roof" --ratio 9:16 --length 75 --episodes 8 --language English
python3 $S/project_tool.py new-episode --project ../the-roof --episode ep02   # copies delivery + subtitle style from ep01
python3 $S/project_tool.py status --project ../the-roof                      # which stage files are filled, clips, final cut
python3 $S/project_tool.py export --project ../the-roof --out ../handover [--episode ep01] [--no-media]
python3 $S/project_tool.py verify ../handover
```

`init` records only the brief values given on the command line; the rest stay as placeholders for the brief questions. `status` marks a file `tmpl` while it still has template placeholders.

## source_index.py

See `adaptation.md`. `index`, `verify`, `slice`, `sample`, `coverage`. Detects English and CJK chapter/episode headings (including Roman numerals, spelled-out and Chinese numerals) and stores a source hash so a changed file is caught.

## estimate_runtime.py

```bash
python3 $S/estimate_runtime.py ep01/script.md                    # target from series.md "Episode length"
python3 $S/estimate_runtime.py ep01/script.md --target 75 --wps 2.8 --cps 4.2 --action 2.0 --json
```

Counts spoken words per scene (CJK characters at 4.2/s), action paragraphs, `[BEAT 2s]` / `[SILENCE 3s]` marks, and flags long lines and a mismatched `Estimated runtime:` line. It is an estimate; the generated clip is the measurement.

## check_episode.py

```bash
python3 $S/check_episode.py --project . --episode ep01
python3 $S/check_episode.py --project . --all --strict          # every episode; warnings fail too
```

Errors (must fix): missing or out-of-order prompt blocks; forbidden words in prompt bodies (ratio, filenames, resolution, "masterpiece"...); shot windows with gaps or overlaps or not ending at the unit duration; durations outside 4-30s; `LINES` outside their shot or overlapping; tokens without a matching attachment; **LONG FORM, WARDROBE, SHORT FORM and location/prop blocks not copied verbatim** (whitespace-insensitive); **dialogue in `LINES` that is not in `script.md` word for word** (a quote may split a line at a sentence boundary); attached files no `image-prompts.md` generates; broken `edit.json` / `subtitles.json`.

Warnings: files not generated yet; script lines no prompt uses; subtitle text that differs from the script; scene totals more than 10% off the brief; `scenes.md` units that disagree with the prompts.

It cannot judge acting, staging, whether a shot opens in motion in practice, or whether the story works. Watch the clips.

## produce.py

See `generation.md` §2 for the full flow. Generation itself is done by the session's MCP tools (Higgsfield by default); this script plans, gates and files.

| Command | Does |
|---|---|
| `plan --episode ep01 --kind refs\|keyframes\|video\|tts\|music [--model NAME]` | Writes job files to `ep01/jobs/` from the prompt documents. Options: `--params '{"ratio":"9:16"}'`, `--scenes 1 3`, `--with-keyframe`, `--keyframe-only`, `--integer-duration`, `--audio-format wav`, `--assets` (folder of references), `--props` (extra prop-plate prefixes; `## Prop plate ·` entries are detected) |
| `prepare --jobs ...` | Validates paths, extensions, references, parameters; fingerprints; prints the preview and the `CONFIRM <batch> <code>` phrase |
| `confirm --batch ID --confirmation "CONFIRM ..."` | Records the creator's confirmation after re-checking fingerprints |
| `next --batch ID [--job JOB] [--json]` | Prints the next pending confirmed job: the exact prompt, references with absolute paths, roles and what each may/must not control, parameters, target file. Refuses unconfirmed or edited jobs |
| `record --batch ID --job JOB --file PATH_OR_URL [--job-ref ID] [--credits N]` | Copies or downloads (https) the generated file to its planned name, converting the container if needed; never overwrites (`_t2`, `_t3`); logs to `runs.jsonl` and `takes.md`. `--failed REASON [--not-submitted]` records a failed or refused generation |
| `skip --batch ID --job JOB` | Marks a confirmed job as not to be generated |
| `status [--batch ID]`, `audit` | Progress per job; confirmed jobs never recorded, missing or edited outputs, spent attempts |

Job sources: refs from `image-prompts.md` (`Save as:` + code block), keyframes from the `**Keyframe**` blocks, video from the `**Video**` blocks (duration from the heading, attachments from `Attach:`), TTS from `LINES` (voice from `VOICE ID` / `VOICE REF` in `cast.md`), music and SFX from `## Music · ` / `## SFX · ` sections of `ep01/audio.md`.

A job file, for reference:

```json
{"job_id": "ep01-vid-s01_rooftop", "modality": "video", "model": "<video model>",
 "source": "ep01/video-prompts.md", "source_entry": "Scene 1", "block": "video",
 "outputs": ["ep01/clips/s01_rooftop.mp4"], "parameters": {"duration": 13.0, "ratio": "9:16"},
 "references": ["assets/mara_sheet.png", "assets/rooftop_plate.png"],
 "reference_bindings": [{"order": 1, "path": "assets/mara_sheet.png", "label": "mara sheet", "role": "reference_image",
                         "may_control": ["face", "hair", "build", "wardrobe"],
                         "must_not_control": ["pose", "camera angle", "background", "lighting of the scene"]}]}
```

The prompt is not copied into the job; it is read from the source document each time, so the document stays the single source of truth and any edit after confirmation is caught.

## subtitles_tool.py

```bash
python3 $S/subtitles_tool.py from-prompts --episode ep01
python3 $S/subtitles_tool.py setup-aligner [--cuda cu126]                 # once per machine
python3 $S/subtitles_tool.py align --episode ep01 --language en [--device auto|cuda|mps|cpu]
python3 $S/subtitles_tool.py align --episode ep01 --engine words --words s01=asr/s01.json
python3 $S/subtitles_tool.py export --episode ep01 --srt --vtt
```

Details in `edit-and-subtitles.md` §3. The aligner is Cohere Transcribe 2 Nano (Apache 2.0), installed by `setup-aligner` into an isolated environment in the user cache folder (`~/.cache/short-drama-skill/cohere-asr`, or `%LOCALAPPDATA%\short-drama-skill\cohere-asr` on Windows; override with `SHORT_DRAMA_ALIGNER_HOME`). `cohere_align_worker.py` is the part that runs inside that environment.

## assemble_episode.py

```bash
python3 $S/assemble_episode.py --episode ep01 --dry-run
python3 $S/assemble_episode.py --episode ep01 --srt --contact-sheet --qc
```

Flags and the `edit.json` schema are in `edit-and-subtitles.md`. Writes `ep01/subtitles.ass` and `ep01/out/ep01.mp4`.

## measure_video.py

```bash
python3 $S/measure_video.py qc ep01/out/ep01.mp4 --expect 75 [--target-asl 2.5] [--max-shot 6] [--fade-in 0.2]
python3 $S/measure_video.py measure refs/*.mp4 --out study/                            # cuts, shot lengths, first cut, loudness, contact sheet
python3 $S/measure_video.py transcript study/ep01.measure.json refs/ep01.srt           # speech share, words per second, first line time
python3 $S/measure_video.py profile study/*.measure.json --opening 3 --out study/profile.json   # opening episodes vs the rest
python3 $S/measure_video.py shots study/ep01.measure.json --out study/ep01             # first/mid/last frame per shot
python3 $S/measure_video.py audio refs/ep01.mp4                                        # silences and loudness
```

`qc` reports numbers and things to look at, not verdicts. `measure` and `profile` are for studying reference dramas the creator admires: how fast they cut, how early the first line lands, how long the opening shot holds. Use the numbers to set `series.md` pacing targets; do not copy the dramas themselves.

## What was ported from the source skills, and what was not

| Source | Became | Notes |
|---|---|---|
| bang-film `check_prompts.py` | `check_episode.py` | Extended with verbatim lock checks, script dialogue, sources, runtime, `--all` |
| drama-skills `production_tool.py` | `produce.py` | Same gate (preview → phrase → fingerprints) and takes log; reads this skill's Markdown; generation is handed to the session's MCP tools instead of adapter commands |
| drama-skills `edit_tool.py` | `assemble_episode.py` | Stills with moves, placed voice/SFX, text cards, loudness; reads `edit.json` instead of the Chinese cut list. Its `verify` became `measure_video.py qc` |
| drama-skills `breakdown_tool.py` | `measure_video.py` | `measure`, `transcript`, `profile`, `audio`, `shots`, plus a new `qc` |
| drama-skills `duration_estimate.py` | `estimate_runtime.py` | English screenplay format; CJK rate kept |
| drama-skills `novel_index.py` + `episode_intake.py` | `source_index.py` | One tool for books and multi-episode scripts |
| drama-skills `project_tool.py` | `project_tool.py` | `init`, `new-episode`, `status`, `export`, `verify` |
| — (new) | `subtitles_tool.py` | Subtitle build/align/export |

Not ported, on purpose:

| Source | Why not |
|---|---|
| drama-skills `dashboard_server.py`, `creator_views.py` | A local web dashboard over the Chinese project schema. `project_tool.py status` and `produce.py status` give the same picture in the terminal without a server |
| drama-skills `creator_markdown_check.py` | Validates the Chinese document schema and rule IDs, which this skill does not use; `check_episode.py` covers the English documents |
| drama-skills `breakdown_tool.py` `subtitles` / `subtitle-sheet` | Burned-subtitle OCR of reference dramas; heavy and only needed to transcribe others' work. Use the platform's captions or any STT and `measure_video.py transcript` |
| drama-skills `src/_shared/*`, `tools/sync_shared.py` | Internal helpers copied into each of their skills at build time; the needed parts (numbers, time ranges, dialogue parsing, reference slots) are inside the scripts above |
| drama-skills `evaluations/content_quality_gate.py` | Their repository's evaluation harness for the skill itself, not a creator tool |
| drama-skills `provider_adapters.py` and its adapter contract | Generation runs through the Higgsfield MCP inside the session, so per-provider API adapters, keys and adapter configs are not needed. If a non-MCP provider is ever required, the adapter design can be restored from drama-skills |
