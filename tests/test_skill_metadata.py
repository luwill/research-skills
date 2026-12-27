"""Check the metadata that both clients read before loading a skill."""

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


class SkillMetadataTest(unittest.TestCase):
    def test_entry_points_parse_and_match_directory_names(self):
        entries = sorted(ROOT.glob("*/SKILL.md"))
        self.assertEqual(
            {entry.parent.name for entry in entries},
            {
                "lit-search",
                "medical-imaging-review",
                "conference-talk-slides",
                "research-paper",
                "research-proposal",
                "scholar-slides",
            },
        )
        for name in ("paper-slide-deck", "paper-slides-deck"):
            for parent in (ROOT, ROOT / "optional"):
                self.assertFalse((parent / name).exists(), parent / name)
        for entry in entries:
            with self.subTest(skill=entry.parent.name):
                header, metadata, body = entry.read_text(encoding="utf-8").split(
                    "---\n", 2
                )
                self.assertEqual(header, "")
                fields = yaml.safe_load(metadata)
                self.assertEqual(fields["name"], entry.parent.name)
                self.assertIsInstance(fields["description"], str)
                self.assertTrue(fields["description"].strip())
                self.assertLessEqual(len(fields["description"].strip()), 1024)
                self.assertTrue(body.strip())

    def test_talk_routing_and_install_metadata(self):
        folder = ROOT / "conference-talk-slides"
        interface = yaml.safe_load(
            (folder / "agents/openai.yaml").read_text(encoding="utf-8")
        )["interface"]
        self.assertIn("$conference-talk-slides", interface["default_prompt"])
        for guide in (
            "README.md",
            "README.zh-CN.md",
            "docs/installation.md",
            "docs/skills.md",
            "docs/citation-integrity-core.md",
            ".github/workflows/ci.yml",
        ):
            text = (ROOT / guide).read_text(encoding="utf-8")
            self.assertIn("conference-talk-slides", text, guide)
            self.assertNotIn("paper-slide-deck", text, guide)

    def test_standalone_slide_audits_share_identical_implementations(self):
        for file in (
            "check_tables.py",
            "pptx_tables.py",
            "table_report.py",
            "pdf_backend.py",
        ):
            with self.subTest(file=file):
                self.assertEqual(
                    (ROOT / "scholar-slides/scripts" / file).read_bytes(),
                    (ROOT / "conference-talk-slides/scripts" / file).read_bytes(),
                )
