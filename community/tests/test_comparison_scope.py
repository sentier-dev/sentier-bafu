"""The case selector distinguishes measured patch effects from evidence alone."""

import itertools
import json
import sys
import tomllib
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from sitebuild import comparison


class ComparisonScopeTests(unittest.TestCase):
    def test_counts_only_run_with_no_download_page(self):
        site = SimpleNamespace(walk_page="build.html", patched_page=None, triage={"findings": []})
        diagnostics = {
            "title": "Measured build", "states": [{"label": "Reference"}, {"label": "Rebuild"}],
            "items_count": {"all": 4}, "item": {"one": "product", "many": "products"},
            "indicators": [{"id": "test", "name": "Impact"}], "steps": [{}],
            "counts": {"total": {"test": {"classes": {"agrees": 3, "differs": 1}}}},
        }
        html = comparison.opening(site, None, diagnostics, ("build.html#run", "Run"),
                                  {"headline_indicator": "test", "reference_url": "reference.html",
                                   "reference_label": "Published reference results"}, str)
        self.assertIn('href="build.html">Build</a>', html)
        self.assertIn('href="build.html#run">Build record', html)
        self.assertIn('href="reference.html">Published reference results</a>', html)
        self.assertIn("4 products", html)
        self.assertIn("Agrees 3 · Differs 1", html)

    def cards(self, before="BAFU:2026 v1", **sides):
        root = Path(__file__).resolve().parents[2]
        site = SimpleNamespace(
            root=root, config=json.loads((root / "site/config.json").read_text()),
            target=lambda link, source: (link, False))
        config = site.config["comparison_page"]
        if sides:
            config = {"sides": {**config["sides"], **sides}}
        data = {"before": {"label": before, "about": "What the run says of it."},
                "after": {"label": "Patched copy", "about": None}}
        return comparison.state_cards(site, data, None, config, str)

    def test_the_first_card_names_the_published_release_links_it_and_says_what_was_done(self):
        before, after = self.cards().split('<div class="comparison-state"')[1:]
        self.assertIn('comparison-state-name">BAFU:2026 Version 1</strong>', before)
        self.assertIn('href="https://nexus.openlca.org/database/BAFU"', before)
        self.assertIn('datetime="2026-06-22"', before)
        self.assertIn("Not the newer Version 2", before.partition("<details")[0])
        self.assertIn("No import fixes, no patches", before.partition("<details")[0])
        self.assertNotIn("<details open", before + after)
        for said in ("linked to an EF 3.1 flow", "Not applied", "Version 2", "<code>bafu-2026</code>"):
            self.assertIn(said, before)
        self.assertNotIn("What the run says of it", before)
        self.assertNotIn("nexus.openlca.org", after)
        self.assertIn("<code>bafu-2026-v1-patched</code>", after)

    def test_a_run_of_another_release_is_not_described_as_this_one(self):
        cards = self.cards(before="BAFU:2026 v2")
        self.assertIn('comparison-state-name">BAFU:2026 v2</strong>', cards)
        self.assertIn("What the run says of it", cards)
        self.assertNotIn("nexus.openlca.org", cards)
        self.assertNotIn("Version 1", cards)
        with self.assertRaisesRegex(ValueError, "does not have: 2031-v1"):
            self.cards(release="2031-v1")

    def test_the_card_names_the_flow_links_the_build_uses(self):
        root = Path(__file__).resolve().parents[2]
        pins = tomllib.loads((root / "src/bafu_brightway/sources.toml").read_text())["source"]
        commit = next(p["ref"] for p in pins if p["name"] == "sentier-mappings")
        text = (root / "site/comparison/before.md").read_text()
        self.assertIn(f"sentier-mappings/tree/{commit}/data/bafu-2026-v1__ef-3.1", text)
        self.assertIn(f"sentier-mappings at {commit[:7]}]", text)
        measured = (root / "docs/brightway-build.md").read_text()
        self.assertIn("| BAFU flows linked to an EF 3.1 flow | 2,566 of 2,679 |", measured)
        self.assertIn("2,566 of the 2,679 elementary flows", text)
        self.assertIn(f"The other {2679 - 2566} count in no result", text)

    def test_a_zero_change_measurement_requires_a_recorded_cause(self):
        site = SimpleNamespace(label=str)
        case = {"id": "F1", "stage": "filed", "patches": [{"id": "0001", "slug": "heat"}]}
        data = {"items": {"one": "dataset", "many": "datasets"},
                "causes": [{"id": "0001-heat", "title": "Heat input", "moved": 0, "rows": 1}]}
        measured = comparison.case_result(site, case, data)
        self.assertIn("0 datasets with changed impact results", measured)
        no_cause = comparison.case_result(site, case, None)
        self.assertIn("no separate impact measurement", no_cause)
        self.assertNotIn("0 datasets", no_cause)
        self.assertIn('href="cases/F1.html#case-sources"', no_cause)


    def test_every_registered_case_selection_has_its_own_audited_build(self):
        root = Path(__file__).resolve().parents[2]
        config = json.loads((root / "site/config.json").read_text())["verified_build"]["step_diagnostics"]
        sets = json.loads((root / config["case_sets"]["snapshot"]).read_text())
        builds = {frozenset(b["patches"]): b for b in sets["builds"]}
        cases = sets["cases"]
        for size in range(len(cases) + 1):
            for chosen in itertools.combinations(cases, size):
                wanted = frozenset(p for case in chosen for p in cases[case])
                build = builds[wanted]
                self.assertEqual(len(build["inventory_sha256"]), 64)
                outcome = sets["outcomes"][build["score_sha256"]]
                self.assertEqual(set(outcome["by_indicator"]), set(sets["indicators"]))
                self.assertLessEqual(set(outcome["rows"]), set(sets["listed_datasets"]))
        # Non-adjacent cases retain their joint result, and metadata fixes still record inventory edits.
        strawberry = builds[frozenset(cases["F1"] + cases["F8"])]
        self.assertEqual(sum(sets["outcomes"][strawberry["score_sha256"]]["by_indicator"].values()), 75)
        locations = builds[frozenset(cases["F3"])]
        self.assertEqual((locations["edits"], locations["datasets_edited"]), (25, 25))
        self.assertEqual(sets["outcomes"][locations["score_sha256"]]["changed_datasets"], 0)
        site = SimpleNamespace(root=root, config={"verified_build": {"step_diagnostics": config}})
        self.assertIsNone(comparison.measured_sets(site, {}, {"different": "release"}, {"steps": []}))
