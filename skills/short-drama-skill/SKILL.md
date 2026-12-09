---
name: short-drama-skill
description: "Plan, write, generate and finish an AI short drama (microdrama, vertical series, short film or single scene) end to end: season plan, pilot and episode scripts, cast bible with locked looks and voice designs, character sheets, location and prop plates, per-scene keyframe and video prompts, cost-confirmed generation through image/video/TTS/music APIs, dialogue and music, FFmpeg assembly with word-by-word karaoke subtitles, QC, covers, trailers and localized subtitles. Use this skill whenever someone wants to create an AI short drama, microdrama, vertical series, TikTok/Reels/Shorts drama, web series pilot, adaptation of a novel into episodes, episode scripts, character reference sheets, voice design, consistent AI video prompts, or asks to stitch generated clips into one episode with subtitles - even if they only mention one stage of the pipeline. Also use it when continuing an existing series, fixing inconsistent faces or voices between AI clips, or repairing prompts after a bad generation."
license: MIT
metadata:
  version: "2.2.0"
---

# Short Drama Skill

A production pipeline for AI-made drama, from a one-line idea (or a novel) to a finished, released episode with burned-in karaoke subtitles. The prompts it writes work in any generator; generation runs inside the session through MCP tools (the Higgsfield MCP by default: images, video, voices, audio) behind a cost confirmation; and the edit runs on plain FFmpeg.

The core problem this skill solves is **continuity**. AI video drifts: faces change between clips, a door moves walls, a character wears the wrong jacket, extras move in unison, dialogue is paraphrased. The fix is not a better prompt in isolation. It is a locked bible, one prompt per generation, and a script supervisor's discipline applied before a single credit is spent.

Work in order. Each stage produces one file the next stage reads. Four stages stop for approval, because rewriting a paragraph is cheaper than rewriting forty prompts.

## Before anything: the brief

Ask before assuming. Aspect ratio, episode length, episode count, dialogue language and visual format are the creator's decisions, not defaults. Ask in **two question cards**, not a long interview:

| Card | Ask |
|---|---|
| 1 | **Story** (2-3 concrete pitches, or their own) · **Format** (vertical microdrama series · single short film · one scene/trailer) · **Ratio** (9:16 · 16:9 · 1:1) · **Dialogue language** |
| 2 | **Episode length** (with consequences: 45s vs 75s vs 120s) · **Episode count** (series only) · **Look** (2-3 visual directions that fit the story) |

Skip anything already answered in their first message. If two answers collide (a night-time premise and a daylight look; a three-act short film at 15 seconds), name the collision and offer a resolution instead of silently choosing.

**Never ask how many shots.** Shots come from the script - how many angles the moment needs. Fixing a number up front makes scenes rigid.

If they say "whatever you think", offer two concrete options with consequences and let them point. If they still defer, choose, say clearly that it was your choice, and record it as `(chosen by skill, unconfirmed)` in `series.md`.

## Pipeline

| Stage | You produce | Read first |
|---|---|---|
| 0 · Setup | project folder, `series.md` brief block | this file, `references/tools.md` |
| 1 · **Series plan** | `series.md` - logline, premise, season spine, episode map, hooks | `references/series-planning.md` (+ `adaptation.md` for a source text) |
| 2 · **Bible** | `bible/cast.md` (looks and voices), `bible/world.md`, `bible/look.md` | `references/world-and-cast.md`, `references/voice-and-audio.md` |
| 3 · **Script** | `ep01/script.md` (then `ep02/`...) | `references/script-craft.md` |
| 4 · **Scene breakdown** | `ep01/scenes.md` - 4-30s generations, shot list, risk flags | `references/shot-design.md` |
| 5 · **References** | `ep01/image-prompts.md` - sheets and plates, generated and inspected | `references/reference-prompts.md`, `references/generation.md` |
| 6 · **Scene prompts and clips** | keyframes + `ep01/video-prompts.md`; clips generated one unit at a time | `references/scene-prompts.md`, `references/generation.md` |
| 7 · **Sound** | `ep01/audio.md` - dialogue route, TTS lines, music cues, SFX | `references/voice-and-audio.md` |
| 8 · **Assembly** | subtitles aligned, clips cut, audio mixed, karaoke burned | `references/edit-and-subtitles.md` |
| 9 · **QC and handover** | checker clean, measured, watched, file list | `references/qa-and-repair.md` |
| 10 · **Release** (on request) | cover, title and caption, trailer, delivery files, other languages | `references/release.md` |

