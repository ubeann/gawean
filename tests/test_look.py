import tempfile
import unittest
from pathlib import Path

from PIL import Image

from helpers import run, skill

LOOK = skill("art-critique", "references/look.py")


class LookTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.banner = self.tmp / "banner.png"
        im = Image.new("RGB", (1280, 640), (200, 30, 30))
        im.paste((30, 30, 200), (640, 0, 1280, 640))
        im.save(self.banner)
        self.cutout = self.tmp / "cutout.png"
        im = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
        im.paste((0, 160, 0, 255), (0, 0, 100, 25))
        im.save(self.cutout)

    def test_info_prints_size_mode_and_transparency(self):
        r = run(LOOK, "info", self.banner, self.cutout)
        self.assertEqual(r.returncode, 0, r.stderr)
        first, second = r.stdout.splitlines()
        self.assertIn("1280x640  RGB  PNG", first)
        self.assertNotIn("transparent", first)
        self.assertIn("100x100  RGBA  PNG", second)
        self.assertIn("75% transparent", second)

    def test_crop_writes_the_box_at_full_resolution(self):
        out = self.tmp / "out/crop.png"
        r = run(LOOK, "crop", self.banner, "--box", "600,100,700,150", "--out", out)
        self.assertEqual(r.returncode, 0, r.stderr)
        with Image.open(out) as im:
            self.assertEqual(im.size, (100, 50))
            self.assertEqual(im.getpixel((10, 10)), (200, 30, 30))
            self.assertEqual(im.getpixel((90, 10)), (30, 30, 200))
        self.assertNotIn("cut to", r.stdout)

    def test_crop_scale_enlarges(self):
        out = self.tmp / "crop.png"
        run(LOOK, "crop", self.banner, "--box", "0,0,100,50", "--scale", "3", "--out", out)
        with Image.open(out) as im:
            self.assertEqual(im.size, (300, 150))

    def test_crop_past_the_edge_is_cut_to_the_image_and_says_so(self):
        out = self.tmp / "crop.png"
        r = run(LOOK, "crop", self.banner, "--box", "1200,600,1400,900", "--out", out)
        self.assertEqual(r.returncode, 0, r.stderr)
        with Image.open(out) as im:
            self.assertEqual(im.size, (80, 40))
        self.assertIn("cut to the 1280x640 image", r.stdout)

    def test_crop_outside_the_image_fails(self):
        out = self.tmp / "crop.png"
        r = run(LOOK, "crop", self.banner, "--box", "2000,0,2100,100", "--out", out)
        self.assertEqual(r.returncode, 2)
        self.assertFalse(out.exists())

    def test_sheet_holds_every_file_in_order(self):
        out = self.tmp / "sheet.png"
        r = run(LOOK, "sheet", self.banner, self.cutout, self.banner, "--cols", "2", "--cell", "200",
                "--ground", "#000000", "--out", out)
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = r.stdout.splitlines()
        self.assertIn("3 files in 2 columns", lines[0])
        self.assertEqual([line.split()[0] for line in lines[1:]], ["1", "2", "3"])
        self.assertTrue(lines[2].endswith("100x100"))
        with Image.open(out) as im:
            self.assertEqual(im.size, (12 + 2 * 212, 12 + 2 * 234))
            # Cell 1 is the banner at 200x100, cell 2 the cut-out at 200x200 on the black ground.
            self.assertEqual(im.getpixel((12 + 20, 12 + 22 + 50)), (200, 30, 30))
            self.assertEqual(im.getpixel((12 + 212 + 100, 12 + 22 + 20)), (0, 160, 0))
            self.assertEqual(im.getpixel((12 + 212 + 100, 12 + 22 + 150)), (0, 0, 0))

    def test_a_file_that_is_not_an_image_is_one_line_and_exit_2(self):
        note = self.tmp / "note.txt"
        note.write_text("not an image")
        for cmd in (["info", note], ["info", self.tmp / "missing.png"], ["sheet", note, "--out", self.tmp / "s.png"]):
            r = run(LOOK, *cmd)
            self.assertEqual(r.returncode, 2, cmd)
            self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr)


if __name__ == "__main__":
    unittest.main()
