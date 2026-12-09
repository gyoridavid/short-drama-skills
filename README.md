# Short Drama Skills

An agent skill for making AI drama - vertical microdrama series, short films, single scenes - from an idea or a novel to a released episode:

1. plan the season;
2. write the pilot and the episodes;
3. lock the cast's looks and voices and the world;
4. generate character sheets and location and prop plates;
5. write keyframe and video prompts that hold continuity, and generate the clips behind a cost confirmation;
6. design voices, music and SFX;
7. assemble the episode with FFmpeg and word-by-word karaoke subtitles;
8. QC it, and prepare covers, trailers and other languages.

It writes text and runs local FFmpeg. Generation runs inside Claude Code through MCP tools - the Higgsfield MCP for images, video, voices and audio - and only after the creator has seen the credit cost and typed a confirmation phrase. The prompts also work in any other generator.

## Install

### In the terminal

Run

```bash
claude plugin marketplace add gyoridavid/short-drama-skills
claude plugin install short-drama-skill@short-drama-skills
```

### In Claude

Add the following marketplace (Add from repository)

```markdown
https://github.com/gyoridavid/short-drama-skills
```

Then install the `short-drama-skill` plugin.

### As a Claude Code plugin

```bash
/plugin marketplace add https://github.com/gyoridavid/short-drama-skills
/plugin install short-drama-skill@short-drama-skills
```

### As a plain skill

Copy `skills/short-drama-skill/` into `~/.claude/skills/` (personal) or `.claude/skills/` (one project).

## Recommended: connect the Higgsfield MCP

