"""Run the proposal example through the same CLI used in the README."""

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = Path("examples/proposal")


def check_draft(filename: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            sys.executable,
            "research-proposal/scripts/check_proposal.py",
            EXAMPLE / filename,
        ],
        cwd=ROOT,
        capture_output=True,
        check=False,
        encoding="utf-8",
    )


class ProposalExampleTest(unittest.TestCase):
    def test_broken_reports_both_sides_of_the_mismatch(self):
        result = check_draft("broken.md")
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.assertRegex(result.stdout, r"FAIL \[citation-without-entry\].*\[3\]")
        self.assertRegex(result.stdout, r"FAIL \[entry-never-cited\].*\[2\]")
        self.assertIn("2 finding(s), 0 warning(s)", result.stdout)

    def test_fixed_passes_after_one_citation_change(self):
        broken = (ROOT / EXAMPLE / "broken.md").read_text(encoding="utf-8")
        fixed = (ROOT / EXAMPLE / "fixed.md").read_text(encoding="utf-8")
        self.assertIn("[1,3]", broken)
        self.assertEqual(fixed, broken.replace("[1,3]", "[1,2]", 1))
        result = check_draft("fixed.md")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("no mechanical findings (0 warning(s))", result.stdout)


if __name__ == "__main__":
    unittest.main()
