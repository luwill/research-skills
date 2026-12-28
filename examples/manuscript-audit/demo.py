"""Replay two short manuscripts and isolated transcription/citation errors."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from originals import inspect_pdf

HERE = Path(__file__).resolve().parent
CHECKER = HERE.parents[1] / "research-paper/scripts/check_paper.py"
DRAFT, BIB, LEDGER = "paper_draft.md", "references.bib", "results_ledger.csv"


def mutations(slug, folder):
    lo = slug == "loraplus"
    text = (folder / DRAFT).read_text(encoding="utf-8")
    a, b = ("85.6%", "86.5%") if lo else ("0.8488", "0.9363")
    table = text.index("| Model")
    swapped = text[table:].replace(a, "SWAP", 1).replace(b, a, 1).replace("SWAP", b)
    yield (
        "swap",
        DRAFT,
        text[:table] + swapped,
        {"possible-swap", "inconsistent-result"},
    )
    yield (
        "abstract",
        DRAFT,
        text.replace(b, a, 1),
        {"result-mismatch", "inconsistent-result"},
    )
    for label, heading, old, new in (
        ("caption", "Figure 1.", b, a),
        ("discussion", "## Discussion", a, b),
    ):
        before, after = text.split(heading)
        yield (
            label,
            DRAFT,
            before + heading + after.replace(old, new, 1),
            {"inconsistent-result"},
        )
    yield (
        "unit",
        DRAFT,
        text.replace(b, b[:-1] if lo else b + "%", 1),
        {"result-mismatch"},
    )
    before, after = text.split("## Results")
    prose_swap = after.replace(a, "SWAP", 1).replace(b, a, 1).replace("SWAP", b)
    yield (
        "prose-swap",
        DRAFT,
        before + "## Results" + prose_swap,
        {"result-mismatch", "citation-support-review", "possible-swap"},
    )
    yield (
        "split",
        DRAFT,
        text.replace(
            "| test |" if lo else "| External |",
            "| validation |" if lo else "| Internal |",
            1,
        ),
        {"result-unbound"},
    )
    yield (
        "wrong-number",
        DRAFT,
        text.replace(b, "86.9%" if lo else "0.8001", 1),
        {"result-mismatch"},
    )
    yield "sign", DRAFT, text.replace(b, "-" + b, 1), {"result-mismatch"}
    if not lo:
        yield (
            "direction",
            DRAFT,
            text
            + "\nOn the external Cervical MR example, U-Net outperformed MedSAM in Dice.\n",
            {"direction-conflict"},
        )
    yield (
        "claim",
        DRAFT,
        text.replace(
            "three random seeds" if lo else "a cervical cancer image",
            "ten random seeds" if lo else "a cardiac MR image",
        ),
        {"citation-support-review"},
    )
    if not lo:
        yield (
            "scope",
            DRAFT,
            text.replace("reached a Dice", "reached a mean Dice", 1),
            {"scope-review"},
        )
    bib = (folder / BIB).read_text(encoding="utf-8")
    yield (
        "identifier",
        BIB,
        bib.replace("hayou24a.html", "other24a.html")
        if lo
        else bib.replace("44824-z", "44824-x"),
        {"reference-mismatch"},
    )
    for field, old, new in (
        ("authors", "Hayou" if lo else "Yuting", "Other"),
        ("title", "Efficient" if lo else "medical", "different"),
        ("year", "{2024}" if lo else "= 2024", "{2025}" if lo else "= 2025"),
    ):
        yield field, BIB, bib.replace(old, new), {"reference-mismatch"}
    ledger = (folder / LEDGER).read_text(encoding="utf-8")
    yield "row", LEDGER, ledger.replace("row 2,", "row 999,", 1), {"source-locator"}
    yield (
        "pending",
        LEDGER,
        ledger.replace("verified", "pending", 1),
        {"result-unverified"},
    )


def audit(args, folder, original=False):
    command = [
        sys.executable,
        "-B",
        "-S",
        str(args.checker),
        str(folder / DRAFT),
        "--ledger",
        str(folder / LEDGER),
        "--bib",
        str(folder / BIB),
        "--source-root",
        str(HERE.parent / "paper-audit"),
        "--strict",
        "--json",
    ]
    if original and args.pdf_dir:
        command.extend(["--pdf-dir", str(args.pdf_dir)])
    if original and args.online:
        command.append("--online")
    run = subprocess.run(
        command, text=True, encoding="utf-8", capture_output=True, check=False
    )
    if run.returncode not in (0, 1):
        raise ValueError(run.stderr or "Checker failed")
    data = json.loads(run.stdout)
    if data["mode"] != "strict" or data["passed"] != (run.returncode == 0):
        raise ValueError("Unexpected audit mode or exit status")
    return data


def replay(args, slug):
    original = HERE / slug
    clean = audit(args, original, True)
    if (
        not clean["passed"]
        or clean["warnings"]
        or len(clean["results"]) != 13
        or len({r["source"] for r in clean["results"]}) != 8
        or len(clean["citations"]) != 2
    ):
        raise ValueError(f"{slug}: baseline failed {clean['findings']}")
    pdf = inspect_pdf(slug, args.pdf_dir) if args.pdf_dir else None
    tests = {}
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp) / slug
        shutil.copytree(original, folder)
        for label, filename, content, expected in mutations(slug, original):
            copy = folder / filename
            if content == copy.read_text(encoding="utf-8"):
                raise ValueError(f"{slug}: unchanged negative control {label}")
            copy.write_text(content, encoding="utf-8")
            report = audit(args, folder)
            got = {f["kind"] for f in report["findings"]}
            if report["passed"] or not expected <= got:
                raise ValueError(f"{slug} {label}: expected {expected}, got {got}")
            tests[label] = report["findings"]
            shutil.copyfile(original / filename, copy)
        if not audit(args, folder)["passed"]:
            raise ValueError(f"{slug}: restoration failed")
    return {"clean": clean, "tests": tests, "restored": True, "original": pdf}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checker", type=Path, default=CHECKER)
    parser.add_argument("--pdf-dir", type=Path)
    parser.add_argument("--online", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    results = {s: replay(args, s) for s in ("loraplus", "medsam")}
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for slug, data in results.items():
            print(
                f"{slug}: 8 source rows, 13 mentions, 2 citation links, "
                f"{len(data['tests'])} mutations caught, restored clean"
            )
            if data["original"]:
                for check in data["original"]["checks"]:
                    print(
                        " ",
                        check["label"],
                        check["expected"],
                        "pages",
                        list(check["hits"]),
                    )
            for item in data["tests"]["swap"]:
                if item["kind"] == "possible-swap":
                    print(" ", item["location"], item["detail"])


if __name__ == "__main__":
    main()
