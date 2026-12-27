"""Keep the offline source build, editable samples and licensing boundary in sync."""

import subprocess
import sys
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as XML
from zipfile import ZipFile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from template_profile import open_template

SKILL = Path(__file__).resolve().parents[1]
TEMPLATES = SKILL / "assets/templates"
BUILD = SKILL / "tools/build_templates.py"
KEYS = ("tideline", "dusk", "aperture", "folio", "meridian", "margin")


def run(*flags):
    return subprocess.run(
        [sys.executable, "-B", "-S", BUILD, *flags], capture_output=True, text=True, check=False
    )


def test_fresh_build_and_exclusive_destination(tmp_path):
    dest = tmp_path / "本地 #1"
    result = run("--output", dest)
    assert result.returncode == 0, result.stderr
    assert {f.name for f in dest.iterdir()} == {"LICENSE", *(k + ".potx" for k in KEYS)}
    for name in KEYS:
        with ZipFile(dest / f"{name}.potx") as a, ZipFile(TEMPLATES / f"{name}.potx") as b:
            assert a.namelist() == b.namelist()
            assert all(a.read(k) == b.read(k) for k in b.namelist())
    assert run("--output", dest).returncode != 0
    assert run("--check").returncode == 0


def check_parts(z, *, book=False):
    assert not z.testzip()
    assert len(z.namelist()) == len(set(z.namelist()))
    for key in z.namelist():
        if key.endswith(".xlsx") and not book:
            with ZipFile(BytesIO(z.read(key))) as child:
                check_parts(child, book=True)
            continue
        assert key.endswith((".xml", ".rels")), key
        assert not key.startswith(("ppt/media/", "ppt/fonts/", "ppt/printerSettings/"))
        doc = XML.fromstring(z.read(key))
        assert doc.find(".//{*}blip") is None
        assert doc.find(".//{*}embeddedFontLst") is None
        if key.endswith(".rels"):
            assert all(
                rel.get("TargetMode", "Internal") == "Internal" and ":" not in rel.get("Target", "")
                for rel in doc
            )


@pytest.mark.parametrize("key", KEYS)
def test_only_native_art_and_synthetic_data(key):
    path = TEMPLATES / f"{key}.potx"
    license_text = (TEMPLATES / "LICENSE").read_text(encoding="utf-8")
    assert license_text == (SKILL.parent / "LICENSE").read_text(encoding="utf-8")
    with ZipFile(path) as z:
        check_parts(z)
        assert len([n for n in z.namelist() if n.endswith(".xlsx")]) == 2
        for k in [1, 2]:
            with ZipFile(BytesIO(z.read(f"ppt/embeddings/data{k}.xlsx"))) as workbook:
                grid = XML.fromstring(workbook.read("xl/worksheets/sheet1.xml"))
                assert [int(n.text) for n in grid.findall(".//{*}v")] == [4, 2, 1]
    deck = open_template(path)
    assert "template and its synthetic samples only" in deck.core_properties.comments
    assert license_text.strip() in deck.core_properties.comments
    assert len(deck.slide_layouts) == len(deck.slides) == 9
    assert len({layout.name for layout in deck.slide_layouts}) == 9
    assert all(page.slide_layout == layout for page, layout in zip(deck.slides, deck.slide_layouts))
    charts = [s.chart for page in deck.slides for s in page.shapes if s.has_chart]
    assert len(charts) == 2
    assert all(c.series[0].values == (4, 2, 1) for c in charts)
    (table,) = [s.table for page in deck.slides for s in page.shapes if s.has_table]
    assert [table.cell(i, 2).text for i in range(1, 5)] == ["4", "2", "1", "7"]
    assert len(deck.slide_layouts[0].shapes) > 5
