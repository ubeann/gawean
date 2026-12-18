import json
import os
import tempfile
import unittest
from pathlib import Path

from helpers import run, skill

NAMECHECK = skill("name-check", "references", "namecheck.py")

# Stands in for curl. The App Store reads one app; the Play Store and RDAP answer HTTP 200 with the
# page a consent wall or a rate limit gives.
CURL = """#!/bin/sh
for a; do url=$a; done
case "$url" in
  *itunes*) printf '{"results": [{"trackName": "Notes"}]}\\n200' ;;
  *play.google*) printf '<html><body>Before you continue to Google</body></html>\\n200' ;;
  *rdap*) printf '<html><body>Too many requests</body></html>\\n200' ;;
esac
"""


class NameCheckTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        bin_ = self.tmp / "bin"
        bin_.mkdir()
        for tool, body in (("curl", CURL), ("whois", "#!/bin/sh\n")):
            (bin_ / tool).write_text(body)
            (bin_ / tool).chmod(0o755)
        out = self.tmp / "out.json"
        env = {**os.environ, "PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}"}
        self.r = run(NAMECHECK, "Talo", "--countries", "us", "--tlds", "com", "--json", out, env=env)
        self.assertEqual(self.r.returncode, 0, self.r.stderr)
        self.result = json.loads(out.read_text())["Talo"]

    def test_a_play_page_with_no_apps_is_not_checked(self):
        self.assertEqual(self.result["play_store"]["us"]["status"], "not checked")
        self.assertIn("| Talo | clear (1 read) | not checked (", self.r.stdout)

    def test_an_rdap_answer_that_is_not_json_is_not_checked(self):
        self.assertEqual(self.result["domains"]["com"]["status"], "not checked")
        self.assertIn("| Talo | not checked (", self.r.stdout)
        self.assertNotIn("talo.com: registered", self.r.stdout)


if __name__ == "__main__":
    unittest.main()
