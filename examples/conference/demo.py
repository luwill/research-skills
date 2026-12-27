"""Replay two deliberate swaps in a temporary copy of the seven-slide talk."""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
CHECKER = HERE.parents[1] / "conference-talk-slides/scripts/check_tables.py"
ORIGINAL = HERE / "talk.pptx"
PAIRS = ((3, "E2", "E3"), (6, "D7", "D9"))


def inspect(deck, html, edited=False):
    check = subprocess.run(
        [
            sys.executable,
            "-B",
            "-S",
            CHECKER,
            deck,
            "--source-map",
            HERE / "sources.json",
            "--json",
            "--html",
            html,
        ],
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )
    if check.returncode != int(edited):
        raise ValueError(
            check.stderr or f"Unexpected audit result for {deck.name} (exit {check.returncode})"
        )
    report = json.loads(check.stdout)
    cells = report["cells"]
    expected = (
        {(page, i, j) for page, a, b in PAIRS for i, j in ((a, b), (b, a))} if edited else set()
    )
    bad = {(c["slide"], c["cell"], c.get("swap_with")) for c in cells if c["status"] == "mismatch"}
    n = len(expected)
    if (
        bad != expected
        or len(cells) != 16
        or report["summary"] != {"matched": 16 - n, "mismatched": n, "review": 0, "swaps": n // 2}
    ):
        raise ValueError(f"{deck.name} did not reproduce the demo. Check the source CSVs and PPTX.")
    return {(c["slide"], c["cell"]): c for c in cells}


def swap_copy(source, target, cells):
    """Specific to this fixture. Each selected score occurs in one whole table run.

    Refuse a changed or ambiguous fixture. Leave non-table text, figures, charts,
    notes and relationships byte-identical. Swapping twice undoes our own edits.
    """
    swaps = {}
    for page, i, j in PAIRS:
        a, b = (b"<a:t>" + cells[page, k]["actual"].encode("ascii") + b"</a:t>" for k in (i, j))
        swaps.update({a: b, b: a})
    if len(swaps) != 4:
        raise ValueError("Demo scores must be distinct")
    pattern = re.compile(b"|".join(map(re.escape, swaps)))
    hits = []

    def exchange(match):
        hits.append(match[0])
        return swaps[match[0]]

    with ZipFile(source) as src, ZipFile(target, "x") as dst:
        for part in src.infolist():
            raw = src.read(part)
            if re.fullmatch(r"ppt/slides/slide[0-9]+\.xml", part.filename):
                raw = re.sub(
                    rb"<a:tbl>.*?</a:tbl>",
                    lambda m: pattern.sub(exchange, m[0]),
                    raw,
                    flags=re.DOTALL,
                )
            dst.writestr(part, raw)
    if sorted(hits) != sorted(swaps):
        raise ValueError("The four single-run table cells were not unique in this fixture")


def replay(folder):
    altered = folder / "swapped-for-demo.pptx"
    restored = folder / "restored.pptx"
    original = inspect(ORIGINAL, folder / "original.html")
    swap_copy(ORIGINAL, altered, original)
    edited = inspect(altered, folder / "swapped.html", edited=True)
    swap_copy(altered, restored, edited)
    final = inspect(restored, folder / "restored.html")
    with ZipFile(ORIGINAL) as first, ZipFile(restored) as last:
        if (
            original != final
            or first.namelist() != last.namelist()
            or any(first.read(p) != last.read(p) for p in first.namelist())
        ):
            raise ValueError("Restored presentation differs from its original")
    return edited


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", type=Path, help="keep the two copies and three HTML reports in a new directory"
    )
    args = parser.parse_args()
    try:
        if args.out:
            args.out.mkdir(parents=True, exist_ok=False)
            rows = replay(args.out)
        else:
            with tempfile.TemporaryDirectory() as folder:
                rows = replay(Path(folder))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print("Original   16/16 matched")
    print("Swapped    12/16 matched, 4 mismatches, 2 possible swaps")
    for page, a, b in PAIRS:
        first, second = rows[page, a], rows[page, b]
        paper = Path(first["source_file"]).parent.name
        print(
            f"  Slide {page}  {a} <-> {b}   {first['expected']} <-> {second['expected']}   "
            f"{paper}/source.csv lines {first['source_line']}, {second['source_line']}"
        )
    print("Restored   16/16 matched")
    if args.out:
        print("Open", args.out / "swapped.html")


if __name__ == "__main__":
    main()
