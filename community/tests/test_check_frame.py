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


SHEET = '<link rel="stylesheet" href="style.css">'


def page(colours, *, meta=True, masthead=True, has_index=True, style="", sheets=SHEET):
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
        f'<!doctype html><html lang="en"{mark}><head>{head}{sheets}'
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

    def test_the_frame_restyled_inside_another_block(self):
        for own in (
            "@supports (display:grid){.masthead{padding:9rem}}",
            "@layer x{.logo img{width:3rem}}",
            "@container (min-width:1px){.nav{display:none}}",
            "@media print{@supports (display:grid){.footer{display:none}}}",
            "@scope (.masthead){img{width:3rem}}",
            ".card{color:red;.logo img{width:3rem}}",
            ".logo{img{width:3rem}}",
            ".logo{@media print{width:3rem}}",
        ):
            with self.subTest(own=own):
                self.assertBroken(self.build(own=own), "sets a rule for the frame")

    def test_the_frame_restyled_after_something_that_is_not_a_rule(self):
        for before in (
            '@charset "utf-8";',
            '@import "more.css";',
            "@layer a, b;",
            '.a::before{content:"}"}',
            '.a::before{content:"/*"}',
            ".a{background:url(data:image/svg+xml;utf8,{)}",
            ".a{color:red}}",
        ):
            with self.subTest(before=before):
                own = before + ' .logo img{width:2rem} .b::before{content:"*/"}'
                self.assertBroken(self.build(own=own), "sets a rule for the frame")

    def test_the_shared_sheet_changed_inside_another_block(self):
        for added, words in (
            ("@supports (display:grid){.logo img{width:3rem}}", "the logo is 3rem wide"),
            ("@layer x{.masthead-in{flex-wrap:wrap}}", "second row"),
            ("@container (max-width:40rem){.masthead-in{flex-wrap:wrap}}", "second row"),
            (".logo{img{width:3rem}}", "the logo is 3rem wide"),
        ):
            with self.subTest(added=added):
                self.assertBroken(self.build(style=STYLE + added), words)

    def test_a_token_of_the_frame_given_another_value(self):
        for own in (
            ":root{--good-tint:#e0ded1}",
            "html{--index:#ff0000}",
            "body{--line:red}",
            "@media print{:root{--paper:#fff}}",
            "*{--surface:#eee}",
        ):
            with self.subTest(own=own):
                self.assertBroken(self.build(own=own), "of the shared style sheet")
                self.assertBroken(self.build_with_page_style(own), "its <style> sets --")
        own = ":root{--panel:#eee}.card{color:var(--index)}.listing.of-cases{--cols:1fr 2fr}"
        self.assertEqual(self.build(own=own), [], "a name of its own, or one that is offered")
        html = self.site / "index.html"
        html.write_text(
            html.read_text(encoding="utf-8").replace("<body>", '<body style="--index:red">'),
            encoding="utf-8",
        )
        conf, shared = self.tmp / "config.json", self.tmp / "style.css"
        self.assertBroken(check_frame.check(self.site, conf, shared, root=ROOT), "<body style=")

    def test_a_sites_own_rules_may_stand_in_any_block(self):
        own = (
            '@charset "utf-8"; @import "more.css"; @font-face{font-family:X;src:url(x.woff2)}'
            "@supports (display:grid){.card{display:grid;.title{color:red}}}"
            "@keyframes in{from{opacity:0}to{opacity:1}} .navigator,.my-logo{color:red}"
        )
        self.assertEqual(self.build(own=own), [])

    def test_a_page_that_does_not_load_the_shared_sheet(self):
        own = '<link rel="stylesheet" href="own.css">'
        for sheets in (
            "",
            own,
            '<link rel="stylesheet" href="https://example.org/style.css">',
            '<link rel="stylesheet" href="style.css" media="print">',
            '<link rel="alternate stylesheet" href="style.css">',
            '<link rel="stylesheet" href="style.css" disabled>',
        ):
            with self.subTest(sheets=sheets):
                self.assertBroken(
                    self.build(own=".card{color:red}", sheets=sheets),
                    "does not load the shared style sheet",
                )

    def test_a_page_that_loads_its_own_sheet_first(self):
        own = '<link rel="stylesheet" href="own.css">'
        self.assertEqual(self.build(own=".card{color:red}", sheets=SHEET + own), [])
        self.assertBroken(
            self.build(own=".card{color:red}", sheets=own + SHEET),
            "loads own.css before the shared style sheet",
        )

    def test_every_way_a_page_may_link_the_shared_sheet(self):
        for sheets in (
            '<link rel="stylesheet" href="style.css?v=bc1f0ca583">',
            '<link rel="stylesheet" href="/sentier-bafu/style.css">',
            '<base href="/sentier-bafu/"><link rel="stylesheet" href="style.css">',
        ):
            with self.subTest(sheets=sheets):
                self.assertEqual(self.build(sheets=sheets), [])

    def test_a_page_in_a_folder(self):
        self.build()
        (self.site / "findings").mkdir()
        html = (self.site / "index.html").read_text(encoding="utf-8")
        conf, shared = self.tmp / "config.json", self.tmp / "style.css"
        inner = self.site / "findings" / "F1.html"
        inner.write_text(html.replace('"style.css"', '"../style.css"'), encoding="utf-8")
        self.assertEqual(check_frame.check(self.site, conf, shared, root=ROOT), [])

    def test_a_style_attribute_on_the_frame(self):
        self.build()
        file = self.site / "index.html"
        html = file.read_text(encoding="utf-8")
        conf, shared = self.tmp / "config.json", self.tmp / "style.css"
        for old, new in (
            ('alt="" width="120"', 'alt="" width="120" style="width:40px"'),
            ('<header class="masthead"', '<header class="masthead" style="padding:9rem"'),
            ("</a></div></header>", '</a><div><p style="margin:0">x</p></div></div></header>'),
            ('class="has-index"', 'class="has-index" style="--index:red"'),
        ):
            with self.subTest(new=new):
                self.assertEqual(html.count(old), 1)
                file.write_text(html.replace(old, new), encoding="utf-8")
                self.assertBroken(
                    check_frame.check(self.site, conf, shared, root=ROOT),
                    "styles an element of the frame",
                )
        outside = html.replace("<h1>", '<h1 style="color:red">')
        file.write_text(outside, encoding="utf-8")
        self.assertEqual(check_frame.check(self.site, conf, shared, root=ROOT), [])

    def test_line_endings_of_a_windows_checkout(self):
        self.build()
        conf, shared = self.tmp / "config.json", self.tmp / "style.css"
        ends = {"LF": STYLE.encode("utf-8")}
        ends["CRLF"] = ends["LF"].replace(b"\n", b"\r\n")
        for source, built in (("CRLF", "CRLF"), ("CRLF", "LF"), ("LF", "CRLF")):
            with self.subTest(source=source, built=built):
                shared.write_bytes(ends[source])
                (self.site / "style.css").write_bytes(ends[built])
                self.assertEqual(check_frame.check(self.site, conf, shared, root=ROOT), [])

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
