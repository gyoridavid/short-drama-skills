# Generating the media

Prompts are free; renders cost credits. This file covers how prompts become images, clips, voices and music through the session's generation tools (the Higgsfield MCP by default): the confirmation gate, how to brief each kind of model, and how to keep the takes in order.

## 1. Generation runs through the session's tools

All generation happens inside the agent session, through MCP tools - by default the **Higgsfield MCP**, which covers images, video, character identity (Soul), and audio (text-to-speech, voice cloning, voice change, dubbing), and bills credits per generation. No API keys or adapter scripts are involved; the skill's job is to decide *what* to generate, hand the tool the exact prompt and references, and file what comes back.

**Connect it once** (Claude Code):

```bash
claude mcp add --transport http higgsfield https://mcp.higgsfield.ai/mcp
```

then run `/mcp` in Claude Code and sign in with the Higgsfield account. Check the connector page (higgsfield.ai/mcp) if the address has changed.

**Discover, don't guess.** Tool names and parameters change between versions. At the start of a generation stage, list the available Higgsfield tools (search the tool list for "higgsfield"), read their parameter descriptions, and note in `series.md` under Generators which tool and model you use for images, video, voice and music. If a capability is missing (for example music), say so and offer another route (another MCP the creator has, or a handover of the prompt).

| Need | Look for a tool that | Notes |
|---|---|---|
| Sheets, plates, keyframes | generates an image from text plus reference images | Choose the model with the creator; keep one image model per season |
| Clips | generates video from text, a start frame, and/or reference images | Check duration range, references allowed, start modes (§3) |
| Character identity | creates a reusable character (Soul) from images | Optional extra lock: train it from the approved sheet; the sheet and the text lock stay in place |
| Dialogue (dub route), VO | text-to-speech with a chosen or cloned voice | Record the voice id in `VOICE ID` |
| Voice consistency | voice cloning / voice change | Only with the voice owner's consent |
| Translated versions | dubbing | See `release.md` |
| Cost | reports the credit balance / cost | Use it for every preview |

If no generation tool is connected, hand over the prompt files and the order of use, and say clearly that nothing was generated.

## 2. The confirmation gate (`produce.py`)

Every generation costs credits, so nothing is generated until the creator has seen what, how many, on which model, at what cost - and typed a confirmation phrase. `produce.py` holds that line and keeps the files in order; the MCP tool does the generating.

```bash
S=<skill>/scripts
python3 $S/produce.py plan --episode ep01 --kind refs --model "<image model>"           # sheets, plates
python3 $S/produce.py plan --episode ep01 --kind keyframes --model "<image model>"      # opening frames
python3 $S/produce.py plan --episode ep01 --kind video --model "<video model>" --params '{"ratio":"9:16"}' [--with-keyframe]
python3 $S/produce.py plan --episode ep01 --kind tts --model "<voice model>"            # dub route only
python3 $S/produce.py plan --episode ep01 --kind music --model "<music model>"         # cues in ep01/audio.md

python3 $S/produce.py prepare --jobs ep01/jobs/ep01-ref-*.json   # validates, fingerprints, prints the preview
```

Then:

1. **Price it.** Check the credit balance and the per-generation cost with the generation tool, and add both to the preview (jobs × cost, plus a re-roll allowance - see §6).
2. **Show the preview** and wait. The creator replies with the printed phrase, e.g. `CONFIRM 4c1e9a2b 7f3d10`. Never type it for them, and never treat "sounds good" as the phrase.
3. **Confirm**: `produce.py confirm --batch 4c1e9a2b --confirmation "CONFIRM 4c1e9a2b 7f3d10"`.
4. **One job at a time**:

```bash
python3 $S/produce.py next --batch 4c1e9a2b          # prompt, references (absolute paths), parameters, target file
# call the MCP tool with exactly that prompt and those references, in that order
python3 $S/produce.py record --batch 4c1e9a2b --job ep01-ref-mara_sheet \
    --file <downloaded file or https URL from the tool> --job-ref <generation id> --credits <cost>
```

5. **Inspect the output** (`qa-and-repair.md` §3; view images and contact sheets) and write the verdict in `takes.md` before calling `next` again.

