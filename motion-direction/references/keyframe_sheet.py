#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow==13.0.0"]
# ///
"""A keyframe sheet the owner can mark: each beat's start and end frame, the reference's beside it.

  keyframe_sheet.py sheet beats.json --built <recording | frames dir> [--ref <clip | frames dir>] --out DIR/keyframes.png
  keyframe_sheet.py marks DIR/keyframes.png <marked copy> [--colour "#0066ff"]

beats.json holds one object per beat sheet row, with times in ms from the trigger:
  [{"beat": 1, "start": 0, "end": 400, "label": "hero plate: mask reveal", "ref_start": 1200, "ref_end": 1700}]
ref_start and ref_end are where the same moment sits in the reference clip. Leave them out of a
beat the reference does not have.

--built and --ref take a video file, cut at the exact times with ffmpeg, or a folder of seek
captures named by their time in ms (beat-00400.png), where the nearest one is used.
--offset MS is where the trigger falls in the built recording (default 0).

sheet  writes the PNG and a keyframes.json beside it (each cell's box), and prints the colour to
       mark in: whichever of red, blue and green the frames use least.
marks  finds that colour on the marked copy and prints the cells it touches, one line per mark,
       so each mark becomes a finding tied to its beat.
Needs Pillow, and ffmpeg for video input.
"""
import argparse
import io
import json
import re
import subprocess
import sys
from pathlib import Path

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
    LANCZOS = getattr(Image, "Resampling", Image).LANCZOS
    NEAREST = getattr(Image, "Resampling", Image).NEAREST
except ImportError:
    sys.exit("needs Pillow: run this with `uv run`, or python3 -m pip install pillow")

PENS = {"red": (229, 36, 43), "blue": (0, 102, 255), "green": (0, 170, 68)}
GROUND, INK, QUIET = (238, 238, 238), (24, 24, 24), (110, 110, 110)
NEAR = 75    # per-channel reach that still counts as the pen's colour
IMAGES = {".png", ".jpg", ".jpeg", ".webp"}


def text(s, px, fill=INK):
    """Text at any size on any Pillow: the built-in font, scaled."""
    f = ImageFont.load_default()
    box = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), s, font=f)
    small = Image.new("L", (max(1, box[2]), max(1, box[3] + 2)), 0)
    ImageDraw.Draw(small).text((0, 0), s, fill=255, font=f)
    k = px / small.height
    mask = small.resize((max(1, round(small.width * k)), px), LANCZOS if k < 1 else NEAREST)
    out = Image.new("RGB", mask.size, GROUND)
    out.paste(Image.new("RGB", mask.size, fill), mask=mask)
    return out


def frame_at(source, ms):
    """The frame of a video at ms, or the seek capture nearest to it. None when there is none."""
    source = Path(source)
    if source.is_dir():
        named = []
        for f in source.iterdir():
            n = re.findall(r"\d+", f.stem)
            if f.suffix.lower() in IMAGES and n:
                named.append((abs(int(n[-1]) - ms), f))
        return Image.open(min(named)[1]).convert("RGB") if named else None
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, ms) / 1000:.3f}", "-i", str(source),
                        "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
    return Image.open(io.BytesIO(r.stdout)).convert("RGB") if r.stdout else None


def least_used_pen(tiles):
    used = {}
    for name, (r, g, b) in PENS.items():
        used[name] = sum(1 for t in tiles for (pr, pg, pb) in t.resize((48, 48)).getdata()
                         if abs(pr - r) < NEAR and abs(pg - g) < NEAR and abs(pb - b) < NEAR)
    return min(PENS, key=lambda n: used[n])


