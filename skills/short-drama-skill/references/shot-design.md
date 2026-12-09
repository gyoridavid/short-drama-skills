# Shot design

A generation unit is one prompt, one render, 4-30 seconds. Everything else - the episode, the scene, the shot list - exists to decide what goes in that unit.

## 1. Split the episode

Rules, in priority order:

1. **A change of location always starts a new unit**, however short.
2. Within one location longer than 30 seconds, split at a **natural break**: the end of an exchange, a long silence, someone entering or leaving, a time jump.
3. **Never split mid-line or mid-gesture.**
4. If a fragment is under 4 seconds, merge it into the neighbour or lengthen it with a beat that earns its time - never with filler.

Splits follow the story, not arithmetic:

| Episode | Possible split | Wrong |
|---|---|---|
| 30s, one location | 30 | - |
| 30s, two locations | 14 + 16 | 27 + 3 (3 is under the minimum) |
| 60s | 30 + 30 · 20 + 20 + 20 | 25 + 35 (35 is over the maximum) |
| 90s | 30 + 30 + 30 · 18 + 24 + 28 + 20 | 45 + 45 |

Each unit is rendered separately and joined in order. Its internal timecode always starts at 00:00.

## 2. Shot list

One row per shot inside the unit. Seven columns are enough to direct and to write the prompt from.

| Shot | Duration | Size / angle | Movement | Action at frame one | Others / eyeline | Sound |
|---|---|---|---|---|---|---|
| s01 | 2.4 | ECU insert, low | static | her thumb already pressing the buzzer | - | buzzer, off-screen |
| s02 | 3.1 | WIDE from the street | slow push-in | she steps back, looking up | a neighbour soft at the right edge | her line begins at 0.6s |
| s03 | 2.0 | CLOSE, three-quarter, slightly low | handheld | she turns her head toward the intercom | eyes off the left edge | breath |

Rules:

- **No two consecutive shots from the same camera position.** This is the single biggest difference between footage that feels filmed and footage that feels generated.
- **Every shot opens in motion.** "Action at frame one" must be a verb in progress: stepping, turning, reaching, already walking, camera already moving. `stands`, `waits` or `is standing` mean the model will hold still for a beat, and that beat is the stiffness.
- **Movement follows the action.** Travel with a walk, handheld for contact, slow push-in only where a line lands, static only for inserts, tilt with a lifted object.
- **Vary duration.** Inserts 1-1.5s; reaction or action beats 1.5-3s; dialogue shots the length of the line plus 0.3-0.8s; closing or deliberate silence 3-5s. Five shots of five seconds is a slideshow.
- **Vary size.** After two close-ups, give a wide so the audience remembers the room.
- **A shot without the lead is healthy.** A hand, an object, an empty room, another person reacting.
- **Every shot needs a reason to cut to it.** New information, new pressure, a reaction that changes the meaning, a spatial reorientation. If it only repeats, cut it.

Sum the durations and compare with the brief. If it runs over, report it and offer which shot to lose.

## 3. Shot sizes and camera height

| Size | Cut at | Use |
|---|---|---|
| EXTREME CLOSE insert | object or hand fills frame | proof, texture, a decision made by a finger |
| CLOSE | chin or collarbones | a line that lands, a withheld reaction |
| MEDIUM CLOSE | chest | conversation with visible hands |
| MEDIUM | waist | two people in conflict, physical tactics |
| MEDIUM WIDE | knees | blocking, entrances, space between people |
| WIDE | full body and room | orientation, isolation, scale |

| Height | Effect |
|---|---|
| Low | power, threat, a child's view |
| Eye level | neutrality, honesty |
| Slightly low | quiet authority |
| High | vulnerability, surveillance |
| Looking down | judgment, aftermath |

Name the height in every shot line. A model left to choose will default to eye level and the scene flattens.

## 4. The living camera

Eight principles. They are written for video prompts, but decide them here.

1. **Every shot opens in motion.** Someone already mid-step, mid-turn, mid-reach, or the camera already travelling. No shot starts from a pose.
2. **Camera movement follows the action.** One movement type for the whole scene is the signature of a generated slideshow.
3. **Shots are short and unequal.**
4. **Each shot line names size, framing, side, height and movement.** `CLOSE, cut at the collarbones, three-quarter, slightly low, slow push-in`.
5. **Other people in frame are written softly with their position**, so the room has layers: `Nia soft beside the tank; Dev soft a step behind her`.
6. **Eyelines go to the frame edge, never into the lens.** `his eyes on Mara off the left edge`.
7. **Every character has a goal and a quality.** `Dev is out to get the door open before the inspector arrives, with impatience.`
8. **Dialogue has its own time window** inside the shot, and the words live in `LINES`.

## 5. Blocking map

Before writing shots, draw the room in words from the first camera position:

- Who is where, using `screen left` / `screen right` and `near` / `middle` / `far`.
- Where the doors, windows and hero objects sit.
- Where the camera starts.

```
In frame only: Mara, Dev, the parcel. The fire door far left, the water tank
middle right, the parapet near, the city beyond. Mara near the parapet; Dev
middle, between her and the door; the parcel on the ground between them.
```

This map goes into `MOVEMENT NOTE` and keeps people from swapping sides between cuts. If a shot moves to the opposite side of the room, the map is rewritten from that camera's view - and if the scene uses two location plates, every shot gets a location tag.

## 6. Risky shots

AI video is not equally strong at multi-shot units. These factors create spatial plot holes. They stack: two or three in one generation make each other worse.

