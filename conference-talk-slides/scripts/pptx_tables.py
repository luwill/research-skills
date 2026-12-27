"""Read native PowerPoint tables in presentation order, without extracting the ZIP."""

from __future__ import annotations

import posixpath
import xml.etree.ElementTree as ET
import zipfile
import zlib

# Transitional and Strict OOXML use different namespaces for the same elements.
_NAMESPACES = (
    (
        "http://schemas.openxmlformats.org/presentationml/2006/main",
        "http://schemas.openxmlformats.org/drawingml/2006/main",
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    ),
    (
        "http://purl.oclc.org/ooxml/presentationml/main",
        "http://purl.oclc.org/ooxml/drawingml/main",
        "http://purl.oclc.org/ooxml/officeDocument/relationships",
    ),
)
_PACKAGE = "{http://schemas.openxmlformats.org/package/2006/relationships}"


class _NoDTD(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ValueError("DTD declarations are unsupported in PPTX parts")


def _xml(archive, name):
    try:
        parser = ET.XMLParser(target=_NoDTD())
        with archive.open(name) as part:
            return ET.parse(part, parser=parser).getroot()
    except (ET.ParseError, LookupError, ValueError) as exc:
        raise ValueError(f"Missing or invalid PPTX part {name}: {exc}") from exc


def _slide_paths(archive, presentation, p, rel_ns):
    """Resolve only slide IDs in the ordered manifest. Ignore notes, masters and orphans."""
    rels = _xml(archive, "ppt/_rels/presentation.xml.rels")
    if rels.tag != _PACKAGE + "Relationships":
        raise ValueError("Invalid presentation relationships")
    by_id = {}
    for rel in rels.findall(_PACKAGE + "Relationship"):
        key = rel.get("Id")
        if not key or key in by_id:
            raise ValueError("Missing or duplicate presentation relationship ID")
        by_id[key] = rel

    ordered = presentation.findall(p + "sldIdLst")
    if len(ordered) != 1:
        raise ValueError("Missing or duplicate presentation slide list")
    seen = set()
    for index, entry in enumerate(ordered[0], 1):
        rel = by_id.get(entry.get(f"{{{rel_ns}}}id"))
        if entry.tag != p + "sldId" or rel is None or rel.get("Type") != rel_ns + "/slide":
            raise ValueError(f"Invalid slide relationship on slide {index}")
        target = rel.get("Target", "")
        if (
            rel.get("TargetMode", "Internal") != "Internal"
            or not target
            or target.startswith("//")
            or any(c in target for c in ":?#\\")
        ):
            raise ValueError(f"External or invalid slide target on slide {index}")
        path = target[1:] if target.startswith("/") else "ppt/" + target
        path = posixpath.normpath(path)
        if path.startswith("../") or path in {".", ".."} or path in seen:
            raise ValueError(f"Invalid or duplicate slide target on slide {index}")
        seen.add(path)
        yield path


def _cell_text(cell, a):
    if any(cell.get(key, "1") != "1" for key in ("gridSpan", "rowSpan")) or any(
        cell.get(key, "0") not in ("0", "false") for key in ("hMerge", "vMerge")
    ):
        raise ValueError("Merged cells or invalid spans cannot be verified")

    bodies = cell.findall(a + "txBody")
    if len(bodies) != 1 or not (paragraphs := bodies[0].findall(a + "p")):
        raise ValueError("Missing or invalid cell text body")
    lines = []
    for paragraph in paragraphs:
        parts = []
        for item in paragraph:
            if item.tag in (a + "r", a + "fld"):
                texts = item.findall(a + "t")
                if len(texts) != 1:
                    raise ValueError("Missing or ambiguous text in a cell run")
                parts.append(texts[0].text or "")
            elif item.tag == a + "br":
                parts.append("\n")
            elif item.tag not in (a + "pPr", a + "endParaRPr"):
                raise ValueError("Unsupported cell text content")
        lines.append("".join(parts))
    return "\n".join(lines).strip()


def _table_rows(table, a):
    rows = table.findall(a + "tr")
    if len(rows) < 2:
        raise ValueError("A table needs a header and at least one data row")
    grids = table.findall(a + "tblGrid")
    if len(grids) > 1:
        raise ValueError("Duplicate table grid")
    width = len(grids[0].findall(a + "gridCol")) if grids else len(rows[0].findall(a + "tc"))
    if not width:
        raise ValueError("Empty table grid")
    matrix = []
    for index, row in enumerate(rows, 1):
        cells = row.findall(a + "tc")
        if len(cells) != width:
            raise ValueError(f"Irregular row {index}: expected {width} cells, got {len(cells)}")
        matrix.append([_cell_text(cell, a) for cell in cells])
    return matrix[0], matrix[1:]


def read_pptx(path) -> list[dict]:
    """Return 1-based slide/table locations, columns and rows for every native table.

    Uncheckable tables carry an error at their original location. An unreadable package
    raises ValueError, never a partial result. A deck with no native tables returns [].
    """
    results = []
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)):
                raise ValueError("Duplicate PPTX part names")
            presentation = _xml(archive, "ppt/presentation.xml")
            for p_ns, a_ns, rel_ns in _NAMESPACES:
                p, a = f"{{{p_ns}}}", f"{{{a_ns}}}"
                if presentation.tag == p + "presentation":
                    break
            else:
                raise ValueError("Invalid presentation root")
            paths = _slide_paths(archive, presentation, p, rel_ns)
            for index, name in enumerate(paths, 1):
                slide = _xml(archive, name)
                if slide.tag != p + "sld":
                    raise ValueError(f"Invalid slide root on slide {index}")
                for number, table in enumerate(slide.iter(a + "tbl"), 1):
                    item = {"slide": index, "table": number, "columns": [], "rows": []}
                    try:
                        item["columns"], item["rows"] = _table_rows(table, a)
                    except ValueError as exc:
                        item["error"] = str(exc)
                    results.append(item)
    except (zipfile.BadZipFile, OSError, EOFError, RuntimeError, zlib.error) as exc:
        raise ValueError(f"Cannot read PPTX: {exc}") from exc
    return results
