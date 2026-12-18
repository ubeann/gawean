#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow==13.0.0"]
# ///
"""Sheets a critic reads instead of a downscaled whole image, and the record it leaves.

  critique_sheet.py crops   <img> [<img> ...] --out DIR [--tile 768]
  critique_sheet.py pairs   <img> [<img> ...] --out DIR
  critique_sheet.py tally   VOTES.json --pairs DIR/pairs.json
  critique_sheet.py bench   <img> --refs <ref> [<ref> ...] --out sheet.png
  critique_sheet.py inplace <img> [<img> ...] --width 260 [--width 600] [--ground "#1b1420"] --out sheet.png
  critique_sheet.py zoom    <img> --box eye=310,270,410,330 [--box ...] [--ground "#1b1420"] --out sheet.png
  critique_sheet.py colour  <img> --box frame=120,300,180,340 [--box ...] [--pack art/<name>/pack.json] [--near "#19c7a5"]
  critique_sheet.py recheck <before> <after> [--box feet=300,820,720,1000 ...] [--ground "#1b1420"] --out DIR/<name>.png
  critique_sheet.py record  art/<name>/review.json <file> [<file> ...] --verdict pass|fix|regenerate|waived --note "..."

crops    the whole image at 1024 with a blurred greyscale copy beside it (the value read), and crops
         at full resolution with overlap: a grip on the wrong handle or a smudge on a mouth is a few
         pixels in a whole image read at 1024 and plain in a crop. Prints each crop's pixel box.
pairs    every pair of candidates side by side, in both orders, labelled 1 and 2, with pairs.json.
tally    reads {"pair-01-ab": 1, "pair-01-ba": 2, ...} (1 = left won, 2 = right won, 0 = tie). A pair
         counts only when both orders agree; a pair that flips with the order is a tie, and a judge
         that prefers one side has position bias.
bench    the image beside each benchmark piece at one height, colour over greyscale.
inplace  the image at its real display widths on GitHub's light and dark grounds, or on the
         product's own with --ground. A width of 128 px or less also gets an enlarged copy of the
         same pixels, since a 48 px tile cannot be read off a sheet.
zoom     named places of one image, each enlarged, on one sheet: the closer look at an eye, a hand,
         an edge. A box is name=left,top,right,bottom in the file's pixels.
colour   each box's dominant colour, its distance from the nearest palette colour of a pack (dE,
         CIE76), and the contrast ratio between every two boxes. With --near, the colour of the
         pixels in each box that sit closest to a target, and their distance from it: how far a
         thin mint frame is from the pack's mint, without aiming a box at the frame.
recheck  a fixed file against the file as it was judged: how much changed and where, both whole
         images with the change marked (magenta redrawn, orange a shift of tone), then every named
         place and every changed region enlarged, before beside after. A named place is shown with
         a margin, since a fix can land beside the defect. More than 15% changed is a new drawing:
         judge it in full. --ground matters for a cut-out only.
record   writes a critique verdict per file into review.json, keyed by path relative to the
         review file and pinned to the file's hash, so brand-art's handover gate knows it is current.
Needs Pillow.
"""
import argparse
import hashlib
import itertools
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps
    LANCZOS = getattr(Image, "Resampling", Image).LANCZOS
    NEAREST = getattr(Image, "Resampling", Image).NEAREST
    BOX = getattr(Image, "Resampling", Image).BOX
except ImportError:
    sys.exit("needs Pillow: run this with `uv run`, or python3 -m pip install pillow")

GROUNDS = {"light": (255, 255, 255), "dark": (13, 17, 23)}  # GitHub's page backgrounds


def font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow before 10.1
        return ImageFont.load_default()


def opened(path):
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGBA")
    flat = Image.new("RGB", im.size, "white")
    flat.paste(im, mask=im.getchannel("A"))
    return im, flat


def fit(im, long):
    s = long / max(im.size)
    return im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), LANCZOS)


def label(im, text, size=28):
    out = Image.new("RGB", (im.width, im.height + size + 16), "white")
    out.paste(im, (0, size + 16))
    ImageDraw.Draw(out).text((8, 6), text, fill="black", font=font(size))
    return out


def row(images, gap=16, ground="white"):
    w = sum(i.width for i in images) + gap * (len(images) - 1)
    h = max(i.height for i in images)
    out = Image.new("RGB", (w, h), ground)
    x = 0
    for i in images:
        out.paste(i, (x, 0))
        x += i.width + gap
    return out


