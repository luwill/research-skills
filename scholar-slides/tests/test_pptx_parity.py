"""Unit + integration tests for PPTX content parity (scripts/verify_pptx_parity.py)."""

import json
import os

import pytest
import verify_pptx_parity as vp

ROOT = os.path.dirname(os.path.dirname(__file__))


class TestNorm:
    def test_strip_math_keeps_inner(self):
        assert vp.strip_math("scaled by $1/\\sqrt{d_k}$ here") == "scaled by 1/\\sqrt{d_k} here"

    def test_display_math_does_not_leave_stray_delimiters(self):
        # JS MATH_RE consumes $$...$$ as one block; the old Python mirror only knew
        # single-$, leaving "$x^2$" behind -> false missing-text parity failures.
        assert vp.strip_math("loss is $$x^2$$ here") == "loss is x^2 here"

    def test_emphasis_spans_cross_newlines(self):
        # JS EMPHASIS_RE uses [\s\S]; the old Python "." split the span and left
        # literal == markers in the normalized text.
        assert vp.strip_math("==bold\nline==") == "bold\nline"

    def test_norm_collapses_and_lowercases(self):
        assert vp.norm("  PANDA  wins\nboth ") == "panda wins both"


class TestExpectedTexts:
    def test_assertion_evidence(self):
        s = {
            "layout": "assertion-evidence",
            "action_title": "PANDA wins",
            "figure": {"src": "figures/f.png", "caption": "Fig 1"},
            "annotation": "the takeaway",
        }
        fields = dict(vp.expected_texts(s))
        assert fields["title"] == "PANDA wins"
        assert fields["figure.caption"] == "Fig 1"
        assert fields["annotation"] == "the takeaway"

    def test_results_table_expects_every_cell(self):
        s = {
            "layout": "results-table",
            "action_title": "T",
            "table": {
                "caption": "Deploy",
                "columns": [{"label": "M"}, {"label": "V"}],
                "rows": [["Sensitivity", {"v": "92.9%"}]],
                "footnote": "note",
            },
        }
        texts = [t for _, t in vp.expected_texts(s)]
        assert "92.9%" in texts and "Sensitivity" in texts and "Deploy" in texts and "note" in texts

    def test_paper_title_joins_author_list(self):
        s = {"layout": "paper-title", "title": "X", "authors": ["A", "B"], "venue": "Nature"}
        fields = dict(vp.expected_texts(s))
        assert fields["authors"] == "A, B" and fields["venue"] == "Nature"

    def test_section_has_num_and_title(self):
        assert dict(vp.expected_texts({"layout": "section", "num": "01", "title": "Problem"})) == {
            "num": "01",
            "title": "Problem",
        }


