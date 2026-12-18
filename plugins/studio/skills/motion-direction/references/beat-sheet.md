# Beat sheets

## The build contract

What the builder receives, whether it is you, a subagent, `impeccable`, the Rive CLI or `hyperframes`: the beat sheet, the tokens, the runtime from step 4, and the style frames when there is art. Nothing else; another reference at this point pulls the build away from the sheet.

```text
Build <sequence> exactly as the beat sheet says, in <runtime>.
Every duration, delay and easing is a token from <token file>; no literals.
Each beat ends on the end state in its row. Stateful pieces return to rest.
A part in the coupling table moves by its row: its leader's travel times its share, late by its lag.
Implement the interruption and reduced-motion rows as written.
When you deviate on purpose, keep going, and list each deviation:
| Beat | What the sheet says | What you built | Why |
```

## Sequence

```markdown
### <sequence name>

One line: <what the viewer should feel or understand, in one sentence>
Surface and mode: <surface>, <persuade|operate>
Trigger: <first paint | route change | click on X | element enters viewport | state change>
Total: <ms until the user can act> / <ms until everything rests>

| # | Start | Duration | Element | From → to | Technique | Easing | Sound |
|---|---|---|---|---|---|---|---|
| 1 | 0 | --duration-reveal | hero plate | mask at 0% → 100%, left to right | mask reveal | --easing-reveal | none |
| 2 | --delay-sky | --duration-settle | sky layer | opacity 0, x +2.5rem → 1, 0 | settle | --easing-settle | none |

Interruption: <what happens when the user acts mid-sequence: it jumps to the end state, it retargets, it keeps playing>
Reduced motion: <what is shown instead: the finished state, a cross-fade>
Never moves: <what stays still during this sequence>
```

