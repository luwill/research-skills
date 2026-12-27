"""Synthetic OOXML tests for the native PowerPoint table reader."""

import zipfile

import pytest
from pptx_tables import read_pptx

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
MANIFEST = "ppt/presentation.xml"
RELS = "ppt/_rels/presentation.xml.rels"
SLIDE = "ppt/slides/slide1.xml"


def _cell(text, attrs=""):
    return f"<a:tc{attrs}><a:txBody><a:p><a:r><a:t>{text}</a:t></a:r></a:p></a:txBody></a:tc>"


HEADER = f"<a:tr>{_cell('Model')}{_cell('Dice (%)')}</a:tr>"
GRID = "<a:tblGrid><a:gridCol/><a:gridCol/></a:tblGrid>"


def _table(body, grid=GRID):
    return (
        f'<p:graphicFrame><a:graphic><a:graphicData uri="{A}/table">'
        f"<a:tbl>{grid}{HEADER}<a:tr>{body}</a:tr></a:tbl>"
        "</a:graphicData></a:graphic></p:graphicFrame>"
    )


def _slide(content):
    return f'<p:sld xmlns:p="{P}" xmlns:a="{A}"><p:cSld><p:spTree>{content}</p:spTree></p:cSld></p:sld>'


def _parts(content):
    return {
        MANIFEST: (
            f'<p:presentation xmlns:p="{P}" xmlns:r="{R}"><p:sldIdLst>'
            '<p:sldId id="256" r:id="rId1"/></p:sldIdLst></p:presentation>'
        ),
        RELS: (
            f'<Relationships xmlns="{PKG}"><Relationship Id="rId1" Type="{R}/slide" '
            'Target="slides/slide1.xml"/></Relationships>'
        ),
        SLIDE: _slide(content),
    }


def _write(tmp_path, parts):
    path = tmp_path / "test.pptx"
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, xml in parts.items():
            archive.writestr(name, xml)
    return path


def test_slide_order_multiple_tables_and_runs(tmp_path):
    parts = _parts(_table(_cell("A") + _cell("80")))
    parts[MANIFEST] = parts[MANIFEST].replace(
        '<p:sldId id="256"', '<p:sldId id="264" r:id="rId7"/><p:sldId id="256"'
    )
    parts[RELS] = parts[RELS].replace(
        "</Relationships>",
        f'<Relationship Id="rId7" Type="{R}/slide" Target="/ppt/slides/slide9.xml"/></Relationships>',
    )
    rich = (
        "<a:tc><a:txBody><a:p><a:r><a:t>基线</a:t></a:r><a:br/>"
        '<a:fld id="x"><a:t>B</a:t></a:fld></a:p><a:p><a:r><a:t>&amp; C</a:t></a:r>'
        "</a:p></a:txBody></a:tc>"
    )
    number = _cell('8</a:t></a:r><a:r><a:rPr b="1"/><a:t>1.0')
    parts["ppt/slides/slide9.xml"] = _slide(
        "<p:grpSp>"
        + _table(rich + number)
        + "</p:grpSp>"
        + _table(_cell("D") + "<a:tc><a:txBody><a:p/></a:txBody></a:tc>", grid="")
    )
    parts["ppt/slides/slide2.xml"] = "unused orphan"
    parts["ppt/notesSlides/notesSlide1.xml"] = parts[SLIDE]
    columns = ["Model", "Dice (%)"]
    assert read_pptx(_write(tmp_path, parts)) == [
        {"slide": 1, "table": 1, "columns": columns, "rows": [["基线\nB\n& C", "81.0"]]},
        {"slide": 1, "table": 2, "columns": columns, "rows": [["D", ""]]},
        {"slide": 2, "table": 1, "columns": columns, "rows": [["A", "80"]]},
    ]
    assert list(tmp_path.iterdir()) == [tmp_path / "test.pptx"]


def test_strict_ooxml(tmp_path):
    parts = _parts(_table(_cell("A") + _cell("80")))
    for name, part in parts.items():
        parts[name] = (
            part.replace(P, "http://purl.oclc.org/ooxml/presentationml/main")
            .replace(A, "http://purl.oclc.org/ooxml/drawingml/main")
            .replace(R, "http://purl.oclc.org/ooxml/officeDocument/relationships")
        )
    assert read_pptx(_write(tmp_path, parts))[0]["rows"] == [["A", "80"]]


def test_pictures_and_plain_text_are_not_tables(tmp_path):
    parts = _parts("<p:pic/><p:sp><a:t>Model 80</a:t></p:sp>")
    assert read_pptx(_write(tmp_path, parts)) == []


@pytest.mark.parametrize(
    "bad,reason",
    [
        *[
            (_table(_cell("A", attr) + _cell("80")), "Merged")
            for attr in (' gridSpan="2"', ' rowSpan="2"', ' hMerge="1"', ' vMerge="true"')
        ],
        (_table(_cell("A")), "Irregular row 2"),
        (_table(_cell("A") + _cell("80"), "<a:tblGrid><a:gridCol/></a:tblGrid>"), "Irregular row 1"),
        (_table("<a:tc/>" + _cell("80")), "text body"),
        (_table(_cell("A") + _cell("80")).replace("<a:t>80</a:t>", ""), "cell run"),
        ("<a:tbl>" + HEADER + "</a:tbl>", "header"),
    ],
)
def test_failed_table_keeps_location_and_does_not_hide_next(tmp_path, bad, reason):
    valid = _table(_cell("A", ' hMerge="0" rowSpan="1"') + _cell("80"))
    first, second = read_pptx(_write(tmp_path, _parts(bad + valid)))
    assert reason in first.pop("error")
    assert first == {"slide": 1, "table": 1, "columns": [], "rows": []}
    assert second == {"slide": 1, "table": 2, "columns": ["Model", "Dice (%)"], "rows": [["A", "80"]]}


@pytest.mark.parametrize(
    "part,old,new",
    [
        (MANIFEST, 'r:id="rId1"', 'r:id="unknown"'),
        (RELS, "Target=", 'TargetMode="External" Target='),
        (RELS, "slides/slide1.xml", "https://example.invalid/external.xml"),
        (RELS, "slides/slide1.xml", "../../slide.xml"),
        (RELS, "slides/slide1.xml", "slides/missing.xml"),
        (RELS, '/slide"', '/slideMaster"'),
        (SLIDE, "</p:sld>", ""),
        (SLIDE, "<p:sld ", "<!DOCTYPE sld><p:sld "),
    ],
)
def test_broken_deck_raises(tmp_path, part, old, new):
    parts = _parts("")
    parts[part] = parts[part].replace(old, new)
    with pytest.raises(ValueError):
        read_pptx(_write(tmp_path, parts))


def test_bad_zip_and_missing_parts_raise(tmp_path):
    path = tmp_path / "broken.pptx"
    path.write_bytes(b"bad zip")
    with pytest.raises(ValueError, match="Cannot read PPTX"):
        read_pptx(path)
    with pytest.raises(ValueError, match=MANIFEST):
        read_pptx(_write(tmp_path, {}))
