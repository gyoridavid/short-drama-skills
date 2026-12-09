# Reference prompts

References are generated once and reused for the whole season. They are cheap relative to video, and a bad one is catastrophic: every clip that attaches it inherits the error. Treat this stage as casting, not as a formality.

Write one heading + one prompt block per asset. Name the file in the heading, outside the block, because the heading is for the human and must not be copied into the generator. Write prompts in English.

## 1. Character sheet

The layout is fixed: **close-up left, full-body front middle, full-body back right, name printed on the image.** The name label matters more than it looks. Without it, two sheets get swapped when attaching references, and the mistake surfaces only after the clips are rendered.

````markdown
## Character sheet · MARA
Save as: `mara_sheet.png` → token `[img_mara]`

```
Character reference sheet for film production. Three panels side by side,
separated by thin subtle vertical gaps. One continuous neutral dark grey
seamless studio backdrop across all three panels. Soft even studio lighting,
photorealistic cinematic photography, 35mm film look, fine grain, muted
desaturated colour.

LEFT PANEL: tight close-up portrait, head and shoulders only, neutral
expression, mouth closed, eyes looking straight into the lens, sharp focus on
the eyes.

MIDDLE PANEL: the SAME person, full body head to feet, standing straight facing
the camera, head and face fully visible, arms relaxed at the sides, feet
together, neutral expression.

RIGHT PANEL: the SAME person, full body head to feet, standing straight seen
from directly behind, head fully visible, arms relaxed at the sides, showing the
back of the clothing.

THE PERSON: <LONG FORM, copied exactly>

WARDROBE: <WARDROBE, copied exactly>

A clean white sans-serif label reading MARA printed in the lower left corner of
the left panel.

The same person, the same face, the same clothing in all three panels.
Photorealistic, not illustration.

Avoid: more than one person per panel, different faces between panels, missing
head, patterned or gradient background, hard shadows, dramatic camera angles,
extra text, watermark, logo.
```
````

Do not change:

- **Panel order.** Close-up left, front middle, back right.
- **The name label.** It is the anti-swap mechanism.
- **`missing head` in Avoid.** Models crop the head when the focus is clothing.
- **`different faces between panels` in Avoid.** The entire point is three views of one person.
- **Plain neutral background.** A patterned background becomes scene context when the sheet is used as a video reference.

You may change:

- The close-up expression, if the character has a signature look. Keep the mouth closed.
- Props in hand when they are part of identity - a wrench, a folder, a cane. Replace `arms relaxed at the sides` in the middle and right panels with the specific pose.
- Image ratio. 16:9 is comfortable for three panels; narrower than 3:2 makes the full-body panels too small.

### Generator gotchas

If the generator tends to produce a contact sheet with captions, add `no view labels, no callout lines, no dimension marks`. If it crops feet, add `full body head to feet, with space above the head and below the shoes`. If the back panel faces the wrong way, say `seen from directly behind, the back of the head centred`.

## 2. Expression sheet (optional)

Only for a lead whose face carries the series. Six to nine heads, same lighting, same wardrobe, no body.

```
Expression sheet for film production. Nine head-and-shoulders panels in a 3x3
grid, one continuous neutral grey backdrop, identical soft studio lighting in
every panel. The SAME person in every panel: <LONG FORM copied exactly>, wearing
<WARDROBE copied exactly>.

Expressions, left to right, top to bottom: neutral; listening; disbelief;
contained anger; fear held back; relief; exhaustion; a forced smile; a decision
being made.

Eyes open, mouth mostly closed, no exaggerated theatrical expressions, no tears,
no teeth bared. Photorealistic, same face and hair in every panel.

A clean white sans-serif label reading MARA printed in the lower left corner.
Avoid: different faces, different hair, different clothing, extra people,
captions, watermark.
```

Expression sheets are references for the actor-director, not usually attached to video generations. Use them to tune the keyframes.

## 3. Location plate

One plate per location. **No people at all** - the plate is spatial reference, not a scene. Wide lens, level horizon, straight-on composition: it exists to teach the model the room, not to look cinematic.

Compose the plate from the angle of the scene's **most important wide shot**. Many video models treat a plate as a camera view and return to its composition even when the text asks for another angle. If the key wide is from across the street, shoot the plate from across the street.