A **celebration** is the one sequence an operate surface is allowed to make dramatic, so it is usually the focal moment. A 150-day streak in a running app, read from its frames ([post](https://x.com/BThreeAgency/status/2117589935096225911)), as a sheet:

| # | Start | Duration | Element | From → to | Technique | Easing | Sound |
|---|---|---|---|---|---|---|---|
| 1 | 0 | --duration-state | stage | page dims to a dark stage, spotlight on | cross-fade | --easing-standard | none |
| 2 | 0 | --duration-reveal | streak number | 147 → 150, per digit | kinetic type (roll) | --easing-reveal | tick per step |
| 3 | after 2 | --duration-reveal | mascot | runs in from the left, jumps onto a podium | follow path, then spring settle | --easing-spring | pop on landing |
| 4 | with 3's landing | --duration-settle | confetti | burst from the podium, falls out of frame | particles | linear | none |
| 5 | after 4 | --duration-panel | badge sheet | rises from the bottom: date, tier, three badges, one button | slide | --easing-enter | none |

Durations are this skill's token names; the project's own scale decides their values. Interruption: a tap jumps to the end state of row 5. Reduced motion: the stage and the sheet appear together, the number already at 150. Never moves: the button once it lands; the mascot returns to rest on the podium.

Name each technique with one term from `animation-vocabulary` or this list: fade, slide, scale-in, pop, mask reveal, clip reveal, stroke draw, stagger, shared element, layout (FLIP), cross-fade, morph, follow path, parallax, scrub, pin, spring settle, overshoot, particles, shader, flipbook, rig.

## State table

For anything with states: a Rive character, a toggle with a drawn icon, a multi-step form's progress mark.

```markdown
| State | Enters from | Input | Motion | Returns to | Loops |
|---|---|---|---|---|---|
| rest | start, every state | | breathing on its own layer | | yes, pauses off screen |
| wave | rest | trigger `hover` | arm up, two waves, arm down | rest | no |
| celebrate | rest, wave | trigger `streakLanded` | jump, squash on landing, sparkle | rest | no |
| streak | any | number `streakDays` | badge counts up to the value | (layer) | no |
```

Every row except `rest` names `rest` (directly or through another row) in "Returns to". A state that cannot get back to rest is the bug to fix before any motion is built.

## Coupling table

For any piece built from parts that move: a rigged mascot, an icon with parts. A model moves the part it was asked to move and leaves its neighbours where they were. Asked for eyes that track an object, it keeps the head and the glasses still, where a person would turn all three by different amounts ([guide](https://www.agentiquette.dev/animating)). The table writes each relation as numbers, so the builder enforces it and the review measures it.

```markdown
| Leader | Follower | Share of the leader's travel | Lag | Limit | At rest |
|---|---|---|---|---|---|
| look target | pupils | point at it | none | 2 px inside the eye's rim | centred |
| pupils | head | 30%, same direction | --delay-follow | 8° of turn | upright |
| head | glasses | 115%: they sit in front of the face | none | the bridge stays on the nose | seated on the nose |
| head | ears | 100%, then 6° of swing past it | 2 × --delay-follow | 10° | as the hero draws them |
| body | tail | 50%, the opposite way | 2 × --delay-follow | 12° | as the hero draws it |
```

- **Every attached part has a row.** A part that is attached to a leader, or looks with it, names that leader, a share and a lag. A part with no row is rigid to its parent and moves exactly as the parent does.
- **One leader starts each chain**: an input (the look target, the pointer) or a state's own motion. A chain runs one way; no follower leads its own leader.
- **Shares shrink and lags grow down the chain.** The eyes arrive first, the head after them, what the head wears last. Each lag is a delay token from step 3.
- **Limit** is where the follower stops however far its leader goes. **At rest** is its place when the leader is at rest, and the state table's `rest` shows exactly that.
- **Part names come from the rig**: the rows of `rig/rig.md` in `brand-art`'s rig pack, so each row names a file or group the builder can find. A row that needs a part the rig lacks (pupils cut apart from the eyes) sends the art back to `brand-art` before the build.

## Video

A launch video adds three things to the sequence sheet.

**Director's brief.** Film in one line; the references, each with its job; the tools and skills to load; a character bible (every angle, proportion and expression of each character, from `brand-art`); the beat sheet; every line of on-screen text; the gates; the critique loop; the deliverables (sizes, lengths, formats). A brief with this skeleton gave much better results than a one-line prompt ([video at 16:30](https://www.youtube.com/watch?v=747ZnEtsRbg&t=990s)).

**Shot list.**

| Shot | Start | Length | What is on screen | Camera or container move | Transition out | Text on screen |
|---|---|---|---|---|---|---|

**Beat grid.** When there is music, measure it first and write `beats.json` (BPM, beats, downbeats, hits), then put every cut and every entrance on a beat ([video at 14:37](https://www.youtube.com/watch?v=747ZnEtsRbg&t=877s)). Without music, use one tempo for the whole film.

Gates, in order, each approved before the next: style frames as stills, the beat sheet, a 480p draft, the final render ([video at 19:30](https://www.youtube.com/watch?v=J4oygRI6mN0&t=1170s)). Generated footage follows the same order: character sheet, location, the two combined, every shot as a still, then motion ([video at 13:01](https://www.youtube.com/watch?v=J4oygRI6mN0&t=781s)).

## Reading a reference clip's grammar

Take the grammar of the reference, never its content, logos or characters ([video at 11:32](https://www.youtube.com/watch?v=747ZnEtsRbg&t=692s)). Extract frames finely enough to time it:

```sh
INTERVAL=0.5 sh <skill-dir>/../video-context/references/extract.sh <url-or-file> <tmp-dir>
```

For a stretch under five seconds, trim it and extract at `INTERVAL=0.1`. From the frames, write:

| Measure | How to read it from frames |
|---|---|
| Shot length | frames between cuts × interval |
| Entrance duration | frames from first visible to settled × interval |
| Easing personality | where the distance is covered: early (decelerating), evenly (linear), late (accelerating), past and back (overshoot) |
| Transition types | cut, cross-fade, push, mask, shared element, morph |
| How text enters and exits | whole, per line, per word, per letter; from which side |
| Camera and container moves | static, push in, pan, one container that never cuts |
| Texture | grain, blur, light, colour treatment |

Write the readings into the sequence's notes, snap each duration to the nearest token, and drop everything else the clip shows.