def stack(images, gap=16, ground="white"):
    w = max(i.width for i in images)
    h = sum(i.height for i in images) + gap * (len(images) - 1)
    out = Image.new("RGB", (w, h), ground)
    y = 0
    for i in images:
        out.paste(i, (0, y))
        y += i.height + gap
    return out


def rgb_of(hexa):
    h = hexa.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def on_ground(path, ground):
    """The file flattened on a ground colour, so a cut-out is seen where it will sit."""
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGBA")
    flat = Image.new("RGB", im.size, rgb_of(ground))
    flat.paste(im, mask=im.getchannel("A"))
    return flat


def boxes_of(specs, size):
    out = []
    for spec in specs or []:
        name, _, nums = spec.rpartition("=")
        try:
            x0, y0, x1, y1 = (int(float(n)) for n in nums.split(","))
        except ValueError:
            sys.exit(f"--box {spec!r}: write it as name=left,top,right,bottom in pixels")
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(size[0], x1), min(size[1], y1)
        if x1 <= x0 or y1 <= y0:
            sys.exit(f"--box {spec!r} is empty inside a {size[0]}x{size[1]} image")
        out.append((name or f"box{len(out) + 1}", (x0, y0, x1, y1)))
    return out


def enlarged(im, box, cell):
    c = im.crop(box)
    k = cell / max(c.size)
    return c.resize((max(1, round(c.width * k)), max(1, round(c.height * k))), NEAREST if k >= 4 else LANCZOS), k


