"""Copy selected research skills to a user account without running their setup scripts."""

import argparse
import os
import shlex
import shutil
import subprocess
from contextlib import ExitStack
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOSTS = {"codex": ".agents", "claude": ".claude"}
SKILLS = (
    "conference-talk-slides",
    "lit-search",
    "medical-imaging-review",
    "research-paper",
    "research-proposal",
    "scholar-slides",
)

# The presentation package includes binary templates and a PowerShell renderer.
# Allow just these named files, including in an unstaged checkout. Keep tests
# that require the repository examples out of standalone installations.
CONFERENCE_FILES = {
    Path(name)
    for name in (
        "SKILL.md",
        "requirements.txt",
        "agents/openai.yaml",
        "assets/templates/LICENSE",
        "references/design.md",
        "references/integrity.md",
        "references/presets.md",
        "references/rationale.md",
        "references/table-audit.md",
        "references/template-sources.md",
        "references/tools.md",
        "scripts/check_tables.py",
        "scripts/compose.py",
        "scripts/figure.py",
        "scripts/pdf_backend.py",
        "scripts/pptx_tables.py",
        "scripts/presets.py",
        "scripts/proof.py",
        "scripts/render.ps1",
        "scripts/render.py",
        "scripts/replace_pages.py",
        "scripts/research_layouts.py",
        "scripts/table_report.py",
        "scripts/template_profile.py",
        "tools/build_templates.py",
        "tools/template_art.py",
        "tools/template_samples.py",
    )
} | {
    Path("assets/templates") / f"{name}.potx"
    for name in ("aperture", "dusk", "folio", "margin", "meridian", "tideline")
}

# Only ship package resources, even in a checkout with extra tracked files.
ROOT_FILES = {
    "SKILL.md",
    "README.md",
    "LICENSE",
    "IMPLEMENTATION_PLAN.md",
    ".env.example",
    "install.sh",
    "pyproject.toml",
    "uv.lock",
    "requirements.txt",
    "package.json",
    "package-lock.json",
}
SKIP_DIRS = {"__pycache__", "node_modules", "venv", "runs"}
RESOURCES = {
    "agents": {".yaml"},
    "assets": {".md", ".css"},
    "benchmarks": {".md", ".json"},
    "docs": {".md", ".png"},
    "examples": {".md", ".yaml"},
    "learnings": {".md"},
    "out": {".json"},
    "references": {".md", ".yaml"},
    "scripts": {".py", ".mjs", ".md"},
    "src": {".py"},
    "tests": {".py", ".mjs", ".html", ".xml", ".json"},
}
# Omit working notes and decks in both Git and archive installations.
# The example used by scholar-slides/install.sh is self-contained.
ARCHIVE_CONTENTS = {
    ".": ROOT_FILES | set(RESOURCES),
    "learnings": {"README.md"},
    "out": {"emphasis_demo"},
    "out/emphasis_demo": {"deck.json"},
}


# Entry points can reference new files before the maintainer stages them.
# Include only named dependencies and install.sh self-tests, never arbitrary local files.
SLIDE_DEPENDENCIES = {
    Path(name)
    for name in (
        "references/table-audit.md",
        "scripts/check_tables.py",
        "scripts/pdf_backend.py",
        "scripts/pptx_tables.py",
        "scripts/table_report.py",
        "scripts/lib/cli.mjs",
        "scripts/lib/local_page.mjs",
        "scripts/lib/render_review.mjs",
        "tests/release.test.mjs",
        "tests/table_qa.test.mjs",
        "tests/test_check_tables.py",
        "tests/test_pdf_backend.py",
        "tests/test_pptx_tables.py",
    )
}


def archive_files(source, folder=Path(".")):
    allowed = ARCHIVE_CONTENTS.get(folder.as_posix())
    for entry in (source / folder).iterdir():
        path = folder / entry.name
        if allowed is not None and entry.name not in allowed:
            continue
        if entry.name in SKIP_DIRS or (folder.parts and entry.name.startswith(".")):
            continue
        if entry.is_symlink():
            raise ValueError(f"Refusing source symlink: {entry}")
        if entry.is_dir():
            yield from archive_files(source, path)
        else:
            yield path


