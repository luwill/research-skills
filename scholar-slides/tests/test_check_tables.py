"""Synthetic test results only. All tests run offline."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from check_tables import address, audit, read_source
from pptx import Presentation
from table_report import render_report

CHECK = Path(__file__).resolve().parents[1] / "scripts" / "check_tables.py"
COLUMNS = ["Model", "Dataset", "Split", "Version", {"label": "Dice", "unit": "fraction"}, "Accuracy (%)"]
HEADER = "model,dataset,split,version,metric,unit,value,source\n"
CSV = HEADER + (
    "Alpha,Circles,test,v1,Dice,fraction,0.913,Table A\n"
    "Beta,Circles,test,v1,Dice,fraction,0.842,Table A\n"
    "Alpha,Circles,test,v1,Accuracy,fraction,0.963,Table A\n"
    "Beta,Circles,test,v1,Accuracy,fraction,0.951,Table A\n"
)
ALPHA = ["Alpha", "Circles", "test", "v1", {"v": "0.913", "bold": True}, "96.30"]
BETA = ["Beta", "Circles", "test", "v1", 0.842, "95.1%"]
SETTING_COLUMNS = ["Model", "Dataset", "Split", "Setting", "Accuracy (%)"]
SETTING_ROWS = [
    ["RoBERTa-base", "MNLI", "test", "Near-equal", "85.6"],
    ["RoBERTa-base", "MNLI", "test", "Full grid", "86.5"],
]
SETTING_CSV = (
    "model,dataset,split,setting,metric,unit,value\n"
    "RoBERTa-base,MNLI,test,Near-equal,Accuracy,fraction,0.856\n"
    "RoBERTa-base,MNLI,test,Full grid,Accuracy,fraction,0.865\n"
)


def prepare(tmp_path, rows=None, cols=COLUMNS, source=CSV, cover=True):
    csv = tmp_path / "scores.csv"
    csv.write_text(source, encoding="utf-8")
    deck = tmp_path / "deck.json"
    table = {"columns": cols, "rows": [ALPHA, BETA] if rows is None else rows}
    slides = [{"layout": "results-table", "table": table}]
    if cover:
        slides.insert(0, {"layout": "paper-title"})
    deck.write_text(json.dumps({"slides": slides}), encoding="utf-8")
    return deck, csv


def run(tmp_path, **kwargs):
    return audit(*prepare(tmp_path, **kwargs))


def test_match_mixed_types_and_scales(tmp_path):
    report = run(tmp_path, rows=[BETA, ALPHA])
    assert report["summary"] == {"matched": 4, "mismatched": 0, "review": 0, "swaps": 0}
    cells = report["cells"]
    assert [c["source_line"] for c in cells] == [3, 5, 2, 4]
    assert cells[0]["slide"] == 2 and cells[0]["field"] == "table[0][4]"
    assert cells[3]["actual"] == "96.30" and cells[3]["expected"] == "96.3%"
    assert cells[3]["conversion"] == "fraction-to-percent"
    assert address(28, 27) == "AA28"


def test_swaps_require_a_unique_reverse_pair(tmp_path):
    rows = [[*ALPHA[:4], ".842", "96.3"], [*BETA[:4], ".913", "95.1"]]
    report = run(tmp_path, rows=rows)
    assert report["summary"] == {"matched": 2, "mismatched": 2, "review": 0, "swaps": 1}
    assert [(c["cell"], c.get("swap_with")) for c in report["cells"] if c.get("swap_with")] == [
        ("E2", "E3"),
        ("E3", "E2"),
    ]
    assert "CSV line 2" in report["cells"][0]["detail"]
    assert report["cells"][0]["expected"] == "0.913"
    extra = "Gamma,Circles,test,v1,Dice,fraction,0.913,Table A\n"
    rows.append(["Gamma", *ALPHA[1:]])
    assert run(tmp_path, rows=rows, source=CSV + extra)["summary"]["swaps"] == 0


def test_swapped_metrics_in_one_row(tmp_path):
    result = run(tmp_path, rows=[[*ALPHA[:4], "0.963", "91.3%"], BETA])
    assert result["summary"]["swaps"] == 1
    assert result["cells"][0]["swap_with"] == "F2"


@pytest.mark.parametrize("wrong", ["0.945", "0.842", "0.91301"])
def test_a_single_error_is_not_a_swap(tmp_path, wrong):
    report = run(tmp_path, rows=[[*ALPHA[:4], wrong, "96.3"], BETA])
    assert report["summary"] == {"matched": 3, "mismatched": 1, "review": 0, "swaps": 0}


@pytest.mark.parametrize(("column", "different"), [(0, "alpha"), (1, "Other"), (2, "val"), (3, "v2")])
def test_never_cross_identity_boundaries(tmp_path, column, different):
    row = ALPHA.copy()
    row[column] = different
    c = run(tmp_path, rows=[row])["cells"][0]
    assert c["status"] == "review" and "expected" not in c
    assert "no source" in c["reason"]


def test_two_versions_with_the_same_model(tmp_path):
    source = CSV + "Alpha,Circles,test,v2,Dice,fraction,0.700,Other table\n"
    row = [*ALPHA[:3], "v2", "0.700", "96.3"]
    c = run(tmp_path, rows=[row], source=source)["cells"][0]
    assert c["status"] == "match" and c["source_line"] == 6
    c = run(tmp_path, rows=[row[:3] + row[4:]], cols=COLUMNS[:3] + COLUMNS[4:], source=source)["cells"][
        0
    ]
    assert c["status"] == "review" and "expected" not in c


def test_version_optional_on_both_sides(tmp_path):
    src = CSV.replace("version,", "").replace(",v1,", ",")
    rows = [ALPHA[:3] + ALPHA[4:]]
    cols = ["模型", "数据集", "划分", "Dice（比例）", "准确率（％）"]
    assert run(tmp_path, source=src, rows=rows, cols=cols)["summary"]["matched"] == 2


@pytest.mark.parametrize("swapped", [False, True])
def test_setting_traces_agree_for_single_slide_json_and_pptx(tmp_path, swapped):
    rows = [row.copy() for row in SETTING_ROWS]
    if swapped:
        rows[0][-1], rows[1][-1] = rows[1][-1], rows[0][-1]
    deck, csv = prepare(tmp_path, rows=rows, cols=SETTING_COLUMNS, source=SETTING_CSV, cover=False)
    pptx = deck.with_suffix(".pptx")
    presentation = Presentation()
    page = presentation.slides.add_slide(presentation.slide_layouts[6])
    table = page.shapes.add_table(3, 5, 0, 0, presentation.slide_width, presentation.slide_height).table
    for ri, row in enumerate([SETTING_COLUMNS, *rows]):
        for ci, value in enumerate(row):
            table.cell(ri, ci).text = value
    presentation.save(pptx)
    result = audit(deck, csv)
    cells = result["cells"]
    assert audit(pptx, csv)["cells"] == cells
    assert [(c["slide"], c["cell"], c["setting"], c["source_line"]) for c in cells] == [
        (1, "E2", "Near-equal", 2),
        (1, "E3", "Full grid", 3),
    ]
    assert "MNLI / test / Near-equal / Accuracy" in cells[0]["detail"]
    assert "MNLI / test / Full grid" in render_report(result)
    if swapped:
        assert result["summary"] == {"matched": 0, "mismatched": 2, "review": 0, "swaps": 1}
        assert [c["swap_with"] for c in cells] == ["E3", "E2"]
    else:
        assert result["summary"] == {"matched": 2, "mismatched": 0, "review": 0, "swaps": 0}


def test_setting_alias_and_exact_row_identity(tmp_path):
    first, second = SETTING_ROWS
    cols = [*SETTING_COLUMNS[:3], "实验设置", SETTING_COLUMNS[-1]]
    src = SETTING_CSV.replace("setting", "实验设置")
    result = run(tmp_path, rows=[second, first], cols=cols, source=src)
    assert [c["source_line"] for c in result["cells"]] == [3, 2]
    for value in ("near-equal", "", 1.0):
        row = [*first[:3], value, first[-1]]
        assert run(tmp_path, rows=[row], cols=cols, source=src)["summary"]["review"] == 1


def test_missing_or_repeated_setting_is_never_guessed(tmp_path):
    first = SETTING_ROWS[0]
    cols = SETTING_COLUMNS
    src = SETTING_CSV
    no_setting = "model,dataset,split,metric,unit,value\nRoBERTa-base,MNLI,test,Accuracy,%,85.6\n"
    for headers, row, source in [
        (cols[:3] + cols[4:], first[:3] + first[4:], src),
        (cols, first, no_setting),
        (cols, first, src.replace("Near-equal", "")),
        (cols[:3] + cols[4:], first[:3] + first[4:], src.replace("Near-equal", "")),
        ([*cols, "实验设置"], [*first, "Near-equal"], src),
        (cols, first, src + src.splitlines()[1]),
    ]:
        result = run(tmp_path, rows=[row], cols=headers, source=source)
        assert result["summary"] == {"matched": 0, "mismatched": 0, "review": 1, "swaps": 0}
    assert run(tmp_path, rows=[first, first], cols=cols, source=src)["summary"]["review"] == 2


def test_repeated_value_in_a_third_setting_suppresses_swap(tmp_path):
    first, second = SETTING_ROWS
    rows = [[*first[:4], "86.5"], [*second[:4], "85.6"], [*first[:3], "Baseline", "85.6"]]
    src = SETTING_CSV + "RoBERTa-base,MNLI,test,Baseline,Accuracy,percent,85.6\n"
    result = run(tmp_path, rows=rows, cols=SETTING_COLUMNS, source=src)
    assert result["summary"] == {"matched": 1, "mismatched": 2, "review": 0, "swaps": 0}


@pytest.mark.parametrize("dimension", ["model", "metric", "version"])
def test_setting_cannot_change_alongside_another_dimension_in_a_swap(tmp_path, dimension):
    cols = SETTING_COLUMNS.copy()
    rows = [row.copy() for row in SETTING_ROWS]
    rows[0][-1], rows[1][-1] = rows[1][-1], rows[0][-1]
    src = SETTING_CSV
    if dimension == "model":
        rows[1][0] = "Beta"
        src = src.replace("RoBERTa-base,MNLI,test,Full grid", "Beta,MNLI,test,Full grid")
    elif dimension == "metric":
        cols.append("Dice (%)")
        rows[0].append("90")
        rows[1][-1:] = ["92", "85.6"]
        src = src.replace("Full grid,Accuracy", "Full grid,Dice") + (
            "RoBERTa-base,MNLI,test,Near-equal,Dice,percent,90\n"
            "RoBERTa-base,MNLI,test,Full grid,Accuracy,percent,92\n"
        )
    else:
        cols.append("Version")
        rows[0].append("v1")
        rows[1].append("v2")
        src = src.replace("setting", "setting,version").replace("Near-equal", "Near-equal,v1")
        src = src.replace("Full grid", "Full grid,v2")
    result = run(tmp_path, rows=rows, cols=cols, source=src)
    assert result["summary"]["mismatched"] == 2
    assert result["summary"]["swaps"] == 0


def test_csv_duplicate_lines_are_never_selected(tmp_path):
    src = "\ufeff" + CSV + "\n" + CSV.splitlines()[1]
    c = run(tmp_path, source=src)["cells"][0]
    assert c["source_lines"] == [2, 7] and c["status"] == "review"
    assert "expected" not in c


def test_quoted_multiline_provenance_preserves_physical_line(tmp_path):
    src = CSV.replace("Table A", '"Table A,\npage 5"', 1)
    cells = run(tmp_path, source=src)["cells"]
    assert cells[0]["source_line"] == 2 and cells[2]["source_line"] == 4


@pytest.mark.parametrize("v", ["—", "", "0.91 ± 0.02", "91.3%", "1.1", "-.1", "NaN", "1e-2", "0.9–1"])
def test_uncertain_or_incompatible_scores_stay_unverified(tmp_path, v):
    cell = run(tmp_path, rows=[[*ALPHA[:4], v, "96.3"]])["cells"][0]
    assert cell["status"] == "review" and "swap_with" not in cell


def test_unsupported_or_missing_units(tmp_path):
    for label in ("Dice", "Dice (↑)", "Dice (mm)", "Dice (%) (%)"):
        cols = COLUMNS[:4] + [label, COLUMNS[-1]]
        assert run(tmp_path, cols=cols)["summary"]["review"] == 2
    for source in ("NaN", "inf", "0.913%"):
        assert run(tmp_path, source=CSV.replace("0.913", source))["summary"]["review"] == 1
    src = CSV.replace("fraction,0.913", "%,91.3%")
    assert run(tmp_path, source=src)["cells"][0]["conversion"] == "percent-to-fraction"


def test_no_model_or_missing_header_and_irregular_rows(tmp_path):
    for cols in (None, [], ["Model"] * 6, ["Model", "", *COLUMNS[2:]], ["Task", *COLUMNS[1:]]):
        assert run(tmp_path, cols=cols)["summary"]["review"] > 0
    for rows in ([], [ALPHA[:3]], [ALPHA, ALPHA], [["", *ALPHA[1:]]]):
        assert run(tmp_path, rows=rows)["summary"]["review"] > 0
    cols = COLUMNS[:5] + ["Dice (%)"]
    assert run(tmp_path, cols=cols)["summary"]["review"] == 4


def test_numeric_version_is_not_silently_changed_by_the_js_exporter(tmp_path):
    src = CSV.replace("v1", "1.0") + "Alpha,Circles,test,1,Dice,fraction,0.842,Table B\n"
    report = run(tmp_path, rows=[[*ALPHA[:3], 1.0, *ALPHA[4:]]], source=src)
    assert report["summary"]["review"] == 1
    assert "use text" in report["cells"][0]["reason"]


def test_table_in_an_unrendered_layout_cannot_pass(tmp_path):
    spec, src = prepare(tmp_path)
    spec.write_text(spec.read_text().replace("results-table", "section"))
    assert audit(spec, src)["summary"]["review"] == 1


def test_repeated_displayed_value_suppresses_ambiguous_swap(tmp_path):
    src = CSV + "Gamma,Circles,test,v1,Dice,fraction,0.765,Table A\n"
    rows = [[*ALPHA[:4], ".842", "96.3"], [*BETA[:4], ".913", "95.1"], ["Gamma", *BETA[1:]]]
    result = run(tmp_path, rows=rows, source=src)
    assert result["summary"]["mismatched"] == 3
    assert result["summary"]["swaps"] == 0


def test_no_native_table_does_not_pass(tmp_path):
    deck, source = prepare(tmp_path)
    deck.write_text('{"slides":[{"layout":"paper-title"}]}')
    report = audit(deck, source)
    assert report["tables"] == 0 and report["summary"]["review"] == 1
    assert "No unique row" in render_report(report)


@pytest.mark.parametrize(
    "bad",
    [
        "",
        HEADER,
        CSV + "short,row",
        CSV.replace("model", "metric"),
        CSV.replace("v1,", ",", 1),
        CSV.replace("source", "unmapped"),
    ],
)
def test_invalid_reference_is_an_input_error(tmp_path, bad):
    with pytest.raises(ValueError):
        read_source(prepare(tmp_path, source=bad)[1])


def test_cli_preserves_inputs_and_writes_safe_html(tmp_path):
    deck, csv = prepare(tmp_path, source=CSV.replace("Table A", "<script>alert(1)</script>"))
    before = [p.read_bytes() for p in (deck, csv)]
    html = tmp_path / "report.html"
    args = [sys.executable, "-B", str(CHECK), str(deck), "--source", str(csv), "--json"]
    ok = subprocess.run([*args, "--html", str(html)], check=False, capture_output=True, text=True)
    assert ok.returncode == 0 and json.loads(ok.stdout)["summary"]["matched"] == 4
    report = html.read_text()
    assert "<script>" not in report and "&lt;script&gt;" in report
    for target in (html, csv, deck):
        assert (
            subprocess.run([*args, "--html", str(target)], check=False, capture_output=True).returncode
            == 2
        )
    assert before == [p.read_bytes() for p in (deck, csv)]
    prepare(tmp_path, rows=[[*ALPHA[:4], "0.945", "96.3"]])
    issue = subprocess.run(args, check=False, capture_output=True)
    assert issue.returncode == 1 and json.loads(issue.stdout)["summary"]["mismatched"] == 1
    csv.write_text("bad\n")
    invalid = subprocess.run(args, check=False, capture_output=True)
    assert invalid.returncode == 2 and b"Traceback" not in invalid.stderr