def cmd_crops(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    written = 0
    paths = list(map(Path, a.images))
    stems = [p.stem for p in paths]
    for p in paths:
        # cards/learn.png and scene/learn.webp both have the stem learn: name by folder when stems repeat
        name = f"{p.parent.name}-{p.stem}" if stems.count(p.stem) > 1 else p.stem
        _, flat = opened(p)
        g = ImageOps.grayscale(flat)
        value = fit(g.filter(ImageFilter.GaussianBlur(max(g.size) * 0.012)), 512).convert("RGB")
        row([fit(flat, 1024), value]).save(out / f"{name}-whole.png")  # the value read rides beside the whole
        written += 1
        tiles = []
        t = a.tile
        if max(flat.size) > t:
            step = round(t * 0.85)
            xs = list(range(0, max(1, flat.width - t), step)) + [max(0, flat.width - t)]
            ys = list(range(0, max(1, flat.height - t), step)) + [max(0, flat.height - t)]
            for r, y in enumerate(sorted(set(ys)), 1):
                for c, x in enumerate(sorted(set(xs)), 1):
                    box = (x, y, min(flat.width, x + t), min(flat.height, y + t))
                    flat.crop(box).save(out / f"{name}-r{r}c{c}.png")
                    tiles.append(f"r{r}c{c}=" + ",".join(map(str, box)))
                    written += 1
        print(f"{p.name}: {flat.width}x{flat.height}" + (", crops " + " ".join(tiles) if tiles else ""))
    print(f"{written} files in {out}: open every one")


def cmd_pairs(a):
    paths = [Path(p) for p in a.images]
    if not 2 <= len(paths) <= 6:
        sys.exit("pairs takes 2 to 6 candidates; screen the rest out on the rubric first")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tiles = {p: fit(opened(p)[1], 900) for p in paths}
    key = {}
    for n, (x, y) in enumerate(itertools.combinations(paths, 2), 1):
        for order, (left, right) in (("ab", (x, y)), ("ba", (y, x))):
            pid = f"pair-{n:02d}-{order}"
            row([label(tiles[left], "1"), label(tiles[right], "2")], gap=40).save(out / f"{pid}.png")
            key[pid] = [str(left), str(right)]
    (out / "pairs.json").write_text(json.dumps(key, indent=1))
    print(f"{len(key)} pair sheets in {out}, key in {out / 'pairs.json'}")
    print("judge each sheet on its own, in a shuffled order; write votes as {\"pair-01-ab\": 1, ...}")


def cmd_tally(a):
    key = json.loads(Path(a.pairs).read_text())
    votes = json.loads(Path(a.votes).read_text())
    missing = sorted(set(key) - set(votes))
    if missing:
        sys.exit(f"no vote for {', '.join(missing)}")
    bad = [f"{k}={votes[k]!r}" for k in sorted(key) if type(votes[k]) is not int or votes[k] not in (0, 1, 2)]
    if bad:
        sys.exit(f"a vote is the number 0, 1 or 2; not {', '.join(bad)}")
    wins, ties, bias = {}, [], {1: 0, 2: 0}
    for pid in sorted(key):
        for f in key[pid]:
            wins.setdefault(f, 0.0)
    for base in sorted({k[:-3] for k in key}):
        ab, ba = votes[f"{base}-ab"], votes[f"{base}-ba"]
        for v in (ab, ba):
            if v in bias:
                bias[v] += 1
        x, y = key[f"{base}-ab"]
        winner_ab = {1: x, 2: y}.get(ab)
        winner_ba = {1: y, 2: x}.get(ba)
        if winner_ab and winner_ab == winner_ba:
            wins[winner_ab] += 1
        else:
            wins[x] += 0.5
            wins[y] += 0.5
            ties.append(f"{Path(x).name} vs {Path(y).name}")
    print("| rank | candidate | wins |")
    print("|---|---|---|")
    for i, (f, w) in enumerate(sorted(wins.items(), key=lambda kv: -kv[1]), 1):
        print(f"| {i} | {Path(f).name} | {w:g} |")
    if ties:
        print("\nties (the verdict flipped with the order, or a 0 vote):")
        for t in ties:
            print(f"- {t}")
    total = bias[1] + bias[2]
    if total and max(bias.values()) / total > 0.7:
        side = "left" if bias[1] > bias[2] else "right"
        print(f"\nposition bias: {max(bias.values())} of {total} votes went to the {side} image; re-judge the ties")


def cmd_bench(a):
    h = 720
    cols = []
    for p, name in [(a.image, "OURS " + Path(a.image).name)] + [(r, Path(r).parent.name or Path(r).name) for r in a.refs]:
        _, flat = opened(p)
        s = h / flat.height
        c = flat.resize((max(1, round(flat.width * s)), h), LANCZOS)
        cols.append(stack([label(c, name[:40]), ImageOps.grayscale(c).convert("RGB")]))
    row(cols, gap=32).save(a.out)
    print(f"bench sheet: {a.out} (ours first, then {len(a.refs)} benchmark pieces)")


def cmd_inplace(a):
    blocks = []
    grounds = {h: rgb_of(h) for h in a.ground} if a.ground else GROUNDS
    for gname, g in grounds.items():
        tiles = []
        for p in a.images:
            im, _ = opened(p)
            for w in a.width:
                s = w / im.width
                t = im.resize((w, max(1, round(im.height * s))), LANCZOS)
                k = min(6, 384 // w) if w <= 128 else 1  # a small tile also shown enlarged, same pixels
                big = t.resize((t.width * k, t.height * k), NEAREST) if k > 1 else None
                cell = Image.new("RGB", (t.width + 48 + (big.width + 24 if big else 0), max(t.height, big.height if big else 0) + 72), g)
                cell.paste(t, (24, 48), t)
                if big:
                    cell.paste(big, (t.width + 48, 48), big)
                ImageDraw.Draw(cell).text((24, 14), f"{Path(p).stem} at {w}px on {gname}",
                                          fill=(140, 140, 140), font=font(18))
                tiles.append(cell)
        blocks.append(row(tiles, gap=0, ground=g))
    stack(blocks, gap=0).save(a.out)
    print(f"in-place sheet: {a.out}")


def cmd_zoom(a):
    flat = on_ground(a.image, a.ground)
    boxes = boxes_of(a.box, flat.size)
    if not boxes:
        sys.exit("zoom needs at least one --box name=left,top,right,bottom")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    files = []
    for n in range(0, len(boxes), 6):  # six places a sheet, so each stays large when the sheet is read
        cells = []
        for name, box in boxes[n:n + 6]:
            im, k = enlarged(flat, box, 600)
            cells.append(label(im, f"{name}  {','.join(map(str, box))}  x{k:.1f}", 20))
        sheet = stack([row(cells[i:i + 3], ground=(238, 238, 238)) for i in range(0, len(cells), 3)], ground=(238, 238, 238))
        f = out if n == 0 else out.with_name(f"{out.stem}-{n // 6 + 1}{out.suffix}")
        sheet.save(f)
        files.append(str(f))
    print(f"zoom of {Path(a.image).name} ({flat.width}x{flat.height}), {len(boxes)} places: " + ", ".join(files))


def lab(rgb):
    def lin(v):
        v /= 255
        return ((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92
    r, g, b = map(lin, rgb)
    xyz = ((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047, 0.2126 * r + 0.7152 * g + 0.0722 * b,
           (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883)
    fx, fy, fz = (v ** (1 / 3) if v > 0.008856 else 7.787 * v + 16 / 116 for v in xyz)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def luminance(rgb):
    r, g, b = (v / 3294.6 if v <= 10.31475 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def dominant(im, box):
    """The most common colour among a box's opaque pixels, and its share of them."""
    c = im.crop(box)
    c.thumbnail((96, 96))
    px = [p[:3] for p in c.getdata() if p[3] > 200]
    if not px:
        return None, 0.0
    solid = Image.new("RGB", (len(px), 1))
    solid.putdata(px)
    q = solid.quantize(4)
    count, index = max(q.getcolors())
    pal = q.getpalette()[index * 3:index * 3 + 3]
    return tuple(pal), count / len(px)


def cmd_colour(a):
    im = ImageOps.exif_transpose(Image.open(a.image)).convert("RGBA")
    boxes = boxes_of(a.box, im.size)
    if not boxes:
        sys.exit("colour needs at least one --box name=left,top,right,bottom")
    palette = []
    if a.pack:
        for role, cols in json.loads(Path(a.pack).read_text()).get("palette", {}).items():
            palette += [(role, h, lab(rgb_of(h))) for h in cols]
    if a.near:  # the part of each box that is meant to be the target colour, and how far off it is
        target = lab(rgb_of(a.near))
        print(f"| Box | Colour nearest {a.near} | Share of the box | dE from {a.near} |")
        print("|---|---|---|---|")
        for name, box in boxes:
            c = im.crop(box)
            c.thumbnail((128, 128))
            px = [q[:3] for q in c.getdata() if q[3] > 200]
            close = [q for q in px if sum((x - y) ** 2 for x, y in zip(lab(q), target)) ** 0.5 < 30]
            if not close:
                print(f"| {name} | none within dE 30 | 0% | |")
                continue
            mean = tuple(round(sum(q[i] for q in close) / len(close)) for i in range(3))
            d = sum((x - y) ** 2 for x, y in zip(lab(mean), target)) ** 0.5
            print(f"| {name} | {'#%02x%02x%02x' % mean} | {len(close) / len(px):.0%} | {d:.1f} |")
        return
    print("| Box | Dominant colour | Share of the box | Nearest palette colour | dE |")
    print("|---|---|---|---|---|")
    seen = []
    for name, box in boxes:
        rgb, share = dominant(im, box)
        if rgb is None:
            print(f"| {name} | transparent | | | |")
            continue
        hexa = "#%02x%02x%02x" % rgb
        near = ""
        if palette:
            mine = lab(rgb)
            d, role, h = min((sum((x - y) ** 2 for x, y in zip(mine, ref)) ** 0.5, role, h) for role, h, ref in palette)
            near = f"{h} ({role}) | {d:.1f}"
        print(f"| {name} | {hexa} | {share:.0%} | {near or '| '} |")
        seen.append((name, rgb))
    for (n1, c1), (n2, c2) in itertools.combinations(seen, 2):
        hi, lo = sorted((luminance(c1), luminance(c2)), reverse=True)
        print(f"contrast {n1} / {n2}: {(hi + 0.05) / (lo + 0.05):.2f}:1")


# Share of pixels changed past which a file is a new drawing. On one product's flat art, 14 pairs:
# code fixes and vendor edits changed 0 to 9%, redraws 24 to 32%, two different drawings 39%.
NEW_DRAWING = 0.15


def changed_regions(mask, strong, grid=16):
    """Boxes round the clusters of changed pixels, largest first, from a coarse grid over the mask.
    A cell counts when it holds a redrawn patch or 8% of it shifted in tone. A vendor's edit moves a
    pixel or two along every outline; thinning the redrawn pixels first drops those lines and keeps
    patches, so outline jitter alone is not a change to read."""
    w, h = mask.size
    cover = list(mask.resize((grid, grid), BOX).getdata())
    patches = list(strong.filter(ImageFilter.MinFilter(3)).resize((grid, grid), BOX).getdata())
    hot = {i for i in range(grid * grid) if patches[i] >= 1 or cover[i] > 20}
    regions = []
    while hot:
        todo, cells = [hot.pop()], []
        while todo:
            i = todo.pop()
            cells.append(i)
            x, y = i % grid, i // grid
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                j = ny * grid + nx
                if 0 <= nx < grid and 0 <= ny < grid and j in hot:
                    hot.remove(j)
                    todo.append(j)
        xs, ys = [c % grid for c in cells], [c // grid for c in cells]
        box = (min(xs) * w // grid, min(ys) * h // grid, (max(xs) + 1) * w // grid, (max(ys) + 1) * h // grid)
        tight = mask.crop(box).getbbox()
        if tight:
            pad = max(w, h) // 40
            box = (max(0, box[0] + tight[0] - pad), max(0, box[1] + tight[1] - pad),
                   min(w, box[0] + tight[2] + pad), min(h, box[1] + tight[3] + pad))
            regions.append((sum(cover[c] for c in cells), box))
    return [b for _, b in sorted(regions, reverse=True)]


def cmd_recheck(a):
    before, after = on_ground(a.before, a.ground), on_ground(a.after, a.ground)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    resized = before.size != after.size
    if resized:
        if abs(before.width / before.height - after.width / after.height) > 0.02:
            print(f"{Path(a.after).name}: the canvas changed shape ({before.width}x{before.height} to "
                  f"{after.width}x{after.height}). A new drawing: judge it with the full critique.")
            sys.exit(0)
        before = before.resize(after.size, LANCZOS)
    diff = ImageChops.difference(before, after)
    most = ImageChops.lighter(ImageChops.lighter(*diff.split()[:2]), diff.split()[2])
    # Three readings of one difference, each measured on one product's fixes: over 16 catches a shadow
    # tone painted out, over 24 is the share the new-drawing limit was set on, over 48 is a redrawn pixel.
    mask, strong = most.point(lambda v: 255 if v > 16 else 0), most.point(lambda v: 255 if v > 48 else 0)
    share = sum(most.histogram()[25:]) / (mask.width * mask.height)
    named = {}
    for name, b in boxes_of(a.box, after.size):  # two findings on one place share a pair
        named[b] = f"{named[b]} + {name}" if b in named else name
    named = [(n, b) for b, n in named.items()]
    regions = changed_regions(mask, strong)

    covered = Image.new("L", mask.size, 0)
    for _, b in named:
        covered.paste(255, b)
    seen = ImageChops.darker(mask, covered)

    def mostly_named(r):  # a changed region counts as looked at when the named places hold most of it
        return seen.crop(r).histogram()[255] > 0.6 * mask.crop(r).histogram()[255]
    outside = [r for r in regions if not mostly_named(r)]
    # A region over most of the canvas is the whole outline shifting: the overview shows it better than a zoom.
    spread = [r for r in outside if (r[2] - r[0]) * (r[3] - r[1]) > 0.4 * mask.width * mask.height]
    outside = [r for r in outside if r not in spread]
    places = named + [(f"change {i}", r) for i, r in enumerate(outside[:6], 1)]

    marked = after.convert("L").convert("RGB")
    marked.paste((255, 150, 0), mask=mask)
    marked.paste((255, 0, 200), mask=strong)
    draw = ImageDraw.Draw(marked)
    for _, b in places:
        draw.rectangle(b, outline=(0, 120, 255), width=max(2, after.width // 256))
    overview = row([label(fit(before, 512), "as judged"), label(fit(after, 512), "as fixed"),
                    label(fit(marked, 512), f"changed: {share:.1%} of pixels")])
    overview.save(out)
    files = [str(out)]
    small, large = [], []
    for name, b in places:
        m = max(16, round(0.12 * max(b[2] - b[0], b[3] - b[1])))  # a margin: a fix can land beside the defect
        wide = (max(0, b[0] - m), max(0, b[1] - m), min(after.width, b[2] + m), min(after.height, b[3] + m))
        big = max(wide[2] - wide[0], wide[3] - wide[1]) > 400  # a large place is never shown shrunk
        x, k = enlarged(before, wide, 760 if big else 440)
        y, _ = enlarged(after, wide, 760 if big else 440)
        pair = label(row([x, y], gap=8), f"{name}  shown {','.join(map(str, wide))}  x{k:.1f}  as judged | as fixed", 18)
        (large if big else small).append(pair)
    sheets = [stack(large[i:i + 2], ground=(238, 238, 238)) for i in range(0, len(large), 2)]
    for n in range(0, len(small), 4):  # four small places a sheet, two large ones
        sheets.append(stack([row(small[i:i + 2], gap=32, ground=(238, 238, 238)) for i in range(n, min(n + 4, len(small)), 2)],
                            ground=(238, 238, 238)))
    for n, sheet in enumerate(sheets, 1):
        f = out.with_name(f"{out.stem}-places-{n}{out.suffix}")
        sheet.save(f)
        files.append(str(f))

    print(f"{Path(a.after).name}: {share:.1%} of pixels changed" + (", compared after resizing the judged file" if resized else ""))
    for name, b in named:
        area = max(1, (b[2] - b[0]) * (b[3] - b[1]))
        drawn, tone = strong.crop(b).histogram()[255] / area, mask.crop(b).histogram()[255] / area
        note = "" if drawn >= 0.005 else " (not redrawn)" if tone >= 0.08 else " (untouched)"
        print(f"- {name} {','.join(map(str, b))}: {drawn:.1%} redrawn, {max(0, tone - drawn):.1%} shifted in tone{note}")
    for i, r in enumerate(outside[:6], 1):
        print(f"- change {i} {','.join(map(str, r))}: changed outside every named place")
    if len(outside) > 6:
        print(f"- and {len(outside) - 6} smaller changed regions, marked on the overview")
    if spread:
        print("- small changes run across the whole drawing (its outline moved): read them on the overview")
    if share == 0:
        print("nothing changed: the fix did not reach this file")
    elif share > NEW_DRAWING:
        print(f"more than {NEW_DRAWING:.0%} changed: a new drawing. Judge it with the full critique, not as a re-check.")
    print("open: " + ", ".join(files))


def sha(path):
    """First 16 hex of the sha256 of the file's content. A Git LFS pointer names that hash itself,
    so a checkout without LFS answers the same and the gate downloads nothing."""
    data = Path(path).read_bytes()
    if len(data) < 1024 and data.startswith(b"version https://git-lfs.github.com/spec/v1"):
        for line in data.decode("ascii", "replace").splitlines():
            if line.startswith("oid sha256:"):
                return line[len("oid sha256:"):].strip()[:16]
    return hashlib.sha256(data).hexdigest()[:16]


def cmd_record(a):
    review = Path(a.review)
    data = json.loads(review.read_text()) if review.exists() else {}
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for f in a.files:
        key = Path(os.path.relpath(Path(f).resolve(), review.parent.resolve())).as_posix()
        e = data.get(key, {})
        if e.get("sha") != sha(f):
            e = {"sha": sha(f)}  # a changed file loses every earlier verdict
        e["critique"] = {"status": a.verdict, "t": now, "note": a.note}
        data[key] = e
    review.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    print(f"{len(a.files)} critique verdicts written to {review}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("crops")
    p.add_argument("images", nargs="+")
    p.add_argument("--out", required=True)
    p.add_argument("--tile", type=int, default=768)
    p = sub.add_parser("pairs")
    p.add_argument("images", nargs="+")
    p.add_argument("--out", required=True)
    p = sub.add_parser("tally")
    p.add_argument("votes")
    p.add_argument("--pairs", required=True)
    p = sub.add_parser("bench")
    p.add_argument("image")
    p.add_argument("--refs", nargs="+", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("inplace")
    p.add_argument("images", nargs="+")
    p.add_argument("--width", type=int, action="append", required=True)
    p.add_argument("--ground", action="append", help="a product ground as #RRGGBB (repeatable); default GitHub's light and dark")
    p.add_argument("--out", required=True)
    p = sub.add_parser("zoom")
    p.add_argument("image")
    p.add_argument("--box", action="append")
    p.add_argument("--ground", default="#ffffff", help="what a cut-out is laid on")
    p.add_argument("--out", required=True)
    p = sub.add_parser("colour")
    p.add_argument("image")
    p.add_argument("--box", action="append")
    p.add_argument("--pack")
    p.add_argument("--near", help="a target colour as #RRGGBB: report the pixels of each box closest to it")
    p = sub.add_parser("recheck")
    p.add_argument("before")
    p.add_argument("after")
    p.add_argument("--box", action="append")
    p.add_argument("--ground", default="#ffffff", help="what a cut-out is laid on")
    p.add_argument("--out", required=True)
    p = sub.add_parser("record")
    p.add_argument("review")
    p.add_argument("files", nargs="+")
    p.add_argument("--verdict", required=True, choices=["pass", "fix", "regenerate", "waived"])
    p.add_argument("--note", required=True)
    a = ap.parse_args()
    {"crops": cmd_crops, "pairs": cmd_pairs, "tally": cmd_tally, "bench": cmd_bench,
     "inplace": cmd_inplace, "zoom": cmd_zoom, "colour": cmd_colour, "recheck": cmd_recheck,
     "record": cmd_record}[a.cmd](a)


if __name__ == "__main__":
    main()