| Factor | What happens | If you keep it | Safer alternative |
|---|---|---|---|
| Same place from both sides of a door in one generation | character leaks to the other side; camera ends up on the wrong side | reference map + location tags + positions in CONTINUITY | one side per generation |
| Shot through a gap, glass, window or keyhole | a face or head appears; glass turns transparent; door opens | describe only what is visible, with no words about people | a normal interior shot, or an insert of an object |
| An angle the plate does not show (reverse, inside-out) | reverts to plate composition, or camera set on the wrong side | state camera position and what is behind the character, once | an angle close to the plate; or generate a reverse plate |
| Absence of an object that must read (a clean patch, a missing item) | rendered as an object - a slab, a mat, a patch | flat surface, `not an object`, no contrast words | carry the beat through an object that exists or a reaction |
| A prop that must survive a cut (parked car, parcel, open gate) | disappears, duplicates, moves | one CONTINUITY bullet per object, max three | reduce objects; let unimportant ones leave frame |
| A no-face close-up (hands, object) next to dialogue | model inserts an off-screen line | line count and placement in LANGUAGE - not guaranteed | show the speaker's face in the shot where they speak |
| Many shots in one generation | every factor multiplies; last shot is shortened | consistent per-shot and per-line windows | a two-person room scene is strong at 6-10 short shots; a scene with spatial factors wants fewer |

After the shot list is built, mark the shots that contain these factors in `scenes.md` under **Risky shots**. Report them together with the approval request: which shot, which factor, which alternative. The creator decides. Do not quietly replace a shot, and do not refuse to write it.

A two-person conversation in one room contains almost none of these factors. A stakeout through a doorway, a vehicle arriving and leaving, or an object left behind contains many.

## 7. A worked unit

Episode beat: Mara confronts Dev on the roof about the parcel.

| Shot | Dur | Size / angle | Move | Opens on | Others / eyeline | Sound (unit time) |
|---|---|---|---|---|---|---|
| s01 | 1.6 | ECU insert, low beside the parcel | static | her boot already nudging the crushed corner | - | wind, tape crackle |
| s02 | 3.4 | MEDIUM, from the fire door, eye level | travelling back ahead of her | she walks away from the door toward him | Dev soft far right | her line 2.4-4.8 |
| s03 | 2.2 | CLOSE, three-quarter, slightly low | slow push-in | Mara's head turns from the parcel toward him | eyes off the left edge | her breath |
| s04 | 3.0 | MEDIUM, over her shoulder, handheld | handheld | he steps in, closing the distance | her shoulder soft near right | his line 7.6-10.0 |
| s05 | 2.8 | CLOSE, from the front, eye level | static | she lifts the parcel between them | eyes on him off the right edge | her line 10.5-12.8 |

Total 13.0s. Note that no two consecutive shots share a position, every shot opens on a verb, the sizes alternate, and the durations are uneven. That is the shape of something that will feel cut rather than generated.

## 8. Scene table for `scenes.md`

Start the file with a table so the episode can be checked at a glance:

| Unit | Script scenes | Location | Cast | Purpose | Duration |
|---|---|---|---|---|---|
| U01 | SC01-SC02 | Stairwell | Mara | Establish the dead door and her rule | 14.0 |
| U02 | SC03 | Rooftop | Mara, Dev | The parcel changes hands | 13.0 |

Then one section per unit with the shot table, the blocking map, the props in play, and the risk flags. `video-prompts.md` is written from these sections; nothing new should be invented there.

## 9. Reveal and concealment

Every shot decides what the audience knows. Decide it on purpose.

- **Write down who knows what** for each unit: the audience, the lead, the antagonist. Dramatic irony (the audience knows, a character does not) is the engine of most microdrama; protect it with framing, not dialogue.
- **Conceal with the frame, not with darkness or blur.** Put the hidden thing behind a shoulder, off the frame edge, or in a reflection the character cannot see. Generators fill darkness with invention.
- **Reveal in two shots.** Reaction then object makes the audience lean in ("what did she see?"); object then reaction makes them watch the character find out what they already know. Choose by who should be ahead.
- **One reveal per unit.** Two reveals in one generation flatten each other; split the unit.
- **Never reveal through readable text.** A letter, a phone screen, a document: show the object, the reaction and a spoken line or sound; put any necessary words in an edit overlay.
- **Hold the reveal long enough to read** - a reaction needs 1.5-2.5 seconds after the trigger; cut on the decision, not before it.

## 10. Fights and physical contact

Contact is where generators fail most. Plan fights as exchanges, not as choreography.

1. **Write the fight as rounds**: who attacks, how the other answers, what changes (a weapon lost, a position taken, a choice forced). Every round changes something, or cut it.
2. **One round per shot, in the shortest duration that holds it.** Probes found that a round given six seconds was stretched with a pause in the middle; at four seconds it played through in about three. If a round fits one generation, play it whole; give separate shots only to the disarm, the decisive blow, and the reaction that changes the next move.
3. **Misses, blocks and hits on the environment**: a stable side angle that shows the path. **Hits on a body**: move behind the striker's shoulder on the same side of the line, let the foreground hide the contact point, and let the receiver's reaction (moving with the force) sell it. Do not cross the line to hide contact.
4. **Several attackers**: each has a fixed position around the lead; only one attacks per round; after the lead turns, re-establish the positions. Waiting attackers stand visibly in frame from the first frame rather than entering later (late entrants changed clothes in probes).
5. **Vertical frames**: stage attacks along depth or a diagonal, not across a narrow width.
6. **Timing is made in the edit.** Generated fights start and end with dead seconds and pause after dodges. Ask for a three-shot structure (wind-up medium / impact close / aftermath medium) in one unit if the model supports multi-shot, then cut the impact to about 0.4s, cut mid-action to the other person, and remove pauses after dodges.
7. Flag every contact shot as risky with a fallback (the sound of the blow over the reaction; the aftermath only).
