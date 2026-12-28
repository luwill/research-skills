"""Exercise argument checks without using the two real papers as answer keys."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import develop_paper as dev


class SectionTests(unittest.TestCase):
    def test_indented_disclosures_survive(self):
        for heading in (
            "## Data availability",
            "   ## Conflicts",
            "  # References",
            " ## 利益冲突",
            "Data access\n---------------",
        ):
            with self.subTest(heading=heading):
                suffix = heading + "\nDo not remove this disclosure.\n"
                result = dev.replace_discussion(
                    "## 4. Discussion\nold\n### Notes\nold\n" + suffix, "NEW"
                )
                self.assertEqual(result, "## 4. Discussion\n\nNEW\n\n" + suffix)

    def test_zh_and_fenced_examples(self):
        before = "~~~markdown\n## Discussion\n~~~\n   ## 讨论\n"
        self.assertEqual(
            dev.replace_discussion(before + "旧\n", "新"), before + "\n新\n"
        )

    def test_prevent_ambiguous_replacement(self):
        for draft in (
            "## Results\nx",
            "## Discussion\nx\n## 讨论\ny",
            "## Discussion and Conclusion\na",
            "## Discussion\n~~~\n",
        ):
            with self.subTest(draft=draft), self.assertRaises(ValueError):
                dev.replace_discussion(draft, "new")


class ArgumentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.work = {
            "id": "W1",
            "title": "Earlier",
            "date": "2020-01-01",
            "url": "https://example.org/one",
            "known": "One encoder",
            "locator": "Methods",
            "overlap": "Shared encoder",
            "difference": "New loss",
        }
        self.c = {
            "id": "C1",
            "against": ["W1"],
            "anchors": ["E1"],
            "claim": "New loss",
            "verdict": "narrow",
            "limit": "Other components changed",
            "test": "Hold encoder fixed",
            "defensible": "A loss contrast",
        }
        self.plan = {
            "title": "Article",
            "cutoff": "2021-01-01",
            "cutoff_url": "https://example.org/target",
            "search_scope": "One related method",
            "works": [self.work],
            "claims": [self.c],
        }
        self.a = {
            "key": "paper",
            "locator": "p. 1 Table 1",
            "quote": "test probe",
            "reading": "Scoped result",
        }

    def run_matrix(self):
        return dev.novelty(self.plan, {}, {"E1": self.a}, self.root)

    def test_prior_but_not_same_day(self):
        self.assertEqual(self.run_matrix()[0]["W1"], "prior")
        for date in ("2021-01-01", "2021-01-02"):
            self.work["date"] = date
            with self.assertRaisesRegex(ValueError, "earlier"):
                self.run_matrix()

    def test_cannot_compare_with_target_or_duplicate(self):
        self.work["url"] = self.plan["cutoff_url"]
        with self.assertRaisesRegex(ValueError, "own predecessor"):
            self.run_matrix()
        self.work["url"] = "https://arxiv.org/abs/1234.56789v1"
        self.plan["works"].append(
            {**self.work, "id": "W2", "url": "https://arxiv.org/abs/1234.56789v2"}
        )
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.run_matrix()

    def test_no_unsupported_priority(self):
        for text in ("The first method to do X", "首次实现", "Clinically proven"):
            self.c["defensible"] = text
            with (
                self.subTest(text=text),
                self.assertRaisesRegex(ValueError, "unbounded"),
            ):
                self.run_matrix()

    def test_withdraw_rejects_surviving_copy(self):
        self.c["verdict"] = "withdraw"
        with self.assertRaisesRegex(ValueError, "withdrawn"):
            self.run_matrix()
        del self.c["defensible"]
        self.run_matrix()
        self.assertNotIn(
            "A loss contrast", (self.root / "novelty.md").read_text(encoding="utf-8")
        )

    def test_unsupported_links(self):
        for name in ("against", "anchors", "results"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "unknown"):
                self.c[name] = ["missing"]
                self.run_matrix()
            self.c.pop(name)
            self.c.update(against=["W1"], anchors=["E1"])

    def test_draft_anchor_must_match_original_line(self):
        data = {
            "cutoff": "2021",
            "cutoff_url": "https://example.org",
            "anchors": {
                "E1": {
                    "key": "draft",
                    "locator": "L2",
                    "quote": "observed",
                    "sha256": dev.digest("title\nobserved"),
                }
            },
        }
        for text in ("title\nobserved", "observed\ntitle"):
            plan = {"anchors": [{"id": "E1", "reading": "check"}], "works": []}
            if text.startswith("title"):
                dev.extend_evidence(data, plan, {}, text, self.root)
            else:
                with self.assertRaisesRegex(ValueError, "draft text changed"):
                    dev.extend_evidence(data, plan, {}, text, self.root)

    def test_only_matched_arms_can_be_subtracted(self):
        def row(value, **fields):
            exp = {
                "model": "A",
                "dataset": "data",
                "setting": "control",
                "metric": "Dice",
                **fields,
            }
            return {
                "experiment": exp,
                "expected": value,
                "expected_unit": "percent",
                "citekey": "demo",
            }

        data = {
            "A": row("85.6"),
            "B": row("86.5", setting="proposed"),
            "C": row("90", dataset="other"),
            "D": row("96", model="X", version="v2"),
            "E": {**row("0.8", model="Y"), "expected_unit": "fraction"},
        }
        self.assertEqual(
            dev.contrasts(data),
            [
                {
                    "axis": "setting",
                    "left": "A",
                    "right": "B",
                    "difference": "0.9",
                    "unit": "pp",
                }
            ],
        )

    def test_stale_reviews_fail_before_rendering(self):
        p = self.root / "reviews.json"
        p.write_text(json.dumps({"sha256": dev.digest("draft"), "basis_sha256": "old"}))
        for draft, basis in (("draft", "changed"), ("revised", "old")):
            with self.assertRaisesRegex(ValueError, "different"):
                dev.peer_review(p, draft, basis, {}, {}, self.root)
