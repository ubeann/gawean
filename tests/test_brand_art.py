import json
import re
import tempfile
import unittest
from pathlib import Path, PurePosixPath

from PIL import Image, ImageDraw

from helpers import run, skill

CHECK = skill("brand-art", "references/check.py")
POST = skill("brand-art", "references/postprocess.py")
COMPOSE = skill("brand-art", "references/compose_check.py")

GROUND = (60, 90, 200)


def blob(path, body=(40, 60, 140)):
    im = Image.new("RGB", (512, 512), "white")
    d = ImageDraw.Draw(im)
    d.ellipse((120, 100, 392, 440), fill=body, outline=(17, 17, 17), width=6)
    d.rectangle((230, 300, 280, 330), fill=(255, 176, 32))
    im.save(path)


def figure(d, x, body, hat=None):
    """A figure with a dark outline, its body in one colour, and a hat in another."""
    d.ellipse((x, 100, x + 200, 400), fill=body, outline=(20, 20, 20), width=8)
    if hat:
        d.rectangle((x + 10, 60, x + 190, 200), fill=hat, outline=(20, 20, 20), width=8)


class Tmp(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)


class CheckTest(Tmp):
    def test_out_folder_after_clean_skips_what_is_not_raster_and_scores_the_rest(self):
        art = self.tmp / "art"
        (art / "hero").mkdir(parents=True)
        blob(art / "hero/hero-v1.png")
        (art / "pack.json").write_text(json.dumps({
            "name": "m", "version": 1, "family": "set", "hero": "hero/hero-v1.png",
            "palette": {"dominant": ["#283c8c"], "accent": ["#ffb020"], "neutral": ["#111111"]}}))
        out = art / "out"
        (out / "icon").mkdir(parents=True)  # step 6 writes the icon set into a folder
        blob(out / "a.png")
        blob(out / "b.png")
        (out / "bg.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"/>')
        r = run(CHECK, art / "pack.json", *sorted(out.iterdir()))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("| a.png |", r.stdout)
        self.assertIn("| b.png |", r.stdout)
        self.assertIn("2 images, 0 with findings", r.stdout)
        skipped = [line for line in r.stdout.splitlines() if "skipped" in line]
        self.assertEqual(len(skipped), 1, r.stdout)
        self.assertIn("bg.svg", skipped[0])
        self.assertIn("icon", skipped[0])

    def test_nothing_raster_to_score_fails(self):
        art = self.tmp / "art"
        (art / "hero").mkdir(parents=True)
        blob(art / "hero/hero-v1.png")
        (art / "pack.json").write_text(json.dumps({
            "name": "m", "version": 1, "family": "set", "hero": "hero/hero-v1.png",
            "palette": {"dominant": ["#283c8c"], "accent": ["#ffb020"]}}))
        (art / "bg.svg").write_text("<svg/>")
        r = run(CHECK, art / "pack.json", art / "bg.svg")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("bg.svg", r.stdout + r.stderr)


class SnapTest(Tmp):
    def test_snap_changes_colours_and_leaves_references_alone(self):
        pack = self.tmp / "pack.json"
        pack.write_text(json.dumps({"palette": {"dominant": ["#a0b0c0"], "accent": ["#ffb020"]}}))
        svg = self.tmp / "a.svg"
        svg.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 10 10">'
            '<style>.c{fill:#abc}</style>'
            '<defs><linearGradient id="abc"><stop offset="0" stop-color="#abc"/></linearGradient>'
            '<filter id="fed"><feFlood flood-color="#abc"/></filter></defs>'
            '<circle class="c" r="4" fill="url(#abc)" stroke="#aabbcc"/>'
            '<rect width="2" height="2" style="fill: #abc; stroke:url(#abc)" filter="url(#fed)"/>'
            '<use href="#abc"/><use xlink:href="#fed"/><a href="#abc"><text color="#abc">t</text></a></svg>')
        r = run(POST, "snap", svg, "--pack", pack)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = (self.tmp / "a-snap.svg").read_text()
        for kept in ('fill="url(#abc)"', 'stroke:url(#abc)', 'filter="url(#fed)"', '<use href="#abc"/>',
                     'xlink:href="#fed"', '<a href="#abc">', 'id="abc"', 'id="fed"'):
            self.assertIn(kept, text)
        for snapped in ('.c{fill:#a0b0c0}', 'stop-color="#a0b0c0"', 'flood-color="#a0b0c0"', 'stroke="#a0b0c0"',
                        'fill: #a0b0c0;', 'color="#a0b0c0"'):
            self.assertIn(snapped, text)


class ComposeTest(Tmp):
    def layout(self, name, *figures):
        for folder in ("out", "plates"):
            (self.tmp / folder).mkdir(exist_ok=True)
        im = Image.new("RGB", (960, 480), GROUND)
        Image.new("RGB", im.size, GROUND).save(self.tmp / "plates" / name)
        d = ImageDraw.Draw(im)
        for x, body, hat in figures:
            figure(d, x, body, hat)
        im.save(self.tmp / "out" / name)
        return self.tmp / "out" / name

    def compose(self, *layouts):
        return run(COMPOSE, *layouts, "--plates", self.tmp / "plates")

    def row(self, r, name):
        cells = next(line for line in r.stdout.splitlines() if line.startswith(f"| {name} |")).split("|")
        return [c.strip() for c in cells[1:-1]]

    def test_a_body_the_colour_of_its_ground_is_camouflage(self):
        # The navy body on a blue banner: the body is within dE 8 of the ground, only its outline
        # and hat differ from the plate.
        p = self.layout("melt.png", (200, (64, 92, 204), (240, 140, 40)), (560, (64, 92, 204), (240, 140, 40)))
        r = self.compose(p)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("melt.png: camo", r.stdout)
        self.assertEqual(self.row(r, "melt.png")[1], "2", r.stdout)

    def test_a_body_away_from_its_ground_passes_and_is_counted(self):
        p = self.layout("clear.png", (200, (240, 140, 40), None), (560, (240, 140, 40), None))
        r = self.compose(p)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.row(r, "clear.png")[1], "2", r.stdout)


class FaceKitTest(unittest.TestCase):
    def test_the_sheet_check_does_not_score_the_face_kit(self):
        steps = skill("brand-art", "SKILL.md").read_text()
        scored = re.search(r"check\.py art/<name>/pack\.json (art/<name>/sheet/\S+)", steps).group(1)
        pack_doc = skill("brand-art", "references/identity-pack.md").read_text()
        kit = re.search(r"\*\*Face kit\*\*.*?saved as `([^`]+)`", pack_doc).group(1)
        self.assertFalse(PurePosixPath("art/<name>", kit).match(scored), f"{kit} is scored by {scored}")


if __name__ == "__main__":
    unittest.main()
