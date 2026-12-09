# Script craft

A short-drama script is not a novel with dialogue. It is a sequence of visible attempts to change something, in a place that constrains them, by people who want incompatible things. If a scene can be removed without changing what anyone can do next, it is not a scene.

## 1. Format

Keep `script.md` readable by a human and parseable by the rest of the pipeline.

```markdown
# EP01 · The Door That Never Opens

## SC01 · INT · STAIRWELL · NIGHT

MARA (29) climbs with a parcel under one arm. The stair light dies at the fourth floor. She keeps climbing.

MARA
Fourth floor. Still me.

[SFX] A door closes somewhere above, soft, deliberate.

## SC02 · INT · FOURTH FLOOR LANDING · CONTINUOUS

The parcel is addressed to this floor. The door is chained from the inside.

MARA
(quiet, to the door)
I know you're in there.

She slides the delivery slip under the door. It comes back, pushed by a finger.

[ON SCREEN] 3 missed calls
```

Conventions:

- `## SC01 · INT/EXT · LOCATION · TIME` - one scene ID, never reused.
- Action in present tense, one or two visible actions per paragraph. Do not hide psychology in action lines; convert it to something an actor can do.
- Dialogue as `NAME` on its own line, then the line. Parentheticals only for delivery that cannot be inferred, never for blocking.
- `[VO]` for inner voice or narration, `[OS]` for a voice from off-screen in the same scene, `[SFX]` for a sound that changes behaviour, `[ON SCREEN]` for text added in the edit (never for a beat the audience must read in the generated frame), `[CONTINUITY]` for a state the next scene must inherit.
- Do not write shot sizes or camera moves here. That belongs in `scenes.md`.

A silent beat gets its own numbered beat in the script, not an empty line. Silence is a move.

## 2. Build a scene in four moves

1. **Want** - what the character is trying to make happen, expressed as a physical action that can start now. Not "she wants respect"; "she makes him repeat the order in front of the crew".
2. **Obstacle** - the other side does not simply say no. They change the subject, offer a trade, take away a resource, attack the source of the proof, make the public cost higher than the private one, or bring in a third person.
3. **Break** - the situation changes because of a choice, a fact, a cost or a piece of leverage. The character cannot continue on the old plan.
4. **Exit** - the scene stops the moment the new state is visible. Late in, early out.

If the obstacle only says "no" and the lead only repeats the request louder, the scene is a placeholder.

## 3. Escalate, don't repeat

Each exchange should move one of four needles: who holds the leverage, what the room knows, what it costs to continue, or who is willing to go further.

A three-round confrontation often looks like:

- **Round 1:** polite pressure against a polite excuse.
- **Round 2:** a concrete proof or cost changes the terms.
- **Round 3:** someone must choose in public and loses something by choosing.

If round 3 has the same terms as round 1, cut rounds 2 and 3.

## 4. Dialogue is a tactic

Before writing a line, know what the speaker is trying to do to the listener, what they are afraid will be seen, what they are holding back, and what they will not say in front of witnesses. Then write the line that achieves the tactic without stating the fear.

The same fact - "the door locks at nine" - becomes a different weapon depending on the speaker:

- Urgency: "You have three minutes."
- Distance: "After nine, the keys aren't my problem."
- Probe: "You think nobody can get in after nine?"
- Threat: "At nine, it won't matter who's inside."
- Protection: "Leave before nine and I never saw you."

### Subtext in three layers

1. **Literal** - what the words say.
2. **Intent** - what the speaker wants the listener to do.
3. **Constraint** - why they cannot say it directly: a witness, a debt, a promise, pride, fear of losing the person.

If there is no constraint, let them say it plainly. Forced mystery is worse than directness.

### Give the audience a visible tell

Do not explain the subtext afterwards. Leave a physical leak: a hand pausing on a coat pocket, a name changed mid-sentence, a form turned face down, a step back toward the door.

## 5. English dialogue rules

- **Lead with the conclusion, then the condition.** English lands the point first: "You're not staying. Not after what you signed." Not "After what you signed, I believe you should not stay."
- **Use "you", not job titles.** Characters do not say "Does the director require anything?" unless the formality is the point. Titles appear when someone is being put in their place or a relationship is being reset.
- **Short lines on vertical.** A line over roughly fourteen words starts to feel like a speech. Break it, or cut it.
- **Not everyone speaks.** In a group of five, two speak. The rest act.
- **Names are rarely said.** People do not use each other's names every line. Use a name when it is a weapon, a plea or a formality shift.
- **Contractions and fragments.** "You coming?" "Not tonight." "Why." Read it aloud; if it sounds like a newsreader, rewrite it.
- **Numbers as words.** "Two thousand eleven", not "2011" - the video model pronounces it correctly and the actor can stress it.
- **One idea per line.** Two clauses can share a line; three become a paragraph.
- **Let people interrupt.** A half-line that gets cut off is more alive than a finished sentence.

### English vs other languages

Write in the target language from the start; do not draft in English and translate. English is subject-verb-object and pronominal. Japanese and Korean are verb-final and rely on honorifics and role terms; forcing English word order into them produces dialogue no native speaker would say.