class TestCheckParity:
    def _extracted(self, text, notes="", pic=False, tbl=False):
        return {"text": text, "notes": notes, "has_picture": pic, "has_table": tbl}

    @pytest.mark.parametrize(
        ("source", "native"),
        [
            (r"$1/\sqrt{d_k}$", "1/√(dₖ)"),
            ("$h_{t-1}$ and $n_t$", "hₜ₋₁ and nₜ"),
            ("$O(L^2)$", "O(L²)"),
            ("$x_{12}$ and $y^{-3}$", "x₁₂ and y⁻³"),
            (r"$\frac{x_t}{y}$", r"\frac{x_t}{y}"),
        ],
    )
    def test_editable_math_and_old_literal_exports(self, source, native):
        deck = {"slides": [{"layout": "bullets", "points": [source]}]}
        for value in (native, source.replace("$", "")):
            assert vp.check_parity(deck, [self._extracted(value)]) == []

    def test_wrong_exponent_or_index_is_still_a_finding(self):
        deck = {"slides": [{"layout": "bullets", "points": ["$O(n^2)$", "$h_{t-1}$"]}]}
        findings = vp.check_parity(deck, [self._extracted("O(n³) and hₜ₊₁")])
        assert [f["field"] for f in findings] == ["points[0]", "points[1]"]

    def test_clean_deck_has_no_findings(self):
        deck = {
            "slides": [
                {"layout": "section", "num": "01", "title": "The problem"},
                {
                    "layout": "assertion-evidence",
                    "action_title": "PANDA wins",
                    "figure": {"src": "f.png", "caption": "Fig 1"},
                    "annotation": "beats readers",
                    "speaker_notes": "here is why",
                },
            ]
        }
        extracted = [
            self._extracted("01 The problem"),
            self._extracted("PANDA wins Fig 1 beats readers", notes="here is why", pic=True),
        ]
        assert vp.check_parity(deck, extracted) == []

    def test_flags_dropped_annotation(self):
        deck = {
            "slides": [
                {
                    "layout": "assertion-evidence",
                    "action_title": "T",
                    "figure": {"src": "f.png"},
                    "annotation": "the crucial takeaway",
                }
            ]
        }
        extracted = [self._extracted("T", pic=True)]  # annotation text missing
        kinds = {(f["kind"], f.get("field")) for f in vp.check_parity(deck, extracted)}
        assert ("missing-text", "annotation") in kinds

    def test_flags_missing_notes(self):
        deck = {
            "slides": [
                {
                    "layout": "bullets",
                    "action_title": "T",
                    "points": ["a"],
                    "speaker_notes": "spoken script",
                }
            ]
        }
        extracted = [self._extracted("T a", notes="")]
        assert any(f["kind"] == "missing-notes" for f in vp.check_parity(deck, extracted))

    def test_flags_missing_figure_and_table(self):
        deck = {
            "slides": [
                {"layout": "assertion-evidence", "action_title": "T", "figure": {"src": "f.png"}},
                {
                    "layout": "results-table",
                    "action_title": "U",
                    "table": {"columns": [{"label": "M"}], "rows": [["x"]]},
                },
            ]
        }
        extracted = [self._extracted("T", pic=False), self._extracted("U x", tbl=False)]
        kinds = {f["kind"] for f in vp.check_parity(deck, extracted)}
        assert "missing-figure" in kinds and "missing-table" in kinds

    def test_superstring_number_does_not_satisfy_dropped_cells(self):
        # Regression: substring matching let an unrelated "59" in the slide text satisfy the
        # dropped table cells "5" and "9" — a false PASS on exactly the load-bearing numbers.
        deck = {
            "slides": [
                {
                    "layout": "results-table",
                    "action_title": "T",
                    "table": {"columns": [{"label": "M"}], "rows": [["5", "9"]]},
                }
            ]
        }
        extracted = [self._extracted("T 59", tbl=True)]
        fields = {f.get("field") for f in vp.check_parity(deck, extracted)}
        assert "table.cell[0]" in fields and "table.cell[1]" in fields

    def test_word_boundary_still_matches_normal_prose(self):
        deck = {
            "slides": [
                {
                    "layout": "bullets",
                    "action_title": "Top-k wins",
                    "points": ["achieves 92.9% at top-k selection."],
                }
            ]
        }
        extracted = [self._extracted("Top-k wins \n achieves 92.9% at top-k selection.")]
        assert vp.check_parity(deck, extracted) == []

    def test_native_cells_are_consumed_as_a_multiset(self):
        # Two expected "5" cells need two native "5" cells — one cannot vouch twice.
        deck = {
            "slides": [
                {
                    "layout": "results-table",
                    "action_title": "T",
                    "table": {"columns": [{"label": "M"}], "rows": [["5", "5"]]},
                }
            ]
        }
        one_cell = {
            "text": "T 5 5",
            "notes": "",
            "has_picture": False,
            "has_table": True,
            "cells": ["5"],
        }
        fields = {f.get("field") for f in vp.check_parity(deck, [one_cell])}
        assert "table.cell[1]" in fields and "table.cell[0]" not in fields

    def test_edited_powerpoint_keeps_the_numbers_but_moves_them(self, tmp_path):
        from pptx import Presentation

        headers = ["Model", "Accuracy (%)"]
        spec = {
            "columns": ["Model", {"label": "Accuracy", "unit": "%"}],
            "rows": [["Alpha", {"v": "85.6", "bold": True}], ["Beta", "86.5"]],
        }
        deck = {"slides": [{"layout": "results-table", "table": spec}]}
        doc = Presentation()
        page = doc.slides.add_slide(doc.slide_layouts[6])
        table = page.shapes.add_table(3, 2, 0, 0, doc.slide_width, doc.slide_height).table
        for ri, row in enumerate([headers, ["Alpha", "85.6"], ["Beta", "86.5"]]):
            for ci, text in enumerate(row):
                table.cell(ri, ci).text = text

        def check():
            file = tmp_path / "test.pptx"
            doc.save(file)
            return vp.check_parity(deck, vp.extract_from_pptx(file))

        assert not check()
        table.cell(1, 1).text, table.cell(2, 1).text = "86.5", "85.6"
        assert [(f["cell"], f["kind"]) for f in check()] == [("B2", "table-cell"), ("B3", "table-cell")]
        table.cell(0, 1).text = "Accuracy (fraction)"
        assert check()[0]["kind"] == "table-header"
        assert check()[0]["cell"] == "B1"

    def test_shape_case_and_zero_cannot_be_satisfied_by_nearby_cells(self):
        spec = {"columns": ["Model", "Dice"], "rows": [["Alpha", 0]]}
        deck = {"slides": [{"layout": "results-table", "table": spec}]}
        rows = [["Model", "Dice"], ["alpha", "0.9"]]
        ex = [{"has_table": True, "tables": [rows]}]
        assert [f["cell"] for f in vp.check_parity(deck, ex)] == ["A2", "B2"]
        rows[1] = ["Alpha", "0"]
        assert not vp.check_parity(deck, ex)
        rows.append(["Extra", "0"])
        assert vp.check_parity(deck, ex)[0]["kind"] == "table-shape"
        ex[0]["tables"].append(rows)
        assert vp.check_parity(deck, ex)[0]["kind"] == "table-count"

    def test_native_numbers_use_js_display_and_strings_keep_precision(self):
        spec = {
            "columns": ["a", "b", "c", "d", "e", "f"],
            "rows": [[-0.0, 1e-6, 1e-7, 1.0, 1e20, "0.900"]],
        }
        deck = {"slides": [{"layout": "results-table", "table": spec}]}
        cells = ["0", "0.000001", "1e-7", "1", "100000000000000000000", "0.900"]
        ex = [{"has_table": True, "tables": [[spec["columns"], cells]]}]
        assert not vp.check_parity(deck, ex)
        cells[-1] = "0.9"
        assert vp.check_parity(deck, ex)[0]["cell"] == "F2"

    def test_missing_equation_images_block_parity(self):
        deck = {"slides": [{"layout": "equation", "equations": [{"latex": "x"}, {"latex": "y"}]}]}
        assert vp.check_parity(deck, [{"pictures": 1}])[0]["kind"] == "missing-equation"
        assert not vp.check_parity(deck, [{"pictures": 2}])

    def test_native_text_below_slide_is_not_a_successful_export(self, tmp_path):
        from pptx import Presentation
        from pptx.util import Inches

        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        box = slide.shapes.add_textbox(Inches(1), prs.slide_height - Inches(0.12), Inches(3), Inches(1))
        box.text = "Fully present in XML"
        path = tmp_path / "outside.pptx"
        prs.save(path)
        spec = {"slides": [{"layout": "section", "title": box.text}]}
        findings = vp.check_parity(spec, vp.extract_from_pptx(path))
        assert [f["kind"] for f in findings] == ["off-slide"]
        assert findings[0]["slide"] == 1
        box.top = prs.slide_height - box.height
        prs.save(path)
        assert vp.check_parity(spec, vp.extract_from_pptx(path)) == []

    @pytest.mark.parametrize(
        "rect,expected",
        [
            ((0, 0, 100000, 100000), False),
            ((-1000, 0, 100000, 100000), False),
            ((-8000, 0, 100000, 100000), True),
            ((0, -8000, 100000, 100000), True),
            ((0, 0, 108000, 100000), True),
            ((0, 50000, 80000, 60000), True),
        ],
    )
    def test_content_frame_boundaries(self, rect, expected):
        from types import SimpleNamespace

        shape = SimpleNamespace(left=rect[0], top=rect[1], width=rect[2], height=rect[3])
        assert vp.outside_frame(shape, 100000, 100000) is expected

    def test_flags_slide_count_mismatch(self):
        deck = {"slides": [{"layout": "section", "title": "A"}, {"layout": "section", "title": "B"}]}
        extracted = [self._extracted("A")]
        assert any(f["kind"] == "slide-count" for f in vp.check_parity(deck, extracted))


@pytest.mark.integration
@pytest.mark.parametrize("deck_dir", ["out/attention", "out/deepseek_v32", "out/deepseek_conf"])
def test_real_exported_decks_are_faithful(deck_dir):
    deck_json = os.path.join(ROOT, deck_dir, "deck.json")
    pptx = os.path.join(ROOT, deck_dir, "deck", "deck.pptx")
    if not (os.path.exists(deck_json) and os.path.exists(pptx)):
        pytest.skip(f"{deck_dir} not built")
    with open(deck_json, encoding="utf-8") as file:
        deck = json.load(file)
    findings = vp.check_parity(deck, vp.extract_from_pptx(pptx))
    assert findings == [], f"parity issues: {findings}"
