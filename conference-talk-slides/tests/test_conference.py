"""Rebuild the two-paper talk and exercise the same CLI that a speaker uses."""

import csv
import json
import subprocess
import sys
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as XML
from zipfile import ZipFile

import pytest
from pptx import Presentation
from pptx.util import Pt

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "conference-talk-slides"
EXAMPLE = ROOT / "examples/conference"
BRIEF = EXAMPLE / "talk.json"
SOURCES = EXAMPLE / "sources.json"


def cli(name, *args, code=0):
    p = subprocess.run(
        [
            sys.executable,
            "-B",
            "-Werror::DeprecationWarning",
            "-Werror::FutureWarning",
            SKILL / "scripts" / f"{name}.py",
            *args,
        ],
        capture_output=True,
        check=False,
        text=True,
    )
    assert p.returncode == code, p.stdout + p.stderr
    assert "DeprecationWarning:" not in p.stderr and "FutureWarning:" not in p.stderr
    return p


def verify(path, expected):
    result = cli("check_tables", path, "--source-map", SOURCES, "--json", code=int(bool(expected)))
    report = json.loads(result.stdout)
    assert report["summary"] == {
        "matched": 16 - len(expected),
        "mismatched": len(expected),
        "review": 0,
        "swaps": len(expected) // 2,
    }
    assert {
        (c["slide"], c["cell"], c["swap_with"]) for c in report["cells"] if c["status"] == "mismatch"
    } == expected
    for cell in report["cells"]:
        paper = "loraplus" if cell["slide"] == 3 else "medsam"
        assert cell["source_file"] == f"../paper-audit/{paper}/source.csv"
        assert cell["source_line"] >= 2 and cell["source_ref"]
    return report["cells"]


@pytest.fixture(scope="module")
def original(tmp_path_factory):
    deck = tmp_path_factory.mktemp("演讲 #1") / "final version.pptx"
    cli("compose", BRIEF, deck)
    return deck


def test_source_truth_is_independent_of_brief_and_repair_is_scoped(original, tmp_path):
    matched = verify(BRIEF, set())
    assert verify(original, set()) == matched
    spec = json.loads(BRIEF.read_text(encoding="utf-8"))
    for page in spec["slides"]:
        if "image" in page:
            page["image"] = str((EXAMPLE / page["image"]).resolve())
    for page, i, j in [(3, 1, 2), (6, 6, 8)]:
        table = spec["slides"][page - 1]["table"]
        table[i][-1], table[j][-1] = table[j][-1], table[i][-1]
    brief, bad, fixed = (tmp_path / p for p in ("wrong.json", "wrong.pptx", "restored.pptx"))
    brief.write_text(json.dumps(spec), encoding="utf-8")
    cli("compose", brief, bad)
    # Fidelity is a separate question. This deck agrees with a wrong brief.
    fidelity = cli("proof", bad, "--brief", brief, "--audit-only")
    assert "Brief check PASSED" in fidelity.stdout
    assert "Independent table audit not run" in fidelity.stdout
    wrong = {(3, "E2", "E3"), (3, "E3", "E2"), (6, "D7", "D9"), (6, "D9", "D7")}
    assert verify(brief, wrong) == verify(bad, wrong)
    report = tmp_path / "wrong.html"
    result = cli(
        "proof",
        bad,
        "--brief",
        brief,
        "--map",
        "1:1",
        "--source-map",
        SOURCES,
        "--html",
        report,
        "--audit-only",
        code=1,
    )
    assert "4 mismatched" in result.stdout and "Table audit requires review" in result.stderr
    html = report.read_text(encoding="utf-8")
    assert "loraplus/source.csv" in html and "medsam/source.csv" in html
    assert "#s3-t1-E3" in html and "#s6-t1-D7" in html
    # A change after export must still leave locatable evidence when the brief also fails.
    edited = tmp_path / "edited.html"
    proof = cli(
        "proof", bad, "--brief", BRIEF, "--source-map", SOURCES, "--audit-only", "--html", edited, code=1
    )
    assert "table differs from the brief" in proof.stderr
    assert edited.read_bytes() == report.read_bytes()
    cli("replace_pages", bad, original, fixed, "--map", "3:3", "6:6")
    cli("proof", fixed, "--brief", BRIEF, "--audit-only", "--source-map", SOURCES)
    assert verify(fixed, set()) == matched
    with ZipFile(bad) as before, ZipFile(fixed) as after:
        assert set(before.namelist()) == set(after.namelist())
        assert {k for k in before.namelist() if before.read(k) != after.read(k)} == {
            "ppt/slides/slide3.xml",
            "ppt/slides/slide6.xml",
        }