Approve at the end of stages 1, 2, 3 and 4. Those are the cheapest places to change your mind. **Every generation that may cost money needs the creator's explicit confirmation first** (stage 5 onward).

## Stage 0 · Set up the project

Ask where the project should live if it is not obvious, then create it from the template:

```bash
python3 <skill>/scripts/project_tool.py init <path> --title "<title>" --ratio 9:16 --length 75 --episodes 8 --language English
```

Pass only values the creator has given. This creates the layout below:

```
<project>/
├── series.md                  # brief, logline, season spine, episode map
├── bible/
│   ├── cast.md                # locked character cards, short forms, voice cards
│   ├── world.md               # locked locations, props, continuity ledger
│   └── look.md                # palette, lens, grade, sound, on-screen rules
├── ep01/
│   ├── script.md              # readable screenplay
│   ├── scenes.md              # production breakdown, one row per shot
│   ├── image-prompts.md       # character sheets, location and prop plates
│   ├── video-prompts.md       # one prompt block per generation
│   ├── audio.md               # dialogue route, music cues, SFX (optional)
│   ├── subtitles.json         # karaoke source
│   ├── edit.json              # clip order, placed audio, text cards, music, output
│   ├── takes.md               # every generation and its verdict
│   ├── frames/ clips/ audio/  # keyframes, generated clips, voice lines and cues
│   └── out/                   # finished episode, SRT, contact sheet
├── assets/                    # generated reference images (and voice samples)
```

Later episodes: `project_tool.py new-episode --episode ep02`. Progress at any point: `project_tool.py status`.

If the project already exists, read `series.md` and the bible and **reuse them as written**. Do not rewrite a locked block because you would phrase it differently - that is exactly how faces change between episodes.

## Stage 1 · Series plan → approve

Read `references/series-planning.md`.

Write `series.md` with: logline, three-line premise, tone and look, season spine, an episode map with one row per episode, and the setup/payoff ledger. Offer **three hooks built on three different formulas**, not three drafts of the same joke.

Check before submitting: the hook and every episode row must be consistent with the premise, and no important beat may depend on text the audience has to read.

Stop. Wait for the creator to pick a hook and approve the arc.

## Stage 2 · Bible → approve

Read `references/world-and-cast.md`.

Write three files:

- `bible/cast.md` - one locked card per character: long form for image sheets, short form for video prompts (locked line only; the action follows after `; ` in each prompt), a voice card with a `VOICE DESIGN` paragraph and audition line, a look/wardrobe card, and an image token. Offer to audition voices now if the creator has a TTS tool (`voice-and-audio.md` §2).
- `bible/world.md` - one locked block per location, including **every door and entrance the story uses**; props that recur or change shape; a continuity ledger.
- `bible/look.md` - the season's visual grammar: palette, lens language, grade, lighting logic, aspect and safe areas, sound identity.

Rules that prevent the most expensive failures:

- **Copy locked blocks verbatim.** Never retype, shorten or paraphrase them between files. "Short black hair" and "cropped black hair" produce two different people.
- **Never invent facial marks** - scars, moles, tattoos, piercings, unusual teeth - as identity anchors. Image and video models exaggerate them until the character looks ill, and the mark jumps sides between generations. Differentiate with age, height, build, hair shape and especially wardrobe colour and silhouette.
- **Give every character, location and plated prop a token and a filename that match**: `[img_mara]` → `mara_sheet.png`, `[img_rooftop]` → `rooftop_plate.png`. The creator attaches files by matching these names. A mismatch attaches the wrong face.
- **Write every location's entrances.** If a character enters through a door that was never described, the model invents a different one in every clip.

Stop. Changing a character description after prompts exist means rewriting every prompt.

## Stage 3 · Script → approve

Read `references/script-craft.md`.

Write `ep01/script.md`: scene headings, visible action in present tense, and dialogue that can be read aloud as a story. Put production marks (`[VO]`, `[OS]`, `[SFX]`, `[ON SCREEN]`, `[CONTINUITY]`) only where they carry meaning.

For the pilot, the extra job is to make a first-time viewer understand who this person is, what they want, what stands in the way, and why watching one more minute is worth it - without a narrator explaining the premise.

Check duration against the brief:

```bash
python3 <skill>/scripts/estimate_runtime.py ep01/script.md
```

(English dialogue runs about 2.8-3.2 words per second; each visible action beat adds ~1.5-2.5s.) If it runs long, say so and offer which scene to cut. Do not quietly trim.