## 6. Physicalise psychology

| On the nose | Playable |
|---|---|
| She is devastated by the betrayal. | She folds the signed paper into quarters, then keeps folding until it will not fold again. |
| He is losing control of the meeting. | He refills a glass that is already full. |
| She no longer trusts him. | She takes her key off the shared ring and puts it in her pocket. |
| He is guilty. | He answers the question he was not asked. |

Favour verbs that change position, ownership or distance: set down, slide across, pocket, lock, hand back, step between, block the doorway, tear, initial, wipe.

## 7. Setup and payoff

Anything that resolves the ending must appear earlier, unremarked. A key, a scar, a habit, a phrase, a photograph. Plant it in the background of an unrelated beat; do not put a spotlight on it.

The ledger in `series.md` tracks:

| Planted | Detail | Paid | How |
|---|---|---|---|
| EP01 | The chained door opens inward | EP06 | The chain saves her because he cannot push in |

If a payoff has no plant, it is a coincidence. If a plant has no payoff by the finale, cut it or pay it.

## 8. Runtime

Estimate before writing the shot list:

- English dialogue: **2.8-3.2 words per second** at natural pace, including small pauses.
- A visible action beat: **1.5-2.5 seconds**.
- A reaction hold that matters: **1-2 seconds**.
- A scene change: **0.5-1 second** of visual reorientation, usually absorbed by the first shot.

A 75-second episode is roughly **120-170 spoken words plus 8-12 action beats** - less than people expect. If the draft runs long, cut a round of argument, not the payoff.

State the estimate at the end of `script.md`:

```markdown
Estimated runtime: 74 s (dialogue 132 words @ 3.0 w/s + 9 action beats)
```

## 9. Scene surgery

When a scene is not working, diagnose before rewriting lines:

| Problem | Likely cause | Fix |
|---|---|---|
| Scene reads flat | Nobody wants anything visible | Give each side a tactic and a thing to lose in this room |
| Scene is confusing | The audience lacks one fact | Add a physical proof or a witness line, not narration |
| Scene is boring | The outcome is obvious | Change who holds the leverage halfway through |
| Scene is too long | Two scenes wearing one heading | Split at the change of tactic, or cut the weaker half |
| Dialogue sounds written | Characters explain what both already know | Delete the exposition; let a prop or action carry it |
| Audience dislikes the lead | The lead only reacts | Give the lead a plan that costs them something |
| Twist feels unfair | No plant | Re-plant the detail in an earlier, unrelated scene |

## 10. Cliché detector

Scan the draft and rewrite any line that appears in this list or sounds like it.

**Dialogue**
- "You'll never understand!"
- "Who are you, really?"
- "Don't ever come back here."
- "I'm so done with you."
- "Just you wait."
- "You'll regret this."
- "If you only knew..."
- Evil laughter written as "HAHAHA."
- The listener's name in every line.
- A villain explaining the whole plan before acting.

**Description**
- "a tense atmosphere", "a chilling silence"
- "tears streamed down her cheeks"
- "a sharp gaze full of hatred"
- "a faint, meaningful smile"
- "the world seemed to stop"
- "time slowed down"

**Prompt English**
- "cinematic masterpiece", "breathtaking", "stunning", "epic"
- "8k ultra realistic hyper detailed"
- "award-winning photography"
- "dramatic lighting" with no named source

Those words give a model no information. Replace them with a named light source, a lens, a distance, a material.

## 11. Score before submitting

Rate 1-5. Every row at least 4, average at least 4.3. Rewrite what is low; do not ship it with a note.

| Aspect | Question |
|---|---|
| Hook | Is there a concrete reason not to scroll in the first three seconds? |
| Specificity | Is there at least one detail that could not be used in another story? |
| Off-detail | Is there one thing that does not fit and is not explained yet? |
| Dialogue | Read aloud, does it sound like people or like a script? |
| Silence | Is there at least one silent beat with a duration? |
| Setup/payoff | Is something planted early and paid late? |
| Ending | Does it stop on movement rather than a frozen pose? |
| Consistency | Do hook, arc, location and character reasons agree with the premise? |
| No text | Can every important beat be understood without reading? |

The last two are pass/fail, not taste. If either is no, the script is not ready.

## 12. Pilot checklist

- [ ] First frame is already inside the problem.
- [ ] The lead does something competent or costly within 15 seconds.
- [ ] The premise is visible in action, not explained by a narrator.
- [ ] The series' core pleasure appears at least once.
- [ ] The antagonist has a real reason and real power.
- [ ] One question is planted that the season will answer.
- [ ] The last image implies the next episode without a title card.
- [ ] Runtime is within 10% of the brief.
- [ ] No important beat needs on-screen text.
- [ ] A first-time viewer can say who, what they want, and what is in the way.

## 13. When the creator rejects it

Do not patch one line. Return to the three-line premise and find the weak line. Nine times out of ten it is line 2, the off-detail: the draft is flat because every detail makes sense. Add the thing that does not fit, then rewrite the scene that should have been haunted by it.
