# Assembly and karaoke subtitles

The edit is where the episode becomes watchable. Keep it boring and reproducible: one manifest, one subtitle file, one command.

## 1. Name the clips so the timeline reads itself

Save rendered units in `ep01/clips/` with the scene number and a short slug:

```
ep01/clips/s01_stairwell.mp4
ep01/clips/s02_rooftop.mp4
ep01/clips/s03_rooftop_reverse.mp4
```

If a unit was rendered in pieces, append the shot: `s02a`, `s02b`. Keep the order visible in the filename so a missing file is obvious before FFmpeg complains.

**Trim in the edit, not in the prompt.** Generators often add a beat at the head and a drift at the tail. Trim 0.2-0.6s at the head if the first frame is already in motion, and cut the tail before the model starts repeating a gesture. Keep the finished clip; do not overwrite the original.

## 2. `edit.json`

One file per episode, paths relative to the episode folder.

```json
{
  "width": 1080,
  "height": 1920,
  "fps": 30,
  "crf": 18,
  "preset": "medium",
  "clips": [
    {"id": "s01", "scene": 1, "file": "clips/s01_stairwell.mp4", "in": 0.0, "out": null},
    {"id": "s02", "scene": 2, "file": "clips/s02_rooftop.mp4", "in": 0.3, "out": 12.4, "gain_db": -3},
    {"id": "s03", "scene": 3, "file": "clips/s03_rooftop_reverse.mp4", "mute": true},
    {"id": "end", "file": "../assets/rooftop_plate.png", "duration": 2.5, "motion": "push_in"}
  ],
  "audio": [
    {"file": "audio/s03_rooftop_reverse_l01_dev.mp3", "clip": "s03", "at": 0.6},
    {"file": "audio/hinge.mp3", "at": 14.2, "gain_db": -6}
  ],
  "overlays": [
    {"text": "THE ROOF\nEpisode 1", "clip": "end", "start": 0.3, "end": 2.4, "style": "title", "position": "center"}
  ],
  "music": {"file": "../audio/bed.m4a", "gain_db": -26, "duck": true, "loop": true, "start": 0.0, "fade_in": 0.5, "fade_out": 1.0},
  "subtitles": {"file": "subtitles.json", "enabled": true, "fonts_dir": null},
  "loudness": {"target_lufs": -14, "true_peak": -1.5, "lra": 11},
  "output": "out/ep01.mp4",
  "fade_in": 0.0,
  "fade_out": 0.35
}
```

| Field | Meaning |
|---|---|
| `width`, `height` | Delivery canvas. 1080x1920 for vertical; 1920x1080 for horizontal |
| `fps` | Delivery frame rate. 24, 25 or 30; pick one for the series |
| `clips` | Playback order. `in`/`out` are seconds inside the source clip; `out: null` uses the whole clip. An `out` past the clip's end is clamped with a warning |
| `id` | Used by subtitles, audio tracks and overlays that are timed relative to a clip |
| `scene` | Scene number from `video-prompts.md`; lets `subtitles_tool.py from-prompts` map `LINES` onto the clip |
| `gain_db`, `mute` | Per-clip audio. `mute: true` drops the model's audio (the TTS-dub route) |
| stills | A `.png`/`.jpg` clip needs `duration`; `motion` is `none`, `push_in`, `pull_out`, `pan_left`, `pan_right`, `pan_up` or `pan_down` (a slow 10% move). For motion-comic episodes, end cards, a missing shot |
| `audio` | Placed tracks: dialogue lines, VO, SFX, ambience. `at` is seconds on the episode, or inside `clip` when given. Optional `gain_db`, `fade_in`, `fade_out`, `duration` |
| `overlays` | On-screen text added in the edit, not by the generator: title cards, `[ON SCREEN]` beats, captions. `style` is `title` (centre, large), `card` (boxed, top) or `caption` (small, top); `position` `top`/`center`/`bottom` overrides; timed like audio |
| `music` | Optional bed. `gain_db` before mixing; `duck` lowers it under dialogue; `loop` repeats a short cue to fill the episode; `start` delays its entry; `in` skips into the file |
| `subtitles` | `enabled: false` or `--no-subtitles` renders clean. `fonts_dir` points libass at a folder of font files (CJK, a brand font) |
| `loudness` | Delivery target. -14 LUFS is right for social; -16 for web, -23 for broadcast |
| `fade_in`, `fade_out` | Video and audio fades at the head and tail. 0 disables |