Stop. The script is the source of truth for every downstream prompt.

## Stage 4 · Scene breakdown → approve

Read `references/shot-design.md`.

Write `ep01/scenes.md`: a scene table (scene ID, location, time, cast, purpose, duration), then a shot table per scene with size, angle, camera height, movement, action at frame one, eyeline and dialogue. Split the episode into **generation units of 4-30 seconds**, always at a natural break, never mid-line and never mid-gesture; a change of location always starts a new unit.

Flag risky shots before generation: the same place from both sides of a door, shots through gaps or glass, angles the location plate does not show, props that must survive a cut, text that must be readable, crowd scenes. Each flag comes with a safer alternative. The creator decides.

Stop. This is the last cheap moment to change the shape of the episode.

## Stage 5 · Reference prompts → generate assets

Read `references/reference-prompts.md`.

Write `ep01/image-prompts.md` containing only assets **new in this episode**, plus one reuse line for earlier assets. The character sheet is always the same three-panel layout: close-up left, full body front middle, full body back right, **the character's name printed on the image**. Location plates are empty of people and composed from the angle of the scene's most important wide shot. Prop plates use a neutral studio backdrop and the angle that shows the prop's identifying feature.

Then produce the images (`references/generation.md`):

1. List the Higgsfield MCP tools in the session and choose the image model with the creator. If none are connected, recommend connecting it (`claude mcp add --transport http higgsfield https://mcp.higgsfield.ai/mcp`, then `/mcp` to sign in; see `references/generation.md` §1) or offer to hand over the prompts instead.
2. `produce.py plan --kind refs --model "<model>"` → `prepare` → price it with the tool's credit check → show the preview → the creator types the `CONFIRM` phrase → `confirm`. Never type the phrase for them.
3. For each job: `produce.py next` → call the MCP tool with exactly that prompt and those references → `produce.py record --file <output>` → look at the image before the next one.

Iterate on the sheet, not on the video prompts. If no generation tool is connected, hand over the prompt sheet with one instruction: generate these first, save them under the given filenames.

Inspect returned images before proceeding: same face in all three panels, head present, correct wardrobe, name label legible, plate has no people and no invented text. A bad sheet poisons every clip that attaches it.

## Stage 6 · Scene image and video prompts

Read `references/scene-prompts.md`.

For each generation unit, write:

1. **A keyframe prompt** - the still that opens the unit, composed exactly as the first shot line describes. If the generator supports first/last frames, add a last-frame prompt only where a clean end pose helps (a turn finishing, a hand arriving). Derive adjacent frames from the previous accepted frame when the camera has barely moved; re-anchor to the location plate when the angle reverses.
2. **One video prompt** in eleven fixed blocks, plus an optional `CONTINUITY`: `VIDEO STYLE & FORMAT`, `LANGUAGE`, `OPTICS`, `CAMERA`, `LIGHTING`, `CRITICAL`, `CHARACTERS`, `LOCATION`, `AUDIO`, `MOVEMENT NOTE`, `SHOT BREAKDOWN`. Rules come first; the scene comes last.
   `AUDIO` holds only steady location sound and dialogue texture, and ends with the clean-audio line (`scene-prompts.md` §3.10). Video models hallucinate music and stray effects; never invite them by naming music, instruments, notes or story sounds (phone buzz, chime, ringtone) - those go in the edit.

The rules that make clips feel filmed rather than generated:

- Every shot **opens in motion** - someone mid-step, mid-turn, mid-reach, or the camera already travelling. A shot described as "standing" starts with a pause, and the pause is the stiffness.
- Camera movement follows the action: travel with a walk, handheld for contact, slow push-in only where a line lands, static only for inserts. Never two consecutive shots from the same position.
- Every character wants something in the scene: `MARA is out to get the key back, with restraint.` Without a goal, people wait their turn to speak.
- Dialogue lives in a `LINES` section with a time window inside its shot. Only words in double quotation marks are ever spoken. The first line per speaker carries the voice card.
- In a crowd, split the extras and forbid synchronised movement, or they nod like a choir.
- The clip ends on movement, never a freeze frame.

Name the attachments above each block, outside it. Never put filenames, aspect ratio, resolution, episode numbers or human headers inside the prompt - models read them as stage directions.

Before rendering, check the target model's limits and start modes (`generation.md` §3): duration range, how many references, whether a first frame and references can be combined, how references are named. Adjust only what the model forces.