The skill writes every prompt and plans every generation, but the images, clips, voices and audio themselves come from a generation tool connected to Claude. We recommend the [Higgsfield MCP](https://higgsfield.ai/mcp): one connector for image and video models, consistent characters (Soul), text-to-speech, voice cloning and dubbing. Higgsfield uses your account login, so there are no API keys to manage.

**Claude Code:**

```bash
claude mcp add --transport http higgsfield https://mcp.higgsfield.ai/mcp
```

Then run `/mcp` inside Claude Code, choose `higgsfield` and sign in with your Higgsfield account.

**Claude (web and desktop):** add a custom connector in Settings → Connectors with the URL `https://mcp.higgsfield.ai/mcp`, then sign in.

Every generation uses Higgsfield credits. The skill never generates without asking. It checks the cost, shows a preview and waits for you to type a `CONFIRM` phrase. Then it hands each prompt to Higgsfield, files the result under its planned name and logs every take. The skill works without the connector too: it hands you the prompt files to use in any generator.

## Use

Ask for the whole thing or a single stage:

- "Plan an 8-episode vertical drama about a courier who keeps delivering to a dead man's door."
- "Adapt the first ten chapters of this novel into one-minute episodes."
- "Write the pilot script and break it into 4-30 second scenes."
- "Make the character sheet prompts and voice designs for Mara and Dev, then the video prompts for episode 1."
- "Generate the references and clips for episode 1 on Higgsfield." (shows a credit preview first)
- "I have the clips - stitch episode 1, add the dialogue, music bed and karaoke subtitles."
- "Make a cover, three captions and a 20-second trailer, and Spanish subtitles."

The skill asks for format, ratio, episode length, episode count, dialogue language and look before it invents them. It stops for approval after the season plan, the bible, the script and the scene breakdown, and before any generation that may cost money.

## What is in the box

```
.claude-plugin/                  marketplace and plugin manifests
skills/short-drama-skill/
  SKILL.md                     the pipeline, gates and non-negotiables
  references/
    series-planning.md         logline, premise, spine, episode map, hooks, format presets, tropes, paywalls
    adaptation.md              adapting a novel or long script: index, triage, extracts
    script-craft.md            scene construction, dialogue, subtext, format, runtime, clichés
    world-and-cast.md          locked character/voice/location/prop blocks, tokens, continuity
    voice-and-audio.md         voice design, auditions, native vs dub, TTS, music cues, SFX, the mix
    reference-prompts.md       three-panel sheets, plates, look-dev frames, image QC
    shot-design.md             scene splitting, shot grammar, living camera, risky shots, reveals, fights
    scene-prompts.md           keyframes, the eleven-block video prompt, performance, reference roles, style lock
    generation.md              Higgsfield MCP, confirmation gate, model limits and start modes, takes
    edit-and-subtitles.md      edit.json, subtitle build/align/export, karaoke design, FFmpeg, loudness
    qa-and-repair.md           checks, severity, symptom-to-cause, repair loop, handover
    release.md                 cover, titles and captions, trailer, delivery, localisation
    tools.md                   every script, its commands, port inventory
  scripts/
    project_tool.py            init a project, add episodes, status, checksummed export
    source_index.py            index a novel/long script by chapter; slice, sample, coverage
    estimate_runtime.py        screen-time estimate of a script against the brief
    check_episode.py           structural + verbatim-lock checker for bible, prompts, script, subtitles, edit
    produce.py                 plan generation jobs, credit preview, CONFIRM gate, hand jobs to the MCP, file takes
    subtitles_tool.py          subtitles from prompts, transcription + forced alignment, SRT/VTT export
    cohere_align_worker.py     runs the aligner (Cohere Transcribe 2 Nano) in its own environment
    assemble_episode.py        cut clips and stills, place audio, mix music, burn karaoke + text cards, loudness
    measure_video.py           QC a render; measure cuts, shot lengths and loudness of reference dramas
  assets/
    project-template/          empty project (project_tool.py init copies it)
    examples/rooftop/          a complete one-scene example project and test fixture
```

## Requirements

- Python 3.9+, standard library only.
- FFmpeg and ffprobe with `libass` (burned subtitles) and `loudnorm`. Most full builds include both; macOS `brew install ffmpeg` usually works.
- For generation (recommended): the Higgsfield MCP and credits on the account (see above).
- For frame-accurate karaoke (recommended): the open Cohere Transcribe 2 Nano aligner, installed once with `python3 skills/short-drama-skill/scripts/subtitles_tool.py setup-aligner` (add `--cuda cu126` for an NVIDIA GPU). Needs [`uv`](https://docs.astral.sh/uv/) or Python 3.11+, and about 3 GB of disk. Runs on Apple Silicon, NVIDIA GPUs or the CPU.

## Generation in a session

```bash
S=<path-to>/skills/short-drama-skill/scripts
python3 $S/produce.py plan --episode ep01 --kind refs --model "<image model>"
python3 $S/produce.py prepare --jobs ep01/jobs/ep01-ref-*.json      # preview + CONFIRM phrase; nothing generated
# Claude checks the credit cost with the Higgsfield tools and shows the preview; you reply with the phrase
python3 $S/produce.py confirm --batch <batch> --confirmation "CONFIRM <batch> <code>"
python3 $S/produce.py next --batch <batch>                           # exact prompt + references for the MCP call
python3 $S/produce.py record --batch <batch> --job <job> --file <output path or URL>
```

Claude runs these steps itself; you see the preview, type the phrase, and review each result. Then `subtitles_tool.py from-prompts` / `align` and `assemble_episode.py --episode ep01 --srt --qc`.

## Check a project

```bash
python3 skills/short-drama-skill/scripts/check_episode.py --project . --episode ep01      # or --all
```

It verifies locked blocks copied verbatim, dialogue against the script, attachments and their sources, section order, durations, timecodes, dialogue windows, required camera lines, banned text, sheet and plate requirements, runtime against the brief, subtitles and the edit plan. Errors block; warnings need a human look.

## Design notes

- A generation unit is 4-30 seconds. Longer episodes split along the story, never mid-line.
- The same written block must appear letter for letter in every prompt. One changed word changes a face. The checker enforces it.
- Every shot opens in motion; every character has a goal. Static poses and waiting are what make generated footage feel dead.
- No important beat depends on readable text. Models render labels and screens as gibberish; text is added in the edit.
- Nothing is generated without the creator's confirmation, nothing generated is overwritten, and every take is logged.
- Karaoke subtitles keep the whole line visible and light the current word, rather than sweeping a colour across it. The words come from the script; alignment only moves the timings.

## Credits

Built from two open short-drama skills: bang-film (Indonesian) and drama-skills (Chinese, MIT). Several scripts are English ports of drama-skills' tools (see `references/tools.md`).

## License

MIT.
