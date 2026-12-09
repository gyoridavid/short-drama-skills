# Voice, dialogue audio, music and sound

Half of a drama is sound. Viewers forgive a soft frame; they leave on a voice that changes between shots, a line the actor did not say, or music that buries the words. This file covers voice casting, the two dialogue routes, music cues, SFX, and the mix.

## 1. Choose the dialogue route per episode

| Route | How | Choose it when | Costs |
|---|---|---|---|
| **Native** | The video model speaks the `LINES` itself | The model has native audio and lip-sync matters (close shots, long exchanges) | Voices drift between units unless a reference voice is bound; lines can be paraphrased or clipped |
| **Dub** | Clips are rendered with mouths moving; each line is made by TTS and placed in the edit | No native audio; a voice must be identical across the season; a language version | Lip-sync is approximate - whole-line, not syllable. Best for voice-over, phones, off-screen and backs of heads |
| **Mixed** | Native for on-camera dialogue, TTS for VO, phone voices and narration | Most series | Two voices per character must match - audition the TTS voice against the native one |

Record the route in `ep01/audio.md` and in `series.md` under Generators. Do not switch route mid-scene.

Probes in the drama-skills project found that binding a reference voice to each character is what keeps a voice stable across units on models that accept reference audio (speaker similarity rose from about 0.3 with a text description alone to about 0.7). Re-dubbing a native clip with TTS to fix a drifting voice looked worse than the drift, because the mouths no longer matched. Fix voice drift at generation, not in the edit.

## 2. Cast the voices

Each card in `bible/cast.md` has a `VOICE` card (identity), a `VOICE DESIGN` paragraph, an `AUDITION LINE`, and two fields filled once a voice is approved: `VOICE ID` and `VOICE REF`. See `world-and-cast.md` §2 for the card itself.

**Write `VOICE DESIGN` for a voice-design tool**, not for a reader. One paragraph, no name, no plot, no single-scene emotion:

```
Woman in her late twenties, low mezzo, dry and slightly husky, south-London
accent, calm and clipped, speaks close to the microphone, unhurried.
```

Order: gender and age → register → timbre → accent → pace and energy → mic distance. Most voice-design and TTS tools take this paragraph directly; for tools with presets, use it to choose the nearest preset.

**Audition against each other.** Generate the audition line in two or three candidate voices per character, then play the main pair back to back on the same line. Two characters in the same register need an audible difference named in the cards ("his sentences end flat and clipped; her last word falls"). Record the chosen voice's id in `VOICE ID` and keep a clean 8-15 second sample as `assets/<name>_voice.wav` in `VOICE REF`.

A good reference sample: one speaker, dry room, no music, a neutral-to-mild emotion, natural pace, at least two full sentences. The reference controls timbre and perceived age; it must not control the emotion, the room, or the pace. Say so when passing it to the voice tool (`produce.py next` lists what it may and must not control).

Never clone a real person's voice without their documented consent, and never let a voice be presented as a real person's.

## 3. The dub route with `produce.py`

```bash
python3 <skill>/scripts/produce.py plan --episode ep01 --kind tts --model "<voice model>"
```

One job per `LINES` entry, generated with the Higgsfield MCP's text-to-speech (or voice-clone) tool through `next` → tool call → `record`. The text is the quoted line exactly; the voice comes from `VOICE ID`, the reference from `VOICE REF`. Output: `ep01/audio/s01_rooftop_l01_mara.mp3`, with the line's planned window in the job's `meta`.

**Delivery.** A TTS voice reads flat unless told how. The performance comes from the script's parenthetical and the `LINES` direction ("careful", "quiet and final"):

- If the provider accepts a natural-language style note, pass one sentence before the line: "Quiet, final, almost bored - she has already decided."
- If it only accepts an emotion enum (`neutral`, `sad`, `angry`...), map to the nearest and use `speed`, `pitch` and `vol` to finish the job. Keep `speed` within 0.9-1.1 or it sounds processed.
- Spell numbers and abbreviations as words; add a pronunciation note for names.

**Place the lines** in `edit.json`:

```json
"audio": [
  {"file": "audio/s01_rooftop_l01_mara.mp3", "clip": "s01", "at": 2.3},
  {"file": "audio/s01_rooftop_l02_dev.mp3", "clip": "s01", "at": 7.6}
]
```

Set the clip to `"mute": true` if its native audio has competing speech, or lower it with `gain_db` to keep its room tone. Then align the subtitles to the final mix (`subtitles_tool.py align`) - TTS lines rarely last exactly the planned window.

**Lip-sync.** Where the dub must match a visible mouth, either regenerate the clip with the TTS line bound as reference audio and "lips in sync with the audio" in the prompt (models that support it; the voice will be exact, the sync slightly worse than native), or cover the line: over the listener, from behind, in a wide. Plan this in the breakdown, not after.