Then produce the clips, after confirmation:

- `produce.py plan --kind keyframes`, then `--kind video [--with-keyframe]`, each through `prepare` → credit price → creator's phrase → `confirm`, then `next` → Higgsfield MCP call with the listed references in order → `record`. One unit at a time, at the duration in its heading, saved as `ep01/clips/sNN_slug.mp4`. Takes are never overwritten (`_t2`); verdicts go in `takes.md`.
- No generation tool connected: hand over `video-prompts.md` with the one-line instruction at the top of the file.

Watch each unit before rendering the next; a wrong face or a broken room is cheaper to catch at unit two than at unit twelve.

## Stage 7 · Sound

Read `references/voice-and-audio.md`.

Choose the dialogue route with the creator - **native** (the video model speaks), **dub** (TTS lines placed in the edit) or **mixed** - and write `ep01/audio.md`: the route, music cues (sting, bed, theme) and story SFX as prompts with `Save as:` lines. Generate them through the same confirmation gate (`produce.py plan --kind tts` / `--kind music`, then `next` → MCP audio tool → `record`). Keep one voice per character for the whole season; fix a drifting voice by binding a reference voice at generation, not by re-dubbing.

## Stage 8 · Assemble with FFmpeg and karaoke subtitles

Read `references/edit-and-subtitles.md`.

1. Write `ep01/edit.json`: accepted clips in order (with `scene` numbers and trims), stills with slow moves where needed, placed `audio` (TTS lines, SFX), text `overlays` for anything the audience must read, the music bed, and delivery settings. Set `width`/`height` to the ratio in the brief (1080x1920 for 9:16, 1920x1080 for 16:9, 1080x1080 for 1:1).
2. Build and align the subtitles - the words come from the script, the timings from the audio:

```bash
python3 <skill>/scripts/subtitles_tool.py from-prompts --episode ep01   # LINES -> subtitles.json (planned timings)
python3 <skill>/scripts/subtitles_tool.py setup-aligner                 # once per machine (asks first: ~3 GB download)
python3 <skill>/scripts/subtitles_tool.py align --episode ep01 --language en
```

**Never estimate subtitle timings by eye, ear or from silence gaps** - planned windows drift by seconds once a model speaks late or pauses. If the aligner is not set up, ask the creator before installing it (it downloads PyTorch and a 1 GB model); if they decline, render, but say plainly in the handover that the subtitles use planned timings and will drift. `align` also reports lines the clip CHANGED, did NOT say, or speech it added - raise each with the creator as a take decision.

3. From the project root (here `<skill>` is the folder containing this `SKILL.md`):

```bash
python3 <skill>/scripts/assemble_episode.py --episode ep01 --dry-run                     # writes subtitles.ass, prints the plan
python3 <skill>/scripts/assemble_episode.py --episode ep01 --srt --contact-sheet --qc    # renders out/ep01.mp4
```

The tool normalises every clip to one canvas and frame rate, turns stills into moving shots, keeps every clip's audio exactly as long as its picture, places dialogue and SFX, mixes a looping music bed with side-chain ducking, burns word-by-word karaoke subtitles and text cards, loudness-normalises to -14 LUFS / -1.5 dBTP, and reports what it measured.

Karaoke here means **the whole line stays on screen and the current word is lit in the accent colour**, one word at a time. That reads better on a phone than a coloured sweep and survives compression. Do not colour-code speakers and do not put subtitles over faces - the default bottom margin sits above the platform UI.

## Stage 9 · QC and handover

Read `references/qa-and-repair.md`.

From the project root, run the structural checker (after stages 4, 5 and 6, and before assembly):

```bash
python3 <skill>/scripts/check_episode.py --project . --episode ep01     # --all for the whole season
python3 <skill>/scripts/measure_video.py qc ep01/out/ep01.mp4 --expect 75
```

Fix every error. Then watch the finished file: first three seconds, every cut, the last two seconds, subtitles against faces, audio at the joins. Rank findings as blocker / major / minor, protect what already works, and report honestly what is still weak before the creator spends more credits.

Hand over a file list, the order of use, and what was and was not generated in this session (`project_tool.py export` writes a checksummed handover folder). Never name a specific image or video model as required.

## Stage 10 · Release (when asked)

Read `references/release.md`: a cover from a real frame, three titles and captions to choose from, a trailer assembled with the same tool, delivery checks per platform, and subtitles in other languages translated from the script with the original timings.

## Episodes after the pilot