````markdown
## Location plate · ROOFTOP
Save as: `rooftop_plate.png` → token `[img_rooftop]`

```
Photorealistic exterior photograph, absolutely no people in frame.

<LOCATION BLOCK, copied exactly>

Night. Sodium orange light from the single gooseneck lamp above the fire door,
cool blue city glow filling the rest. 24mm lens, eye height, level horizon,
straight-on composition showing the whole roof.

Avoid: people, text, signage, extra furniture, coloured practical lights, lens
flare, watermark, packages, footprints.
```
````

For interiors use `Photorealistic interior photograph`. Add to Avoid anything that must **not** exist in the empty state even though it appears in the story - parcels, blood, furniture moved. The plate is the baseline room; things characters bring in belong in video prompts.

### Reverse-angle plate

If a scene plays a conversation from both sides of the room, generate a second plate from the reverse angle and give it its own token: `[img_rooftop_rev]`. Attach both and map which shots use which (see `scene-prompts.md`, reference map). Without the map, characters leak to the wrong side of the room.

## 4. Prop plate

Only for plated props. Studio grey, one object, hero angle that shows its identifying feature.

````markdown
## Prop plate · THE PARCEL
Save as: `parcel_plate.png` → token `[img_parcel]`

```
Photorealistic reference photograph of a single object, absolutely no people.

A shoebox-sized brown cardboard parcel, clear packing tape across the top, one
corner crushed, a blank white label with no writing anywhere.

Plain neutral grey seamless studio backdrop, soft even studio lighting.
Three-quarter view from the left so the crushed corner and the taped seam are
both visible, 50mm lens, eye height, the whole object in frame with space
around it.

Avoid: hands, people, text, labels with writing, logos, extra objects, dramatic
shadows, watermark.
```
````

## 5. Look-development frames

Before generating a season, spend two or three images on the look. Pick frames that expose the show's risks:

- The lead in the main wardrobe, in the main light, at the main shot size.
- The main location at the hour it is most used.
- The signature scene type - the confrontation, the tender beat, the scare.

Attach a style reference if the creator supplied one, and constrain it: `Use only the palette, contrast, grain and lens character. Do not copy faces, furniture, people or text.`

A look-dev frame is not a character sheet and does not get a token. It is a decision aid. Once approved, distill it into `bible/look.md` as words the video prompts can repeat.

## 6. Image prompt hygiene

- **Order:** asset type → fixed identity → wardrobe/state → framing and layout → light and material → background and exclusions.
- **No empty adjectives.** "Cinematic masterpiece, 8k, award-winning" carries no information. Name the lens, the light source, the material.
- **One state per image.** Do not ask for "open and closed" unless you explicitly declare a two-panel comparison.
- **Text is a liability.** Only request text when the story needs it, and then state the exact words and language.
- **Keep exclusions specific.** `no people` on a plate, `no logos` on a prop. A long generic negative list dilutes the prompt.
- **Do not put filenames or tokens inside the prompt body.**

## 7. Inspect what comes back

Before accepting a sheet:

- [ ] Same face in all three panels; the back view is the same person.
- [ ] Head present in both full-body panels; feet not cropped.
- [ ] Wardrobe matches the card item by item, including colour.
- [ ] Name label present and legible.
- [ ] Background clean and neutral, no pattern.
- [ ] No invented scars, moles, jewellery or text.
- [ ] Body proportions plausible; hands not mangled in the close-up.

Before accepting a plate:

- [ ] No people, no shadows of people.
- [ ] All described entrances visible or plausibly placed.
- [ ] Floor material and light direction match the card.
- [ ] No invented signage, furniture or text.
- [ ] The composition matches the key wide shot's angle.

If an asset fails, fix the asset prompt and regenerate. Do not try to compensate later in the video prompt - the reference wins.

## 8. Save and attach

Save every accepted image into `assets/` using the exact filename in its heading. The video prompt headings name the attachments; the creator attaches them by that name.

If the session can generate images, do it and show the results. If it cannot, hand over the prompt sheet with: *"Generate these first and save each under the filename in its heading. These names are what the video prompts refer to."*
