# The identity pack

Everything a later image is generated from and scored against, versioned in one folder.

## Folder

```
art/<name>/
  README.md     the art bible, targets, credit balances, the budget, decisions
  character.md  a mascot's character brief, written by character-design
  pack.json     machine-readable identity (below)
  seed/         what the owner made or picked
  hero/         the approved hero, one file per version (hero-v1.png, hero-v2.png)
  sheet/        turnaround and expressions (mascot), siblings (set)
  face-kit.png  a mascot's eye and mouth shapes, kept out of sheet/: not a pose to score against the hero
  raw/          vendor downloads, untouched
  out/          cleaned, shippable files
  log.jsonl     one line per generation call
  drift.png     the latest contact sheet
  rig/          parts and state poses, for a mascot that will move (below)
  rivals/       the category's icons, for an icon's lineup (below)
  handover.md   the file table and rules, with handover.png the sheet (below)
```

## pack.json

```json
{
  "name": "oliver",
  "version": 1,
  "family": "mascot",
  "character": "character.md",
  "hero": "hero/hero-v1.png",
  "sheet": ["sheet/front.png", "sheet/three-quarter.png", "sheet/side.png", "sheet/back.png",
            "sheet/happy.png", "sheet/thinking.png"],
  "identity_text": "A small round snow monster, body 1.2 heads tall, white fur with pale blue #cfe3f7 shading, two short rounded horns, large black oval eyes set wide, no mouth, stubby arms, no feet visible. Flat vector with soft cel shading, no outlines, light from the upper left.",
  "prompt_suffix": "",
  "palette": {
    "dominant": ["#ffffff", "#cfe3f7"],
    "secondary": ["#6d3df5"],
    "accent": ["#ffb020"],
    "neutral": ["#111111"]
  },
  "styles": {"recraft": {"style_id": "<uuid>", "model": "recraftv4_1_raster"}},
  "soul_id": null,
  "checks": {"shape_min": 0.75},
  "benchmark": [
    {"ref": "x-<author>-<id>", "url": "https://x.com/<author>/status/<id>", "bar": "icon finish: two or three tones per shape, no outline"},
    {"ref": "pinterest-<id>", "url": "https://www.pinterest.com/pin/<id>/", "bar": "scene light: one warm source"},
    {"ref": "x-<author>-<id>", "url": "https://x.com/<author>/status/<id>", "bar": "character sheet: poses that overlap at new angles"}
  ],
  "targets": {"source": ["raw/*.png"], "image": ["out/icon-1024.png"], "layout": ["out/layouts/*.png"]}
}
```

- `family` is `mascot`, `set`, `scene` or `icon`. Mascot and icon packs get the silhouette check.
- `character` is the mascot's character brief. `check.py --pack` fails a mascot pack without one, or with one whose first line is not `Status: approved`.
- `palette` roles are `dominant`, `secondary`, `accent`, `neutral`; values are `#RRGGBB`.
- `checks` overrides any default threshold in `check.py` (its source lists them). Loosen one only with a reason in the README.
- `styles` holds one entry per vendor model: a Recraft style ID works only with the model it was created for.
- `benchmark` is the art bible's field 13 as data: three to five pieces, each with `ref` (its folder in the moodboard library), `url` and `bar`. `check.py --pack` fails a pack without one, so it exists before any target is generated.
- `targets` lists every shipped file by kind, as globs relative to the pack (`../../assets/...` reaches outside it): `source` ships only inside a layout, `image` ships as it is, `layout` is composed. `check.py --handover` reads it; its docstring says which verdicts each kind needs.

`review.json` beside the pack holds the verdicts: `check.py --record`, `compose_check.py --record` and `art-critique`'s `record` each write theirs, pinned to the file's hash. Commit it with the art.