Repeat stages 3-9 for each new episode, with the same bible, voices and look (`project_tool.py new-episode` copies delivery and subtitle settings).

- Open from the previous episode's **handoff** in `series.md`: the exact physical state, knowledge and possession the last episode left behind.
- Carry the episode row forward: goal, conflict, turn, payoff, ending hook. If the row no longer fits what the pilot established, update the row in `series.md` and say what changed.
- Reuse every locked block and every reference image. `image-prompts.md` for a later episode contains only assets that are new there, plus one reuse line.
- Keep the shot grammar and delivery settings identical. A season that changes its average shot length or font halfway through feels like two shows.

## When a generated clip comes back wrong

Dissect before rewriting. With the clip in hand:

```bash
python3 <skill>/scripts/measure_video.py measure clip.mp4 --out dissect/   # cut points, shot lengths, contact sheet
python3 <skill>/scripts/measure_video.py shots dissect/clip.measure.json --out dissect/frames
```

Separate a plot hole from a harmless deviation. A different angle with the story intact is fine. A door that opens in a story about a door that never opens is not.

Change **one or two sentences** that target the cause, save as `video-prompts-v2.md`, and test with the same model, ratio and reference images. If it gets worse, roll back. Prompt length is not compliance: every added object is another thing the model can alter. If a hole survives two rounds, it is the model's limit, not the text's - offer a safer shot or a different model.

## Non-negotiables

1. **Ask, don't assume, for ratio, length, episode count, language and look.** Record changes in `series.md` only.
2. **One video prompt = one generation = 4-30 seconds.** Longer episodes split along the story.
3. **Locked blocks are copied, not rewritten.** One changed word changes a face.
4. **No beat depends on readable text.** Labels, phone screens, letters and signs render as gibberish. Convert them to an object, a sound or a reaction.
5. **Dialogue is written once, in the script, and copied into `LINES` with matching windows.** Numbers are spelled as words.
6. **Every prompt shot opens in motion and every character has a goal.**
7. **Ratio, resolution, fps, seed, model names, filenames and human headers stay out of prompt bodies.**
8. **Risky shots are flagged, not hidden or silently replaced.** The creator decides.
9. **Do not claim media was generated if it was not.** If no generator is available, say so and hand over prompts.
10. **Inspect references before generating clips.** A wrong sheet is the most expensive mistake in the pipeline because it is discovered after every clip is paid for.
11. **No spending without the creator's confirmation.** Show what will be generated, how many and how long; the `CONFIRM` phrase is theirs to type. Credits are spent only through confirmed jobs; check the balance before each batch.
12. **Text on screen is added in the edit**, never asked of the generator. Voices are designed once and reused; never clone a real person's voice without consent.

## Reference index

| File | Read when |
|---|---|
| `references/series-planning.md` | stage 1: logline, premise, season spine, episode map, hooks and cliffhangers, pilot, pacing, format presets, tropes, paywalls, studying reference dramas |
| `references/script-craft.md` | stage 3: scene construction, conflict escalation, subtext, English dialogue, format, runtime, cliché detector |
| `references/world-and-cast.md` | stage 2: character cards, voice cards, location and prop blocks, wardrobe variants, tokens, continuity |
| `references/reference-prompts.md` | stage 5: character sheets, expression sheets, location and prop plates, look-dev frames, image QC |
| `references/shot-design.md` | stage 4: scene splitting, shot grammar, living camera, blocking, eyelines, risky-shot table, reveals, fights |
| `references/scene-prompts.md` | stage 6: keyframes, the eleven video-prompt blocks, LANGUAGE, LINES, performance order, reference roles, style lock, banned words |
| `references/generation.md` | stages 5-7: Higgsfield MCP, the confirmation gate, model limits and start modes, reference priority, shot load, space, takes |
| `references/voice-and-audio.md` | stages 2 and 7: voice design and auditions, native vs dub, TTS delivery, music cues, SFX, the mix |
| `references/edit-and-subtitles.md` | stage 8: clip naming, edit.json (stills, audio, overlays, music), subtitles build/align/export, karaoke design, loudness |
| `references/qa-and-repair.md` | stage 9 and after a bad generation: checks, severity, symptom-to-cause, repair loop, handover |
| `references/release.md` | stage 10: cover, titles and captions, trailer, delivery, localisation |
| `references/adaptation.md` | stage 1 from a novel or long script: index, triage, extracts, compression |
| `references/tools.md` | every script, its commands, and what was ported from the source skills |
