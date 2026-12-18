import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from helpers import run, skill

EXTRACT = skill("video-context", "references", "extract.sh")
HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


@unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg and ffprobe")
class ExtractTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def clip(self, seconds):
        """A silent clip from ffmpeg's test pattern, which changes every frame."""
        clip = self.tmp / "clip.mp4"
        r = run("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=duration={seconds}:size=160x120:rate=10", clip)
        self.assertEqual(r.returncode, 0, r.stderr)
        return clip

    def extract(self, src, **env):
        out = self.tmp / "bundle"
        r = run("sh", EXTRACT, src, out, env={**os.environ, **env})
        return r, out

    def frames_line(self, out):
        return re.search(r"^\| Frames \| (.*) \|$", (out / "README.md").read_text(), re.M).group(1)

    def test_a_fractional_interval_samples_twice_a_second(self):
        r, out = self.extract(self.clip(4), INTERVAL="0.5")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("one every 0.5s", self.frames_line(out))
        self.assertGreater(len(list((out / "frames").glob("*.png"))), 4)

    def test_frame_names_keep_the_fraction_of_a_second(self):
        r, out = self.extract(self.clip(4), INTERVAL="0.5")
        self.assertEqual(r.returncode, 0, r.stderr)
        times = [f.stem.split("_")[1] for f in sorted((out / "frames").glob("*.png"))]
        self.assertEqual(len(times), len(set(times)), times)
        self.assertEqual(times[:3], ["0s", "0.5s", "1s"])

    def test_max_frames_stretches_a_fractional_interval(self):
        r, out = self.extract(self.clip(4), INTERVAL="0.1", MAX_FRAMES="4")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("one every 1s", self.frames_line(out))
        self.assertLessEqual(len(list((out / "frames").glob("*.png"))), 5)

    def test_a_file_that_is_not_a_video_fails_with_one_line(self):
        text = self.tmp / "notes.txt"
        text.write_text("hello\n")
        r, _ = self.extract(text)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr)
        self.assertIn("not a video", r.stderr)


if __name__ == "__main__":
    unittest.main()
