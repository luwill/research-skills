"""Two real teaching drafts and deliberate changes, using a standalone installation."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "examples" / "paper-development"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class DevelopmentReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.base = Path(tmp.name)
        cls.env = {**os.environ, "HOME": str(cls.base)}
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-S",
                str(ROOT / "scripts/install.py"),
                "--host",
                "codex",
                "research-paper",
            ],
            env=cls.env,
            cwd=cls.base,
            check=True,
        )
        cls.skill = cls.base / ".agents/skills/research-paper"
        cls.cmd = [
            sys.executable,
            "-B",
            "-S",
            str(cls.skill / "scripts/develop_paper.py"),
            "--project",
            str(ROOT / "examples/manuscript-audit/medsam"),
            "--source-root",
            str(ROOT / "examples/paper-audit"),
        ]

    def test_replay_isolated_install(self):
        dest = self.base / "full"
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-S",
                str(CASES / "demo.py"),
                "--out",
                str(dest),
                "--skill",
                str(self.skill),
            ],
            env=self.env,
            cwd=self.base,
            check=True,
        )
        for slug, pairs, issues in [("loraplus", 4, 2), ("medsam", 12, 3)]:
            d = dest / slug
            s = read(d / "summary.json")
            self.assertEqual(s["pairs"], pairs)
            self.assertEqual(list(s["works"].values()).count("prior"), 3)
            self.assertEqual(
                s["verdicts"], {"C1": "retain", "C2": "narrow", "C3": "withdraw"}
            )
            self.assertEqual(
                [x["severity"] for x in s["actions"]].count("major"), issues
            )
            self.assertEqual(len(s["actions"]), 4)
            if slug == "medsam":
                self.assertEqual(s["works"]["W4"], "context")
            doc = (d / "revised.md").read_text(encoding="utf-8")
            for x in s["actions"]:
                self.assertIn(x["quote"], doc.splitlines()[x["line"] - 1])
            old = (
                ROOT / "examples/manuscript-audit" / slug / "paper_draft.md"
            ).read_text(encoding="utf-8")
            self.assertEqual(
                doc.split("## Discussion")[0], old.split("## Discussion")[0]
            )
            self.assertIn("模拟同行评审", (d / "review.md").read_text(encoding="utf-8"))
            for name in ("paper_draft", "revised"):
                audit = read(d / (name + ".audit.json"))
                self.assertTrue(audit["passed"])
                self.assertEqual(audit["mode"], "strict")
                self.assertTrue(all(x["matched"] for x in audit["results"]))

    def test_preparation_and_no_overwrite(self):
        dest = self.base / "brief"
        cmd = [*self.cmd, "--out", str(dest)]
        subprocess.run(cmd, env=self.env, check=True)
        self.assertIn("anchors", read(dest / "support-template.json"))
        self.assertEqual(
            read(dest / "plan-template.json")["input_sha256"],
            read(dest / "facts.json")["draft_sha256"],
        )
        blocked = subprocess.run(
            cmd, env=self.env, check=False, capture_output=True, text=True
        )
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("new output", blocked.stderr)

    def test_mutations_fail_closed(self):
        cases = [
            ("analysis", ("anchors", 0, "locator"), "p. 999 Fig. 99", "source field"),
            ("analysis", ("anchors", 0, "quote"), "Imaginary evidence", "source field"),
            (
                "analysis",
                ("paragraphs", 0, "text"),
                "An edit.\n  ## Data availability",
                "structure",
            ),
            ("analysis", ("paragraphs", 1, "claims"), ["C3"], "withdrawn"),
            (
                "analysis",
                ("paragraphs", 0, "text"),
                "An isolated result.",
                "citation-link-stale",
            ),
            ("analysis", ("paragraphs", 0, "results"), ["M6"], "named results"),
            ("analysis", ("paragraphs", 3, "moves"), ["boundary"], "Discussion lacks"),
            ("analysis", ("claims", 0, "against"), ["W4"], "no earlier comparison"),
            (
                "analysis",
                ("anchors", 0, "reading"),
                "Different interpretation",
                "different evidence",
            ),
            ("support", ("support", 0, "status"), "pending", "missing status"),
            ("support", ("anchors", "E2", "sha256"), "wrong", "PDF version"),
            ("reviews", ("reviews", 0, "role"), "statistics", "Expected methods"),
            (
                "reviews",
                ("reviews", 1, "issues", 0, "quote"),
                "not in manuscript",
                "missing quote",
            ),
            ("reviews", ("reviews", 2, "issues", 0, "basis"), ["E99"], "unknown basis"),
        ]
        for idx, (kind, keys, value, reason) in enumerate(cases):
            with self.subTest(kind=kind, path=keys):
                files = {
                    k: CASES / "medsam" / (k + ".json")
                    for k in ("analysis", "support", "reviews")
                }
                obj = read(files[kind])
                parent = obj
                for k in keys[:-1]:
                    parent = parent[k]
                parent[keys[-1]] = value
                files[kind] = self.base / "bad.json"
                files[kind].write_text(json.dumps(obj), encoding="utf-8")
                dest = self.base / f"fail-{idx}"
                cmd = [
                    *self.cmd,
                    "--out",
                    str(dest),
                    "--plan",
                    str(files["analysis"]),
                    "--reviews",
                    str(files["reviews"]),
                    "--support",
                    str(files["support"]),
                ]
                result = subprocess.run(
                    cmd,
                    cwd=self.base,
                    env=self.env,
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 1)
                self.assertIn(reason, result.stderr)
                self.assertFalse(dest.exists())