def is_resource(path):
    for folder in path.parents:
        allowed = ARCHIVE_CONTENTS.get(folder.as_posix())
        if allowed is not None and path.relative_to(folder).parts[0] not in allowed:
            return False
    if len(path.parts) == 1:
        return path.name in ROOT_FILES
    if any(part.startswith(".") or part in SKIP_DIRS for part in path.parts):
        return False
    return path.suffix in RESOURCES.get(path.parts[0], ())


def source_dir(name):
    if name not in SKILLS:
        raise ValueError(f"unknown skill: {name}")
    return ROOT / name


def tracked_files(folder):
    output = subprocess.check_output(
        ["git", "ls-files", "-z", "--", folder.as_posix()], cwd=ROOT
    )
    return {Path(os.fsdecode(f)).relative_to(folder) for f in output.split(b"\0") if f}


def package_files(name):
    source = source_dir(name)
    if source.is_symlink() or not source.is_dir():
        raise ValueError(f"Invalid skill directory: {source}")
    if name == "conference-talk-slides":
        files = CONFERENCE_FILES.copy()
    else:
        if os.path.lexists(ROOT / ".git"):
            paths = tracked_files(source.relative_to(ROOT))
        else:
            paths = archive_files(source)
        files = {p for p in paths if is_resource(p)}
    if name == "scholar-slides":
        files.update(SLIDE_DEPENDENCIES)
    if name == "research-paper" and Path("scripts/check_paper.py") in files:
        files.update(
            Path(path)
            for path in (
                "scripts/develop_paper.py",
                "scripts/experiment.py",
                "scripts/revise_paper.py",
                "references/EXPERIMENT_REVISION.md",
                "assets/analysis_template.json",
                "references/SCIENTIFIC_ARGUMENT.md",
                "scripts/audit_results.py",
                "scripts/audit_citations.py",
                "scripts/reference_snapshot.py",
                "references/EVIDENCE_AUDIT.md",
            )
        )
    if Path("SKILL.md") not in files:
        raise ValueError(f"Missing {name}/SKILL.md")
    for path in sorted(files):
        if any((source / p).is_symlink() for p in (*reversed(path.parents), path)):
            raise ValueError(f"Refusing source symlink: {source / path}")
        if not (source / path).is_file():
            raise ValueError(f"Missing or invalid file: {source / path}")
    return sorted(files)


def install(host, names, dry_run):
    base = Path.home() / HOSTS[host] / "skills"
    for parent in (base.parent, base):
        if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
            raise ValueError(f"Expected a real directory: {parent}")
    for name in names:
        if os.path.lexists(base / name):
            raise ValueError(f"Already exists, refusing to overwrite: {base / name}")
    packages = {name: package_files(name) for name in names}
    if not dry_run:
        with ExitStack() as rollback:
            for name, files in packages.items():
                target = base / name
                target.mkdir(mode=0o700, parents=True)
                rollback.callback(shutil.rmtree, target)
                for path in files:
                    (target / path).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source_dir(name) / path, target / path)
            rollback.pop_all()
    for name in names:
        target = base / name
        print("Would install" if dry_run else "Installed", target)
        if name in ("lit-search", "scholar-slides"):
            tools = "uv" if name == "lit-search" else "Node 18+ and npm"
            print(f"  Manual setup (Python 3.11+, {tools}):")
            print(f"    cd {shlex.quote(str(target))} && bash install.sh")
        elif name == "conference-talk-slides":
            print("  Standalone table audit: Python 3.10+, no dependencies.")
            print("  Manual setup for PPTX generation and proof (Python 3.11+):")
            print(
                f"    cd {shlex.quote(str(target))} && python3 -m venv .venv"
                " && .venv/bin/python3 -m pip install -r requirements.txt"
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--host", required=True, choices=HOSTS)
    parser.add_argument("--all", action="store_true", help="install all six skills")
    parser.add_argument("--dry-run", action="store_true", help="check without writing")
    parser.add_argument(
        "skills",
        nargs="*",
        metavar="SKILL",
        help=", ".join(SKILLS),
    )
    args = parser.parse_args()
    if args.all == bool(args.skills):
        parser.error("choose one or more skills or --all")
    for name in args.skills:
        if name not in SKILLS:
            parser.error(f"unknown skill: {name}")
    try:
        names = SKILLS if args.all else list(dict.fromkeys(args.skills))
        install(args.host, names, args.dry_run)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
