"""Check PPTX/PDF page counts, verify brief fidelity, run overflow audit, and generate contact sheets."""

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw
from pptx import Presentation
from pptx.shapes.picture import Picture

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from check_tables import add_source_options, run_audit
from pdf_backend import load_pymupdf
from render import audit_deck, render_fallback_sheets


def rgb(page, scale):
    fitz = load_pymupdf()
    p = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csRGB, alpha=False)
    return Image.frombytes("RGB", (p.width, p.height), p.samples)


def _expected_texts(slide):
    expected = []
    for k in (
        "title",
        "subtitle",
        "context",
        "metric_label",
        "metric",
        "reading",
        "caption",
        "takeaway",
        "citation",
        "innovation",
        "setup",
        "pros",
        "cons",
        "footnote",
        "hero_caption",
        "presenter",
        "date",
        "affiliation",
    ):
        if slide.get(k):
            expected.append(str(slide[k]))
    if isinstance(slide.get("text"), str) and slide["text"]:
        expected.append(slide["text"])
    elif isinstance(slide.get("text"), list):
        # List items can be strings or inline [label, body] runs.
        for bullet in slide["text"]:
            if isinstance(bullet, list) and len(bullet) == 2:
                expected.append("".join(map(str, bullet)))
            else:
                expected.append(str(bullet))
    for pair_list in ("rows", "steps"):
        for pair in slide.get(pair_list, []):
            for cell in pair:
                expected.append(str(cell))
    return expected


def _expected_images(slide, base_dir):
    imgs = []
    for k in ("image", "hero_image"):
        if slide.get(k):
            imgs.append(base_dir / slide[k])
    for list_key in ("images", "figures"):
        for entry in slide.get(list_key, []):
            if isinstance(entry, dict) and entry.get("image"):
                imgs.append(base_dir / entry["image"])
    return imgs


def check_brief(deck, path, mapping):
    spec = json.loads(path.read_text(encoding="utf-8-sig"))["slides"]
    if mapping:
        pairs = [tuple(map(int, v.split(":"))) for v in mapping]
    else:
        if len(spec) != len(deck.slides):
            raise SystemExit("Different deck/brief lengths; provide --map DECK:BRIEF")
        pairs = [(i, i) for i in range(1, len(spec) + 1)]

    for page, record in pairs:
        if not 1 <= page <= len(deck.slides) or not 1 <= record <= len(spec):
            raise SystemExit("Out-of-range brief verification mapping")
        s = deck.slides[page - 1]
        slide = spec[record - 1]
        all_text_shapes = [sh.text for sh in s.shapes if sh.has_text_frame]
        joined_text = "\n".join(all_text_shapes)
        actual = Counter(all_text_shapes)

        # Check standalone text fields (exact match or contained in combined card text)
        for exp in _expected_texts(slide):
            if actual[exp] > 0:
                actual[exp] -= 1
            elif exp not in joined_text:
                raise SystemExit(f"Page {page} lacks editable text: {exp[:60]!r}")

        # Check structured bullets / cards / stats presence
        for bkey in ("motivation", "modules", "roadmap_items"):
            for item in slide.get(bkey, []):
                frag = str(item[1] if isinstance(item, (list, tuple)) and len(item) == 2 else item)
                if frag not in joined_text:
                    raise SystemExit(f"Page {page} lacks bullet text ({bkey}): {frag[:50]!r}")
        for card in slide.get("cards", []):
            ct = card["title"] if isinstance(card, dict) else card[0]
            if str(ct) not in joined_text:
                raise SystemExit(f"Page {page} lacks card title: {ct!r}")
        for st in slide.get("stats", []):
            sv = str(st["value"] if isinstance(st, dict) else st[0])
            if sv not in joined_text:
                raise SystemExit(f"Page {page} lacks stat chip: {sv!r}")

        if slide.get("chart"):
            charts = [sh.chart for sh in s.shapes if sh.has_chart]
            data = slide["chart"]
            if len(charts) != 1:
                raise SystemExit(f"Page {page} needs one editable chart")
            labels = [category.label for category in charts[0].plots[0].categories]
            values = [(series.name, list(series.values)) for series in charts[0].series]
            if labels != list(map(str, data["categories"])) or values != [
                (n, list(v)) for n, v in data["series"]
            ]:
                raise SystemExit(f"Page {page} chart differs from the brief")

        if slide.get("table"):
            tables = [sh.table for sh in s.shapes if sh.has_table]
            expected_table = [[str(cell) for cell in row] for row in slide["table"]]
            if len(tables) != 1 or [[c.text for c in r.cells] for r in tables[0].rows] != expected_table:
                raise SystemExit(f"Page {page} table differs from the brief")

        pic_digests = {
            hashlib.sha256(sh.image.blob).digest() for sh in s.shapes if isinstance(sh, Picture)
        }
        for img_path in _expected_images(slide, path.parent):
            digest = hashlib.sha256(img_path.read_bytes()).digest()
            if digest not in pic_digests:
                raise SystemExit(f"Page {page} lacks the exact source image: {img_path.name}")

        notes = s.notes_slide.notes_text_frame.text if s.has_notes_slide else ""
        for field in ("notes", "source"):
            if slide.get(field) and slide[field] not in notes:
                raise SystemExit(f"Page {page} lacks {field} in speaker notes")

    print(
        f"Brief check PASSED: {len(pairs)} page(s) match editable text, tables/charts, exact image SHA-256 bytes, and notes."
    )