def test_editable_slide_objects_and_workbook_match_the_independent_csv(original):
    deck = Presentation(original)
    assert len(deck.slides) == 7
    assert all(s.has_notes_slide and s.notes_slide.notes_text_frame.text for s in deck.slides)
    tables = [sh.table for s in deck.slides for sh in s.shapes if sh.has_table]
    assert len(tables) == 2
    assert sum(len(row.cells) for tbl in tables for row in tbl.rows) == 81
    (chart,) = [sh.chart for s in deck.slides for sh in s.shapes if sh.has_chart]
    tasks = [cat.label for cat in chart.plots[0].categories]
    with (ROOT / "examples/paper-audit/loraplus/source.csv").open(encoding="utf-8-sig", newline="") as f:
        index = {(r["dataset"], r["setting"]): Decimal(r["value"]) for r in csv.DictReader(f)}
    assert set(tasks) == {name for name, _ in index} and len(tasks) == 4
    expected = [index[t, "Full grid"] - index[t, "Near-equal"] for t in tasks]
    assert [Decimal(str(n)) for n in chart.series[0].values] == expected
    with ZipFile(original) as deck_zip:
        (file,) = [p for p in deck_zip.namelist() if p.endswith(".xlsx")]
        with ZipFile(BytesIO(deck_zip.read(file))) as xlsx:
            grid = XML.fromstring(xlsx.read("xl/worksheets/sheet1.xml"))
    assert [Decimal(grid.find(f'.//{{*}}c[@r="B{i}"]/{{*}}v').text) for i in range(2, 6)] == expected


@pytest.mark.parametrize("preset", ["tideline", "dusk", "aperture", "folio", "meridian", "margin"])
def test_presets_preserve_all_table_rows_and_native_objects(tmp_path, preset):
    deck = tmp_path / "preset.pptx"
    cli("compose", BRIEF, deck, "--preset", preset)
    cli("proof", deck, "--brief", BRIEF, "--source-map", SOURCES, "--audit-only")
    verify(deck, set())


def test_custom_template_keeps_size_and_strips_sample_copy(tmp_path):
    custom = Presentation()
    custom.slide_width, custom.slide_height = Pt(720), Pt(540)
    for idx in (0, 1):
        slide = custom.slides.add_slide(custom.slide_layouts[idx])
        slide.shapes.title.text = "Sample only"
        slide.placeholders[1].text = "Sample only"
    template = tmp_path / "meeting.pptx"
    custom.save(template)
    deck = tmp_path / "talk.pptx"
    cli("compose", BRIEF, deck, "--template", template)
    doc = Presentation(deck)
    assert (doc.slide_width, doc.slide_height) == (Pt(720), Pt(540))
    assert all(
        "Sample only" not in s.text for page in doc.slides for s in page.shapes if s.has_text_frame
    )
    cli("proof", deck, "--audit-only", "--brief", BRIEF, "--source-map", SOURCES)


def test_proof_rejects_duplicate_effect_list(original, tmp_path):
    broken = tmp_path / "broken.pptx"
    with ZipFile(original) as source, ZipFile(broken, "w") as out:
        for part in source.namelist():
            data = source.read(part)
            if part == "ppt/slides/slide2.xml":
                assert b"<a:effectLst/>" in data
                data = data.replace(b"<a:effectLst/>", b"<a:effectLst/>" * 2, 1)
            out.writestr(part, data)
    result = cli("proof", broken, "--audit-only", code=1)
    assert "duplicate DrawingML effect lists" in result.stderr


def test_proof_checks_list_text_and_does_not_overwrite_reports(tmp_path, original):
    spec = {"slides": [{"layout": "content", "title": "MNLI", "text": ["MNLI 85.6%", "SST2 94.0%"]}]}
    path, deck = tmp_path / "brief.json", tmp_path / "new.pptx"
    path.write_text(json.dumps(spec), encoding="utf-8")
    cli("compose", path, deck)
    cli("proof", deck, "--brief", path, "--audit-only")
    spec["slides"][0]["text"][0] = "MNLI 55.0%"
    path.write_text(json.dumps(spec), encoding="utf-8")
    assert "lacks editable text" in cli("proof", deck, "--brief", path, "--audit-only", code=1).stderr
    before = deck.read_bytes()
    cli("proof", original, "--source-map", SOURCES, "--html", deck, "--audit-only", code=2)
    cli("proof", original, "--html", tmp_path / "x", "--audit-only", code=2)
    cli("compose", BRIEF, deck, code=1)
    assert deck.read_bytes() == before


def test_replacement_refuses_chart_donor(original, tmp_path):
    target = tmp_path / "unsupported.pptx"
    result = cli("replace_pages", original, original, target, "--map", "4:4", code=1)
    assert "charts" in result.stderr and not target.exists()
