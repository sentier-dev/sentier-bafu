"""The check of the frame every Sentier site shares: it passes on the frame and fails on each
way the frame can be lost. Every case plants one break in a small site built from the real
shared style sheet, so a check that stops seeing a break fails here."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import check_frame  # noqa: E402

THEME = check_frame.load_theme(ROOT)
STYLE = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
CONFIG = {"index": "#3e5c76"}


def page(colours, *, meta=True, masthead=True, has_index=True, style=""):
    head = '<meta name="color-scheme" content="light">' if meta else ""
    rule = (
        f"<style>{THEME.rule(colours)}{style}</style>"
        if colours
        else (f"<style>{style}</style>" if style else "")
    )
    mark = ' class="has-index"' if has_index else ""
    top = (
        (
            '<header class="masthead"><div class="wrap masthead-in"><a class="logo" href="/">'
            '<img src="assets/dds-logo.svg" alt="" width="120"></a></div></header>'
        )
        if masthead
        else ""
    )
    return (
        f'<!doctype html><html lang="en"{mark}><head>{head}<link rel="stylesheet" href="style.css">'
        f"{rule}</head><body>{top}<main><h1>A page</h1></main></body></html>"
    )


class Frame(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.site = self.tmp / "_site"
        self.site.mkdir()

    def build(self, *, style=STYLE, config=CONFIG, own=None, **page_options):
        shared = self.tmp / "style.css"
        shared.write_text(style, encoding="utf-8")
        (self.site / "style.css").write_text(style, encoding="utf-8")
        if own is not None:
            (self.site / "own.css").write_text(own, encoding="utf-8")
        conf = self.tmp / "config.json"
        conf.write_text(json.dumps(config), encoding="utf-8")
        colours = THEME.read(config)
        (self.site / "index.html").write_text(page(colours, **page_options), encoding="utf-8")
        return check_frame.check(self.site, conf, shared, root=ROOT)

    def assertBroken(self, wrong, words):
        self.assertTrue(any(words in line for line in wrong), f"no line says {words!r}: {wrong}")

    def test_the_frame_holds(self):
        self.assertEqual(self.build(), [])

    def test_the_built_site_holds_it(self):
        site = ROOT / "_site"
        if not (site / "index.html").exists():
            self.skipTest("the site is not built (scripts/build_site.py --out _site)")
        self.assertEqual(
            check_frame.check(site, ROOT / "site" / "config.json", ROOT / "site" / "style.css"), []
        )

    def test_a_site_without_an_index_colour(self):
        self.assertBroken(self.build(config={}), "has no index colour")

    def test_the_band_over_the_masthead(self):
        style = STYLE.replace(".has-index .masthead { border-top: 4px solid var(--index); }", "")
        self.assertBroken(self.build(style=style), "band of the index colour")

    def test_a_masthead_of_two_rows(self):
        style = STYLE + "\n.masthead-in { flex-wrap: wrap; }\n"
        self.assertBroken(self.build(style=style), "second row")

    def test_a_smaller_logo_on_a_narrow_screen(self):
        style = STYLE + "\n@media (max-width: 40rem) { .logo img { width: 7rem; } }\n"
        self.assertBroken(self.build(style=style), "the logo is 7rem wide")

    def test_a_larger_logo(self):
        style = STYLE.replace(".logo img { width: 7.5rem; }", ".logo img { width: 12.5rem; }")
        self.assertBroken(self.build(style=style), "the logo is 12.5rem wide")

    def test_good_that_is_not_green(self):
        tint = check_frame.rules(STYLE)
        current = next(
            d["--good-tint"] for m, s, d in tint if s.strip() == ":root" and "--good-tint" in d
        )
        style = STYLE.replace(f"--good-tint: {current}", "--good-tint: #e0ded1")
        self.assertBroken(self.build(style=style), 'the tint of "good" is #e0ded1')

    def test_a_page_that_follows_a_dark_setting(self):
        own = "@media (prefers-color-scheme: dark) { :root { --paper: #181b19; } }"
        self.assertBroken(self.build(own=own), "light only")

    def test_every_other_way_of_following_a_dark_setting(self):
        for own in (
            "@media not (prefers-color-scheme: light) { :root { --paper: #181b19; } }",
            ":root { color-scheme: light dark; }",
            ".card { color-scheme: dark; }",
            ":root { --paper: light-dark(#f0ebe1, #181b19); }",
        ):
            with self.subTest(own=own):
                self.assertBroken(self.build(own=own), "light only")

    def test_the_shared_sheet_no_longer_light_only(self):
        style = STYLE.replace("color-scheme: light;", "")
        self.assertBroken(self.build(style=style), "no longer light only")

    def test_a_site_that_restyles_the_frame_in_its_own_sheet(self):
        self.assertBroken(
            self.build(own=".masthead { padding: 2rem 0; }"), "sets a rule for the frame"
        )
        self.assertBroken(
            self.build(own=".footer-links a { color: red; }"), "sets a rule for the frame"
        )

    def test_a_page_that_restyles_the_frame(self):
        self.assertEqual(self.build(), [])
        self.assertBroken(
            self.build_with_page_style(".logo img { width: 3rem; }"), "sets a rule for the frame"
        )

    def build_with_page_style(self, css):
        shared = self.tmp / "style.css"
        conf = self.tmp / "config.json"
        colours = THEME.read(CONFIG)
        (self.site / "index.html").write_text(page(colours, style=css), encoding="utf-8")
        return check_frame.check(self.site, conf, shared, root=ROOT)

    def test_a_page_without_the_masthead(self):
        self.assertBroken(self.build(masthead=False), "masthead with the logo is missing")

    def test_a_page_that_does_not_say_light(self):
        self.assertBroken(self.build(meta=False), "light only")

    def test_a_page_without_the_index_colour(self):
        self.assertBroken(self.build(has_index=False), "does not carry the index colour")

    def test_a_terminal_the_colour_of_the_stage(self):
        colours = THEME.read(CONFIG)
        same = f":root{{--stage-well:{colours['index-dark']};}}"
        self.assertEqual(self.build(), [])
        self.assertBroken(self.build_with_page_style(same), "does not stand apart")

    def test_the_shared_sheet_missing_from_the_site(self):
        wrong = self.build()
        self.assertEqual(wrong, [])
        (self.site / "style.css").write_text(STYLE + "\n/* edited copy */\n", encoding="utf-8")
        conf, shared = self.tmp / "config.json", self.tmp / "style.css"
        self.assertBroken(
            check_frame.check(self.site, conf, shared, root=ROOT), "is the shared one"
        )


if __name__ == "__main__":
    unittest.main()
