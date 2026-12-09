# Rooftop example

A complete, minimal project showing the file formats and the level of specificity the skill expects. It is also a test fixture:

```bash
python3 scripts/check_episode.py --project assets/examples/rooftop --episode ep01
python3 scripts/estimate_runtime.py assets/examples/rooftop/ep01/script.md
```

Expected result: no errors. Warnings about missing sheets, plates and clips are expected - generated media is not shipped.

What is here:

- `series.md` - a one-episode plan with the premise, episode row and payoff ledger.
- `bible/cast.md` - locked cards with SHORT FORM, voice cards and VOICE DESIGN; `bible/world.md` - the rooftop and the parcel; `bible/look.md` - the visual grammar.
- `ep01/script.md` - the 13-second scene (15 spoken words, four action beats).
- `ep01/scenes.md` - one 13-second unit, five shots, blocking map and risk note.
- `ep01/image-prompts.md` - two character sheets, one location plate, one prop plate.
- `ep01/video-prompts.md` - keyframe + eleven-block video prompt, consistent with the script and blocking.
- `ep01/subtitles.json` - built by `subtitles_tool.py from-prompts` (planned timings; `align` replaces them once a clip exists).
- `ep01/edit.json` - one clip, `clips/s01_rooftop.mp4`; music is not shipped (use `--no-music`).

To try assembly without generating anything, make a 13-second stand-in clip and render with `--no-music`:

```bash
ffmpeg -f lavfi -i testsrc2=s=1080x1920:d=13 -f lavfi -i sine=d=13 -shortest assets/examples/rooftop/ep01/clips/s01_rooftop.mp4
python3 scripts/assemble_episode.py --episode assets/examples/rooftop/ep01 --no-music --srt
```
