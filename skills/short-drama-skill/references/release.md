# Release: cover, copy, trailer, delivery, languages

A finished episode still has to be found. This stage turns the episode into what a platform needs: a cover frame, a title and caption, a trailer, the right file, and subtitles in other languages. Do it after QC; never let release work change a locked block.

## 1. Cover (thumbnail)

The cover sells the question, not the plot. One face, one object, one tension.

- **Prefer a real frame.** Pull candidates from the finished episode at the hook, the reveal and the cliffhanger, and pick the one where a face shows a readable emotion and the eyeline points at something. Real frames match the show; generated covers drift from it.

```bash
ffmpeg -ss 11.2 -i ep01/out/ep01.mp4 -frames:v 1 -q:v 2 ep01/out/cover_a.jpg
ffmpeg -i ep01/out/ep01.mp4 -vf "select='gt(scene,0.25)',scale=270:-1,tile=6x3" -frames:v 1 ep01/out/cover_candidates.jpg
```

- **If generating**, write it like a keyframe (`scene-prompts.md`), attach the same sheets and plate, and keep the show's grade. Compose for the platform's crop: vertical 9:16, with the face in the upper-middle third, clear of the title area and the bottom UI. No text in the prompt.
- **Title text goes on in the edit**, not in the generator: render it with an `overlays` card on a one-frame export or in any design tool. Two to five words, high contrast, never over the face.

## 2. Title, caption, hashtags

Write three of each and let the creator choose.

- **Episode title**: the question or the turn, in under 40 characters. "She signed for the wrong box", not "Episode 1".
- **Caption**: first line is the hook in under 80 characters (it is all most viewers see), then one line of context, then a call to the next episode. No spoilers of the cliffhanger.
- **Hashtags**: three to six - one for the genre, one for the format (#shortdrama, #microdrama), one or two for the trope, one for the series name. Avoid hashtag walls.
- **Series description**: the logline from `series.md`, rewritten for a stranger in two sentences.

Respect platform rules on AI-generated content: label the work as AI-generated where the platform requires or offers it.

## 3. Trailer

A 15-30 second trailer from finished episodes, assembled with the same tool:

1. Pick four to seven moments: the world (one wide), the lead's want, the obstacle, two escalations, the strongest line, the best unanswered question. No ending.
2. Write `trailer/edit.json` with clips pointing at the finished episodes (`"file": "../ep01/out/ep01.mp4", "in": 11.0, "out": 13.4`), a music `sting` near the end, a title card `overlay` and an end card still.
3. Subtitles only for the lines kept; write `trailer/subtitles.json` with absolute times or clip-relative ones.
4. `python3 <skill>/scripts/assemble_episode.py --project . --episode trailer --srt`

Cut on sound: let one line carry over a cut to the next image. End on a held question and the title, not on a fade.

## 4. Delivery

| Platform shape | Canvas | Notes |
|---|---|---|
| Vertical feed (TikTok, Reels, Shorts, microdrama apps) | 1080x1920, 30 fps | Keep faces and subtitles out of the bottom 20% and right 12%; loudness -14 LUFS |
| Horizontal (YouTube, web) | 1920x1080, 24/25/30 fps | Subtitles at ~9% margin |
| Square | 1080x1080 | Re-frame, do not letterbox |

The assembler output (H.264, yuv420p, AAC 48 kHz, faststart) uploads to all of them. Keep a clean master (`--no-subtitles --no-overlays`) for re-versioning, plus the subtitled version and an `.srt` for platforms that take captions separately.

Before uploading: `measure_video.py qc ep01/out/ep01.mp4 --expect <seconds>`; first frame is not black; the episode number on the file and in the caption match; the cover is from this episode.

`project_tool.py export --out <folder>` writes a handover folder with a manifest and SHA-256 checksums; `project_tool.py verify <folder>` checks it after copying.

## 5. Other languages

Subtitles first, dubbing second.

1. **Translate from the script, not from the subtitles.** Keep line boundaries identical so each translated line uses the original window. Translate meaning and register, not words; keep names and the show's recurring phrases consistent in a glossary in `series.md`.
2. Save as `ep01/subtitles.<lang>.json` with the same `clip`, `start`, `end` per line and no `words` (word timings belong to the original audio; the assembler spreads them).
3. For CJK, set `style.font` to an installed CJK font (Noto Sans CJK, Source Han Sans) or use `fonts_dir`; `max_chars` around 14-16 for vertical.
4. Render: `assemble_episode.py --episode ep01 --subtitles-file subtitles.es.json --output out/ep01_es.mp4`.
5. Reading speed: no more than ~17 characters per second for Latin scripts, ~9 for CJK. If a translation is too long for its window, shorten the translation, not the window.

**Dubbing** a version: TTS each translated line with a voice chosen to match the original's card (`voice-and-audio.md`), place them in a copy of `edit.json` with the original clips muted or ducked, and accept that lip-sync is approximate. Keep one voice per character per language for the whole season.