def cmd_sheet(a):
    beats = json.loads(Path(a.beats).read_text())
    cols = [("built start", "built", "start"), ("built end", "built", "end")]
    if a.ref:
        cols = [("reference start", "ref", "ref_start"), cols[0], ("reference end", "ref", "ref_end"), cols[1]]
    gutter, gap, strip, head = 120, 16, 34, 30
    rows, tiles = [], []
    for b in beats:
        cells = []
        for title, side, key in cols:
            ms = b.get(key)
            im = None
            if ms is not None:
                im = frame_at(a.ref if side == "ref" else a.built, ms + (a.offset if side == "built" else 0))
            if im is not None:
                im = im.resize((max(1, round(im.width * a.height / im.height)), a.height), LANCZOS)
                tiles.append(im)
            cells.append((title, ms, im))
        rows.append((b, cells))
    if not tiles:
        sys.exit("no frame found for any beat: check --built and the times in beats.json")
    tile_w = max(t.width for t in tiles)
    width = gutter + len(cols) * (tile_w + gap) + gap
    sheet = Image.new("RGB", (width, head + len(rows) * (strip + a.height + gap) + gap), GROUND)
    for i, (title, _, _) in enumerate(cols):
        sheet.paste(text(title.upper(), 16, QUIET), (gutter + gap + i * (tile_w + gap), 8))
    boxes, y = [], head
    for b, cells in rows:
        label = f"{b['start']} to {b['end']} ms   {b.get('label', '')}"[:110]
        sheet.paste(text(label, 20), (gutter + gap, y + 6))
        sheet.paste(text(str(b["beat"]), 72), (20, y + strip + 8))
        for i, (title, ms, im) in enumerate(cells):
            x = gutter + gap + i * (tile_w + gap)
            box = [x, y + strip, x + tile_w, y + strip + a.height]
            if im is None:
                ImageDraw.Draw(sheet).rectangle(box, outline=QUIET)
                sheet.paste(text("no frame" if ms is not None else "not in the reference", 16, QUIET), (x + 12, y + strip + 12))
            else:
                sheet.paste(im, (x, y + strip))
            boxes.append({"beat": b["beat"], "cell": title, "box": box})
        boxes.append({"beat": b["beat"], "cell": "margin", "box": [0, y, width, y + strip + a.height + gap]})
        y += strip + a.height + gap
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    pen = least_used_pen(tiles)
    hexa = "#%02x%02x%02x" % PENS[pen]
    out.with_suffix(".json").write_text(json.dumps({"size": list(sheet.size), "pen": pen, "colour": hexa, "cells": boxes}, indent=1))
    print(f"keyframe sheet: {out} ({len(rows)} beats, {'with' if a.ref else 'no'} reference)")
    print(f"mark in {pen} ({hexa}): the colour these frames use least")


def near(im, rgb, reach=NEAR):
    """Mask of pixels within reach of rgb on every channel."""
    masks = [ch.point(lambda v, c=c: 255 if abs(v - c) < reach else 0) for ch, c in zip(im.split(), rgb)]
    return ImageChops.darker(ImageChops.darker(masks[0], masks[1]), masks[2])


def cmd_marks(a):
    sheet_path = Path(a.sheet)
    meta = json.loads(sheet_path.with_suffix(".json").read_text())
    rgb = tuple(int(a.colour.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) if a.colour else PENS[meta["pen"]]
    sheet, marked = Image.open(sheet_path).convert("RGB"), Image.open(a.marked).convert("RGB")
    if abs(marked.width / marked.height - sheet.width / sheet.height) > 0.03:
        sys.exit("the marked copy is a crop or another shape: read it by eye, each row has its beat number in the left margin")
    marked = marked.resize(sheet.size, LANCZOS)
    # A pasted copy is often rescaled and recompressed, which shifts colours at every edge. So a mark is
    # the pen's colour where the sheet has nothing like it nearby, in an area bigger than a speck.
    own = near(sheet, rgb, NEAR + 45).filter(ImageFilter.MaxFilter(11))
    ink = ImageChops.darker(near(marked, rgb), ImageChops.invert(own)).filter(ImageFilter.MinFilter(3))
    found, in_frame = [], Image.new("L", sheet.size, 0)
    for c in meta["cells"]:
        if c["cell"] == "margin":
            crop = ImageChops.darker(ink, ImageChops.invert(in_frame)).crop(c["box"])
        else:
            crop = ink.crop(c["box"])
            in_frame.paste(255, c["box"])
        n, box = crop.histogram()[255], crop.getbbox()
        if n >= 40 and box:
            cx, cy = (box[0] + box[2]) / 2 / crop.width, (box[1] + box[3]) / 2 / crop.height
            found.append((c["beat"], c["cell"], n, cx, cy))
    for beat, cell, n, cx, cy in found:
        where = "between its frames" if cell == "margin" else f"{cell}, {cx:.0%} across and {cy:.0%} down"
        print(f"- beat {beat}: mark on {where} ({n} px)")
    if not found:
        print(f"no marks found in {a.colour or meta['colour']}: if another colour was used, pass --colour")
    else:
        print(f"\n{len(found)} marks: each one is a finding row with its beat")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sheet")
    p.add_argument("beats")
    p.add_argument("--built", required=True)
    p.add_argument("--ref")
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--height", type=int, default=320, help="height of each frame on the sheet in px")
    p.add_argument("--out", required=True)
    p = sub.add_parser("marks")
    p.add_argument("sheet")
    p.add_argument("marked")
    p.add_argument("--colour")
    a = ap.parse_args()
    {"sheet": cmd_sheet, "marks": cmd_marks}[a.cmd](a)


if __name__ == "__main__":
    main()
