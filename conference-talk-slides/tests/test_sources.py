"""Check independent evidence, locations, and source selection with no network."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.util import Inches

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
EXAMPLE = SCRIPTS.parents[1] / "examples/conference"
CHECKER = SCRIPTS / "check_tables.py"


def check(deck, *arguments, code=0):
    result = subprocess.run(
        [sys.executable, "-B", "-S", CHECKER, deck, *arguments, "--json"],
        text=True,
        capture_output=True,
        check=False,
        cwd=deck.parent,
    )
    assert result.returncode == code, result.stderr or result.stdout
    assert "Traceback" not in result.stderr
    return result.stderr if code == 2 else json.loads(result.stdout)


@pytest.fixture
def two_tables(tmp_path):
    # Both sources have the exact same identity. Taking the first CSV or
    # concatenating the files would yield a disagreement or a duplicate.
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    for n, score in enumerate(("0.817", "0.902")):
        table = slide.shapes.add_table(2, 4, Inches(1), Inches(1 + n * 2), Inches(7), Inches(1)).table
        for i, (label, value) in enumerate(
            zip(["Model", "Dataset", "Split", "Dice (fraction)"], ["A", "B", "test", score])
        ):
            table.cell(0, i).text = label
            table.cell(1, i).text = value
        csv = tmp_path / f"研究 {n + 1}" / "source.csv"
        csv.parent.mkdir()
        csv.write_text(
            "model,dataset,split,metric,unit,value,source\n"
            f"A,B,test,Dice,fraction,{score},Table <{n + 1}>\n",
            encoding="utf-8",
        )
    path = tmp_path / "two tables.pptx"
    deck.save(path)
    return path


def test_table_specific_map_resolves_relative_to_file_and_escapes_html(two_tables, tmp_path):
    folder = tmp_path / "map #1"
    folder.mkdir()
    mapping = folder / "sources.json"
    sources = {"1:1": "../研究 1/source.csv", "1:2": "../研究 2/source.csv"}
    mapping.write_text(json.dumps(sources), encoding="utf-8-sig")
    output = tmp_path / "proof.html"
    report = check(two_tables, "--source-map", mapping, "--html", output)
    assert report["summary"] == {"matched": 2, "mismatched": 0, "review": 0, "swaps": 0}
    assert [c["source_file"] for c in report["cells"]] == list(sources.values())
    assert all(c["source_line"] == 2 for c in report["cells"])
    page = output.read_text(encoding="utf-8")
    assert "Table &lt;1&gt;" in page and all(v in page for v in sources.values())
    check(two_tables, "--source-map", mapping, "--html", output, code=2)
    assert output.read_text(encoding="utf-8") == page


def test_omissions_and_cross_table_values_never_pass(two_tables, tmp_path):
    mapping = tmp_path / "sources.json"
    mapping.write_text('{"1:1":"研究 1/source.csv"}', encoding="utf-8")
    report = check(two_tables, "--source-map", mapping, code=1)
    assert report["summary"]["review"] == 1
    assert report["cells"][1]["status"] == "review"
    assert report["cells"][1]["table"] == 2
    mapping.write_text('{"1:1":"研究 2/source.csv","1:2":"研究 1/source.csv"}', encoding="utf-8")
    totals = check(two_tables, "--source-map", mapping, code=1)["summary"]
    assert totals["mismatched"] == 2 and totals["swaps"] == 0
    mapping.write_text('{"1":"研究 1/source.csv"}', encoding="utf-8")
    totals = check(two_tables, "--source-map", mapping, code=1)["summary"]
    assert totals["matched"] == totals["mismatched"] == 1


@pytest.mark.parametrize(
    "invalid",
    [
        "[]",
        "{}",
        "null",
        '{"3":"a.csv","3":"b.csv"}',
        '{"3":"a.csv","3:1":"b.csv"}',
        '{"3:1":"b.csv","3":"a.csv"}',
        '{"3:2":"fake.csv"}',
        '{"0":"fake.csv"}',
        '{"3:0":"fake.csv"}',
        '{"03":"fake.csv"}',
        '{"1":"fake.csv"}',
        '{"6":42}',
        '{"6":""}',
        '{"3":"nonexistent.csv"}',
        '{"6":"talk.json"}',
        "{",
    ],
)
def test_invalid_map_stops_before_report(tmp_path, invalid):
    mapping = tmp_path / "map.json"
    mapping.write_text(invalid, encoding="utf-8")
    output = tmp_path / "audit.html"
    check(EXAMPLE / "talk.json", "--source-map", mapping, "--html", output, code=2)
    assert not output.exists()


def test_conflicting_options_and_orphaned_source(two_tables, tmp_path):
    check(two_tables, code=2)
    check(two_tables, "--source", "results.csv", "--source-map", "map.json", code=2)
    check(two_tables, "--source-map", tmp_path / "absent.json", code=2)


@pytest.mark.parametrize("layout", ["table", "table_figures", "paper_results"])
def test_conference_matrix_keeps_identity_and_units(tmp_path, layout):
    sample = json.loads((EXAMPLE / "talk.json").read_text(encoding="utf-8"))["slides"][2]
    sample["layout"] = layout
    brief = tmp_path / "deck.json"
    source = EXAMPLE.parent / "paper-audit/loraplus/source.csv"
    brief.write_text(json.dumps({"slides": [sample]}), encoding="utf-8")
    assert check(brief, "--source", source)["summary"]["matched"] == 8
    for bad in (None, [], [None], [[], []], sample["table"][:1], [[{}]], [["model"], [True]]):
        sample["table"] = bad
        brief.write_text(json.dumps({"slides": [sample]}), encoding="utf-8")
        assert check(brief, "--source", source, code=1)["summary"]["review"] > 0