A **derived** file is a cut of one reviewed master: a resize, crop, pad, mask or format change, with no pixel redrawn or recoloured (an icon's size set, a trimmed cut-out, a store icon). It takes its verdicts from the master, for as long as neither file changes:

```sh
python3 <skill-dir>/references/check.py --derived art/<name>/review.json --from art/<name>/out/icon/icon-1024.png art/<name>/out/icon/sizes/*.png
```

A dark or tinted version, a recolour, a drawing simplified for small sizes and a vector traced from the master are new images: each is reviewed as itself. Run the command again after every export, since a re-cut file has a new hash.

## Mascot

1. **Hero**: one front-facing, full-body image in a neutral pose on a plain light background, made from the seed. Before the owner approves it, show it in two of the places it will live, at their real size (the app icon at 29 px, an empty state on the product's background): a character drawn for a white artboard over-details and blurs where it is used. The owner approves it before anything else is generated.
2. **Identity text**: 30 to 90 words naming body shape, proportions, colours in hex, eyes, the one memorable feature, and the rendering and light. The character brief's Locked rows supply everything but the rendering and light, numbers included. Paste it into every prompt **verbatim**; a reworded description slowly changes the character. Describe what the character has, completely: "its face is only two small black ovals" holds where "no mouth" does not. In the toolbox comparison, two of four models added a smile to a "no mouth" mascot as soon as the prompt asked for a happy expression.
3. **Turnaround**: front, three-quarter, side, back, same scale, same plain background, flat even light, generated from the hero. A sheet whose panels disagree teaches the disagreement to every later image, so score each panel against the hero before keeping it.
4. **Expressions**: one per row of the character brief's Moments field, generated from the front panel, with the body in the state the brief's body mechanic gives that moment. A mascot with no brief yet falls back to the product's states: neutral, happy (success), thinking (loading), surprised, sorry (error), working (empty state). Give each its **emanata**, the marks drawn around the character (motion lines, sparkles, a steam puff, a sweat drop): at icon and notification sizes the face is a few pixels and the marks carry the emotion. Fix their line weight and colour in the identity text so every expression draws them the same way.
5. **Face kit**: the eye and mouth shapes the expressions are built from, drawn once (open, closed, happy arcs, wide, the mouths the states need; none for a mouthless mascot) and saved as `face-kit.png`, outside `sheet/`. A new expression combines shapes from the kit, which is what keeps a large expression set reading as one face.
6. **Base construction**: when several mascots form a family, they share the eye and face design, the line and the rendering, and differ in silhouette and colour.
7. **One character, many costumes**: a single hero dressed per job, each costume generated from the hero alone with the costume, its pose and a kit expression as the one change, under the rules in the art bible's Costumes and casts. In this repo's cast, 9 of 9 costumes held identity on the first call (`gpt_image_2_medium` through Recraft's `image_edit`).

Ask for one figure per image; a sheet given as a reference is copied as a layout unless the prompt says the sheet is for identity only.

## Rig pack

For a mascot that `motion-direction` will animate, in Rive or in code. A runtime moves parts, and one flat image has none: a mascot rigged from a single generated image moved clunkily until the same character was generated in more poses ([video at 8:30](https://www.youtube.com/watch?v=Hrcq00y9EhU&t=510s)).

1. **States first.** Take the state list from the motion beat sheet's state table (rest, wave, celebrate, sorry). Every state needs a pose; rest is the hero's pose.
2. **Poses as style frames.** Generate one still per state from the front panel, one change per call (the pose), and score each against the hero like any sheet panel. These are the frames the owner approves before any motion, and the targets the animation lands on.
3. **Parts.** Split the rest pose into the layers the states move: body, head, each eye open and closed, each mouth shape the states need (none for a mouthless mascot), each limb, each prop. Flat vector art: `vectorize_image` on Recraft, then group the paths by part and name each group. Raster or soft 3D art: cut each part's mask from the approved pose and fill the hole behind it with `erase_region` or `inpaint_image`, so the part can move without exposing a gap. Generate a missing part (closed eyes, a raised arm) from the hero with the part as the one change.
4. **Pivots and order.** For each part, record its pivot (where it rotates from: a shoulder, the neck, the base) in rest-pose pixels, and the drawing order from back to front.

```
rig/
  parts.svg       or parts/<part>.png at the rest pose's size and position
  poses/<state>.png
  rig.md          | Part | File or group | Pivot (x, y) | Order | Moves in states |
```

Done when the parts, stacked in order at their positions, reproduce the rest pose (lay them over the hero and compare), and every state in the beat sheet has an approved pose.

## Set and scene

1. **Hero**: the first image the owner approves, chosen from the thumbnail round or generated from the seed.
2. **Siblings**: two more images with different subjects in the same bible, approved by the owner. Hero plus siblings define the style.
3. **Custom style**: on Recraft, create the style from the hero and the siblings, your own approved images. A style built from someone else's crops keeps their identity.
4. **Prompt suffix**: one shared ending with rendering, light, palette hex and composition, appended to every prompt unchanged. The subject varies; the suffix never does.

## Icon

An app icon wins on appeal and clarity, so a character beats an abstract mark ([post](https://x.com/Kubai087/status/2116744536034824457)):

- The **character carries the personality, the canvas or an accessory carries the function**: the mascot holds the product's object, or the background shows it.
- **Few details** on the subject, so it reads at 29 px.
- **Contrast as high as the palette allows**; add an outline and a drop shadow when the subject does not separate from the background.
- **Peek crop**: tilt the subject and let it enter from an edge so only part shows. The eye goes to the face, and small flaws fall outside the frame.
- **A face, not a body**: the silhouette fills 65 to 80% of the tile and crops through the bottom edge, unless the shape is closed (a star, a flame). The eyes look off-centre; a straight stare reads as the generic default ([post](https://x.com/ktnr23/status/2118102254360182971)).

The category's icons are in `art/<name>/rivals/`, collected for the character brief (`character-design` step 1 has the search command), with what the category is crowded with written in the README: one shared colour, the same symbol, the same gradient. The icon claims what none of them holds.

Generate at 1024 on the mascot pack's hero and sheet, then `postprocess.py export --icon` writes every size and the favicon. Then hide it among the rivals at home-screen sizes on light and dark grounds:

```sh
python3 <skill-dir>/references/check.py --lineup art/<name>/lineup.png art/<name>/out/icon/icon-1024.png art/<name>/rivals/*
```

Two tests on `lineup.png`, which mixes the icon into a different place in every block:

- **Ownable**: open it cold. The eye lands on the icon in each block, and it could not swap places with a rival without anyone noticing.
- **Recall**: show the owner, or three other people, the icon alone for five seconds, then the lineup without the key. They find it in every block; when several pick the same wrong rival, compare the two shapes and change what they share.

Done when both tests pass at 60 and 29 px on both grounds.

## Handover

What the people who use the art read, so they pick the right file without asking. Write `art/<name>/handover.md` and its image `handover.png`:

- **Sheet**: the hero largest, showing the character's primary trait rather than a neutral stance; the other poses smaller, overlapping, each at a new angle; short do and don't notes beside the parts that drift (hands, eye shape); a small lineup for scale ([video at 1:43](https://www.youtube.com/watch?v=qO1DZCi27Xg&t=103s)); the palette as a strip of swatches with hex and role; each state pose with the name of the place it is used (empty state, loading, success), never only the emotion; the face kit for a mascot.
- **In place**: the art in two or three of its real placements, at their sizes (an icon on a home screen, an empty state in the product, a social card).
- **Files**: one row per file in `out/`, named by where it goes (`icon-1024.png` for the store, `favicon.ico` for the site, `empty-state@2x.webp`), with its size and format, and what goes to a printer and how it is checked first (a physical proof before a run).
- **Rules**: the identity text, and what the art never does (the features it rules out).

Done when every file in `out/` has a row, and every state pose on the sheet names its placement.
