# Scene prompts

Two outputs per generation unit: a **keyframe image prompt** and a **video prompt**. The keyframe decides composition, the video prompt decides movement. Keep them consistent with the shot table in `scenes.md` and with the locked blocks in the bible.

Contents: [1 File shape](#1-file-shape) · [2 Keyframes](#2-keyframe-prompts) · [3 The video prompt](#3-the-video-prompt) · [4 Dialogue timing](#4-dialogue-timing) · [5 Banned inside the block](#5-what-must-never-appear-inside-the-block) · [6 Model notes](#6-model-notes) · [7 Handover](#7-handover-line)

## 1. File shape

````markdown
## Scene 1 · Rooftop · 13.0s
Attach: `mara_sheet.png`, `dev_sheet.png`, `rooftop_plate.png`

**Keyframe**
```
...
```

**Video**
```
VIDEO STYLE & FORMAT
...
```
````

Headings, filenames and notes live **outside** the prompt block. Inside the block there are no filenames, no episode numbers, no `===` headers, no aspect ratio. Models read stray headers as stage directions and sometimes render them as text on screen.

## 2. Keyframe prompts

The keyframe is the first frame of the shot the video prompt will open on. It is not a poster. Its job is to lock face, wardrobe, blocking and light so the video model starts inside the scene instead of inventing an entrance.

Write in this order:

1. **Framing** - vertical/horizontal, shot size, cut point, height, lens, depth.
2. **Space** - which room, which direction we look, which fixed objects are in frame, where entrances sit.
3. **People** - position, body orientation *and* head direction separately, limbs, gaze, object in hand.
4. **Frozen expression and detail** - only what is visible at this size.
5. **Light and exclusions** - the room's named sources, the season's grade, specific things not to draw.

```
9:16 vertical medium close-up, framed from mid-chest up, 50mm lens at chest
height with a slight low angle. Rooftop of a 1990s office block at night: the
brick parapet behind her, the water tank soft far right, the city out of focus
beyond. Mara stands three-quarters to camera on the left third, torso squared
toward the fire door off frame right, head turned back toward the lens side, the
crushed parcel held against her chest with both hands. Jaw set, eyes dry, mouth
closed. Sodium orange key from the gooseneck lamp above the door at frame right,
cool blue city fill from behind, faint grain, muted desaturated grade. No Dev in
frame, no text, no watermark.
```

Rules:

- **A keyframe shows only the opening state.** If the shot ends with a hand on the door, the keyframe does not show the hand on the door.
- **Separate body and head direction.** `torso squared to the door, head turned back over her shoulder` is directable; `turned toward the door` is not.
- **Name the fixed objects left to right when the angle is new.** On a reverse angle, models put doors and lamps on the wrong wall. One sentence - "the fire door is at frame left, the water tank at frame right, the parapet behind" - fixes most of it.
- **Do not carry the whole bible into the frame.** Include only people and objects visible in this shot. A paragraph mentioning a second character will draw them in.
- **Close-ups and inserts do not need room description.** A hand and a parcel need the surface, the light and the wardrobe cuff, nothing else.
- **Derive from the previous accepted frame** when the camera has barely moved (a push from medium to close, a small reframe). Use an image-edit model with "same scene, same wardrobe, reframe to..." This preserves folds, sweat and background continuity better than a fresh generation.
- **Re-anchor to the plate** when the angle reverses or the background changes side.

### Last frames

Add a last-frame prompt only when the shot has a clean, static end state that the video model should land on: a turn completed, a hand arriving on a handle, a character seated. Do not use first/last interpolation for complex action - the model will invent the middle. For a fight, a fall or a delicate hand action, use one keyframe and describe the movement.

## 3. The video prompt

Eleven fixed blocks plus an optional `CONTINUITY`. Order matters: all the rules first, the scene last, so the model reads the top as constraints on the whole clip. Items 1-8 and 10-12 below are the eleven fixed blocks; item 9 is the optional one, numbered here for navigation.

1. `VIDEO STYLE & FORMAT`
2. `LANGUAGE`
3. `OPTICS`
4. `CAMERA`
5. `LIGHTING`
6. `CRITICAL`
7. `CHARACTERS`
8. `LOCATION`
9. `CONTINUITY` (optional)
10. `AUDIO`
11. `MOVEMENT NOTE`
12. `SHOT BREAKDOWN`

### 3.1 VIDEO STYLE & FORMAT

Names the kind of footage, the duration, the tempo, the acting style and the look. It must state that this is **one continuous moment covered from several angles**, not a trailer and not a montage; without that, the model cuts into disconnected fragments.

```
VIDEO STYLE & FORMAT
13-second scene in the style of a modern British short drama. ONE continuous
confrontation - a single unbroken moment on one roof, NOT a trailer, NOT a
montage - covered like a real film: cut between MULTIPLE camera positions,
angles changing every few seconds while the moment flows continuously. Slow,
heavy pacing with real silence between lines. Naturalistic acting, underplayed,
never theatrical. Look: cold filmic grade, crushed blacks, fine 35mm grain,
shallow depth of field, accurate skin tones. NOT a soap opera, NO dramatic
zooms, NO rapid cutting, dialogue never rushed.
```

- State the duration here; the timecodes below are meaningless without it.
- Repeat the tempo once in `Pace:` at the end of `MOVEMENT NOTE`.
- Name the genre it is **not** when the premise could be misread. An empty flat, someone watching through a gap and an old woman appearing silently reads as horror unless told otherwise: `This is a quiet family drama, NOT horror and NOT a thriller.`
- Never mention ratio, resolution, fps, seed or model.

### 3.2 LANGUAGE

The most forgotten block and the one that decides whether dialogue comes out right.

```
LANGUAGE
All spoken dialogue in ENGLISH, neutral contemporary British, casual spoken
form - not formal narration. Speak the lines exactly as written in the
breakdown below: do not translate them, do not paraphrase them, do not invent
extra lines. Only the words inside double quotation marks are ever spoken
aloud; every voice direction and every other word of this text stays silent.
Mara speaks aloud twice, between 0.8s and 6.8s, and never again; she is silent
before 0.8s and from 6.8s to the end. Dev speaks once, between 7.2s and 9.8s,
and is silent otherwise. Numbers are spoken as English words. No subtitles, no
captions, no on-screen text of any kind burned into the frame. Character names
are never spoken aloud unless they appear inside quotation marks.
```

Eight things it must contain:

1. The language, capitalised.
2. The register and region.
3. Speak exactly as written - no translation, no paraphrase, no extra lines.
4. Only quoted words are spoken; directions stay silent. Without this, models sometimes perform "calm low voice" as dialogue.
5. Per-speaker speech count, window, and silence outside it. Then one sentence listing everyone who never speaks in the clip.
6. Numbers as words.
7. No subtitles, captions or on-screen text. This is the only place the word "subtitle" may appear - as a prohibition.
8. Character names are not spoken unless quoted.

For a silent scene:

```
LANGUAGE
This scene has NO spoken dialogue - no voices, no narration, no inner
monologue, no whispering. No subtitles, no captions, no on-screen text of any
kind burned into the frame.
```

Without it, some models add narration or muttering.

If a non-character voice speaks - a phone, a tannoy, a radio - name it and write its line in `SHOT BREAKDOWN` like dialogue: `PHONE VOICE (off-screen, flat, synthetic): "Delivery failed."`

### 3.3 OPTICS

The base lens and the lens rule per shot size, so shot lines do not repeat millimetres.

```
OPTICS
Base 35mm spherical at T2.0 - natural perspective, SHALLOW depth of field so
whoever is not the subject falls soft. The lens follows the shot size: wide and
medium on 35mm, close on 50mm, extreme close inserts on 85mm. Framed on the
rule of thirds, with a light anamorphic character - softly oval out-of-focus
highlights - and a fine 35mm grain. No wide-angle distortion, no fisheye, no
zoom moves.
```

| Lens | Field of view | Feel |
|---|---|---|
| 24mm | wide | room dominates, person small, perspective stretches |
| 35mm | natural | all-purpose dialogue lens |
| 50mm | neutral | close to human vision |
| 85mm | narrow | face isolated, background soft |
| 135mm | compressed | strong compression, emotional distance |
| 200mm | very narrow | surveillance feel, background flattened |

Name the aperture when depth matters.

### 3.4 CAMERA

The movement rules. Four things must be present.

```
CAMERA
Every shot opens in motion - someone already mid-step, mid-turn or mid-reach,
or the camera already travelling; no shot starts from a posed stand. Every cut
moves to a DIFFERENT physical position - travelling back ahead of Mara, three-
quarter and slightly low at the tank, over Dev's shoulder, low beside the
parcel. Never two consecutive shots from the same position. Movement follows
the action: travelling with whoever walks, handheld only for physical contact, a
slow push-in only where a line lands, static only for inserts. Eyelines go to
someone off the frame edge, never into the lens. No orbit, no crane, no slow
motion.
```

1. `Every shot opens in motion` and the form it takes.
2. The list of physical positions and `Never two consecutive shots from the same position`.
3. The movement map:

| Action | Camera |
|---|---|
| someone walks or crosses the room | `travelling back ahead of him`, `alongside`, `following behind` |
| physical contact - shove, grab, snatch | `handheld` |
| a line lands, a decision, a realisation | `slow push-in` |
| an object, hand or detail | `static` (insert only) |
| lifting or lowering an object | `tilt up with`, `tilt down with` |
| two people facing off | `over <name>'s shoulder`, switching sides on the next shot |

4. Eyeline to the frame edge, never the lens.

Do not lock the camera for the whole scene. `Locked-off tripod shots` and "movement limited to very slow pushes" produce the photo-that-moves look. A quiet scene can still be calm - write `slow` in the move - but every shot still opens in motion: a hand already moving, dust already drifting, the camera already easing in.

### 3.5 LIGHTING

Not adjectives. Sources, direction, colour temperature, contrast, one accent.

```
LIGHTING
People and set are lit only by this place's named sources: one sodium
gooseneck lamp above the fire door camera-right, undiffused - a hot orange edge
down the right side of every face; cool blue city glow from the open sky behind,
filling the left side softly. 2700K key against a 6500K field. Low-key, high
contrast, no flat front light. The wet concrete floor bounces a thin cold sheen
up onto chins.
```

Five things:

1. **Source** - sun through a window, ceiling fluorescent, a desk lamp, a phone screen, a streetlight.
2. **Direction** - camera-left, from above, from behind, from below.
3. **Colour temperature** - 3200K warm, 5600K daylight, cyan-teal cold.
4. **Contrast and negative fill** - low-key or high-key, is the shadow side filled or left deep.
5. **One accent colour** - a warm lamp in a cold room, or the reverse. This is what makes a frame feel designed.

`Dramatic lighting` names nothing. Ban it.

A strong opener: **`People and set are lit only by this place's named sources:`** then list them. The word *only* stops the model adding studio lights that are not in the room.

### 3.6 CRITICAL

Consistency rules. Always present, almost always the same sentences.

```
CRITICAL
TWO speaking characters, nobody else on the roof at any point. Every character
keeps the exact face, hairstyle and clothing from their reference images in
every shot. No face swapping, no morphing, no duplicated faces, no extra people
appearing or vanishing between cuts. Accurate English lip-sync - only the
speaking character's mouth moves; everyone else keeps their mouth closed while
their body keeps moving with intention.
```

- State the exact number of speaking characters and background people. Uncounted, the model adds people between cuts.
- For one character alone: `ONE character only. Nobody else appears at any point.` Empty streets and corridors get filled with passers-by otherwise.
- Do not write `everyone else stays still`; it freezes the non-speakers into statues. Lock the mouth, not the body.
- Screens - phones, laptops, TVs - get `screen always angled away from camera, no readable screen`. A screen facing camera fills with random text.

### 3.7 CHARACTERS

The short form from `cast.md`, copied exactly (em dash included), then `; ` and this scene's action. One entry per character, with tokens. Do not repeat full physical descriptions here; the attached sheet locks the face.

```
CHARACTERS (from reference images)
MARA [img_mara] — 29, charcoal courier jacket, orange hi-vis tabard, black cargo
trousers; holding the parcel [img_parcel] against her chest.
DEV [img_dev] — 41, navy building-inspector coat, white shirt, lanyard; a
clipboard under one arm.
```

Line breaks inside a locked line do not matter (the checker compares with whitespace collapsed); words, punctuation and order do.

### 3.8 LOCATION

The location block copied **verbatim** after the dash. Props follow it in the same block.

```
LOCATION (from references)
The rooftop [img_rooftop] - High-rise rooftop of a 1990s London office block at
night. Low brick parapet on three sides, a rusted fire-escape door on the
fourth, one grey water tank on steel legs. Weathered concrete floor with a
shallow central drain. A single gooseneck lamp above the fire door, sodium
orange.

The parcel [img_parcel] - A shoebox-sized brown cardboard parcel, clear packing
tape across the top, one corner crushed, a blank white label with no writing
anywhere.
```

Text-only props (no plate) are written the same way without a token.

A location seen only briefly - a room glimpsed through a gap - is still written, attached and labelled with when it is visible: `The living room, SHOT 7 only [img_living] - ...`

#### Reference map for multiple locations

Two location plates in one prompt - inside and outside the same door, a room and the street - leave the model unsure which applies where. Characters leak across.

Open the block with a map:

```
LOCATION (from references)
Two reference images show the SAME house from opposite sides of the SAME
frosted sliding door:
- [img_terrace] is the OUTSIDE - the terrace, the fence, the lane. SHOTS 1 to 6
  all happen here, outside the house.
- [img_living] is the INSIDE - the living room. It is used ONLY in SHOT 7, and
  only as seen from floor level through the gap under the door.
Whenever the sliding door appears in SHOTS 1 to 6, it is seen from OUTSIDE.
...
```

Pair the map with **location tags** in every shot line and **positions** in `CONTINUITY`. One without the other is not enough.

### 3.9 CONTINUITY (optional)

Use when the scene has more than one location reference (mandatory), or an object that must survive a cut: a parked car, a placed parcel, an open gate.

```
CONTINUITY
People and objects persist between cuts exactly where they were left. Nothing
appears or disappears between cuts unless Mara moves it on screen.
- MARA: on the roof for the WHOLE scene, between the parapet and the tank. She
  never goes through the fire door.
- THE PARCEL: from SHOT 1 it sits on the concrete between them; in SHOT 5 Mara
  lifts it and holds it to her chest until the end. Visible in SHOTS 1 and 5;
  otherwise below frame or behind the camera, never gone.
```

One bullet per person or object: where exactly, from which shot, in which shots it is visible, and that in other shots it is merely out of frame. That last clause is what prevents disappearance.

Write it once, simply, then stop. **Do not pile up insistence.** An object mentioned in five places becomes a handle for the model to do something with - a door told three times to stay closed gets opened. Maximum three objects; more than that, remove objects from the script.

### 3.10 AUDIO

The location's natural sound and how the dialogue sits in it - nothing else. Video models with native audio (Seedance especially) hallucinate background music and stray effects: a phone buzz, a chime, a sting, a tonal drone. Every named sound is an invitation, and the model does not respect timing ("only in the last two seconds") or tone ("one soft note"). Keep the block plain and close it with the fixed clean-audio line.

Rules:

1. **No music, ever, in a video prompt.** No score, instruments, notes, stings, melodies or "music swells" - not even "until the last second". Music is added in the edit (`voice-and-audio.md` §4), where it can be timed, ducked and changed.
2. **No story sounds.** A phone vibrating, a ringtone, a doorbell, a notification, an alarm, an elevator chime, a gunshot - anything the plot depends on is placed in the edit as SFX (`voice-and-audio.md` §5), clean and on the frame. In the picture, show the action silently (a hand pressing flat on a pocket).
3. **Steady ambience only**, two or three sources, described by what makes them: wind, rain, traffic, distant voices, footsteps, cloth, cups. Avoid tonal words - *hum, buzz, drone, ring, whine, electric* - which models render as music-like tones.
4. **Dialogue texture**: close or distant, dry or reverberant, pace, silence between lines.
5. **End with the clean-audio line, word for word:**

   `Sound: only the spoken lines and the natural sound of this place. No music, no instruments, no singing, no phone sounds, no added sound effects.`

```
AUDIO
Room tone of an open roof at night: steady wind over the parapet, distant
traffic ten floors down. A boot scuffing concrete, parcel tape crackling.
Dialogue close and dry, unhurried, with real silence between lines.
Sound: only the spoken lines and the natural sound of this place. No music, no instruments, no singing, no phone sounds, no added sound effects.
```

`check_episode.py` fails an `AUDIO` block without the line, or one that asks for music or a story sound.

### 3.11 MOVEMENT NOTE

Always present. It controls blocking: who is where, what is already moving at zero, and what each character is after.

Five parts, in order:

1. **`In frame only:`** - everyone allowed in frame, then the spatial map with `screen left/right` and `near/middle/far` from the first camera position.
2. **`Opening:`** - each person's state at zero. At least one person already moving (`mid-stride`, `mid-turn`, `already reaching`). Models move what is already moving.
3. **Each character's goal** - one sentence: **`<NAME> is out to <goal in this scene>, with <quality>.`** Quality is one word or a short phrase: willpower, resilience, persistence, grit, restraint, pride, patience, cunning, quiet warmth. Goals give direction to small movements; without one, people wait their turn to speak.
4. **Rhythm and extras** - two leads on opposing rhythms; with more than two people, split the extras and forbid synchronised movement.
5. **`Pace:`** - the cutting tempo, ending with `every shot opens in motion, a beat only where a line lands`.

Crowded scene:

```
MOVEMENT NOTE
In frame only: Mara, Dev and two porters in grey overalls. The parcel on the
concrete in the middle; the water tank screen right, the fire door far left, the
parapet near. Mara near the parapet; Dev middle left, between her and the door;
the porters middle right, by the tank.
Opening: Mara already stepping away from the door; Dev already turning from the
parcel toward her; one porter already lifting a crate.
Mara is out to get the parcel out of the building unseen, with restraint.
Dev is out to stop her without touching her, with patience.
The two porters NEVER react as a block - one keeps stacking crates, one watches
the door; never a synchronised turn.
Pace: slow and heavy; every shot opens in motion, a beat only where a line lands.
```

One character:

```
MOVEMENT NOTE
In frame only: Mara. The fire door far left, the tank screen right, the parapet
near.
Opening: Mara already crouching beside the parcel, one hand on the crushed corner.
Mara is out to decide whether to open it, with patience.
Her body is economical: weight on one leg when she waits, every movement small
and finished. She never sits - when she goes down, she crouches.
Pace: slow and quiet; every shot opens in motion, a beat only where a line lands.
```

Without this block in a crowded scene, extras move like a choir, which is the fastest visual tell that a clip is generated.

### 3.12 SHOT BREAKDOWN

The section heading is exactly `SHOT BREAKDOWN`. Three parts, in order: the scene line, the shot lines, then `LINES`.

```
SHOT BREAKDOWN

SCENE [00:00-00:13.0] ROOFTOP - one continuous confrontation, cut between positions:

SHOT 1 (0.0-1.6s) · EXTREME CLOSE insert, low beside the parcel, static · Mara's
boot already nudging the crushed corner; the tape lifting slightly.
SHOT 2 (1.6-5.0s) · MEDIUM, from the fire door, eye level, travelling back ahead
of her · Mara walks away from the door toward Dev, the parcel under one arm; Dev
soft far right, already turning; her voice begins at 1.8s and ends at 4.6s.
SHOT 3 (5.0-7.2s) · CLOSE, cut at the collarbones, three-quarter, slightly low,
slow push-in · Mara stops, her head turning toward the intercom off the left
edge; the tank soft behind her.
SHOT 4 (7.2-9.8s) · MEDIUM, over Mara's shoulder, handheld · Dev steps in and
stops at arm's length, his clipboard lowering to his side; Mara's shoulder soft
in the near right; his voice begins at 7.3s and ends at 9.6s.
SHOT 5 (9.8-13.0s) · CLOSE, from the front, eye level, static · Mara lifts the
parcel between them with both hands, her eyes on him off the right edge; his
face soft far left.

LINES
S2 (1.8-4.6s) MARA to DEV, woman, 29, dry low voice, soft south-London accent,
careful: "You signed for it. That makes it yours."
S4 (7.3-9.6s) DEV to MARA, man, 41, flat mid-range voice, northern accent, quiet
and final: "Then stop carrying it like it's mine."

No speech in S1, S3, S5.

The clip ends on Mara's hands tightening on the parcel - no freeze frame, no fade
to black.
```

Anatomy of a shot line:

```
SHOT <n> (<start>-<end>s) · <SIZE>, <framing / side>, <height>, <movement> · <action already in progress>; <others soft and where>; <when voice starts/ends>.
```

| Part | Vocabulary |
|---|---|
| Size | `EXTREME CLOSE insert`, `CLOSE, cut at the chin`, `CLOSE, cut at the collarbones`, `MEDIUM CLOSE, cut at the chest`, `MEDIUM` (waist), `MEDIUM WIDE` (knees), `WIDE` |
| Side / framing | `from the front`, `three-quarter`, `in profile`, `from behind`, `over X's shoulder`, `from beside X`, `low under X` |
| Height | `eye level`, `slightly low`, `low`, `high`, `looking up at`, `looking down at` |
| Movement | `static` (inserts only), `slow push-in`, `travelling back ahead of him`, `alongside`, `following behind`, `handheld`, `tilt up with`, `pan with` |
| Action | a verb already happening - `strides`, `lifts`, `turns`, `shoves` - not `stands`, `is standing`, `waits` |
| Others | `X soft beside it`, `X soft far left`, `X's shoulder soft in the near right` |
| Eyeline | `his eyes on X off the left edge` |
| Voice | `his voice begins at 5.9s and ends at 9.4s` - numbers identical to `LINES` |

`LINES` anatomy:

```
S<n> (<start>-<end>s) <SPEAKER> to <LISTENER>, <voice card>: "<line>"
```

- `S<n>` is the shot number where the line is spoken. The window must sit **inside** that shot's window, and lines must not overlap.
- The first line per speaker carries the voice card: gender, age, voice colour, accent. Later lines carry only delivery: `final`, `hard and cold`, `low and pressing`.
- Off-screen voices are written the same way: `S1 (0.5-2.8s) DEV (off-screen) to MARA, man, 41, flat mid-range voice: "..."`.
- After the last line: `No speech in S...` listing every silent shot.
- Silent scene: `LINES` contains `No speech in any shot.`

Duration guide:

| Shot type | Sensible duration |
|---|---|
| object or hand insert | 1-1.5s |
| action or reaction without dialogue, tense scene | 1.5-3s |
| dialogue shot | length of the line + 0.3-0.8s |
| closing shot or deliberate silence | 3-5s |

Equal durations - 5, 5, 5, 5 - feel like a slideshow even when the positions change.

When a generation uses more than one location reference, put a **location tag** in every shot line immediately after the timecode, replacing the first separator:

```
SHOT 6 (23.0-26.0s) - OUTSIDE, terrace, seen from the lane - MEDIUM, from out in
the lane through the fence bars, eye level, slow push-in · ...
SHOT 7 (26.0-30.0s) - INSIDE, living-room floor, seen through the gap - WIDE,
the lens at floor level at the gap, static · ...
```

Every shot gets a tag, even the obvious ones.

Other rules:

- The scene line is `SCENE [00:00-00:NN] LOCATION`, with no scene number. Each prompt is a standalone generation, so timecodes always start at 00:00.
- `NN` equals the duration in the first line and is always 4-30.
- Timecodes use one decimal (`0.0-2.5s`), run continuously with no gaps or overlaps, and the last shot ends exactly at `NN`.
- Every shot line begins with an action already in progress; the first shot follows `Opening:`.
- Dialogue appears **only** in `LINES`; shot lines only say when the voice starts and ends.
- The closing line explains how the clip stops, and always **on movement**: `no freeze frame, no fade to black`.
- Shots through a gap, glass, window or from a character's eyes: describe **only what is visible**. Do not name the character, their breath, their eyes, or use people-words, including prohibitions like `no face, no head, nobody`. Those words plant a face in frame. The general no-people rule belongs in `CRITICAL`, once.
- Absence is a surface, not an object: `flat, level with the floor, nothing on it, not an object`. Do not reinforce with contrast words like `darker` or `deeper colour`; those render as a slab or a mat.
- A reverse angle is written with the camera position and what is behind the character, once. Angles the plate does not show remain risky - see the risky-shot table in `shot-design.md`.

## 3.13 Performance inside the shot lines

Generators act what they are told, in the order they are told it. Write reactions as a sequence, not as a label ("shocked", "50% angry").

**The reaction order**: perceive → leak → body decision → hold.

1. **Perceive** - the eyes stop on something, a hand freezes mid-task, a breath catches.
2. **Leak** - the smallest facial change: the brow tightens, a smile stays on the mouth after it has left the eyes, the jaw sets.
3. **Body decision** - the weight moves: she leans back from the table, pushes the file away, turns and walks.
4. **Hold** - the new state stays to the end of the shot.

"Her pen stops; her eyes lift to the door; the smile stays on her mouth a beat too long; she closes the ledger" plays. "She is shocked" plays as a soap opera.

- **Only the characters who change get a reaction.** A bystander whose state does not change gets an action, not an expression. When several people receive the same news, stagger them: the one who knew looks down and does not move; the one who did not turns a half-beat late.
- **Contact in four steps**: approach → touch the reference point → apply force → settle. For a hand-over, say who offers, who takes, and when the first lets go.
- **"At the same time" only for things that do not depend on each other** (she speaks while lifting her eyes; rain keeps falling). Cause and effect go in order.
- **Intensity by form**: photoreal drama keeps everyday scenes in the eyes and small movements and saves one clean, large change for the peak (eyes snap up, a hard stop, a turn away). Animation and high-conflict revenge shows can play peaks with the whole face and upper body.

## 3.14 What each reference may control

Every attached image controls some things and must not control others. Say so when the generator accepts a reference description, and keep it in mind when choosing attachments:

| Reference | May control | Must not control |
|---|---|---|
| Character sheet | face, hair, build, wardrobe | pose, framing, lighting, background, the studio backdrop |
| Location plate | architecture, layout, set dressing, palette | people, camera angle of this shot, time of day if it differs |
| Prop plate | shape, colour, material, scale | position in the scene, the studio light, the plate's background |
| Keyframe | composition, opening pose, spatial placement | anything after the first second |
| Voice reference | timbre, perceived age | emotion, pace, room sound of the sample |

`produce.py` writes these into each job's `reference_bindings`, and `produce.py next` prints them, so a tool that accepts role descriptions can be given them. The commonest failure is a sheet's grey backdrop or flat studio light leaking into a night scene: add "lighting and background from the location, not from the reference images" to `CRITICAL` when it happens.

## 3.15 Style lock for animation, 3D and motion comics

The blocks assume photoreal drama. For any other form, lock the style as hard as the faces:

- Put one style sentence at the start of `VIDEO STYLE & FORMAT` and repeat it, word for word, in every keyframe and sheet prompt: "2D anime, clean line art, cel shading with two tones, flat painted backgrounds, 24 fps limited animation feel." Write it in `bible/look.md` as a locked block.
- Generate the sheets in that style; never mix photoreal sheets with an animated prompt.
- State it negatively once in `CRITICAL`: "not photorealistic, no live-action, no 3D rendering" (or the reverse for 3D).
- Anime and stylised faces drift less in identity and more in proportion: lock head-to-body ratio and eye shape in the long form.
- **Motion comic**: generate keyframes only, assemble them as stills with `motion` moves in `edit.json`, add TTS dialogue as `audio` tracks and on-screen text as `overlays`. No video generation needed; the episode costs images and voices only.

## 4. Dialogue timing

The three numbers must agree: the speech count and window in `LANGUAGE`, `voice begins/ends` in the shot line, and the window in `LINES`.

For English, a comfortable line is about **14 words in 4 seconds**. Count syllables for short punchy lines; count words for normal speech. Leave 0.2-0.4s of air at each end of the shot. Never give a line 0.6s and a 12-word sentence; the model will either rush or overshoot the clip.

If a line does not fit its shot, either lengthen the shot or cut words. Do not split the line across shots unless the pause is intentional and written as two lines.

## 5. What must never appear inside the block

| Banned | Reason |
|---|---|
| `9:16`, `16:9`, `vertical`, `horizontal` | set in the generator's UI before rendering |
| resolution, fps, seed, model name | same |
| human headers, `=== PROMPT ... ===` | the model does not understand them and may render them as text |
| filenames such as `mara_sheet.png` | written in the markdown heading, outside the block |
| episode numbers or series title | no use to the model |
| `subtitle`, `caption` | except as a prohibition in `LANGUAGE` |
| `8k`, `ultra realistic`, `masterpiece`, `award winning` | no information, destabilises style |
| `SCREENPLAY`, `ACTION`, `SCENE` as section headings | only `SHOT BREAKDOWN` |

## 6. Model notes

- For models that accept **reference images**, attach every file named in the heading. The sheet locks the face; the plate locks the room.
- For models with **native multi-shot** generation, one block per unit works as written. For models that only generate one continuous take, render each shot separately using the same block with one shot line, then assemble; keep `LANGUAGE` and `CHARACTERS` identical so the voice and face carry over.
- For models with a **shorter maximum** (say 10s), split the unit at a shot boundary and duplicate the rules blocks, with per-scene timecodes restarting at 00:00.
- For models that generate **audio separately**, keep `LANGUAGE` for lip-sync direction, generate the voice from the same `LINES`, and place it in the edit. The line timings still apply.

## 7. Handover line

Above the list of scenes, write one line:

> Render one scene per generation, at the duration in its heading. Attach the files named in the heading as image references, then set the ratio and duration in the generator before rendering.

Then list the files and keep the acceptance criteria from `qa-and-repair.md` close.
