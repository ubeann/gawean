---
name: design-direction
description: Set a product's design direction before any UI is generated, then measure built screens for drift from it. Writes the brief (who it serves, the category assumption it bets against, its peak and end moments), gives each reference one job, shows an undecided look as one screen drawn in three directions for the owner's pick, locks a token system into DESIGN.md for app, website or desktop, and counts drift in type, spacing, colour and radius, with the primary actions, repeated labels and words on each screen. Use when starting UI from references, when generated screens look generic or off-brand, or when screens stop matching each other. Building and polishing screens is the impeccable skill; a behaviour bug, its edge cases, or how users behave on a flow is ux-behaviour-audit; how the product moves is motion-direction.
---

# Design direction

A model asked for UI with no direction returns the **average** of every app it has seen: clean, consistent and forgettable. Handing it more references does not fix that; past one reference per job, each pulls a different way and the result is a **Frankenstein** whose components stop matching ([video at 5:07](https://www.youtube.com/watch?v=YS7uOXjmJTA&t=307s)). **Direction** is the missing input: a person deciding what the product is, which reference supplies what, and what to cut. This skill writes that direction down as files the generator and `impeccable` both read, then measures the built screens against it.

Everything here serves three outcomes the user can see: the brand survives generation, the product has a point of view, and screen 80 matches screen 1.

## Steps

### 1. Read what exists

Find the platforms (app, website, desktop; one product can have several), any `PRODUCT.md` and `DESIGN.md`, and where the code keeps its tokens (CSS custom properties, a Tailwind theme, a theme file, native style constants). Pick the branch:

- **New:** no UI yet. Run steps 2 to 6 in order.
- **Existing:** UI exists, with or without a `DESIGN.md`. A commented token file in the code (a `Design.swift`, a theme file) is the system already in use. Run step 6 first on two or three core screens to see the system actually in use, then steps 2 to 4 keep what works and settle the rest, then step 6 again.
- **Redesign:** the user wants a new look. Treat the current UI as evidence of what the product does, never as a source of tokens.

Then find who owns the design. When it is someone else's product (an upstream repository you contribute to), the files this skill writes stay in your fork or your notes, and every change to the owner's UI is a proposal.

Done when the platforms, the branch, the owner, and the location of every existing token source are written down.

### 2. Write the brief

Fill every field in `references/brief.md`: who and their job, the surfaces, three adjectives each translated into something visible, three things the product is not, the **bet** against the category's hidden assumption, the peak and end moments of the core flow, the hard moments, and a candidate **signature element** with at most two other standout ingredients. Infer from the product, the code and the conversation; ask the user once for what you cannot infer.

Write the product fields into `PRODUCT.md` and keep the visual fields for `DESIGN.md` in step 4, as `references/brief.md` maps them. Update an existing `PRODUCT.md` in place.

Done when every field has an answer or is marked open, each adjective names a visible consequence, and each "not" names a concrete pattern, not a mood.

### 3. Give each reference one job

Take at most one reference per **job**: type, colour, surfaces and shape. Add one **pattern reference** per core flow, which supplies structure only (what is on the screen and in what order), never its look. A reference with no job is dropped, and "make it look like X" is never an instruction.

Measure every reference that has a URL with `references/inventory.js` and take only the values its job covers; `references/measure.md` has the recipe for URLs, screenshots and native apps. Record a table: reference, job, values taken, and the line "everything else from this reference is ignored".

Done when every reference holds exactly one job and its taken values are written down with the measurement they came from (or "estimated from a screenshot").

### 4. Lock the system

When type, colour, or surfaces and shape has no measured reference, when the owner cannot choose between two references for one job, or when the owner asks to see options, run the round in `references/direction-round.md` first: the brief's peak screen drawn in three directions, and the owner's pick supplies those values.

Start from the platform preset in `references/presets.md`, replace each value a reference's job or the round's pick supplies, and apply the rules in that file's first section. Write `DESIGN.md` in the format `impeccable` reads: YAML frontmatter tokens, then the canonical sections (`references/presets.md` lists them). Put the adjectives and the signature element in Overview, and each "not" from the brief in Do's and Don'ts beside the positive rule that replaces it. Mark the source of every token in a comment: a reference, the round's pick, the preset, or a brief decision.

Then check the tokens themselves (`<skill-dir>` is the folder holding this file):

```sh
python3 <skill-dir>/references/drift.py DESIGN.md --platform <app|web|desktop>
```

Done when `drift.py` reports the token system within budget for every platform the product ships on, every token has a source comment, and each of type, colour, and surfaces and shape came from a reference's measured values, the system already in use, or the owner's pick in a direction round.

### 5. Build the core flow first

Generate or build the core flow before anything else, from `DESIGN.md`, `PRODUCT.md` and that flow's pattern reference only, using the contract in `references/handoff.md`. Build the peak screen, the end screen and the hard-moment states in the same pass. When `impeccable` is installed, hand it the build: it reads both files.

Done when the core flow renders at the platform's check widths with its empty, loading, error and end states, and the generator's deviation list exists (an empty list is fine).

### 6. Measure drift

Inventory each built screen as `references/measure.md` describes for its platform: `inventory.js` on a rendered page at each check width, `native_inventory.py` on the files that draw a native screen. Save each result as JSON and compare them all against the tokens:

```sh
python3 <skill-dir>/references/native_inventory.py <screen files> --tokens <token file> --out screen-<name>.json   # native
python3 <skill-dir>/references/drift.py DESIGN.md screen-*.json --platform <app|web|desktop> --mode <doing|selling>
```

Beside the token counts, each screen's table carries three content counts: primary actions in one screenful, labels that repeat their heading, and words in the densest screenful, checked against the word budget of the screen's mode. Run selling screens and doing screens separately, each with its `--mode`. `references/presets.md` has the budgets and how the word budget is measured from the pattern reference.

On the existing branch with no `DESIGN.md` yet, pass `none` in its place to check the counts against the platform's budgets only.

Put the first screen built and the latest screen side by side in one image and look for what the counts miss: two cards that do not feel like the same product, a second icon style, an accent that moved. For each drift, either snap the value to its nearest token or, when the deviation is deliberate and recurs on three or more screens, promote it to a token and record why.

Render the result in chat as one table per screen (metric, budget, found, status), then the findings, each with element, value, nearest token and fix.

End with the **next-thread brief**, in chat and ready to paste into a new thread: the next job and the skill for it (more screens with `impeccable`, an existing app rebuilt page by page with `ui-slice`, motion with `motion-direction`, art with `brand-art`), the files that hold what was decided (`PRODUCT.md`, `DESIGN.md`, the round galleries), and each finding or decision still open. Give it too when the owner turns to a job for another skill, before starting that job. The next job starts from the brief in a new thread, which reads the files and none of this conversation.

Done when every count is within budget or each excess is a finding with its element and fix, each screen's word count has a budget from a measured reference or is reported as unbudgeted, the side-by-side image has been looked at, and the next-thread brief is in chat.

## Working habits

- Cut before adding. Remove everything from a screen, then add back only what the brief or the task needs ([video at 10:16](https://www.youtube.com/watch?v=doiaMtD80p8&t=616s)).
- Expression belongs on selling surfaces (landing pages, onboarding, the peak and end moments). Doing surfaces (lists, settings, editors) carry the brand through the signature element, the copy voice and precise details, and stay calm everywhere else.
- When the model drifts, tighten the input before adding to it: a clearer brief or one fewer reference fixes more than an extra skill file.
- The source videos are cited by timestamp, not stored as frames. To see one, run the `video-context` skill on the link into a temporary folder.