**Clip audio never drifts.** Each clip's audio is padded or trimmed to exactly its picture length, so a generator that returns 4.9s of sound on a 5s clip cannot push later lines out of sync.

**Text on screen comes from the edit.** Generators turn readable text into gibberish, so the video prompt forbids it and the edit adds it: a phone message, a date, a location card, the episode title. Write the text in `overlays`, never in the prompt.

Clips of different sizes or frame rates are normalised, not rejected: scale to fit, pad with black, set the delivery fps and SAR. A landscape clip dropped into a vertical episode will be pillarboxed - fix it at the source rather than living with bars.

## 3. `subtitles.json`

```json
{
  "style": {
    "font": "Arial",
    "size_pct": 5.2,
    "primary": "#FFFFFF",
    "highlight": "#FFD54A",
    "outline": "#000000",
    "outline_px": 4.0,
    "margin_v_pct": 22,
    "max_lines": 2,
    "bold": true
  },
  "mode": "word",
  "lines": [
    {
      "clip": "s02",
      "speaker": "MARA",
      "start": 0.4,
      "end": 3.6,
      "text": "You signed for it. That makes it yours."
    },
    {
      "speaker": "DEV",
      "start": 17.2,
      "end": 20.0,
      "text": "Then stop carrying it like it's mine.",
      "words": [
        {"w": "Then", "s": 17.20, "e": 17.44},
        {"w": "stop", "s": 17.44, "e": 17.72}
      ]
    }
  ]
}
```

- **`clip` is optional.** With it, `start`/`end` are seconds inside that clip and the assembler adds the clip's timeline offset. Without it, times are absolute in the finished episode. Clip-local timing survives reordering and trimming; prefer it.
- **`words` is optional.** Without it, the assembler spreads the line across its window by word length. For short vertical lines this is close enough. With it, the karaoke lands on the syllable. If the word list does not match the text, the assembler warns and falls back to distribution.
- **Style** is in percent of frame height, so the same file works at 720p and 1080p. `margin_v_pct` is measured from the bottom; 22% clears most platform UI on vertical. Use ~9% for horizontal.
- **`mode`:** `word` (karaoke highlight) or `line` (plain subtitles). A single line with no timings still gets a sane duration.
- **Optional extras:** `show_speaker: true` prints a small caps name above the line (off by default - it competes with faces); `max_chars` overrides the automatic line budget; `uppercase: true` is available but slower to read.

### Build it from the prompts, then align it to the clips

```bash
python3 <skill>/scripts/subtitles_tool.py from-prompts --episode ep01   # LINES -> subtitles.json (planned timings)
python3 <skill>/scripts/subtitles_tool.py align --episode ep01          # real word timings from the clips
python3 <skill>/scripts/subtitles_tool.py export --episode ep01 --srt --vtt
```

`from-prompts` copies every `LINES` entry from `video-prompts.md` onto the clip whose `scene` matches (or whose filename starts `sNN_`), subtracting the clip's `in` trim. The text comes from the prompt, which came from the script, so the three stay identical.

`align` listens to each clip and moves the timings to what was actually said. The default engine is **Cohere Transcribe 2 Nano** (open weights, Apache 2.0, 450M parameters, 14 languages), which is both a recogniser and a forced aligner:

1. It **transcribes** each clip with 10 ms word timings, and compares what it heard with the script for that clip - in one pass over the whole clip, so a line is found even when the model spoke it seconds away from its planned window.
2. Where the clip said the lines as written (85%+ of the words), it **force-aligns the script's own words** onto the audio - exact text, exact timing, no recognition errors on names.
3. Where the clip changed the words, it uses the recognised timings, keeps the script's text, and reports the line.

Set it up once per machine; it lives in its own environment in the user cache folder, so the skill's scripts stay standard-library only:

```bash
python3 <skill>/scripts/subtitles_tool.py setup-aligner                 # macOS (Apple GPU), Linux, Windows (CPU)
python3 <skill>/scripts/subtitles_tool.py setup-aligner --cuda cu126    # NVIDIA GPU on Windows/Linux (match your CUDA)
```

