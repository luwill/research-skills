"""Replay the two worked examples in a new local directory. No network by default."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--skill", type=Path, default=HERE.parents[1] / "research-paper")
    p.add_argument("--pdf-dir", type=Path)
    p.add_argument("--online", action="store_true")
    args = p.parse_args()
    if args.out.exists() or args.out.is_symlink():
        p.error("Choose a new output directory")
    for slug in ("loraplus", "medsam"):
        folder = HERE / slug
        dest = args.out / slug
        cmd = [
            sys.executable,
            "-B",
            "-S",
            str(args.skill / "scripts/develop_paper.py"),
            "--project",
            str(HERE.parent / "manuscript-audit" / slug),
            "--source-root",
            str(HERE.parent / "paper-audit"),
            "--plan",
            str(folder / "analysis.json"),
            "--support",
            str(folder / "support.json"),
            "--reviews",
            str(folder / "reviews.json"),
            "--out",
            str(dest),
        ]
        if args.pdf_dir:
            cmd.extend(["--pdf-dir", str(args.pdf_dir)])
        if args.online:
            cmd.append("--online")
        status = subprocess.run(cmd, check=False)
        if status.returncode:
            return status.returncode
        summary = json.loads((dest / "summary.json").read_text(encoding="utf-8"))
        print(
            f"{slug}: {len(summary['verdicts'])} claims, {summary['paragraphs']} paragraphs, "
            f"{len(summary['actions'])} issues, {summary['review']} review",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