## 4. Music

Short dramas use very little score. A bed under the whole episode flattens it. Use:

- **The sting** - one hit or rising note on the ending hook. The most important cue in the episode.
- **The bed** - low, sparse, under the tense middle. Enters after the first line, not on frame one.
- **The theme** - a recognisable two-to-four-note motif reused every episode at the same story function (the reveal, the cliffhanger). Make it once, reuse the file.

Write cues in `ep01/audio.md`:

````markdown
## Music · rooftop bed
Save as: `audio/rooftop_bed.mp3`
Place: from 2.0s to the end, ducked under dialogue

```
Dark minimal underscore for a tense night confrontation, solo cello sustained
low notes over a soft synth pad, 60 BPM, D minor, almost static, slow swell in
the last ten seconds, 45 seconds, instrumental, no vocals, no drums.
```
````

A music prompt names: genre and use, instrumentation, tempo in BPM, key or mood, dynamics over time, length, and "instrumental, no vocals". Never name an artist, a film or a copyrighted piece. Generate one cue per function and reuse it; a new cue every episode erases the show's identity.

Settings in `edit.json`: `gain_db` -24 to -28 for a bed under dialogue, -16 to -20 for a sting in silence; `duck: true`; `loop: true` lets a short cue fill the episode; `start` delays its entry; `fade_out` 1-2s.

For a sting at one moment, place it as an `audio` track at the hook time instead of as the bed.

## 5. Sound effects and ambience

The video model's own sound is usually enough for footsteps and room tone - and that is all it should be asked for (`scene-prompts.md` §3.10). Add SFX in the edit for:

- the **story sound** the plot depends on (the hinge, the lock, the phone buzz) - never in the video prompt, where the model gets it wrong or repeats it; place it here, clean and on the frame. The Higgsfield MCP's sound-effect library (search, preview, download) or its audio generator can supply it;
- **sound bridges** across cuts - start the next unit's ambience 0.3-0.5s early;
- **covering seams** between separately generated clips with a continuous room tone.

````markdown
## SFX · fire door hinge
Save as: `audio/hinge.mp3`
Place: Scene 1 at 10.2s

```
A heavy rusted steel fire door swinging slowly on a dry hinge, long creak
ending in a soft metallic settle, outdoor rooftop, light wind, 2 seconds,
no music.
```
````

Then `{"file": "audio/hinge.mp3", "clip": "s01", "at": 10.2, "gain_db": -4}`.

## 6. The mix

Targets: dialogue around -18 to -16 LUFS short-term before mastering, music 8-12 dB under dialogue, final episode -14 LUFS integrated, -1.5 dBTP (the assembler does the final step).

1. **Match the dialogue first.** Units generated separately arrive at different levels. Set clip `gain_db` so lines of the same character sound equally close, then build the bed under them.
2. **Keep room tone continuous.** A cut that drops to digital silence sounds like an error.
3. **Silence is a cue.** Drop the music two beats before the line that matters.
4. **Check on a phone speaker.** Consonants must survive; bass will not.
5. **Never normalise clips separately** - normalise the episode.

## 7. Problems and fixes

| Symptom | Cause | Fix |
|---|---|---|
| Same character, different voice in two units | No reference voice bound | Bind `VOICE REF` and regenerate the unit; do not paper over it with a TTS re-dub |
| Line paraphrased or extra words | Model improvising; line too long for its window | Regenerate with the window widened and "speak the lines exactly as written"; shorten the line in the script if needed |
| Line starts late and is cut | Model speaks late (common on some models) | Move the window 1s later and extend the shot; trim the head in the edit |
| Words in a foreign language at the start | Model filler | Add one sentence at the end of `AUDIO`: "no speech before the first line" |
| TTS sounds like an announcer | No delivery note; speed too high | Add the style sentence; speed 0.95; choose a less bright voice |
| Music masks words | Bed too loud or not ducked | `gain_db` -26 or lower, `duck: true`; thin the cue's mid-range |
| Music or a melody under a clip nobody asked for | The video model hallucinates score (common on Seedance) | First check the `AUDIO` block follows `scene-prompts.md` §3.10. Then either regenerate, or keep the take and strip it: separate stems (Higgsfield MCP `separate_stems`), keep the vocal stem as the clip's dialogue (`mute` the clip, place the vocal as `audio`), and lay a clean room-tone bed under it |
| Stray effects: phone buzz, chime, beep, sting, drone | Named in the prompt, or hallucinated | Remove every story sound and tonal word from `AUDIO`; place the sound in the edit. If the take is otherwise good, separate stems as above, or `mute` the clip for that stretch by cutting it into two clips |
| Subtitle highlight runs ahead of the voice | Planned timings, not real ones | `subtitles_tool.py align` |
