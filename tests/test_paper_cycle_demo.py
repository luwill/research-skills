"""Check the v0.2.0 case against an isolated install and the two README charts."""

import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "examples/paper-cycle"


class PaperCycleDemo(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)

    def call(self, *args, ok=True):
        proc = subprocess.run(
            [sys.executable, "-B", "-S", *args],
            cwd=self.home,
            env={**os.environ, "HOME": str(self.home)},
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode == 0, ok, proc.stdout + proc.stderr)
        return proc

    def test_installed_replay(self):
        self.call(ROOT / "scripts/install.py", "--host", "claude", "research-paper")
        skill = self.home / ".claude/skills/research-paper"
        out = self.home / "paper 审稿 #1"
        args = [CASE / "demo.py", "--skill", skill, "--out", out]
        self.call(*args)
        with (out / "observations.csv").open(encoding="utf-8") as file:
            observations = list(csv.DictReader(file))
        self.assertEqual(len(observations), 16)
        # Recover per-target hits independently of the summary rows.
        correct = {}
        for row in observations:
            target = row["target"]
            hits = correct.setdefault(target, [0, 0, 0])
            hits[0] += row["title_pick"] == target
            hits[1] += row["author_pick"] == target
            hits[2] += 1
        self.assertEqual(
            correct,
            {
                **{target: [2, 5, 5] for target in "AB"},
                **{target: [1, 0, 1] for target in "CDEF"},
                **{target: [1, 1, 1] for target in "GH"},
            },
        )
        audit = json.loads(
            (out / "revision/paper_draft.audit.json").read_text(encoding="utf-8")
        )
        self.assertTrue(audit["passed"])
        self.assertEqual(audit["metadata"], "snapshot")
        self.assertTrue(audit["bibliography"][0]["matched"])
        self.assertEqual(
            {result["claim"]: result["actual"] for result in audit["results"]},
            {
                "QTitle": "62.5",
                "QAuthor": "75",
                "QDiff": "12.5",
                "TTitle": "85",
                "TAuthor": "50",
                "TDiff": "-35",
            },
        )
        summary = json.loads(
            (out / "revision/summary.json").read_text(encoding="utf-8")
        )
        self.assertEqual(summary["open"], ["D4"])
        self.assertEqual({e["issue"] for e in summary["edits"]}, {"M1", "S1"})
        self.assertIn(
            "TDiff", (out / "revision/revision.diff").read_text(encoding="utf-8")
        )
        findings = json.loads(
            (out / "negative-control.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            {x["kind"] for x in findings}, {"inconsistent-result", "result-mismatch"}
        )
        self.assertTrue(any("statistics-2.csv:4" in x["detail"] for x in findings))
        self.call(*args, ok=False)

    def test_changed_query_stops_replay(self):
        case = self.home / "case"
        shutil.copytree(CASE, case)
        queries = case / "queries.csv"
        queries.write_text(
            queries.read_text(encoding="utf-8").replace("Aster", "Vale", 1),
            encoding="utf-8",
        )
        proc = self.call(case / "demo.py", "--skill", ROOT / "research-paper", ok=False)
        self.assertIn("Input changed: queries.csv", proc.stderr)

    def test_example_and_charts_in_both_languages(self):
        self.call(CASE / "draw_results.py")
        for lang, path in [("en", "README.md"), ("zh", "README.zh-CN.md")]:
            readme = (ROOT / path).read_text(encoding="utf-8")
            for suffix in ["", "-mobile"]:
                self.assertIn(
                    f"examples/paper-cycle/weights-{lang}{suffix}.svg", readme
                )
            self.assertIn("docs/releases/v0.2.0.md", readme)
            self.assertIn("python3 -B -S examples/paper-cycle/demo.py", readme)
