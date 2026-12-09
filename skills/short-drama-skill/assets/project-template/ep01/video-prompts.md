# Video prompts — EP01

<!-- Stage 6 output. One heading + one keyframe block + one video block per
     generation unit. Eleven fixed sections plus optional CONTINUITY.
     Headings, filenames and notes stay outside the code fences. -->

Render one scene per generation, at the duration in its heading. Attach the files named in the heading as image references, then set the ratio and duration in the generator before rendering.

## Scene 1 · <LOCATION> · <00.0>s
Attach: `<name>_sheet.png`, `<location>_plate.png`

**Keyframe**
```
<first-frame prompt: framing, space, people, frozen detail, light, exclusions>
```

**Video**
```
VIDEO STYLE & FORMAT
<duration, one continuous moment NOT a montage, tempo, acting style, look, what it is not>

LANGUAGE
<language, register, speak exactly as written, only quoted words spoken,
speech counts and windows, numbers as words, no subtitles, names not spoken>

OPTICS
<base lens, aperture, depth of field, lens per shot size, framing, grain>

CAMERA
<every shot opens in motion; list of positions; never two consecutive shots from
the same position; movement map; eyelines to the edge>

LIGHTING
<People and set are lit only by this place's named sources: source, direction,
colour temperature, contrast, one accent>

CRITICAL
<exact number of characters; same face/wardrobe; no morphing; lip-sync; screens away from camera>

CHARACTERS (from reference images)
<SHORT FORM copied from cast.md, one line per character>

LOCATION (from references)
<location block copied verbatim, then props with tokens>

CONTINUITY
<only if multiple location plates or props that must survive a cut; max three bullets>

AUDIO
<two or three steady ambience sources, dialogue texture, silence - no music, no story sounds>
Sound: only the spoken lines and the natural sound of this place. No music, no instruments, no singing, no phone sounds, no added sound effects.

MOVEMENT NOTE
In frame only: <people and spatial map>
Opening: <state at zero; at least one already moving>
<NAME> is out to <goal>, with <quality>.
Pace: <tempo>; every shot opens in motion, a beat only where a line lands.

SHOT BREAKDOWN

SCENE [00:00-00:00.0] LOCATION - one continuous <event>, cut between positions:

SHOT 1 (0.0-0.0s) · <SIZE>, <framing>, <height>, <movement> · <action in progress>.

LINES
S1 (0.0-0.0s) <SPEAKER> to <LISTENER>, <voice card>: "<line>"

No speech in S<n>.

The clip ends on <movement> - no freeze frame, no fade to black.
```
