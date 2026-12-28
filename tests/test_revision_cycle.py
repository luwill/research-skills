"""Exercise the installed offline tools using an explicitly synthetic supplement."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RevisionCycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.home = Path(tmp.name)
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-S",
                ROOT / "scripts/install.py",
                "--host",
                "codex",
                "research-paper",
            ],
            cwd=cls.home,
            env={**os.environ, "HOME": str(cls.home)},
            check=True,
        )
        cls.skill = cls.home / ".agents/skills/research-paper"
        cls.scripts = cls.skill / "scripts"
        assets = ROOT / "examples"
        inputs = assets / "paper-development/medsam"
        cls.review = [
            "--project",
            assets / "manuscript-audit/medsam",
            "--source-root",
            assets / "paper-audit",
            "--plan",
            inputs / "analysis.json",
            "--support",
            inputs / "support.json",
            "--reviews",
            inputs / "reviews.json",
        ]
        doc = (cls.skill / "references/EXPERIMENT_REVISION.md").read_text(
            encoding="utf-8"
        )
        for ext, name in [("csv", "scores.csv"), ("json", "plan.json")]:
            (cls.home / name).write_text(
                doc.split("```" + ext + "\n", 1)[1].split("```", 1)[0], encoding="utf-8"
            )
        cls.call("experiment", "--plan", "plan.json", "--root", ".", "--out", "stats")
        cls.review.extend(["--experiment", "stats", "--data-root", "."])
        cls.call("revise_paper", *cls.review, "--out", "prepare")

    @classmethod
    def call(cls, script, *args, ok=True):
        proc = subprocess.run(
            [sys.executable, "-B", "-S", cls.scripts / (script + ".py"), *args],
            cwd=cls.home,
            capture_output=True,
            text=True,
            check=False,
        )
        if ok != (proc.returncode == 0):
            raise AssertionError(proc.stderr)
        return proc.stderr

    def changes(self):
        packet = json.loads((self.home / "prepare/changes-template.json").read_text())
        for item in packet["replies"]:
            item.update(
                reply="This requires further measurements.",
                remaining="Collect independent material.",
            )
        packet["replies"][0].update(
            state="partial",
            edits=[
                {
                    "match": "## Methods",
                    "replace": "{{original}}\n\nIndependent synthetic arithmetic check only. The mean change was {{Delta}}.",
                }
            ],
        )
        return packet

    def run_packet(self, packet, folder, ok=True):
        file = self.home / (folder + ".json")
        file.write_text(json.dumps(packet))
        result = self.call(
            "revise_paper", *self.review, "--changes", file, "--out", folder, ok=ok
        )
        self.assertEqual((self.home / folder).exists(), ok)
        return result

    def test_replay(self):
        self.run_packet(self.changes(), "edited")
        dest = self.home / "edited"
        audit = json.loads((dest / "paper_draft.audit.json").read_text())
        (extra,) = [row for row in audit["results"] if row["claim"] == "Delta"]
        self.assertEqual(extra["actual"], "0.025")
        self.assertIn(f"L{extra['line']}", (dest / "response.md").read_text())
        self.assertEqual(
            len(json.loads((dest / "summary.json").read_text())["open"]), 4
        )
        self.assertNotIn(
            "synthetic arithmetic", (dest / "reviewed/revised.md").read_text()
        )
        self.call(
            "check_paper",
            "edited/paper/paper_draft.md",
            "--ledger",
            "edited/paper/results_ledger.csv",
            "--bib",
            "edited/paper/references.bib",
            "--strict",
        )

    def test_refuse_plan_drift(self):
        for field in [
            "manuscript_sha256",
            "basis_sha256",
            "experiment_sha256",
            "project_sha256",
            "reviews_sha256",
        ]:
            packet = self.changes()
            packet[field] = "bad"
            self.assertIn("different", self.run_packet(packet, field, False))

    def test_protected_citation_and_missing_binding(self):
        for i, edit in enumerate(
            [
                {
                    "match": "The MedSAM external examples",
                    "replace": "{{original}} calculated {{Delta}}",
                },
                {"match": "## Methods", "replace": "{{original}}\n\nNo experiment."},
            ]
        ):
            packet = self.changes()
            packet["replies"][0]["edits"] = [edit]
            self.assertIn("failed P0", self.run_packet(packet, f"failed{i}", False))
