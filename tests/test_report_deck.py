"""report-deck: the banned-strings gate that step 5 of SKILL.md tells the project to run on every render.

report-web runs the same gate; its own file tests it on the report-web page and script.
"""
import re
import unittest

from helpers import skill


def gate(name):
    """The gate as the skill's SKILL.md states it: a strip pattern and a banned pattern."""
    text = skill(name, "SKILL.md").read_text()
    strip = re.search(r"^\s*strip:\s+(\S.*)$", text, re.M)
    banned = re.search(r"^\s*banned:\s+(\S.*)$", text, re.M)
    if not (strip and banned):
        raise AssertionError(f"{name}/SKILL.md states no strip: and banned: pattern")
    return strip.group(1), banned.group(1)


def found(name, html):
    """What the gate reports for one rendered HTML file: every banned token the reader would see."""
    strip, banned = gate(name)
    return re.findall(banned, re.sub(strip, "", html))


def page(text):
    return f'<section class="page"><h1>{text}</h1></section>'


class BannedStrings(unittest.TestCase):
    def test_words_that_start_with_a_banned_token_pass(self):
        for word in ["Inflasi naik", "Infrastruktur", "Information", "Infinite", "the null hypothesis", "Nanas", "%"]:
            with self.subTest(word=word):
                self.assertEqual(found("report-deck", page(word)), [])

    def test_unrendered_values_fail(self):
        for text, token in [("Rp NaN", "NaN"), ("-Inf%", "Inf"), ("Infinity", "Infinity"), ("Total: undefined", "undefined"),
                            ("[object Object]", "[object Object]"), ("%!d(string=x)", "%!")]:
            with self.subTest(text=text):
                self.assertEqual(found("report-deck", page(text)), [token])

    def test_the_deck_passes_with_its_own_script_and_stylesheet(self):
        js = skill("report-deck", "references", "deck.js").read_text()
        css = skill("report-deck", "references", "style.css").read_text()
        deck = f"<html><head><style>{css}</style></head><body>{page('Inflasi')}<script>{js}</script></body></html>"
        self.assertEqual(found("report-deck", deck), [])

    def test_both_report_skills_and_their_examples_hold_one_gate(self):
        deck = gate("report-deck")
        self.assertEqual(gate("report-web"), deck)
        for name, example in [("report-deck", "go-example.md"), ("report-web", "node-example.md")]:
            text = skill(name, "references", example).read_text()
            for pattern in deck:
                with self.subTest(example=example, pattern=pattern):
                    self.assertIn(pattern, text)


if __name__ == "__main__":
    unittest.main()
