import tempfile
import unittest
from pathlib import Path

from helpers import run, skill

CHECK = skill("ux-behaviour-audit", "references", "check_report.py")

REPORT = """<html><body><div class="wrap">
<section><h1>Acme: sign up</h1><div class="frame">A visitor wants to sign up on phone, once; done when account exists</div>
<div class="tiles"><div class="card tile"><b>1</b><span>screens on the path</span></div><div class="card tile"><b>1</b><span>findings</span></div></div>
<div class="sevkey"><span class="sev-blocker"><i></i>1 blocker</span><span class="sev-friction"><i></i>0 friction</span></div></section>
<section><h2>The path</h2><div class="strip"><div class="card shot"><img src="{src}" alt="S1"><div><span class="id">S1</span></div></div></div></section>
<section><h2>Findings, most costly first</h2><div class="findings">
<article class="card f sev-blocker lens-D"><b>Blocks</b><dl><dt>Evidence</dt><dd>shot</dd><dt>Fix</dt><dd>prefill</dd>
<dt>Precedent</dt><dd><a href="https://example.com/case">booking</a></dd><dt>Watch</dt><dd>completion</dd></dl></article>
</div></section>
<section><table class="mx"><tr><th></th><th>Decide</th></tr><tr><td class="t">S1</td><td class="m1">1</td></tr></table></section>
<section><ul class="next"><li class="card"><span class="id">S1</span><p>junior to mid: x</p></li></ul></section>
<section><p class="note">No persuasion techniques on this path.</p></section>
</div></body></html>
"""


class CheckReportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "shots").mkdir()
        (self.dir / "shots/S1.png").write_bytes(b"png")
        self.report = self.dir / "report.html"

    def check(self, src):
        self.report.write_text(REPORT.format(src=src))
        # Run from another folder, so a relative path is resolved against the report, not the cwd.
        return run(CHECK, self.report, cwd=self.dir / "shots")

    def test_a_relative_image_beside_the_report_passes(self):
        r = self.check("shots/S1.png")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_a_relative_image_that_does_not_exist_fails(self):
        r = self.check("missing/S1.png")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("error: screen 1: image missing/S1.png does not exist", r.stdout)

    def test_an_absolute_image_that_does_not_exist_fails(self):
        r = self.check(self.dir / "missing.png")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("does not exist", r.stdout)


if __name__ == "__main__":
    unittest.main()