It needs `uv` (recommended) or Python 3.11+, and downloads PyTorch and transformers (a few GB) plus the model (~1 GB) on first use. It runs on CUDA, Apple Metal or CPU - chosen automatically, falling back to CPU if a GPU step fails; a one-minute episode takes well under a minute on CPU. `--device cpu` forces the CPU; `--language en` is recommended for short clips.

Other engines: `--engine whisper` (if `faster-whisper` or `openai-whisper` is installed in the same Python), or `--words s01=asr/s01.json` with word timestamps from any speech-to-text service (`{"words": [{"word", "start", "end"}]}` or Whisper's `segments`).

What `align` reports, and what to do:

| Report | Meaning | Action |
|---|---|---|
| `heard 100% as written -> forced alignment` | Clean | Nothing |
| `CHANGED '...' heard as '...'` | The model paraphrased the line | Keep the take and update the script, or regenerate; never "fix" it in the subtitles |
| `NOT HEARD '...'` | The line is missing or unintelligible; planned timing kept | Listen; regenerate or cover the line |
| `UNSCRIPTED speech heard` | Extra words (often foreign-language filler at the head) | Trim them in `edit.json` or regenerate |

Do not estimate timings by eye or from silence gaps. Planned windows are where the prompt *asked* for speech, not where the model put it; the difference is often one to three seconds.

If a line is spoken across a cut, keep it as one line on the timeline, timed to the voice, not to the picture. Subtitles belong to the audio.

## 4. Why the karaoke looks like this

The line stays fully visible and the **current word** lights in the accent colour. This is the pattern viewers already read on short-form video: it keeps the whole sentence available for comprehension, gives the eye a moving anchor, and survives heavy compression better than a coloured wipe.

Rules that keep it clean:

- All lines white, current word amber. Do not colour-code speakers; the audience cannot learn a legend in 60 seconds.
- Two lines maximum, roughly 30-38 characters total per cue on vertical. The assembler wraps by measured character budget and rebalances lines, preferring punctuation.
- Bold, heavy outline, no box. A box covers faces and looks like a broadcast captions plug-in.
- Sit above the platform's caption and button zone. If the show is delivered to a specific app, render one test frame with the app's UI overlaid and adjust `margin_v_pct`.
- Uppercase only for a stylistic reason; mixed case reads faster.
- Do not subtitle a line that is intentionally inaudible or foreign unless the story needs it.

## 5. Run it

```bash
# from the project root
python3 <skill>/scripts/assemble_episode.py --episode ep01 --dry-run
python3 <skill>/scripts/assemble_episode.py --episode ep01
python3 <skill>/scripts/assemble_episode.py --episode ep01 --contact-sheet
```

Useful flags:

| Flag | Use |
|---|---|
| `--dry-run` | Writes `subtitles.ass` and prints the filtergraph. Use it to check timing and paths before rendering |
| `--subs-only` | Writes `subtitles.ass` and stops |
| `--no-subtitles` | Clean master, e.g. for an external editor |
| `--no-music` | Ignore the bed without editing the manifest |
| `--no-overlays` | Render without the on-screen text overlays |
| `--no-loudnorm` | Skip loudness normalisation |
| `--srt` | Also write `out/<name>.srt` from the same cues (`--subs-only` writes it too) |
| `--subtitles-file` | Use another subtitle file, e.g. `subtitles.es.json` for a localised version, with `--output out/ep01_es.mp4` |
| `--contact-sheet` | Write `out/contact.jpg` from the finished file |
| `--qc` | Run `measure_video.py qc` on the result: duration, black frames, frozen tail, shot lengths, loudness |
| `--keep-work` | Keep `.work/base.mp4` for inspection |
| `--crf`, `--preset` | Override encode quality/speed |

What the tool does, in order:

1. Probes every clip; computes the timeline and clip offsets.
2. Normalises each clip to the delivery canvas, fps and SAR; trims `in`/`out`; turns stills into moving shots; pads clip audio to picture length, supplies silence when a clip has none or is muted.
3. Concatenates on hard cuts.
4. Places the `audio` tracks on the timeline.
5. Mixes the music bed (looped and delayed as asked), side-chain ducking it under all dialogue when `duck` is true.
6. Encodes an intermediate at CRF 17.
7. Measures loudness (two-pass EBU R128) and renders the final with the ASS subtitles and overlays, fades and normalisation to the target.
8. Reports duration, canvas, cue count, tracks, music and file size.

Cuts are the default and the right choice for drama. Do not add cross-dissolves to hide a bad join; fix the join with a cut on action, a reaction shot or a sound bridge.

## 6. Loudness and audio

- **-14 LUFS integrated, -1.5 dBTP true peak** for social. The tool measures and reports; if the source is dynamic, the two-pass normaliser preserves more of it than a limiter.
- **Dialogue sits on top.** Duck the bed 6-10 dB under speech rather than setting it low everywhere; the silence between lines should still feel scored.
- **Keep room tone under cuts.** Clips generated separately have different noise floors. A continuous low bed hides the seams better than noise reduction.
- **Cross the cut with sound.** Start the next scene's ambience 0.3-0.5s before the picture cut (a J-cut) where the edit feels abrupt.
- **Do not normalise each clip separately.** Normalise the assembled episode; per-clip normalisation pumps at every cut.

If the mix clips or a line is buried, fix the clip audio or the music gain, not the subtitle.

## 7. Inspect the finished file

```bash
ffprobe -v error -show_entries format=duration:stream=codec_type,width,height,r_frame_rate -of json out/ep01.mp4
ffmpeg -hide_banner -nostats -i out/ep01.mp4 -af loudnorm=print_format=json -f null -
ffmpeg -i out/ep01.mp4 -vf "fps=1/2,scale=270:-1,tile=5x4" -frames:v 1 out/contact.jpg
```

Check:

- [ ] Duration matches the plan within a few frames.
- [ ] Every cut is on an action or a reaction, not mid-gesture.
- [ ] No black frame, flash or repeated tail at a join.
- [ ] Face, wardrobe and prop continuity across cuts.
- [ ] Subtitles appear on the right line, never over a face, never clipped at the edge.
- [ ] The current word advances in step with the voice.
- [ ] Dialogue is intelligible at phone volume; music does not mask consonants.
- [ ] The first two seconds work with sound off.
- [ ] The last frame is movement, not a freeze.

## 8. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `ass` filter not found | FFmpeg built without libass | Install a full build (`brew install ffmpeg` usually includes it; some minimal builds do not) |
| Subtitles render as boxes | font missing, especially CJK | Set `style.font` to an installed font, or install one (Noto Sans, Source Han Sans) |
| Subtitles sit under the app UI | margin too low for the platform | Raise `margin_v_pct` to 24-26 and re-render |
| Subtitle line overflows | long unbreakable word or too-large font | Lower `size_pct`, raise `max_lines`, or shorten the line |
| Audio drifts after a cut | mixed frame rates or variable frame rate source | Re-encode sources to constant fps before assembly; the tool sets fps but VFR can still confuse timestamps |
| Cuts flash black | one frame gap between clips | Trim `in` by 0.05s or use a one-frame overlap; check source durations |
| Music pumps | ducking attack/release too aggressive | Set `duck: false` and lower `gain_db`, or soften with an external compressor |
| Final is quiet | `--no-loudnorm` or measurement failed | Re-run and read the measured value in the log |
| Output missing | render failed silently | Re-run without `--quiet`; the tool prints the failing command |

## 9. When the edit needs more than cuts

The assembler covers hard cuts, stills with a slow move, placed dialogue and SFX, one music bed, text cards and burned subtitles. If the episode needs speed ramps, transitions, animated titles or per-shot colour matching, render a clean master with `--no-subtitles --no-overlays` and take `subtitles.ass` into an external editor. Do not build a fragile filtergraph for a one-off effect that an editor does in two clicks.

If the creator asks for subtitles as a separate file, deliver `subtitles.ass` (styled) plus `--srt` or `subtitles_tool.py export --srt --vtt` for platforms that require it. Keep `subtitles.json` as the source of truth; translations are new files (`subtitles.es.json`) with the same timings (see `release.md`).
