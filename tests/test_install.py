"""Exercise the installation CLI with isolated home and source directories."""

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "install.py"
SKILLS = {
    "lit-search",
    "medical-imaging-review",
    "conference-talk-slides",
    "research-paper",
    "research-proposal",
    "scholar-slides",
}


class InstallTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name) / "user home"
        self.home.mkdir()
        self.codex = self.home / ".agents/skills"
        self.source = Path(temp.name) / "release"
        (self.source / "scripts").mkdir(parents=True)
        shutil.copy2(SCRIPT, self.source / "scripts/install.py")

    def cli(self, *args, source=ROOT, success=True):
        result = subprocess.run(
            [sys.executable, "-B", str(source / "scripts/install.py"), *args],
            env={**os.environ, "HOME": str(self.home)},
            cwd=self.home,
            capture_output=True,
            check=False,
            text=True,
        )
        self.assertEqual(result.returncode, 0 if success else 2, result.stderr)
        return result.stdout if success else result.stderr

    def test_dry_run_and_explicit_selection(self):
        output = self.cli("--host", "codex", "research-proposal", "--dry-run")
        self.assertIn(str(self.codex / "research-proposal"), output)
        for args in (
            ["--host", "codex"],
            ["--all"],
            ["--host", "other", "--all"],
            ["--host", "codex", "../lit-search"],
            ["--host", "claude", "lit-search", "--all"],
        ):
            with self.subTest(args=args):
                self.cli(*args, success=False)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_codex_selection_and_conflict_preflight(self):
        self.cli("--host", "codex", "research-proposal", "research-paper")
        self.assertEqual(
            {p.name for p in self.codex.iterdir()},
            {"research-proposal", "research-paper"},
        )
        file = self.codex / "research-proposal/SKILL.md"
        file.write_text("local edits", encoding="utf-8")
        error = self.cli(
            "--host", "codex", "lit-search", "research-proposal", success=False
        )
        self.assertIn("refusing to overwrite", error)
        self.assertFalse((self.codex / "lit-search").exists())
        self.assertEqual(file.read_text(encoding="utf-8"), "local edits")

    def test_claude_all_includes_runtime_assets_and_setup_instructions(self):
        output = self.cli("--host", "claude", "--all")
        base = self.home / ".claude/skills"
        self.assertEqual({p.name for p in base.iterdir()}, SKILLS)
        for name in SKILLS:
            skill = Path(name) / "SKILL.md"
            self.assertEqual((base / skill).read_bytes(), (ROOT / skill).read_bytes())
        for path in (
            "lit-search/.env.example",
            "lit-search/src/litsearch/cli.py",
            "lit-search/uv.lock",
            "conference-talk-slides/agents/openai.yaml",
            "conference-talk-slides/scripts/proof.py",
            "conference-talk-slides/scripts/render.ps1",
            "conference-talk-slides/scripts/check_tables.py",
            "conference-talk-slides/references/integrity.md",
            "conference-talk-slides/references/table-audit.md",
            "conference-talk-slides/requirements.txt",
            "conference-talk-slides/assets/templates/LICENSE",
            "conference-talk-slides/references/template-sources.md",
            "conference-talk-slides/tools/build_templates.py",
            "conference-talk-slides/tools/template_art.py",
            "conference-talk-slides/tools/template_samples.py",
            "research-proposal/assets/proposal_scaffold_en.md",
            "research-paper/scripts/check_paper.py",
            "medical-imaging-review/scripts/mir_audit/cli.py",
            "scholar-slides/scripts/check_tables.py",
            "scholar-slides/scripts/pdf_backend.py",
            "scholar-slides/scripts/pptx_tables.py",
            "scholar-slides/scripts/table_report.py",
            "scholar-slides/scripts/lib/cli.mjs",
            "scholar-slides/scripts/lib/local_page.mjs",
            "scholar-slides/scripts/lib/render_review.mjs",
            "scholar-slides/references/table-audit.md",
            "scholar-slides/tests/deck.test.mjs",
            "scholar-slides/tests/release.test.mjs",
            "scholar-slides/tests/table_qa.test.mjs",
            "scholar-slides/tests/test_check_tables.py",
            "scholar-slides/tests/test_pdf_backend.py",
            "scholar-slides/tests/test_pptx_tables.py",
            "scholar-slides/out/emphasis_demo/deck.json",
        ):
            self.assertTrue((base / path).is_file(), path)
        self.assertEqual(output.count("bash install.sh"), 2)
        self.assertIn(".venv/bin/python3 -m pip install -r requirements.txt", output)
        self.assertNotIn("paper-slide-deck", output)
        self.assertNotIn("npm ci", output)
        templates = base / "conference-talk-slides/assets/templates"
        self.assertEqual(
            {f.stem for f in templates.glob("*.potx")},
            {"aperture", "dusk", "folio", "margin", "meridian", "tideline"},
        )
        self.assertFalse((base / "lit-search/.venv").exists())

    def test_installed_checker_runs_without_project_imports(self):
        self.cli("--host", "codex", "scholar-slides")
        skill = self.codex / "scholar-slides"
        self.assertFalse((skill / "out/attention").exists())
        example = ROOT / "examples/paper-audit/loraplus"
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "-S",
                skill / "scripts/check_tables.py",
                example / "swapped.pptx",
                "--source",
                example / "source.csv",
            ],
            cwd=self.home,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("E2", result.stdout)
        self.assertIn("possible swap with E3", result.stdout)

    def test_incomplete_package_stops_before_installing_any_skill(self):
        for name in ("scholar-slides", "research-paper"):
            (self.source / name).mkdir()
            (self.source / name / "SKILL.md").touch()
        error = self.cli(
            "--host",
            "codex",
            "research-paper",
            "scholar-slides",
            source=self.source,
            success=False,
        )
        self.assertIn("Missing or invalid file", error)
        self.assertFalse(self.codex.exists())

    def test_archive_excludes_local_artifacts(self):
        skill = self.source / "lit-search"
        excluded = (
            ".env",
            ".env.local",
            ".venv/bin/tool.py",
            "runs/private/notes.md",
            "CCF.pdf",
            "scripts/node_modules/lib/index.mjs",
            "scripts/__pycache__/cached.py",
            "learnings/local.md",
            "out/private/deck.json",
            "credentials.json",
        )
        for path in (*excluded, "SKILL.md", ".env.example"):
            (skill / path).parent.mkdir(parents=True, exist_ok=True)
            (skill / path).touch()
        self.cli("--host", "codex", "lit-search", source=self.source)
        installed = self.codex / "lit-search"
        self.assertEqual(
            {p.name for p in installed.iterdir()}, {"SKILL.md", ".env.example"}
        )

    def test_symlinks_cannot_redirect_copy(self):
        (self.source / "lit-search").mkdir()
        (self.source / "lit-search/SKILL.md").symlink_to(SCRIPT)
        self.cli("--host", "codex", "lit-search", source=self.source, success=False)
        self.codex.mkdir(parents=True)
        (self.codex / "lit-search").symlink_to(self.home / "absent")
        self.cli("--host", "codex", "lit-search", success=False)
        (self.home / ".claude").symlink_to(
            self.home / ".agents", target_is_directory=True
        )
        self.cli("--host", "claude", "research-paper", success=False)
        self.assertFalse((self.codex / "research-paper").exists())

    def test_checkout_includes_named_runtime_files_before_git_add(self):
        spec = importlib.util.spec_from_file_location("install", SCRIPT)
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        installer.ROOT = self.source
        (self.source / ".git").mkdir()
        source = self.source / "scholar-slides"
        for path in [
            Path("SKILL.md"),
            Path("scripts/local.py"),
            Path("references/private.md"),
            *installer.SLIDE_DEPENDENCIES,
        ]:
            (source / path).parent.mkdir(parents=True, exist_ok=True)
            (source / path).touch()
        with patch.object(
            subprocess, "check_output", return_value=b"scholar-slides/SKILL.md\0"
        ):
            files = installer.package_files("scholar-slides")
        self.assertEqual(set(files), {Path("SKILL.md"), *installer.SLIDE_DEPENDENCIES})
        self.assertIn(Path("scripts/check_tables.py"), files)
        self.assertIn(Path("scripts/lib/cli.mjs"), files)
        self.assertIn(Path("tests/test_pptx_tables.py"), files)
        self.assertIn(Path("tests/table_qa.test.mjs"), files)

    def test_checkout_without_git_executable_refuses_archive_fallback(self):
        (self.source / ".git").touch()  # A worktree has a file here.
        (self.source / "lit-search").mkdir()
        (self.source / "lit-search/SKILL.md").touch()
        with patch.dict(os.environ, PATH=""):
            error = self.cli(
                "--host", "codex", "lit-search", source=self.source, success=False
            )
        self.assertIn("git", error)
        self.assertFalse(self.codex.exists())

    def test_checkout_uses_only_git_index_and_rolls_back_copy_failure(self):
        spec = importlib.util.spec_from_file_location("install", SCRIPT)
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        installer.ROOT = self.source
        (self.source / ".git").mkdir()
        for name in ("research-paper", "research-proposal"):
            skill = self.source / name
            (skill / "references").mkdir(parents=True)
            (skill / "references/private.md").touch()
            (skill / "SKILL.md").touch()

        def git_index(cmd, cwd):
            self.assertEqual(cmd[:4], ["git", "ls-files", "-z", "--"])
            self.assertEqual(cwd, self.source)
            return (cmd[-1] + "/SKILL.md\0").encode()

        with (
            patch.object(Path, "home", return_value=self.home),
            patch.object(subprocess, "check_output", side_effect=git_index),
        ):
            self.assertEqual(
                installer.package_files("research-paper"), [Path("SKILL.md")]
            )
            with (
                patch.object(
                    shutil, "copy2", side_effect=[None, OSError("copy failed")]
                ),
                self.assertRaisesRegex(OSError, "copy failed"),
            ):
                installer.install(
                    "codex", ["research-paper", "research-proposal"], False
                )
        self.assertEqual(list(self.codex.iterdir()), [])

    def test_default_selection_leaves_an_existing_legacy_install_alone(self):
        legacy = self.codex / "paper-slide-deck"
        legacy.mkdir(parents=True)
        marker = legacy / "SKILL.md"
        marker.write_text("local customizations", encoding="utf-8")
        self.cli("--host", "codex", "--all")
        self.assertEqual({p.name for p in self.codex.iterdir()}, SKILLS | {legacy.name})
        self.assertEqual(marker.read_text(encoding="utf-8"), "local customizations")

    def test_retired_skill_is_rejected_before_installing_anything(self):
        help_text = self.cli("--help")
        for name in ("paper-slide-deck", "paper-slides-deck"):
            self.assertNotIn(name, help_text)
            for host in ("codex", "claude"):
                for source in (ROOT, self.source):
                    with self.subTest(name=name, host=host, source=source):
                        error = self.cli(
                            "--host",
                            host,
                            "research-paper",
                            name,
                            source=source,
                            success=False,
                        )
                        self.assertIn(f"unknown skill: {name}", error)
                        self.assertEqual(list(self.home.iterdir()), [])

    def test_standalone_conference_checks_offline_without_scholar_slides(self):
        self.cli("--host", "codex", "conference-talk-slides")
        target = self.codex / "conference-talk-slides"
        self.assertEqual(list(self.codex.iterdir()), [target])
        examples = ROOT / "examples"
        self.assertEqual(
            (target / "assets/templates/LICENSE").read_bytes(),
            (ROOT / "LICENSE").read_bytes(),
        )
        checked = subprocess.run(
            [
                sys.executable,
                "-B",
                "-S",
                target / "tools/build_templates.py",
                "--check",
            ],
            capture_output=True,
            text=True,
            cwd=self.home,
            check=False,
        )
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertEqual(checked.stdout.count("Verified "), 6)
        for name, args, status, text in (
            (
                "talk",
                [
                    examples / "conference/talk.json",
                    "--source-map",
                    examples / "conference/sources.json",
                ],
                0,
                "16 matched",
            ),
            (
                "edited",
                [
                    examples / "paper-audit/medsam/swapped.pptx",
                    "--source",
                    examples / "paper-audit/medsam/source.csv",
                ],
                1,
                "possible swap with D9",
            ),
        ):
            with self.subTest(case=name):
                result = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        "-S",
                        target / "scripts/check_tables.py",
                        *args,
                    ],
                    cwd=self.home,
                    text=True,
                    capture_output=True,
                    check=False,
                    env={**os.environ, "PYTHONPATH": "", "HOME": str(self.home)},
                )
                self.assertEqual(result.returncode, status, result.stderr)
                self.assertIn(text, result.stdout)

    def test_archived_conference_allowlist_and_missing_template_preflight(self):
        skill = self.source / "conference-talk-slides"
        shutil.copytree(
            ROOT / skill.name,
            skill,
            ignore=shutil.ignore_patterns(".venv", "__pycache__"),
        )
        local = (
            "assets/templates/private.potx",
            "scripts/extra.ps1",
            "scripts/private.py",
            "references/secret.md",
        )
        for name in local:
            (skill / name).touch()
        template = skill / "assets/templates/dusk.potx"
        template.rename(template.with_suffix(".missing"))
        (self.source / "research-paper").mkdir()
        (self.source / "research-paper/SKILL.md").touch()
        error = self.cli(
            "--host",
            "codex",
            "research-paper",
            skill.name,
            source=self.source,
            success=False,
        )
        self.assertIn("dusk.potx", error)
        self.assertFalse(self.codex.exists())
        template.with_suffix(".missing").rename(template)
        self.cli("--host", "codex", skill.name, source=self.source)
        self.assertFalse(
            any((self.codex / skill.name / path).exists() for path in local)
        )
        self.assertTrue((self.codex / skill.name / "scripts/render.ps1").is_file())

    def test_archive_refuses_template_symlinks(self):
        skill = self.source / "conference-talk-slides"
        shutil.copytree(
            ROOT / skill.name,
            skill,
            ignore=shutil.ignore_patterns(".venv", "__pycache__"),
        )
        file = skill / "assets/templates/dusk.potx"
        file.rename(file.with_suffix(".other"))
        file.symlink_to(file.with_suffix(".other"))
        error = self.cli(
            "--host", "claude", skill.name, source=self.source, success=False
        )
        self.assertIn("symlink", error)
        self.assertFalse((self.home / ".claude").exists())
