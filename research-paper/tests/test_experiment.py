"""Recalculations from tiny artificial exports. No network or linked clinical records."""

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import experiment as exp
import revise_paper as rev


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.raw = self.root / "sample.csv"
        self.raw.write_text(
            "unit,visit,before,after\none,x,1,5\none,y,1,3\ntwo,x,1,0\n"
        )
        self.spec = {
            "id": "D",
            "model": "pair",
            "metric": "change",
            "source": "s",
            "unit": "scalar",
            "setting": "visits",
            "aggregate": "paired_mean",
            "value": {"difference": ["after", "before"]},
            "unit_key": "unit",
            "repeat_key": "visit",
            "expected_rows": 3,
            "expected_units": 2,
        }
        self.plan = {
            "dataset": "demo",
            "split": "dev",
            "version": "v1",
            "sources": [{"id": "s", "file": "sample.csv"}],
            "analyses": [self.spec],
        }

    def calculate(self, folder="run"):
        path = self.root / folder
        exp.publish(
            path, lambda stage: exp.analyze(copy.deepcopy(self.plan), self.root, stage)
        )
        return exp.load(path / "statistics.json")["D"]

    def test_unbalanced_weighting(self):
        paired = self.calculate()
        self.assertEqual(paired["statistics"]["estimate"], 1)
        self.assertEqual(paired["units"], 2)
        self.assertEqual(paired["locators"], ["row 2", "row 3", "row 4"])
        self.spec["aggregate"] = "mean"
        self.assertAlmostEqual(self.calculate("row")["statistics"]["estimate"], 5 / 3)
        self.assertNotIn("one", (self.root / "run/statistics.json").read_text())

    def test_replay_input_change(self):
        self.calculate()
        self.plan = exp.load(self.root / "run/experiment.json")
        self.raw.write_text(self.raw.read_text().replace("1,5", "1,8"))
        with self.assertRaisesRegex(ValueError, "source changed"):
            self.calculate("again")
        self.assertFalse((self.root / "again").exists())

    def test_no_overwrite(self):
        self.calculate()
        with self.assertRaisesRegex(ValueError, "new output"):
            self.calculate()

    def test_degenerate_denominator_and_missing_pair(self):
        self.spec.update(aggregate="mean", value={"ratio": ["before", "after"]})
        with self.assertRaisesRegex(ValueError, "denominator"):
            self.calculate()
        self.spec["value"] = {"difference": ["before", "other"]}
        with self.assertRaisesRegex(ValueError, "Missing field"):
            self.calculate()

    def test_boundaries(self):
        for change in [
            {"expected_units": 1},
            {"expected_rows": 4},
            {"repeat_key": "unit"},
            {"repeat_key": ""},
            {"unit_key": ""},
            {"digits": 20},
            {"where": {"visit": "never"}},
            {"aggregate": "median", "inference": {}},
            {"aggregate": "count"},
            {"where": {"visit": "x", "missing": "Y"}},
            {"unexpected": 5},
        ]:
            with self.subTest(change=change):
                self.plan["analyses"] = [dict(self.spec, **change)]
                with self.assertRaises(ValueError):
                    self.calculate()

    def test_malformed_exports(self):
        for text in [
            "u,u\n1,2\n",
            "x,y\n1\n",
            "x\n1,2\n",
            "x\n",
            "unit,visit,before,after\none,x,1,NaN\none,y,1,3\ntwo,x,1,0\n",
        ]:
            self.raw.write_text(text)
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.calculate()

    def test_json_nested_and_json_lines(self):
        vals = [{"x": {"a": 2, "b": 3}}, {"x": {"a": 4, "b": 3}}]
        self.spec.update(
            aggregate="sum", value={"absolute_error": ["x.a", "x.b"]}, expected_rows=2
        )
        for k in ["repeat_key", "unit_key", "expected_units"]:
            del self.spec[k]
        for ext in ["json", "jsonl"]:
            source = {"id": "s", "file": "run." + ext}
            content = "\n".join(map(json.dumps, vals))
            if ext == "json":
                source["path"] = "body.runs"
                content = json.dumps({"body": {"runs": vals}})
            self.plan["sources"] = [source]
            (self.root / source["file"]).write_text(content)
            result = self.calculate(ext)
            self.assertEqual(result["statistics"]["estimate"], 2)
            self.assertEqual(
                result["locators"][1], "line 2" if ext == "jsonl" else "body.runs[1]"
            )

    def test_duplicate_json_key(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            list(exp.records(b'{"x":1,"x":2}', ".json", ""))

    def test_source_escape(self):
        self.plan["sources"][0]["file"] = "../raw.csv"
        with self.assertRaisesRegex(ValueError, "inside"):
            self.calculate()

    def test_resampling(self):
        self.spec["inference"] = {
            "independent": True,
            "seed": 72,
            "draws": 2000,
            "sign_flip": "symmetric",
        }
        self.spec["emit"] = {"estimate": "D", "lower": "Lo", "upper": "Hi", "p": "P"}
        self.assertEqual(
            self.calculate()["statistics"],
            {"estimate": 1, "lower": -1, "upper": 3, "p": 1},
        )
        self.assertEqual(
            self.calculate("repeat"), exp.load(self.root / "run/statistics.json")["D"]
        )
        self.assertEqual(
            (self.root / "run/results_ledger.csv").read_text().count("verified"), 4
        )
        self.assertEqual(
            exp.inference(self.spec["inference"], [1, 1, 1], True)["p"], 0.25
        )
        self.spec["inference"]["independent"] = False
        with self.assertRaisesRegex(ValueError, "Independent"):
            self.calculate("invalid")

    def test_signed_test_refuses_row_or_excess_units(self):
        settings = {
            "independent": True,
            "seed": 10,
            "draws": 1000,
            "sign_flip": "symmetric",
        }
        for values, paired in [([1], True), ([1, 1], False), ([1] * 19, True)]:
            with self.assertRaises(ValueError):
                exp.inference(settings, values, paired)

    def test_unit_scale_and_filtered_counts(self):
        self.spec.update(
            aggregate="mean",
            value={"above": ["after", "before"]},
            unit="percent",
            digits=2,
        )
        self.calculate()
        self.assertIn(",66.67,", (self.root / "run/statistics.csv").read_text())
        self.spec.update(
            aggregate="count",
            include={"below": ["after", "before"]},
            unit="count",
            expected_rows=1,
            expected_units=1,
        )
        del self.spec["value"]
        self.assertEqual(self.calculate("selected")["statistics"]["estimate"], 1)


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.actions = [{"id": "S"}]
        self.patch = {"match": "old", "replace": "{{original}} {{D}}"}
        self.items = [
            {"id": "S", "state": "addressed", "reply": "Edited.", "edits": [self.patch]}
        ]
        self.mapping = {"D": {"value": "14", "unit": "percent", "setting": "Seed A"}}

    def apply(self):
        return rev.apply_changes("Intro\nold", self.actions, self.items, self.mapping)

    def test_figures_resolve_in_both_drafts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, paper, reviewed = [
                root / n for n in ("source", "paper", "reviewed")
            ]
            (source / "fig").mkdir(parents=True)
            (source / "fig/a.png").write_bytes(b"fixture")
            rev.copy_figures("![plot](fig/a.png)", source, paper, reviewed)
            for draft in (paper, reviewed):
                self.assertEqual((draft / "fig/a.png").read_bytes(), b"fixture")
            with self.assertRaises(ValueError):
                rev.copy_figures("![plot](../a.png)", source, paper, reviewed)

    def test_bound_values(self):
        text, edits, _ = self.apply()
        self.assertEqual(text, "Intro\nold 14%<!--result:D-->")
        self.assertEqual(edits[0]["line"], 2)
        self.assertEqual(edits[0]["results"], ["D"])

    def test_preserved_heading_is_not_the_change(self):
        self.patch["replace"] = "{{original}}\n\nAdded {{D}}\nMore data"
        _, edits, _ = self.apply()
        self.assertEqual((edits[0]["line"], edits[0]["last_line"]), (4, 5))

    def test_no_silent_changes(self):
        for patch in [
            {"match": "not here"},
            {"replace": "{{Other}}"},
            {"replace": "{{original}}"},
            {"replace": "95%"},
            {"replace": "未标记12例"},
            {"replace": "<!--result:D-->"},
            {"replace": "{{setting:D}}"},
        ]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                self.items[0]["edits"] = [dict(self.patch, **patch)]
                self.apply()

    def test_overlapping(self):
        self.items[0]["edits"].append({"match": "ol", "replace": "new"})
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            self.apply()

    def test_unresolved_requires_remaining_evidence(self):
        self.items[0]["state"] = "partial"
        with self.assertRaisesRegex(ValueError, "remaining"):
            self.apply()
        self.items[0]["remaining"] = "Missing cohort."
        self.apply()
        self.items[0]["state"] = "open"
        with self.assertRaisesRegex(ValueError, "state"):
            self.apply()

    def test_missing_issue(self):
        self.actions.append({"id": "X"})
        with self.assertRaisesRegex(ValueError, "every"):
            self.apply()
