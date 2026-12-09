# World and cast bible

The bible is the reason faces stay the same. Image and video models treat description as an anchor: "short black hair" and "cropped black hair" produce two different people. Humans cannot retype a description identically forty times. This file is copied, not retyped.

Write it once, then copy the exact block into every sheet prompt and every video prompt. Never summarise, never paraphrase, never "clean up" the wording between files.

## 1. Character card

Each character gets one `##` card in `bible/cast.md` with five parts: identity, long form, short form, voice, look.

```markdown
## MARA

TOKEN: [img_mara]
SHEET: mara_sheet.png

LONG FORM:
English woman, 29 years old, 168 cm, olive skin, black hair cut in a blunt
shoulder-length bob, narrow oval face with a high forehead, slight build.

WARDROBE:
charcoal grey courier jacket zipped to the chest, faded orange high-visibility
tabard over it, black cargo trousers, scuffed black work trainers, a canvas
shoulder bag with a blank patch.

BODY TONE:
Still and economical. Weight on one leg when waiting; she never fidgets, and
she never sits with her back to a door.

SHORT FORM:
MARA [img_mara] — 29, charcoal courier jacket, orange hi-vis tabard, black cargo trousers

VOICE:
Mezzo, dry and low for her age, faint south-London vowel shift, speaks in short
finished sentences, pauses before the last word rather than after it. Never
loud; when angry she gets quieter and slower. Do not play her as fragile or as
an action heroine.

VOICE DESIGN:
Woman in her late twenties, low mezzo, dry and slightly husky, south-London
accent, calm and clipped, speaks close to the microphone, unhurried.

AUDITION LINE:
"You signed for it. That makes it yours."

VOICE ID: <set once a voice is auditioned and approved>
VOICE REF: <optional reference audio, e.g. mara_voice.wav>

LOOK:
Practical, no jewellery, nails cut short, one ear pierced but empty.
```

### Long form: six facts, in order

1. Nationality and gender.
2. Age and height.
3. Skin tone.
4. Hair: length, colour, how it is styled.
5. Face shape or jaw.
6. Build.

Then wardrobe item by item, with colour and material. Then one line of body tone: how they stand and move.

Why the order: image models weight the opening tokens heavily. Identity first, clothes second, posture last produces a stable face with changeable costume.

### Short form: one locked line, then the action

Name, token, age and the three or four wardrobe cues that survive at thumbnail size. Nothing that changes from scene to scene: no action, no pose, no prop in hand. Do not repeat the full physical description in video prompts - the attached sheet locks the face, and repeating it can fight the reference.

In a video prompt's `CHARACTERS` block, copy the short form exactly, then add this scene's action after a semicolon:

```markdown
DEV [img_dev] — 41, navy building-inspector coat, white shirt, lanyard; reading a clipboard by the fire door.
```

Everything before the semicolon is locked and `check_episode.py` compares it with `cast.md` character for character (the em dash included). Everything after it is free. When the character changes clothes, add a wardrobe variant and a matching `SHORT FORM B`.

### No facial marks

Do not add scars, moles, tattoos, piercings, crooked teeth, freckles or unusual eyebrows as identity anchors. Models exaggerate small marks: a one-centimetre scar becomes a gouge, a mole becomes a growth, and the mark changes side between generations. Keep faces ordinary and lock them with the sheet image.

The only exception is a mark that **does work in the story** - a mother and daughter share a small faint mark that lets the audience connect them before anyone says it. If so: make it small, give it a narrative plant and payoff, state it once in the card and once in `CRITICAL` with its side, and say explicitly that both characters have it.

Differentiate characters with big, ordinary things: age, height, build, hair length and shape, glasses, and above all wardrobe colour and silhouette. Wardrobe is the easiest cue for a model to hold.

### Wardrobe variants

When a character changes clothes, add a variant rather than overwriting:

```markdown
WARDROBE A (EP01-EP03): charcoal courier jacket ...
WARDROBE B (EP04-EP06): black funeral suit, white shirt, no tie ...
```

