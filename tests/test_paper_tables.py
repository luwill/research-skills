"""Audit the published deck specs and native PowerPoint tables offline."""

import csv
import json
import subprocess
import sys
import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / "scholar-slides/scripts/check_tables.py"
EXAMPLES = ROOT / "examples/paper-audit"
SUMMARIES = {
    "clean": {"matched": 8, "mismatched": 0, "review": 0, "swaps": 0},
    "swapped": {"matched": 6, "mismatched": 2, "review": 0, "swaps": 1},
}


def identity(row):
    return row["model"], row["dataset"], row.get("setting", "")


class PaperTablesTest(unittest.TestCase):
    def scan(self, deck, source, expected_code):
        with TemporaryDirectory() as tmp:
            html = Path(tmp) / "report.html"
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-S",
                    CHECK,
                    deck,
                    "--source",
                    source,
                    "--json",
                    "--html",
                    html,
                ],
                capture_output=True,
                check=False,
                encoding="utf-8",
            )
            self.assertEqual(
                result.returncode, expected_code, result.stderr or result.stdout
            )
            if deck.suffix == ".pptx":
                self.assertEqual(
                    html.read_text(encoding="utf-8"),
                    deck.with_suffix(".html").read_text(encoding="utf-8"),
                )
        return json.loads(result.stdout)

    def audit(self, deck, source):
        report = self.scan(deck, source, int(deck.stem == "swapped"))
        self.assertEqual(report["summary"], SUMMARIES[deck.stem])
        snapshot = (EXAMPLES / "audit.js").read_text(encoding="utf-8")
        saved = json.loads(
            snapshot.removeprefix("const audits = ").strip().removesuffix(";")
        )
        gallery = saved[deck.parent.name][deck.stem]
        self.assertEqual(gallery["summary"], report["summary"])
        keys = {
            "cell",
            "actual",
            "source_line",
            "source_value",
            "swap_with",
            "dataset",
            "model",
            "setting",
            "unit",
        }
        self.assertEqual(
            gallery["cells"],
            [{k: v for k, v in c.items() if k in keys} for c in report["cells"]],
        )
        return report["cells"]

    def test_sst2_duplicate_is_one_wrong_cell(self):
        folder = EXAMPLES / "loraplus"
        spec = json.loads((folder / "clean.json").read_text(encoding="utf-8"))
        rows = spec["slides"][1]["table"]["rows"]
        rows[4][-1] = rows[5][-1]
        with TemporaryDirectory() as tmp:
            altered = Path(tmp) / "repeated.json"
            altered.write_text(json.dumps(spec), encoding="utf-8")
            report = self.scan(altered, folder / "source.csv", 1)
        self.assertEqual(
            report["summary"], {"matched": 7, "mismatched": 1, "swaps": 0, "review": 0}
        )
        wrong = [c for c in report["cells"] if c["status"] == "mismatch"]
        self.assertEqual(
            [
                (c["cell"], c["source_line"], c["source_value"], c["actual"])
                for c in wrong
            ],
            [("E6", 6, "94.0", "94.7")],
        )

    def check_example(self, paper, metric, unit, split, scores, pair):
        folder = EXAMPLES / paper
        source = folder / "source.csv"
        with source.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            rows = {}
            for row in reader:
                rows[reader.line_num] = row
        self.assertEqual(len(rows), 8)

        left, right = pair
        for variant in SUMMARIES:
            with self.subTest(variant=variant):
                swaps = {left: right, right: left} if variant == "swapped" else {}
                cells = self.audit(folder / f"{variant}.json", source)
                self.assertEqual(self.audit(folder / f"{variant}.pptx", source), cells)
                self.assertCountEqual((c["source_line"] for c in cells), rows.keys())
                indexed = {identity(c): c for c in cells}
                self.assertEqual(indexed.keys(), scores.keys())
                for key, cell in indexed.items():
                    self.assertEqual((cell["slide"], cell["table"]), (2, 1))
                    row = rows[cell["source_line"]]
                    self.assertEqual(identity(row), key)
                    self.assertEqual(
                        (cell["metric"], cell["unit"], cell["split"]),
                        (metric, unit, split),
                    )
                    self.assertEqual(
                        Decimal(row["value"].rstrip("%")), Decimal(scores[key])
                    )
                    shown = scores[swaps.get(key, key)]
                    self.assertEqual(
                        Decimal(cell["actual"].rstrip("%")), Decimal(shown)
                    )
                    if key in swaps:
                        self.assertEqual(cell["status"], "mismatch")
                        self.assertEqual(cell["swap_with"], indexed[swaps[key]]["cell"])
                    else:
                        self.assertEqual(cell["status"], "match")
                        self.assertNotIn("swap_with", cell)

    def test_loraplus_figure_3(self):
        settings = ("Near-equal", "Full grid")
        results = {
            "MNLI": ("85.6", "86.5"),
            "QQP": ("88.5", "89.1"),
            "SST2": ("94.0", "94.7"),
            "QNLI": ("90.9", "92.1"),
        }
        scores = {
            ("RoBERTa-base", task, setting): value
            for task, values in results.items()
            for setting, value in zip(settings, values)
        }
        pair = [("RoBERTa-base", "MNLI", setting) for setting in settings]
        self.check_example("loraplus", "Accuracy", "percent", "test", scores, pair)

    def test_medsam_figure_4c(self):
        models = ("SAM", "U-Net", "DeepLabV3+", "MedSAM")
        results = {
            "Lymph node CT": ("0.3420", "0.7874", "0.7904", "0.8208"),
            "Cervical MR": ("0.7855", "0.8488", "0.8311", "0.9363"),
        }
        scores = {
            (model, case, ""): value
            for case, values in results.items()
            for model, value in zip(models, values)
        }
        pair = [(model, "Cervical MR", "") for model in ("U-Net", "MedSAM")]
        self.check_example("medsam", "Dice", "fraction", "External", scores, pair)


if __name__ == "__main__":
    unittest.main()
