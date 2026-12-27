#!/usr/bin/env python3
"""HTML/PDF <-> PPTX content-parity regression.

The PPTX is the editable deliverable; the promise is "minimal manual edits". That breaks the
moment the exporter silently drops or mangles content — a lost annotation, a mangled table cell,
missing speaker notes — because the user then has to repair it by hand. There is no LibreOffice
here to pixel-diff, and a pixel diff would be flaky anyway; what actually matters is that every
load-bearing element in the deck spec survives into the PPTX *natively*.

This checks exactly that, per slide:
  - slide count matches
  - every expected text string (titles, bullets, annotations, table cells, captions, questions,
    references, section headers, cover metadata) appears in the slide's native text
  - speaker notes survive as native notes
  - figures and display equations have picture shapes
  - native text, table and picture frames stay inside the slide
  - native headers, units and cell values stay at their original positions

Figures and equations are images by design (the honest, flagged degradation) — parity requires the
image to be PRESENT, not that it carry text. The comparison core (`check_parity`) is pure and
unit-tested; `extract_from_pptx` is the thin python-pptx adapter.
"""

from __future__ import annotations

import json
import re
import sys
from decimal import Decimal

_MATH = re.compile(r"\$\$(.+?)\$\$|\$([^$\n]+?)\$", re.DOTALL)
_EMPH = re.compile(r"==(?:[kpw]\|)?([\s\S]+?)==")


def _math_repl(match: re.Match[str]) -> str:
    return match.group(1) if match.group(1) is not None else match.group(2)


_SCRIPT_CHARS = "0123456789+-"
_SCRIPTS = {
    "_": dict(zip(_SCRIPT_CHARS + "aehijklmnoprstuvx", "₀₁₂₃₄₅₆₇₈₉₊₋ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ", strict=True)),
    "^": dict(zip(_SCRIPT_CHARS, "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", strict=True)),
}


def _native_math(match: re.Match[str]) -> str:
    """Mirror inlineGlyphs. Do not normalize numbers, table cells or arbitrary prose."""
    if match.group(1) is not None:
        return match.group(1)
    source = match.group(2)
    root = re.sub(r"\\sqrt\{([a-zA-Z](?:_[a-z0-9])?)\}", r"√(\1)", source)
    if "\\" in root:
        return source

    def script(token):
        base, op, group, single = token.groups()
        try:
            return base + "".join(_SCRIPTS[op][ch] for ch in (group or single))
        except KeyError:
            return token.group()

    text = re.sub(r"([a-zA-Z])([_^])(?:\{([a-z0-9+-]+)\}|([a-z0-9]))", script, root)
    return source if re.search(r"[{}_^]", text) else text


def strip_math(s: str) -> str:
    """Normalize legacy literal exports: drop $...$/$$...$$ math and ==...== emphasis, keep
    inner text. The regexes must match the JS side exactly: the old single-``$`` pattern left a
    stray ``$x^2$`` behind on ``$$x^2$$`` display math, and ``.`` (no newline) split emphasis
    spans across lines — both produced false missing-text parity failures."""
    return _EMPH.sub(r"\1", _MATH.sub(_math_repl, str(s if s is not None else "")))


def norm(s: str) -> str:
    """Whitespace-collapsed, math/emphasis-stripped, lowercased — for a presence check."""
    return " ".join(strip_math(s).split()).lower()


def contains(haystack_norm: str, want_norm: str) -> bool:
    """Boundary-aware presence check on already-norm()ed strings. Plain substring matching let
    an unrelated "59" satisfy dropped cells "5" and "9"; here the match may not sit inside an
    ASCII-alphanumeric run (CJK has no word delimiters, so CJK containment is unaffected)."""
    if not want_norm:
        return True
    return (
        re.search(r"(?<![0-9a-z])" + re.escape(want_norm) + r"(?![0-9a-z])", haystack_norm) is not None
    )


def _cells(table) -> list[str]:
    out = []
    for row in table.get("rows", []) or []:
        for cell in row:
            out.append(cell.get("v") if isinstance(cell, dict) else cell)
    return out


