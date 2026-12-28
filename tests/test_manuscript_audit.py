"""Run the public two-paper example using only an isolated standalone install."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ManuscriptReplay(unittest.TestCase):
    def test_installed_checker_offline(self):
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, "HOME": home}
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
                cwd=home,
                env=env,
                check=True,
            )
            checker = (
                Path(home) / ".agents/skills/research-paper/scripts/check_paper.py"
            )
            output = subprocess.check_output(
                [
                    sys.executable,
                    "-B",
                    "-S",
                    str(ROOT / "examples/manuscript-audit/demo.py"),
                    "--checker",
                    str(checker),
                    "--json",
                ],
                cwd=home,
                env=env,
                text=True,
            )
            reports = json.loads(output)
            for name, count, rows in (("loraplus", 16, {2, 3}), ("medsam", 18, {7, 9})):
                report = reports[name]
                self.assertTrue(report["restored"])
                self.assertTrue(report["clean"]["bibliography"][0]["matched"])
                self.assertEqual(report["clean"]["metadata"], "snapshot")
                self.assertEqual(len(report["tests"]), count)
                failures = report["tests"]["swap"]
                self.assertEqual(sum(x["kind"] == "possible-swap" for x in failures), 1)
                self.assertEqual(
                    {
                        int(x["detail"].rsplit(":", 1)[-1])
                        for x in failures
                        if x["kind"] == "result-mismatch"
                    },
                    rows,
                )
