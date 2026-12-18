---
name: brand-art
description: Make a product's mascots, illustration sets, scene and background art, and app icons that keep one identity across every image, through Recraft, ElevenLabs or Higgsfield, and compose them into banners and cards. Locks an art bible and an identity pack (the owner's seed, an approved hero, a turnaround, fixed identity text, palette, style IDs) before generating, changes one thing per call, cleans the files (WebP, SVG backgrounds, palette snap, texture, edge, sizes), scores every image for drift against the hero, and checks each composed layout for a lead figure and figure-ground contrast. Use when generating illustrations, a mascot or character, landscapes or backgrounds, or an app icon, when composing a banner, card set or social image from a cast, when AI art looks generic or loses its identity, or to compare image vendors. A mascot's character (role, story, personality, anatomy) is character-design, which runs first; judging finished art cold is art-critique; UI tokens are design-direction; collecting and breaking down references is moodboard; logo marks are ui-ux-pro-max:design; assets cut from an approved mockup are impeccable; animating the art is motion-direction.
---

# Brand art

An image model given a prompt returns the **average**; given someone else's art, it returns that art. Identity comes from three things the model cannot supply: an **original seed** the owner made, an **art bible** that decides shape, line, rendering, light, palette and subjects, and an **identity pack** every later image is generated from and scored against. The approved image is the **hero**. Everything after it is a variation of the hero, one change at a time.

The work lives in the product repo under `art/<name>/`, one folder per asset family. `<skill-dir>` below is the folder holding this file. The scripts need Pillow and numpy: run a script with `uv run` in place of `python3` and uv installs the pinned versions, or `python3 -m pip install pillow numpy`.

A file's size and mode, one crop saved to a file, and a numbered contact sheet come from the `art-critique` skill's `look.py`, never from Pillow code written for the occasion:

```sh
python3 <skill-dir>/../art-critique/references/look.py info <files>
python3 <skill-dir>/../art-critique/references/look.py crop <file> --box <left,top,right,bottom> [--scale 2] --out <scratch>/crop.png
python3 <skill-dir>/../art-critique/references/look.py sheet <files> --out <scratch>/sheet.png [--ground "#1b1420"]
```

## Steps

### 1. Read the direction

Read `DESIGN.md` and `PRODUCT.md` when they exist; the palette and adjectives start there. A product with UI but no `DESIGN.md` runs the `design-direction` skill first, and a product with no `PRODUCT.md` gets its product fields (the users, the bet, the key moments) from that skill's brief before any art. Pick the **family**:

- **mascot**: a character that recurs (empty states, loading, onboarding, the app icon). It is drawn from a **character brief**: without an approved `art/<name>/character.md`, run the `character-design` skill first.
- **set**: spot illustrations or chapter art that must read as one series.
- **scene**: landscapes, hero backgrounds, banners.
- **icon**: an app icon. One that shows a character is a target of that character's mascot pack: the family is mascot, and the icon is built from its hero and sheet.

List every target surface with its size and format (a 1024 app icon, a 1200x630 social card, art printed 34 mm wide). A composed target (a banner, a card set) also names the figures it places; step 8 decides their poses. Check vendor access and credits: `get_user` on the Recraft MCP, `account_get_usage` on the ElevenLabs MCP, `higgsfield account` for Higgsfield. `references/vendors.md` has setup for each. Then write the **budget**: the reserve is every planned image at its final model's rate (the hero, each sheet panel, each expression, each target) plus half as much again for retries, and exploration (the style round, drafts) spends only what is left. Spread the spend across vendors by the credit rules in `references/vendors.md`. Create `art/<name>/` with the folders `references/identity-pack.md` lists.

Done when the family, every target with size and format, each vendor's credit balance and the budget are written in `art/<name>/README.md`, and a mascot's character brief starts with `Status: approved`.

### 2. Write the art bible

Fill every field of `references/art-bible.md` into `art/<name>/README.md`. References arrive from the `moodboard` skill with one job each. A single bare link gets its job here; a batch, or a second link in the same session, goes through moodboard's fetch and breakdown first, so the references are read as one board. A technique flagged as a trend enters as one ingredient, never the whole style.

Field 13 is the **benchmark**: the three to five professional pieces the owner approved as the bar. `art-critique` measures every hero and shipped file against it, so it is fetched through `moodboard` and approved before the hero is drawn.

When the style fields (line, rendering, light, palette, texture) are undecided, when the owner wants to change them, or when a world or scene family needs a style the bible lacks, run the style round in `references/style-round.md` first: the owner's own character drawn in three or four researched directions, identity locked and style varied, and the pick fills those fields. It needs a subject, so it can follow step 3's seed or thumbnail round.

Done when every field has a value, the style fields came from an owner's pick of drawn frames rather than from a reference alone, each adjective names a visible consequence, the palette has dominant, secondary and accent roles in hex, the subject vocabulary names an owned metaphor for every subject the targets need, and the benchmark table has three to five pieces the owner approved, one or more per target kind.

### 3. Get the original seed

A mascot's seed is the anatomy the owner picked for its character brief, already in `art/<name>/seed/`. For the other families, ask the owner once for something they made: a phone photo of a sketch or silhouette, a scanned texture, a doodle, a hand-tuned SVG. With a seed, every generation starts from it. Without one, run a **thumbnail round** (`references/generate.md`, Sketch rounds): four to six images of the silhouette only, as a numbered gallery that ends the turn; the owner's pick plus their notes becomes the seed.

Done when `art/<name>/seed/` holds at least one file the owner made or picked, with a line in the README saying who picked it and what to keep from it.

### 4. Build the identity pack

