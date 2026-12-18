#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow==13.0.0"]
# ///
"""The three looks an agent otherwise writes by hand: a file's facts, one crop, one contact sheet.

  look.py info  <img> [<img> ...]
  look.py crop  <img> --box left,top,right,bottom [--scale 2] --out crop.png
  look.py sheet <img> [<img> ...] --out sheet.png [--cols 4] [--cell 320] [--ground "#1b1420"]

info   one line per file: pixel size, mode, format, size on disk, and for a file with alpha the
       share of its pixels that are fully transparent.
crop   one box of one file at full resolution, or enlarged with --scale. A box that runs past the
       image is cut to the image, and the line printed says so.
sheet  every file at one cell size on one sheet, numbered and named in the order given, on white
       or on --ground. Prints the sheet's size and each file's number and pixel size.

`uv run look.py ...` installs the pinned Pillow; `python3 look.py ...` uses the Pillow installed.
"""
import argparse
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError
    LANCZOS = getattr(Image, "Resampling", Image).LANCZOS
    NEAREST = getattr(Image, "Resampling", Image).NEAREST
except ImportError:
    sys.exit("needs Pillow: run this with `uv run`, or python3 -m pip install pillow")

PAD = 12
LABEL = 16


def stop(msg):
    print(msg, file=sys.stderr)
    sys.exit(2)


def opened(path):
    try:
        im = Image.open(path)
        im.load()
    except FileNotFoundError:
        stop(f"{path}: no such file")
    except (UnidentifiedImageError, IsADirectoryError, OSError):
        stop(f"{path}: not an image Pillow can read")
    return im


def font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow before 10.1
        return ImageFont.load_default()


def rgb_of(hexa):
    h = hexa.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        stop(f"--ground {hexa!r}: write a hex colour such as #1b1420")


def cmd_info(a):
    for path in a.images:
        im = opened(path)
        line = f"{path}  {im.width}x{im.height}  {im.mode}  {im.format}  {Path(path).stat().st_size / 1024:.0f} kB"
        if "A" in im.getbands():
            clear = im.getchannel("A").histogram()[0]
            line += f"  {100 * clear / (im.width * im.height):.0f}% transparent"
        print(line)


def cmd_crop(a):
    im = ImageOps.exif_transpose(opened(a.image))
    try:
        x0, y0, x1, y1 = (int(float(n)) for n in a.box.split(","))
    except ValueError:
        stop(f"--box {a.box!r}: write it as left,top,right,bottom in pixels")
    box = (max(0, x0), max(0, y0), min(im.width, x1), min(im.height, y1))
    if box[2] <= box[0] or box[3] <= box[1]:
        stop(f"--box {a.box} is empty inside the {im.width}x{im.height} image")
    out = im.crop(box)
    if a.scale != 1:
        size = (max(1, round(out.width * a.scale)), max(1, round(out.height * a.scale)))
        out = out.resize(size, NEAREST if a.scale >= 4 else LANCZOS)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    if Path(a.out).suffix.lower() in (".jpg", ".jpeg"):
        out = out.convert("RGB")
    out.save(a.out)
    cut = "" if box == (x0, y0, x1, y1) else f" (cut to the {im.width}x{im.height} image)"
    print(f"{a.out}  {out.width}x{out.height}  box {','.join(map(str, box))}{cut}")


def cmd_sheet(a):
    ground = rgb_of(a.ground)
    ink = "black" if sum(ground) > 382 else "white"
    cols = a.cols or min(len(a.images), 4)
    rows = -(-len(a.images) // cols)
    step_x, step_y = a.cell + PAD, LABEL + 6 + a.cell + PAD
    sheet = Image.new("RGB", (PAD + cols * step_x, PAD + rows * step_y), ground)
    draw = ImageDraw.Draw(sheet)
    lines = []
    for n, path in enumerate(a.images):
        im = ImageOps.exif_transpose(opened(path)).convert("RGBA")
        lines.append(f"{n + 1}  {path}  {im.width}x{im.height}")
        k = a.cell / max(im.size)
        thumb = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), LANCZOS)
        x, y = PAD + (n % cols) * step_x, PAD + (n // cols) * step_y
        text = f"{n + 1} {Path(path).name}"
        while len(text) > 4 and draw.textlength(text, font=font(LABEL)) > a.cell:
            text = text[:-2]
        draw.text((x, y), text, fill=ink, font=font(LABEL))
        sheet.paste(thumb, (x, y + LABEL + 6), mask=thumb.getchannel("A"))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(a.out)
    print(f"{a.out}  {sheet.width}x{sheet.height}  {len(a.images)} files in {cols} columns")
    print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("info")
    p.add_argument("images", nargs="+")
    p = sub.add_parser("crop")
    p.add_argument("image")
    p.add_argument("--box", required=True)
    p.add_argument("--scale", type=float, default=1)
    p.add_argument("--out", required=True)
    p = sub.add_parser("sheet")
    p.add_argument("images", nargs="+")
    p.add_argument("--out", required=True)
    p.add_argument("--cols", type=int)
    p.add_argument("--cell", type=int, default=320)
    p.add_argument("--ground", default="#ffffff")
    a = ap.parse_args()
    {"info": cmd_info, "crop": cmd_crop, "sheet": cmd_sheet}[a.cmd](a)


if __name__ == "__main__":
    main()