def expected_texts(s) -> list[tuple[str, str]]:
    """(field, text) strings the exporter emits as NATIVE text for this slide. Mirrors
    export_pptx.buildSlide — keep in sync when the exporter's text contract changes."""
    layout = s.get("layout")
    out: list[tuple[str, str]] = []

    def add(field, text):
        if text is not None and str(text).strip():
            out.append((field, str(text)))

    if layout == "paper-title":
        add("title", s.get("title"))
        a = s.get("authors")
        add("authors", ", ".join(a) if isinstance(a, list) else a)
        add("affiliation", s.get("affiliation"))
        add("venue", s.get("venue"))
        add("presenter", s.get("presenter"))
        return out
    if layout == "section":
        add("num", s.get("num"))
        add("title", s.get("title"))
        return out

    # every other layout goes through titleBar
    add("eyebrow", s.get("eyebrow"))
    add("title", s.get("action_title") or s.get("title"))

    if layout == "bullets":
        for i, p in enumerate(s.get("points", []) or []):
            add(f"points[{i}]", p)
    elif layout == "outline-agenda":
        for i, it in enumerate(s.get("items", []) or []):
            add(f"items[{i}]", it)
    elif layout == "assertion-evidence":
        if s.get("figure") and s["figure"].get("caption"):
            add("figure.caption", s["figure"]["caption"])
        add("annotation", s.get("annotation"))
    elif layout == "equation":
        add("note", s.get("note"))
    elif layout == "results-table":
        t = s.get("table", {}) or {}
        add("table.caption", t.get("caption"))
        for i, c in enumerate(_cells(t)):
            add(f"table.cell[{i}]", c)
        add("table.footnote", t.get("footnote"))
    elif layout == "two-column":
        for i, p in enumerate(s.get("points", []) or []):
            add(f"points[{i}]", p)
        add("text", s.get("text"))
        for i, p in enumerate(s.get("points2", []) or []):
            add(f"points2[{i}]", p)
    elif layout == "critique-concerns":
        for i, p in enumerate(s.get("points", []) or []):
            add(f"points[{i}].head", p.get("head"))
            add(f"points[{i}].body", p.get("body"))
    elif layout == "discussion-questions":
        for i, q in enumerate(s.get("questions", []) or []):
            add(f"questions[{i}]", q)
    elif layout == "references":
        for i, e in enumerate(s.get("entries", []) or []):
            add(f"entries[{i}]", e)
    return out


def expects_figure(s) -> bool:
    return bool(s.get("figure") and s["figure"].get("src"))


def expects_table(s) -> bool:
    return s.get("layout") == "results-table" and bool(s.get("table"))


def _table_text(value):
    """Match tableRows in lib/pptx_layout.mjs. Preserve case, precision of strings and zero."""
    if isinstance(value, dict):
        value = value.get("v")
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, float):
        # JavaScript uses decimal notation in [1e-6, 1e21) and unpadded exponents.
        if value == 0:
            return "0"
        if 1e-6 <= abs(value) < 1e21:
            return format(Decimal(repr(value)), "f").removesuffix(".0")
        return re.sub(r"e([+-])0+", r"e\1", repr(value))
    return " ".join(str(value).split())


def _header_text(column):
    if isinstance(column, dict):
        unit = column.get("unit")
        return _table_text(column.get("label")) + (f" ({unit})" if unit else "")
    return _table_text(column)


def _cell_address(row, col):
    letters = ""
    while col:
        col, n = divmod(col - 1, 26)
        letters = chr(65 + n) + letters
    return f"{letters}{row}"


def _compare_tables(spec, tables, slide):
    # A results-table slide always exports one native table. Matching as a bag
    # of strings loses which model, split or metric each score belongs to.
    if len(tables) != 1:
        return [
            {
                "slide": slide,
                "kind": "table-count",
                "detail": f"expected 1 native table, found {len(tables)}",
            }
        ]
    header = [_header_text(c) for c in spec["columns"]]
    expected = [header, *spec["rows"]]
    actual = tables[0]
    if list(map(len, actual)) != list(map(len, expected)):
        return [
            {
                "slide": slide,
                "kind": "table-shape",
                "detail": f"expected row widths {list(map(len, expected))}, got {list(map(len, actual))}",
            }
        ]
    findings = []
    for row, (want_row, got_row) in enumerate(zip(expected, actual), 1):
        for col, (want, got) in enumerate(zip(want_row, got_row), 1):
            want, got = _table_text(want), _table_text(got)
            if want != got:
                address = _cell_address(row, col)
                findings.append(
                    {
                        "slide": slide,
                        "kind": "table-header" if row == 1 else "table-cell",
                        "field": f"table.{address}",
                        "cell": address,
                        "detail": f"expected {want!r}, found {got!r}",
                    }
                )
    return findings