def collect_fonts(deck):
    """Collect all explicit Latin & East-Asian (<a:ea>) font names across slides and tables."""
    ns_a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    fonts = set()
    for slide in deck.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                for p in shape.text_frame.paragraphs:
                    for r in p.runs:
                        if r.text.strip():
                            if r.font.name:
                                fonts.add(r.font.name)
                            rpr = r._r.find(ns_a + "rPr")
                            if rpr is not None:
                                for ea in rpr.findall(ns_a + "ea"):
                                    if ea.get("typeface"):
                                        fonts.add(ea.get("typeface"))
            if shape.has_table:
                for row in shape.table.rows:
                    for cell in row.cells:
                        for p in cell.text_frame.paragraphs:
                            for r in p.runs:
                                if r.text.strip():
                                    if r.font.name:
                                        fonts.add(r.font.name)
                                    rpr = r._r.find(ns_a + "rPr")
                                    if rpr is not None:
                                        for ea in rpr.findall(ns_a + "ea"):
                                            if ea.get("typeface"):
                                                fonts.add(ea.get("typeface"))
    return sorted(fonts)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("pptx", type=Path)
    parser.add_argument(
        "pdf", type=Path, nargs="?", help="Rendered PDF (optional when using --audit-only)"
    )
    parser.add_argument(
        "--before", type=Path, help="Baseline PDF from the same renderer, for a fixed-order revision"
    )
    parser.add_argument("--changed", type=int, nargs="+", default=[])
    parser.add_argument(
        "--sheet",
        type=Path,
        help="Output contact sheet path (PDF-based, or Pillow fallback with --audit-only)",
    )
    parser.add_argument("--pages", type=int, nargs="+", help="Pages for the contact sheet, 1-based")
    parser.add_argument(
        "--brief",
        type=Path,
        help="Verify native text, tables, figures and notes against a compose.py brief",
    )
    parser.add_argument("--map", nargs="+", metavar="DECK:BRIEF")
    parser.add_argument("--audit", action="store_true", help="Run static bounds and text-overflow audit")
    parser.add_argument(
        "--audit-only",
        action="store_true",
        help="Run brief + static audit (+ optional Pillow sheet) without PDF",
    )
    parser.add_argument(
        "--expect-font", help="Fail if any slide/table text uses a font other than this typeface"
    )
    parser.add_argument(
        "--overwrite", action="store_true", help="Allow replacing existing contact sheet(s)"
    )
    add_source_options(parser, required=False)
    a = parser.parse_args()
    if a.html and not (a.source or a.source_map):
        parser.error("--html requires --source or --source-map")
    if a.pptx.suffix.lower() != ".pptx":
        parser.error("Supply the final .pptx file")
    if a.audit_only and (a.before or a.changed or a.pdf):
        parser.error("--audit-only cannot compare PDFs. Use --audit with a PDF instead.")

    if bool(a.before) != bool(a.changed):
        parser.error("--before and --changed must be supplied together")
    if a.map and not a.brief:
        parser.error("--map requires --brief")
    if not a.audit_only and a.pdf is None:
        parser.error("Provide a rendered PDF or pass --audit-only")

    # Audit the actual delivery file, even when a separate brief check is scoped
    # to a few changed pages. Emit the evidence before a brief mismatch can exit.
    table_status = 0
    if a.source or a.source_map:
        table_status = run_audit(parser, a.pptx, a)
    else:
        print("Independent table audit not run. Supply --source or --source-map for verified CSVs.")

    deck = Presentation(a.pptx)
    for page_no, slide in enumerate(deck.slides, 1):
        if slide._element.xpath("//*[count(a:effectLst)>1]"):
            raise SystemExit(f"Page {page_no} has duplicate DrawingML effect lists")
    if a.brief:
        check_brief(deck, a.brief, a.map)
    if table_status:
        raise SystemExit("Table audit requires review. Check the source rows before delivery.")
    if a.audit or a.audit_only or a.expect_font:
        fonts = collect_fonts(deck)
        print(f"Font audit: {fonts}")
        if a.expect_font and (not fonts or fonts != [a.expect_font]):
            raise SystemExit(f"Font mismatch: expected only {a.expect_font!r}, found {fonts}")
    if a.audit or a.audit_only:
        count, warns = audit_deck(a.pptx)
        print(f"Static audit: {count} slide(s), {len(warns)} warning(s)")
        for w in warns:
            print("  WARN:", w)

    if a.audit_only:
        if a.sheet:
            sheets, font = render_fallback_sheets(a.pptx, a.sheet, pages=a.pages, overwrite=a.overwrite)
            print(
                f"Generated {len(sheets)} Pillow preview sheet(s) (font={font}): {[str(p) for p in sheets]}"
            )
        print(
            "Audit-only mode completed (native PowerPoint/LibreOffice PDF rendering was NOT run; inspect final projection in PowerPoint/Keynote)."
        )
        return

    fitz = load_pymupdf()
    with fitz.open(a.pdf) as pdf:
        if len(deck.slides) != len(pdf) or not len(pdf):
            raise SystemExit("PPTX/PDF page count mismatch or empty deck")
        selected = a.pages or list(range(1, len(pdf) + 1))
        if any(i < 1 or i > len(pdf) for i in selected + a.changed):
            parser.error("Page outside presentation")
        if a.before:
            with fitz.open(a.before) as before:
                if len(pdf) != len(before):
                    raise SystemExit(
                        "Different counts: use an explicit slide-ID mapping for an insertion or reorder"
                    )
                drift = []
                for i, p in enumerate(pdf, 1):
                    if i in a.changed:
                        continue
                    prior = before[i - 1]
                    if p.rect != prior.rect or ImageChops.difference(rgb(p, 1), rgb(prior, 1)).getbbox():
                        drift.append(i)
                if drift:
                    raise SystemExit(f"Out-of-scope visual differences at 72 dpi on pages {drift}")
                print(f"{len(pdf) - len(set(a.changed))} untouched pages match at 72 dpi")
        if a.sheet:
            tiles = Image.new("RGB", (900, ((len(selected) + 1) // 2) * 285), "#E3E6E8")
            draw = ImageDraw.Draw(tiles)
            for k, i in enumerate(selected):
                p = pdf[i - 1]
                im = rgb(p, min(440 / p.rect.width, 253 / p.rect.height))
                x, y = k % 2 * 450, k // 2 * 285
                tiles.paste(im, (x + 5, y + 20))
                draw.text((x + 5, y + 3), str(i), fill="#203E5A")
            mode = "wb" if a.overwrite else "xb"
            with a.sheet.open(mode) as f:
                tiles.save(f, "PNG")
        print(
            f"{len(pdf)} PPTX and PDF pages verified. Inspect rendered content and verify evidence separately."
        )


if __name__ == "__main__":
    main()