Each variant needs its own sheet and its own token: `[img_mara_b]` / `mara_b_sheet.png`. The face stays; the clothes change. Label the sheet `MARA B` so the two are never swapped.

## 2. Voice card

Voice design has two jobs: keep the voice recognisable across episodes, and tell a text-to-speech or video model how to perform a specific line. Keep them separate.

### Fixed voice (belongs in the card)

| Field | What to write | Example |
|---|---|---|
| Register | Where the voice sits, relative to the rest of the cast | "Mezzo, lower than Dev, lighter than Nia" |
| Timbre | Texture, not mood | "dry, slightly hoarse at the edges" |
| Age sound | How old the voice reads | "reads early thirties, not a teenager" |
| Pace | Habitual speed and pause pattern | "fast until the last clause, then stops" |
| Accent | Region and strength | "soft Manchester, only on vowels" |
| Habits | What the voice does under pressure | "goes quieter and slower when angry" |
| Avoid | The wrong performance | "never breathy, never announcer-bright" |
| Audition line | One line that exposes the voice | "I'm not asking you to open it. I'm asking you to look at me while you don't." |

Do not use single-scene emotions ("angry", "sad") as voice identity. Those belong to the performance.

Below the card, three fields that tools read:

- `VOICE DESIGN:` one paragraph a voice-design or TTS tool can take as-is - gender and age, register, timbre, accent, pace, energy, mic distance. No name, no story, no emotion of one scene.
- `VOICE ID:` the provider's voice id once a voice is auditioned and approved. `produce.py plan --kind tts` puts it on every line the character speaks.
- `VOICE REF:` optional reference audio in `assets/` (cloned or sampled voice). Listed by `produce.py next` as `reference_audio` for the voice tool.

Leave the last two as `<...>` placeholders until they are real. See `voice-and-audio.md` for auditions.

### Per-line performance (belongs in the script and `LINES`)

- The tactic: "as a favour", "as a threat", "as an apology she does not mean".
- The physical state: out of breath, jaw tight, whispering because of a witness.
- One stress: which word carries the turn.

In a video prompt, the first line per speaker carries the voice card; later lines carry only the delivery.

### Voices that must be distinguishable

If two characters share a register, name the difference explicitly: "Dev's sentences end flat and clipped; Mara's last word trails down." If you are casting TTS or cloned voices, audition them against each other on the same line, not separately.

### Reference audio

If the creator supplies a voice sample, record what it may and may not control:

```markdown
VOICE REF: mara_voice.wav
Controls: timbre, resonance, perceived age.
Does not control: the emotion in that recording, its room reverb, pace, background noise.
Status: auditioned.
```

Never let a reference clip's mood or room sound leak into the performance, and never claim a file was auditioned if it was only listed.

### Pronunciation

Keep one spelling per proper noun across the season. Put it in the voice card, and spell numbers as words in dialogue.

## 3. Location card

Locations are characters with walls. The block must let a model rebuild the room from any angle.

Include, in this order:

1. **Type and where** - high-floor office, basement laundry, roadside noodle stall.
2. **One large architectural fact** that determines composition - a full glass wall, a single high window, a staircase, a corridor.
3. **Main furniture and counts** if they matter - twelve chairs, two sinks.
4. **Floor material** - it determines bounce light.
5. **One odd object** that gives the room identity and, ideally, a reason for the scene to happen there.
6. **Every door and entrance the story uses** - front door, kitchen threshold, fire exit, the gap behind the counter.

Number 6 is the one people skip, because entrances are not known until blocking. Think through the arc: who enters from where, who leaves to where. If a character enters through an undescribed door, the model invents a different one each clip.

```markdown
## ROOFTOP

TOKEN: [img_rooftop]
PLATE: rooftop_plate.png

High-rise rooftop of a 1990s London office block at night. Low brick parapet on
three sides, a rusted fire-escape door on the fourth, one grey water tank on
steel legs. Weathered concrete floor with a shallow central drain. A single
gooseneck lamp above the fire door, sodium orange.
```