What the gate guarantees:

- **Nothing is released unconfirmed.** `next` refuses a batch without the exact phrase. The phrase is bound to a fingerprint of every job: its prompt text, parameters, model and the bytes of every reference image.
- **Nothing changes after confirmation.** Edit a prompt, swap a sheet or change a parameter after confirming and `next`/`record` stop with "changed after confirmation". The creator approved *that* spend, not a different one.
- **One confirmation, one generation per job.** A second take of a recorded job needs its own preview and confirmation (`prepare` the job again). Re-rolls are spend.
- **Nothing is overwritten.** A second take of `s01_rooftop.mp4` is saved as `s01_rooftop_t2.mp4`. Choose takes in `edit.json`.
- **Outputs are filed under the planned names.** `record` copies a local file or downloads an https URL, and converts the container if needed (webp → png, wav → mp3) so tokens and filenames keep matching.
- **Every attempt is logged** in `.short-drama/production/runs.jsonl` and the takes table beside the output (`ep01/takes.md`, `assets/takes.md`). A refused or failed generation the service accepted is recorded with `--failed "reason"` and counts as **spent**; add `--not-submitted` only if the service never accepted it.
- `skip` marks a confirmed job you decided not to generate; `status` shows each batch; `audit` lists confirmed jobs never recorded (check the tool's generation history before generating them again - they may already exist and be paid for), missing or edited outputs, and spent attempts.

Order matters: references first, inspected and approved; keyframes next; video last. `prepare` refuses a video job whose sheet or plate is not on disk yet.

**Passing references.** Give the tool the reference files in the order `next` lists them; most video tools number references by upload order, and the prompt's `@Image1`-style names (§3) must match that order. If the tool only takes URLs, upload through the tool's own upload function rather than a third-party host.

**Long jobs.** Video generations can take minutes and some tools return a generation id first. Keep the id; if the session is interrupted, fetch the result by that id (or from the tool's history) and `record` it - do not generate again.

## 3. Know the model before writing for it

Write the prompt in the skill's generic form first (`scene-prompts.md`). Then check the target model's limits and adjust only what they force. Never name a model inside the prompt body.

Higgsfield offers several video and image models behind one connector. Pick one video model per season (switching mid-season changes the look and the acting), read its limits from the tool's own description, and use the table below as a starting point for the families it covers. Trial the riskiest unit type of the show (dialogue close-ups, a fight, a crowd) on two candidate models before committing.

| | Seedance 2.0 | Seedance 2.5 | MiniMax H3 | Kling 4.0 | Wan 3.0 | MAGI-2 |
|---|---|---|---|---|---|---|
| Duration | 4-15s | 4-30s | 4-15s | 3-30s | 2-30s | 4-30s |
| Native audio | yes | yes | yes | yes | yes | yes |
| Start modes | text, first, first+last, reference, extend | + edit | text, first, first+last, reference | text, first, first+last, reference, edit | text, first, first+last, reference | text, first, first+last, reference |
| Reference images | up to 9 | up to 30 (Flash 10) | several | up to 10 | up to 10 | up to 10 |
| Reference audio | up to 3, 2-15s, needs an image too | up to 10 | yes (full-reference only) | up to 3 voices | up to 5 | up to 5 |
| First frame + references together | no | no (reference mode only approximates) | no | **yes** | no | no |
| How a reference is named in the prompt | `@Image1` | `@Image1` | `<Picture 1>` | `@Image1` | `image 1` | `reference image 1` |

These figures come from provider documentation and small probes recorded by the drama-skills project in late 2026. Providers change limits often: check the current docs before relying on a number, and record what you used in `series.md` under Generators.

### Start modes are exclusive on most models

A generation starts from text, from a first frame, from a first and last frame, or from references (sheets, plates, voice). On most models these cannot be combined in one call. Choose per unit:

- **Composition must be exact** (a match cut, a matching angle across a cut, a stylised look) → **first frame**. The keyframe carries the faces, so it must be generated from the sheets.
- **Faces, props and voices must hold** across many units → **reference mode** with the sheets, plates and voice. Write in the prompt that the keyframe image (attached as an ordinary reference) "is the opening frame" - it is followed approximately, not pixel-locked.
- **The end pose matters** → first + last frame. The last frame locks the final composition but **not that the action completes** - in probes the end frame matched but the action finished in one of three takes, against three of three with the first frame alone. Default to the first frame only; add a last frame for match cuts between two units, using the same accepted image as the end of one and the start of the next.

On Kling 4.0 with two keyframes from different camera positions, the model hard-cuts mid-clip instead of moving the camera. Use same-position keyframes for one continuous take.

### When there are more references than slots

Keep, in this order: the start frame, the speaking or acting character, the prop that must be recognised, the location, the other characters in frame, any mood image. For close shots keep faces and hand props; for wide staging keep the location and full-body sheets. Replace what you drop with one exact sentence from the bible. Probes found no loss with seven references against three, but props without a plate deformed at hand-offs - attach the prop plate whenever a prop is handled.

### How much one unit can hold

An overloaded shot is not cut short; it is compressed. Six actions written into five seconds all "happen", each in half a second, from the third onward. Signs: a list of verbs joined by "then"; more than one turn of attention per two seconds; dialogue plus a complicated hand action. Fix it in the breakdown: delete, merge, choose one centre of attention, or split the unit.

Prompt length is a guide, not a gate (Seedance recommends under ~1000 English words). Extra words do not get ignored - extra background gets drawn. Cut what the references already carry before cutting locked blocks or dialogue.

### Model habits worth knowing (small samples, re-test on new versions)

- **MiniMax H3**: in first-frame mode, a turn often goes the opposite way from the prompt; speech starts 1.3-2.4s late, so leave room at the head; a two-syllable name shouted alone is unstable. Voices drift between units unless a reference audio is bound.
- **Seedance 2.5 reference multi-shot**: the opening is not pixel-locked, cuts land slightly early, a line's tail can leak into the next shot, and a pure reaction shot can freeze. Render the key reaction and hard-joint shots singly.
- **Phone notifications** are often drawn as on-screen overlays. Keep screens angled away and add the message in the edit (`overlays` in `edit.json`).

## 4. Single take, multi-shot, extend

- **One prompt, several shots** (the default in `scene-prompts.md`) works on models with native multi-shot. Keep shot windows contiguous and ending at the unit duration; trim to the real cuts in the edit.
- **One take per shot** for models that only make continuous takes: render each `SHOT` with the same blocks and one shot line; keep `LANGUAGE` and `CHARACTERS` identical so voice and face carry over.
- **Extend** only when the next unit is the same continuous action: give the previous accepted clip (and its last frame) to the model's extend mode. To add a beat *before* an existing clip, use first + last frame with the clip's first frame as the end.

Pull the frames you need from accepted clips, never from rejected ones:

```bash
ffmpeg -sseof -0.05 -i ep01/clips/s01_rooftop.mp4 -frames:v 1 -update 1 ep01/frames/s01_rooftop_last.png
ffmpeg -i ep01/clips/s02_stairwell.mp4 -frames:v 1 ep01/frames/s02_stairwell_first.png
```

## 5. Space stays one room

Rooms drift when each keyframe redraws the room from text. Keep space anchored to images:

1. Generate one **wide master view** of each location. Derive other views from it (the reverse angle usually suffices - most scenes need two viewing directions on the same side of the action). Compare each against the master; mirror only if nothing readable is in frame.
2. Every keyframe of a scene takes its space **from one plate only**, not from the previous keyframe plus text.
3. Write distance as bodies: "one arm's length from the counter", "two steps inside the door" - not just "left of".
4. Lay the accepted first and last frames of the episode side by side in order (a contact sheet) to check the room before assembly.

## 6. Takes and verdicts

Every output gets a verdict in `takes.md` once watched: `keep`, `reject (reason)` or `pickup (what)`. Reasons use the symptom names in `qa-and-repair.md` ("face drift", "door moved", "line paraphrased"). Two rejects for the same reason means the prompt or the model is the problem, not luck - go to the repair loop instead of re-rolling.

Budget re-rolls before starting: a 60-second episode of four units typically needs six to ten video generations, and the dialogue-heavy units fail most. Say so when showing the cost preview.
