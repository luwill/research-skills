"""Targeted repeated-quantity checks in the two pinned original PDFs."""

from __future__ import annotations

import re
import subprocess
import unicodedata

# Deliberately paper-specific scopes. The Llama experiments use other seed counts.
ANCHORS = {
    "loraplus": [
        (
            "reported speedup ceiling",
            "2",
            {1: r"up to\s*∼?\s*(\d+)X SpeedUp", 9: r"(\d+)X SpeedUp"},
        ),
        (
            "RoBERTa grid seeds",
            "3",
            {8: r"averaged over (\d+) random seeds", 17: r"random seeds s = (\d+)\."},
        ),
        (
            "RoBERTa sequence length",
            "128",
            {
                8: r"T = (\d+) and half precision",
                17: r"Sequence length T = (\d+), train batch",
            },
        ),
    ],
    "medsam": [
        (
            "image-mask pairs",
            "1570263",
            {
                1: r"([\d,]+)\s+image-mask pairs",
                2: r"dataset with ([\d,]+) medical image-",
                6: r"obtained ([\d,]+) medical image-",
            },
        ),
        (
            "internal validation tasks",
            "86",
            {p: r"(\d+)\s+internal validation tasks" for p in (1, 2, 4)},
        ),
        (
            "external validation tasks",
            "60",
            {p: r"(\d+)\s+external validation" for p in (1, 2, 4)},
        ),
    ],
}


def inspect_pdf(slug, directory):
    # demo.replay verifies each file's full SHA-256 before calling this function.
    run = subprocess.run(
        ["pdftotext", "-layout", str(directory / (slug + ".pdf")), "-"],
        capture_output=True,
        check=True,
        timeout=45,
    )
    pages = (
        unicodedata.normalize("NFKC", run.stdout.decode("utf-8")).rstrip().split("\f")
    )
    checks = []
    for label, expected, anchors in ANCHORS[slug]:
        hits = {}
        for page, pattern in anchors.items():
            matches = re.findall(pattern, pages[page - 1])
            if not matches or any(
                value.replace(",", "") != expected for value in matches
            ):
                raise ValueError(
                    f"{slug} p.{page} {label}: expected {expected}, found {matches!r}"
                )
            hits[page] = matches
        checks.append({"label": label, "expected": expected, "hits": hits})
    return {"pages": len(pages), "checks": checks}