### Orientation, not "left"

Never describe the room as "the window on the left". Left depends on the camera. Use fixed orientation or relationships between objects: "the window wall runs along the north side; the door sits at the east end, opposite the sink". When writing shots, you may then say "the window is behind her" for a specific angle.

### Location variants

If a room is used at two very different times or states, add a variant with its own plate: `ROOFTOP — DAWN`, `STAIRWELL — POWER CUT`. Record what changed, not a new room.

### Entrances and exits

List them as a mini-map:

```markdown
ENTRANCES: fire door (north-east, opens outward, noisy hinge); roof hatch (centre,
bolted); parapet gap (south, one person wide).
```

This map is copied into `CONTINUITY` when a scene depends on where someone can come from.

## 4. Props

Lock anything that appears in more than one shot and could change shape between clips: a vehicle, a bag that is always carried, a photograph, a phone, a key, a document.

Two kinds:

| Kind | When | Form |
|---|---|---|
| **Plated** | Large or complex: vehicle, distinctive furniture, a hero object | Text block + token + plate prompt |
| **Text only** | Small and simple: box, glass, photo, key | Text block, copied identically into every prompt |

```markdown
## THE PARCEL

TOKEN: [img_parcel]
PLATE: parcel_plate.png

A shoebox-sized brown cardboard parcel, clear packing tape across the top,
one corner crushed, a blank white label with no writing anywhere.
```

For anything that would carry writing in reality - shipping labels, number plates, brands, phone screens - write the absence into the block: `no labels, no printed text, no logos, licence plate blank`. Models render text as random glyphs, which instantly reads as fake.

### Text on props: choose one policy

1. **Readable** - the exact words are part of the story, and the shot is designed to show them. Risky in AI video; prefer a close-up still or post-production overlay.
2. **Layout only** - keep the shape and colour of the label or seal, no legible characters.
3. **Blank surface** - clean, no writing.
4. **Decide later** - leave the area clean, add text in the edit.
5. **Post-production only** - system panels, phone UI, chat overlays. Keep the surface empty in generation.

Default to 2, 3 or 5. A plot beat that depends on reading is a beat that will fail.

## 5. Tokens and filenames

| Asset | Token | File |
|---|---|---|
| Character | `[img_mara]` | `mara_sheet.png` |
| Wardrobe variant | `[img_mara_b]` | `mara_b_sheet.png` |
| Location | `[img_rooftop]` | `rooftop_plate.png` |
| Prop | `[img_parcel]` | `parcel_plate.png` |

The token name and the filename must match exactly. The creator reads the token in a prompt, then looks for that file to attach. A mismatch attaches the wrong reference, and the error is only discovered after every clip is paid for.

## 6. Era and look consistency

Decide the story's period before designing anything, and state the evidence: phones, screens, vehicles, uniforms, furniture, lighting. A character who pays by phone cannot live in a room with a CRT television and a pager unless the mismatch is the point.

Aging is allowed when it fits the character's circumstances: worn cuffs, a sun-faded awning, water stains on an old counter. Do not age the entire world because one prop is old.

## 7. Continuity ledger

Keep a running table in `bible/world.md` for states that cross scenes and episodes:

| Item | State at start | Changes | Where |
|---|---|---|---|
| Mara's right hand | bandaged | bandage removed, wound visible | EP02 SC04 → EP03 SC01 |
| The parcel | sealed | opened, corner torn | EP01 SC06 |
| Rooftop lamp | working | smashed | EP04 SC02 |

The ledger is what `CONTINUITY` blocks and the editor's continuity check read. Without it, a wound disappears between episodes and a prop returns to its original state.

## 8. Adding to the bible later

Read the existing file first. Add new characters below the old ones; add variants rather than editing a locked card. An old character returning in a new episode uses the identical block from before.

If a locked block genuinely must change, say so explicitly and list every prompt that must be regenerated. Silent edits are how a series loses its face.
