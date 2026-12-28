"""Black-box regression cases using an isolated synthetic lab and publisher record."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_paper
import reference_snapshot as snapshots

HEADER = "model,dataset,split,metric,setting,version,unit,value"
SOURCE = (
    HEADER
    + """
Alpha,CT,External,Dice,A,v1,fraction,0.70
Beta,CT,External,Dice,A,v1,fraction,0.80
"""
)
LEDGER = (
    HEADER
    + """,claim_id,source_artifact,source_locator,status
Alpha,CT,External,Dice,A,v1,fraction,0.70,R1,lab.csv,row 2,verified
Beta,CT,External,Dice,A,v1,fraction,0.80,R2,lab.csv,row 3,verified
"""
)
CLAIM = "The study used two protocols [@demo]."
ABSTRACT = "Beta on external CT reached a Dice of 0.80."
DRAFT = f"""# Study
## Abstract
{ABSTRACT}
## Methods
{CLAIM}
## Results
| Model | Dataset | Split | Setting | Version | Dice |
| --- | --- | --- | --- | --- | --- |
| Alpha | CT | External | A | v1 | 0.70 |
| Beta | CT | External | A | v1 | 0.80 |
"""
BIB = r"""@article{demo, title={{Two} protocols}, journal="Test",
author={One, Alice and Bob Two}, year=2024, doi={https://doi.org/10.1234/DEMO}}
"""
DOI = "10.1234/demo"
META = {
    "identifier": DOI,
    "provider_url": snapshots.endpoint(DOI),
    "year": "2024",
    "venue": "Test",
    "title": "Two protocols",
    "authors": ["Alice One", "Bob Two"],
}


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.ledger = self.path / "results_ledger.csv"
        self.draft = self.path / "draft.md"
        self.bib = self.path / "paper.bib"
        self.ref = {
            "metadata": META.copy(),
            "pages": {"2": "We used two protocols."},
            "support": [
                {
                    "status": "verified",
                    "locator": "p. 2 Methods",
                    "excerpt": "two protocols",
                    "statement": CLAIM,
                }
            ],
        }
        self.source = {
            "sha256": hashlib.sha256(SOURCE.encode()).hexdigest(),
            "direction": "higher",
        }
        self.lab = self.path / "lab.csv"
        self.lab.write_bytes(SOURCE.encode())
        self.evidence = self.path / "evidence.json"

    def check(
        self,
        *options,
        draft=DRAFT,
        ledger=LEDGER,
        bib=BIB,
        checklist="- [x] Data",
        code=0,
        kinds=(),
    ):
        self.draft.write_text(draft, encoding="utf-8")
        self.ledger.write_text(ledger, encoding="utf-8")
        self.bib.write_text(bib, encoding="utf-8")
        (self.path / "checklist_test.md").write_text(checklist, encoding="utf-8")
        self.evidence.write_text(
            json.dumps(
                {"sources": {"lab.csv": self.source}, "references": {"demo": self.ref}}
            )
        )
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = check_paper.main(
                [
                    str(self.draft),
                    "--ledger",
                    str(self.ledger),
                    "--bib",
                    str(self.bib),
                    "--json",
                    *options,
                ]
            )
        self.assertEqual(status, code, err.getvalue() + out.getvalue())
        if code == 2:
            self.assertFalse(out.getvalue())
            return
        report = json.loads(out.getvalue())
        self.assertEqual(report["mode"], "strict")
        self.assertEqual(report["passed"], code == 0)
        self.assertTrue(set(kinds) <= {x["kind"] for x in report["findings"]}, report)
        return report

    def test_independent_ledger_and_trace(self):
        report = self.check()
        self.assertEqual([x["claim"] for x in report["results"]], ["R2", "R1", "R2"])
        self.assertEqual(report["results"][1]["source"], "lab.csv:2")
        self.assertEqual(report["citations"][0]["locator"], "p. 2 Methods")

    def test_percent_conversion_preserves_scale_and_sign(self):
        for valid in ("80%", "80.00％", ".8", "8e-1"):
            self.check(draft=DRAFT.replace("0.80", valid, 1))
        for wrong in ("0.80%", "-0.8", "−0.80", "8", "0.80 ms"):
            self.check(
                draft=DRAFT.replace("0.80", wrong, 1),
                code=1,
                kinds=["result-mismatch", "inconsistent-result"],
            )

    def test_known_values_wrong_models_in_prose(self):
        text = "On external CT, Alpha reached Dice 0.8 and Beta reached Dice 0.7."
        self.check(
            draft=DRAFT + "\n## Discussion\n" + text,
            code=1,
            kinds=["possible-swap", "inconsistent-result"],
        )

    def test_respectively_order_and_chinese(self):
        for text in (
            "Alpha and Beta on CT achieved Dice scores of 0.70 and 0.80, respectively.",
            "外部CT上Alpha和Beta的Dice分别为0.70和0.80。",
            "外部CT上Beta的Dice为0.8。",
        ):
            with self.subTest(text=text):
                self.check(draft=DRAFT + text)
        self.check(
            draft=DRAFT
            + "Alpha and Beta on CT had Dice scores of 0.8 and 0.7, respectively.",
            code=1,
            kinds=["possible-swap"],
        )

    def test_table_labels_and_unseen_splits(self):
        for old, new in [
            ("External", "Internal"),
            ("CT |", "MR |"),
            ("A |", "B |"),
            ("v1 |", "v9 |"),
            ("external", "internal"),
            ("external", "validation"),
        ]:
            with self.subTest(new=new):
                self.check(
                    draft=DRAFT.replace(old, new, 1), code=1, kinds=["result-unbound"]
                )

    def test_explicit_binding_cannot_override_conflict(self):
        self.check(draft=DRAFT + "Result 0.80<!--result:R2-->.")
        self.check(
            draft=DRAFT + "Alpha 0.80<!--result:R2-->.",
            code=1,
            kinds=["result-unbound"],
        )
        self.check(draft=DRAFT + "Result 0.80.", code=1, kinds=["result-unbound"])
        self.check(draft=DRAFT + "<!--result:R9-->", code=1, kinds=["orphan-marker"])

    def test_unchanged_value_wrong_source_locator(self):
        for row, kind in [("999", "source-locator"), ("3", "source-mismatch")]:
            self.check(
                ledger=LEDGER.replace("row 2", "row " + row), code=1, kinds=[kind]
            )

    def test_ledger_and_draft_changed_in_lockstep(self):
        self.check(
            ledger=LEDGER.replace("0.70", "0.79"),
            draft=DRAFT.replace("0.70", "0.79"),
            code=1,
            kinds=["source-mismatch"],
        )

    def test_source_change_and_duplicate_key(self):
        self.lab.write_text(SOURCE + SOURCE.splitlines()[1] + "\n")
        self.check(code=1, kinds=["source-changed", "source-ambiguous"])

    def test_no_silent_loss_of_previously_reviewed_citation(self):
        self.ref["support"].append(
            {
                "status": "verified",
                "locator": "p. 2 Methods",
                "excerpt": "two protocols",
                "statement": "Second claim [@demo].",
            }
        )
        self.check(code=1, kinds=["citation-link-stale"])

    def test_result_link_and_passage_are_both_required(self):
        self.ref["support"][0]["claims"] = ["R1"]
        self.check(code=1, kinds=["citation-result-link"])
        self.ref["support"][0]["excerpt"] = "fabricated"
        self.check(code=1, kinds=["citation-locator"])

    def test_pending_and_duplicates(self):
        self.check(
            ledger=LEDGER.replace("verified", "pending"),
            code=1,
            kinds=["result-unverified"],
        )
        self.check(ledger=LEDGER.replace("R1", "R2"), code=2)
        self.check(bib=BIB + BIB, code=1, kinds=["duplicate-citekey"])
        self.check(bib=BIB.replace("year=", "year=1999, year="), code=2)

    def test_no_fallback_on_missing_inputs(self):
        self.check("--evidence", str(self.path / "missing.json"), code=2)
        self.check("--source-root", str(self.path / "absent"), code=2)
        self.check("--pdf-dir", str(self.path), code=2)
        self.check(draft="", code=1, kinds=["draft-empty"])
        self.check(checklist="", code=1, kinds=["checklist-empty"])
        self.check(
            checklist="| Name | Where |\n|---|---|", code=1, kinds=["checklist-empty"]
        )

    def test_scope_and_statistical_review(self):
        self.source.update(scope="example")
        self.check(
            draft=DRAFT.replace("a Dice", "a mean Dice"), code=1, kinds=["scope-review"]
        )
        self.check(
            draft=DRAFT + "Beta was significantly superior to Alpha on CT.",
            code=1,
            kinds=["inference-review"],
        )
        self.check(
            draft=DRAFT + "In CT, Alpha outperformed Beta.",
            code=1,
            kinds=["direction-conflict"],
        )
        self.check(draft=DRAFT + "In CT, Beta outperformed Alpha.")

    def test_check_each_mention(self):
        self.check(
            draft=DRAFT + CLAIM.replace("two", "ten"),
            code=1,
            kinds=["citation-support-review"],
        )
        self.check(
            draft=DRAFT + "See also [15].", code=1, kinds=["citation-style-review"]
        )
        self.check(
            draft=DRAFT + "See [@ghost].", code=1, kinds=["citation-without-entry"]
        )
        self.ref["support"][0]["locator"] = "p. 99 Methods"
        self.check(code=1, kinds=["citation-locator"])

    def test_fields_must_match_independently(self):
        for wrong in ("Two", "Bob", "Test", "2024", "10.1234"):
            self.check(
                bib=BIB.replace(wrong, "2025" if wrong == "2024" else "x"),
                code=1,
                kinds=["reference-mismatch"],
            )

    def test_online_rechecks_identifier_and_fails_closed(self):
        with patch("audit_citations.fetch", return_value=META) as api:
            self.check("--online")
            api.assert_called_once_with(DOI)
        with patch("audit_citations.fetch", side_effect=OSError("offline")):
            self.check("--online", code=1, kinds=["reference-unavailable"])
        with patch("audit_citations.fetch", return_value=dict(META, year="2025")):
            self.check(
                "--online",
                code=1,
                kinds=["reference-snapshot-changed", "reference-mismatch"],
            )

    def test_metadata_endpoint_and_response(self):
        for bad in (
            "https://example.org",
            "http://localhost",
            "https://proceedings.mlr.press.evil/v1/x.html",
        ):
            with self.assertRaises(ValueError):
                snapshots.endpoint(bad)
        with self.assertRaises(ValueError):
            snapshots.parse(DOI, '{"message":{"DOI":"10.1234/different"}}')
        data = dict(
            DOI=DOI,
            title=["Two protocols"],
            published={"date-parts": [[2024]]},
            author=[
                {"family": "One", "given": "Alice"},
                {"family": "Two", "given": "Bob"},
            ],
            **{"container-title": ["Test"]},
        )
        self.assertEqual(snapshots.parse(DOI, json.dumps({"message": data})), META)

    def test_reject_path_escape_and_circular_source(self):
        self.check("--source-root", str(self.path / "no-such-root"), code=2)
        self.lab.unlink()
        self.lab.symlink_to(self.ledger)
        self.check(code=2)