Follow `references/identity-pack.md` for the family: generate the hero from the seed and the bible, get the owner's approval, then build the sheet (a mascot's turnaround and expressions, or a set's two siblings and its custom style). Build each expression from a formula in `references/expressions.md`. Write `pack.json`, then validate it and score the sheet against the hero:

```sh
python3 <skill-dir>/references/check.py --pack art/<name>/pack.json
python3 <skill-dir>/references/check.py art/<name>/pack.json art/<name>/sheet/* --sheet art/<name>/sheet.png
```

A mascot that will move also gets the rig pack in `references/identity-pack.md`: a pose per state and the rest pose split into parts with pivots.

Done when the owner approved the hero, `check.py --pack` reports 0 errors, and every sheet panel passes against the hero.

### 5. Generate

Generate each target from the pack through the loop in `references/generate.md`: the hero and the closest sheet panel as references, one change per call, the prompt template, a cost quote before any batch, and a log line per call. A target the owner chooses between goes through Draft, rank, pick in that file: the `art-critique` skill ranks the drafts cold before the owner sees a shortlist. `references/vendors.md` says which model handles which operation.

Done when every target has a raw file in `art/<name>/raw/` and a line in `art/<name>/log.jsonl` with prompt, model, references, cost and job ID, and every finished image the owner saw had passed `art-critique` first.

### 6. Clean

```sh
python3 <skill-dir>/references/postprocess.py normalize art/<name>/raw/* --out art/<name>/out/
```

Then, as the bible says: `snap` SVG colours to the palette, lay the owner's `texture` over raster art, cut an `edge`, and `export` each target size or the `--icon` set. Run `postprocess.py --help` for each command's flags.

Done when every file in `art/<name>/out/` opens as its extension says, every SVG has no full-canvas background, and every target exists at its size with no upscale warning.

### 7. Check drift

```sh
python3 <skill-dir>/references/check.py art/<name>/pack.json art/<name>/out/* --sheet art/<name>/drift.png --record art/<name>/review.json
```

Open `drift.png`: the hero first, each image beside it, and a greyscale row underneath for the value test. `check.py` scores identity, not obedience: a near-copy of the hero passes every metric, and a second rendering style or a stock metaphor passes too. So then run the `art-critique` skill on `out/` in a fresh subagent, handing it the files, the bible, the hero and the benchmark as paths. Add one column of your own per image, **change made**: the one change its call asked for is visible. For each finding, keep a copy of the judged file, then regenerate from the hero with the one fix as the change, or `snap` flat art. The fixed files go back to `art-critique` as a re-check: each file as judged and as fixed, with its finding rows. When a deliberate change recurs on three or more images, promote it into the bible and record why.

Render the result in chat: the `check.py` table, the critique's verdict table and findings, each with its fix, then `drift.png`.

Done when every image passes both `check.py` and the critique or has a finding with its fix, and `drift.png` has been looked at.

### 8. Compose

For a target built from several figures or with text (a banner, a card set, a social image), run the layout round in `references/compose.md`: one composition reference, two or three greyscale layouts for the owner, the poses the pick needs, then the build and `references/compose_check.py`. Then run `art-critique` cold on the built layouts, at their real sizes and on their real grounds.

Done when `references/compose.md`'s criterion holds for every composed target and the critique passed each one.

### 9. Hand over

Build the handover sheet and file table in `references/identity-pack.md` (Handover). An icon also passes the lineup tests in that file's Icon section before handover. List every shipped file in `pack.json` `targets`, record each file cut from a reviewed master as derived (that file's `review.json` paragraph has the command and what counts as a cut), then run the gate:

```sh
python3 <skill-dir>/references/check.py --handover art/<name>
```

It fails any target without a current passing verdict in `review.json`: `check.py` for every image, `compose_check.py` for every layout, `art-critique` for everything a viewer sees. A file changed after its review counts as unreviewed. In the cast pilot, rounds 5 to 7 shipped 20 images with no check run at all; the gate makes that a red build.

A gate holds only where it runs on every push. When the product repo has no `.github/workflows/art-gate.yml`, copy `references/art-gate.yml` there and commit it with the art. In one product's icon work the gate ran nowhere: an icon corrected after its critique was approved and pushed four times, and the gate read 126 problems when it was finally run.

When the owner asks to commit or push while the gate is red, lead the reply with its problem count and the open findings. The way through a finding the owner accepts is `waived` with their reason in `review.json`.

End with the **next-thread brief**, in chat and ready to paste into a new thread: the next job and the skill for it, the files that hold what was decided (`art/<name>/README.md`, `pack.json`, `handover.md`), each decision still open, and what is approved and stays as it is. Give it too when the owner turns to a job for another skill, before starting that job. A new job starts from the brief in a new thread: in one product's work six jobs ran in one thread, every model call re-read about 390,000 tokens of it, and the usage limit stopped the icon work part-way.

Done when the Handover section's criterion holds, an icon's lineup tests pass, `check.py --handover` exits 0, the product repo's workflow runs the gate, and the next-thread brief is in chat.

## Working habits

- Restart from the hero, in a fresh call or chat, when two variations in a row drift. A drifted image is evidence, never a new base.
- A new hero is a new pack version: `pack.json` `version` goes up and earlier outputs keep the version they were made with.
- Report the credit balance before and after each round, and the cost of each retry. A round that would cut into the budget's reserve waits for the owner's yes, with the shortfall in credits.
- The owner reads galleries, not descriptions: show images, then one line per choice.
- The owner is the last critic, not the first. Before any gallery of finished images, `art-critique` has read it cold; what reaches the owner is a choice between images that could ship. A sketch round is the one gallery that reaches the owner unreviewed: it asks for a direction, on the draft model.
- Stop fixing by art-critique's rule (`rubric.md`, When to stop): two fix passes per approved image, then each open major goes to the owner to fix, waive or regenerate.