def check_parity(deck, extracted) -> list[dict]:
    """Pure comparison. `extracted` = per-slide dicts {text, notes, has_picture, has_table}
    (from extract_from_pptx). Returns a list of parity findings (empty = faithful)."""
    findings = []
    slides = deck.get("slides", []) or []
    if len(slides) != len(extracted):
        findings.append(
            {
                "slide": 0,
                "kind": "slide-count",
                "detail": f"spec has {len(slides)} slides, pptx has {len(extracted)}",
            }
        )
    for i, (s, ex) in enumerate(zip(slides, extracted)):
        for shape in ex.get("outside", []):
            findings.append(
                {
                    "slide": i + 1,
                    "kind": "off-slide",
                    "detail": f"{shape} extends beyond the slide frame",
                }
            )
        text = norm(ex.get("text", ""))
        tables = ex.get("tables")
        if expects_table(s) and tables:
            findings.extend(_compare_tables(s["table"], tables, i + 1))
        # Older callers may supply only flat cells or slide text.
        cells = ex.get("cells")
        remaining = [norm(c) for c in cells] if cells is not None else None
        for field, want in expected_texts(s):
            if field.startswith("table.cell[") and tables is not None:
                continue
            w = norm(want)
            if field.startswith("table.cell[") and remaining is not None:
                hit = next((j for j, c in enumerate(remaining) if contains(c, w)), None)
                if hit is None:
                    findings.append(
                        {
                            "slide": i + 1,
                            "kind": "missing-text",
                            "field": field,
                            "detail": f'"{" ".join(str(want).split())[:70]}" not native in pptx',
                        }
                    )
                else:
                    remaining.pop(hit)
                continue
            # Existing decks can contain the original literal TeX. A new export
            # may instead spell the *same* delimited expression in native glyphs.
            if not contains(text, w):
                if (
                    "$" in want
                    and not field.startswith("table.")
                    and contains(text, norm(_MATH.sub(_native_math, want)))
                ):
                    continue
                findings.append(
                    {
                        "slide": i + 1,
                        "kind": "missing-text",
                        "field": field,
                        "detail": f'"{" ".join(str(want).split())[:70]}" not native in pptx',
                    }
                )
        notes = s.get("speaker_notes")
        if notes and not contains(norm(ex.get("notes", "")), norm(notes)):
            findings.append(
                {"slide": i + 1, "kind": "missing-notes", "detail": "speaker notes not native in pptx"}
            )
        if expects_figure(s) and not ex.get("has_picture"):
            findings.append(
                {
                    "slide": i + 1,
                    "kind": "missing-figure",
                    "detail": f"figure {s['figure']['src']} has no picture shape",
                }
            )
        if s.get("layout") == "equation":
            n_eq = len(s.get("equations") or [])
            n_pic = ex.get("pictures", int(bool(ex.get("has_picture"))))
            if n_pic < n_eq:
                findings.append(
                    {
                        "slide": i + 1,
                        "kind": "missing-equation",
                        "detail": f"expected {n_eq} equation images, found {n_pic}",
                    }
                )
        if expects_table(s) and not ex.get("has_table"):
            findings.append(
                {
                    "slide": i + 1,
                    "kind": "missing-table",
                    "detail": "results-table slide has no native table",
                }
            )
    return findings


def outside_frame(shape, width, height):
    """Check the unrotated object frame. Allow half a point for EMU rounding."""
    x, y, w, h = shape.left, shape.top, shape.width, shape.height
    if None in (x, y, w, h, width, height):
        return False
    tolerance = 6350
    return x < -tolerance or y < -tolerance or x + w > width + tolerance or y + h > height + tolerance


def extract_from_pptx(pptx_path) -> list[dict]:
    """Adapter: read a .pptx into the per-slide shape python check_parity expects."""
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    prs = Presentation(pptx_path)
    out = []
    for slide in prs.slides:
        parts, tables, pictures = [], [], 0
        outside = []
        for sh in slide.shapes:
            content = (
                sh.shape_type == MSO_SHAPE_TYPE.PICTURE
                or sh.has_table
                or (sh.has_text_frame and sh.text_frame.text.strip())
            )
            if content and outside_frame(sh, prs.slide_width, prs.slide_height):
                outside.append(sh.name)
            if sh.has_text_frame:
                parts.append(sh.text_frame.text)
            if sh.has_table:
                matrix = [[cell.text for cell in row.cells] for row in sh.table.rows]
                tables.append(matrix)
                for row in matrix:
                    parts.extend(row)
            if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
                pictures += 1
        notes = ""
        if slide.has_notes_slide:
            frame = slide.notes_slide.notes_text_frame
            notes = frame.text if frame is not None else ""
        out.append(
            {
                "text": " \n ".join(parts),
                "notes": notes,
                "tables": tables,
                "cells": [c for t in tables for row in t for c in row],
                "pictures": pictures,
                "outside": outside,
                "has_picture": bool(pictures),
                "has_table": bool(tables),
            }
        )
    return out


def main(argv):
    import argparse

    ap = argparse.ArgumentParser(description="Verify PPTX preserves the deck spec's content natively.")
    ap.add_argument("deck_json")
    ap.add_argument("pptx")
    args = ap.parse_args(argv)
    with open(args.deck_json, encoding="utf-8") as spec:
        deck = json.load(spec)
    findings = check_parity(deck, extract_from_pptx(args.pptx))
    if not findings:
        print(f"PPTX parity OK — {len(deck.get('slides', []))} slides, all native content preserved.")
        return 0
    print(f"PPTX parity: {len(findings)} issue(s)")
    for f in findings:
        print(f"  [slide {f['slide']}] {f['kind']}: {f.get('field', '')} {f['detail']}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
