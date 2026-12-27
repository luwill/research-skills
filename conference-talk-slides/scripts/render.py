"""Cross-platform PPTX export, static layout/overflow audit, and pure-Python visual preview renderer."""

import argparse
import io
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation

_SCRIPT_DIR = Path(__file__).resolve().parent


def _find_cjk_font():
    candidates = [
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    ]
    return next((p for p in candidates if os.path.exists(p)), None)


def audit_deck(pptx_path):
    """Static bounds and text-overflow heuristic check across all slides."""
    prs = Presentation(pptx_path)
    sw = prs.slide_width / 12700.0
    sh = prs.slide_height / 12700.0
    warnings = []
    for idx, slide in enumerate(prs.slides, 1):
        for shape in slide.shapes:
            if shape.left is None or shape.top is None or shape.width is None or shape.height is None:
                continue
            x = shape.left / 12700.0
            y = shape.top / 12700.0
            w = shape.width / 12700.0
            h = shape.height / 12700.0
            if x < -2.0 or y < -2.0 or x + w > sw + 2.0 or y + h > sh + 2.0:
                warnings.append(
                    f"Slide {idx:02d}: shape '{shape.name}' out of canvas ({x:.1f},{y:.1f},{w:.1f},{h:.1f} pt)"
                )
            if shape.has_text_frame and not shape.has_table and shape.text_frame.text.strip():
                total_h = 0.0
                for p in shape.text_frame.paragraphs:
                    txt = p.text
                    if not txt:
                        continue
                    sizes = [r.font.size.pt for r in p.runs if r.font.size]
                    pt = max(sizes) if sizes else 12.0
                    eff_chars = sum(1.02 if ord(ch) > 127 else 0.56 for ch in txt)
                    cpl = max(1.0, (w - 6.0) / pt)
                    lines = int(eff_chars // cpl) + 1
                    ls = p.line_spacing if isinstance(p.line_spacing, (int, float)) else 1.2
                    sa = p.space_after.pt if p.space_after else 0.0
                    total_h += lines * pt * ls + sa
                if total_h > h + 11.0 and h > 22.0:
                    snippet = shape.text_frame.text.replace("\n", " ")[:40]
                    warnings.append(
                        f"Slide {idx:02d}: potential text overflow ({total_h:.1f}pt > {h:.1f}pt) '{snippet}'"
                    )
    return len(prs.slides), warnings


def _to_rgb(color_obj, default=(30, 38, 50)):
    try:
        if color_obj and color_obj.type is not None and color_obj.rgb:
            r = color_obj.rgb
            return (r[0], r[1], r[2])
    except (AttributeError, TypeError, ValueError):
        return default
    return default


def _wrap(draw, text, font, max_w):
    lines = []
    for raw in str(text).splitlines():
        cur = ""
        for ch in raw:
            test = cur + ch
            if draw.textlength(test, font=font) <= max_w or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = ch
        lines.append(cur)
    return lines


def _draw_shapes(im, draw, shapes, dpi, get_font, is_layout=False):
    for sh in shapes:
        if is_layout and sh.is_placeholder:
            continue
        if sh.left is None or sh.top is None or sh.width is None or sh.height is None:
            continue
        x = int(sh.left / 914400 * dpi)
        y = int(sh.top / 914400 * dpi)
        w = max(1, int(sh.width / 914400 * dpi))
        h = max(1, int(sh.height / 914400 * dpi))

        if sh.shape_type == 13:  # PICTURE
            try:
                pic = Image.open(io.BytesIO(sh.image.blob)).convert("RGB").resize((w, h), Image.LANCZOS)
                im.paste(pic, (x, y))
            except (KeyError, OSError, ValueError) as error:
                print(f"Preview could not draw {sh.name}: {error}", file=sys.stderr)
            continue

        if sh.has_table:
            tbl = sh.table
            cy = y
            for r in tbl.rows:
                rh = max(12, int(r.height / 914400 * dpi))
                cx = x
                for ci, cell in enumerate(r.cells):
                    cw = max(12, int(tbl.columns[ci].width / 914400 * dpi))
                    cbg = (255, 255, 255)
                    try:
                        if cell.fill.type == 1:
                            cbg = _to_rgb(cell.fill.fore_color, cbg)
                    except (AttributeError, TypeError, ValueError):
                        cbg = (255, 255, 255)
                    draw.rectangle([cx, cy, cx + cw, cy + rh], fill=cbg, outline=(205, 215, 228))
                    pt, tcol = 8.5, (28, 38, 52)
                    if cell.text_frame.paragraphs and cell.text_frame.paragraphs[0].runs:
                        r0 = cell.text_frame.paragraphs[0].runs[0]
                        if r0.font.size:
                            pt = r0.font.size.pt
                        tcol = _to_rgb(r0.font.color, tcol)
                    fnt = get_font(pt)
                    ty = cy + 2
                    for ln in _wrap(draw, cell.text_frame.text, fnt, max(10, cw - 6)):
                        if ty + pt < cy + rh + 3:
                            draw.text((cx + 3, ty), ln, fill=tcol, font=fnt)
                        ty += int(pt * dpi / 72.0 * 1.14)
                    cx += cw
                cy += rh
            continue

        if sh.has_chart:
            draw.rectangle([x, y, x + w, y + h], fill=(246, 249, 252), outline=(180, 196, 214))
            draw.text((x + 8, y + 8), "[Native Editable Chart]", fill=(40, 80, 130), font=get_font(10))
            continue

        # Support native OOXML <a:gradFill> horizontal linear gradient preview!
        ns_a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
        grad_el = sh._element.find(f".//{ns_a}gradFill")
        if grad_el is not None:
            stops = []
            for gs in grad_el.findall(f".//{ns_a}gs"):
                pos = int(gs.get("pos", "0")) / 100000.0
                clr = gs.find(f"{ns_a}srgbClr")
                if clr is not None and len(clr.get("val", "")) == 6:
                    hv = clr.get("val")
                    stops.append((pos, (int(hv[0:2], 16), int(hv[2:4], 16), int(hv[4:6], 16))))
            stops.sort(key=lambda t: t[0])
            if len(stops) >= 2:
                for dx in range(w):
                    t = dx / max(1, w - 1)
                    c_out = stops[-1][1]
                    for k in range(len(stops) - 1):
                        p0, c0 = stops[k]
                        p1, c1 = stops[k + 1]
                        if p0 <= t <= p1:
                            frac = (t - p0) / max(1e-6, p1 - p0)
                            c_out = tuple(int(c0[m] + (c1[m] - c0[m]) * frac) for m in range(3))
                            break
                    draw.line([(x + dx, y), (x + dx, y + h - 1)], fill=c_out)
        else:
            try:
                if sh.fill.type == 1:
                    fc = _to_rgb(sh.fill.fore_color, None)
                    oc = None
                    try:
                        if sh.line.fill.type == 1:
                            oc = _to_rgb(sh.line.color, None)
                    except (AttributeError, TypeError, ValueError):
                        oc = None
                    if fc:
                        draw.rectangle([x, y, x + w, y + h], fill=fc, outline=oc)
            except (AttributeError, TypeError, ValueError):
                # Some placeholders inherit their fill from a theme.
                fc = None

        if sh.has_text_frame and sh.text_frame.text.strip():
            # Sample background brightness at shape top-left so inherited light text on dark covers previews legibly
            sx_c = min(im.width - 1, max(0, x + 6))
            sy_c = min(im.height - 1, max(0, y + 6))
            bg_px = im.getpixel((sx_c, sy_c))
            is_dark_bg = (0.2126 * bg_px[0] + 0.7152 * bg_px[1] + 0.0722 * bg_px[2]) < 110
            default_tcol = (242, 246, 252) if is_dark_bg else (28, 38, 52)
            default_pt = (
                28.0
                if (sh.is_placeholder and sh.placeholder_format.idx == 0 and is_dark_bg)
                else (
                    14.0
                    if (sh.is_placeholder and sh.placeholder_format.idx == 1 and is_dark_bg)
                    else 11.0
                )
            )
            ty = y + 2
            for p in sh.text_frame.paragraphs:
                txt = p.text
                if not txt:
                    continue
                pt, tcol = default_pt, default_tcol
                for r in p.runs:
                    if r.font.size:
                        pt = r.font.size.pt
                    c = _to_rgb(r.font.color, None)
                    if c:
                        tcol = c
                        break
                fnt = get_font(pt)
                ls = p.line_spacing if isinstance(p.line_spacing, (int, float)) else 1.18
                sa = int((p.space_after.pt if p.space_after else 1.5) * dpi / 72.0)
                for ln in _wrap(draw, txt, fnt, max(16, w - 6)):
                    draw.text((x + 3, ty), ln, fill=tcol, font=fnt)
                    ty += int(pt * dpi / 72.0 * ls)
                ty += sa


def render_fallback_sheets(pptx_path, sheet_prefix, pages=None, dpi=86, overwrite=False):
    """Render pure-Python Pillow contact sheets (8 slides per sheet) when PDF renderer is unavailable."""
    prs = Presentation(pptx_path)
    w_px = int(prs.slide_width / 914400 * dpi)
    h_px = int(prs.slide_height / 914400 * dpi)
    font_path = _find_cjk_font()
    cache = {}

    def get_font(pt):
        px = max(7, int(pt * dpi / 72.0))
        if px not in cache:
            cache[px] = ImageFont.truetype(font_path, px) if font_path else ImageFont.load_default()
        return cache[px]

    selected = pages or list(range(1, len(prs.slides) + 1))
    if not selected or any(p < 1 or p > len(prs.slides) for p in selected):
        raise ValueError("Preview page outside presentation")
    thumbs = []
    for pno in selected:
        slide = prs.slides[pno - 1]
        bg = (255, 255, 255)
        try:
            if slide.background.fill.type == 1:
                bg = _to_rgb(slide.background.fill.fore_color, bg)
        except (AttributeError, TypeError, ValueError):
            bg = (255, 255, 255)
        im = Image.new("RGB", (w_px, h_px), bg)
        draw = ImageDraw.Draw(im)
        _draw_shapes(im, draw, slide.slide_layout.shapes, dpi, get_font, is_layout=True)
        _draw_shapes(im, draw, slide.shapes, dpi, get_font, is_layout=False)
        thumbs.append((pno, im.resize((600, 338), Image.LANCZOS)))

    written = []
    sheet_prefix = Path(sheet_prefix)
    sheet_prefix.parent.mkdir(parents=True, exist_ok=True)
    per_sheet = 8
    for s_idx in range(0, len(thumbs), per_sheet):
        chunk = thumbs[s_idx : s_idx + per_sheet]
        rows = (len(chunk) + 1) // 2
        sheet = Image.new("RGB", (2 * 616 + 16, rows * 358 + 16), (222, 228, 238))
        sdraw = ImageDraw.Draw(sheet)
        for k, (pno, th) in enumerate(chunk):
            r, c = divmod(k, 2)
            ox, oy = 16 + c * 616, 16 + r * 358
            sheet.paste(th, (ox, oy + 14))
            sdraw.text((ox + 2, oy), f"Slide {pno:02d}", fill=(20, 42, 74))
        out_path = (
            sheet_prefix
            if len(thumbs) <= per_sheet and sheet_prefix.suffix.lower() in (".png", ".jpg", ".jpeg")
            else sheet_prefix.with_name(f"{sheet_prefix.stem}_{s_idx // per_sheet + 1}.jpg")
        )
        mode = "wb" if overwrite else "xb"
        fmt = "PNG" if out_path.suffix.lower() == ".png" else "JPEG"
        with out_path.open(mode) as f:
            sheet.save(f, format=fmt, quality=86)
        written.append(out_path)
    return written, font_path


def export_pdf(deck_path, pdf_path):
    """Try native PowerPoint COM (Windows) or LibreOffice headless (macOS/Linux)."""
    deck_path = Path(deck_path).resolve()
    pdf_path = Path(pdf_path)
    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError("Choose a new .pdf path")
    if os.path.lexists(pdf_path):
        raise FileExistsError(f"Output PDF already exists: {pdf_path}")

    # LibreOffice derives its output name from the input even when --pdf
    # names something else. Never render into the user's working directory.
    with TemporaryDirectory(prefix="conference-render-") as temp:
        staging = Path(temp)
        generated = staging / (deck_path.stem + ".pdf")
        if sys.platform.startswith("win"):
            ps1 = _SCRIPT_DIR / "render.ps1"
            subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-NonInteractive",
                    "-File",
                    str(ps1),
                    "-Deck",
                    str(deck_path),
                    "-Pdf",
                    str(generated),
                ],
                check=True,
            )
            renderer = "PowerPoint COM (Windows)"
        else:
            soffice = shutil.which("soffice") or shutil.which("libreoffice")
            if not soffice and sys.platform == "darwin":
                mac_lo = "/Applications/LibreOffice.app/Contents/MacOS/soffice"
                if os.path.exists(mac_lo):
                    soffice = mac_lo
            if not soffice:
                return None
            subprocess.run(
                [
                    soffice,
                    f"-env:UserInstallation={(staging / 'profile').as_uri()}",
                    "--headless",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    str(staging),
                    str(deck_path),
                ],
                check=True,
            )
            renderer = f"LibreOffice ({soffice})"

        if not generated.is_file():
            raise ValueError(f"{renderer} did not produce a PDF")
        with generated.open("rb") as src:
            if src.read(5) != b"%PDF-":
                raise ValueError(f"Invalid PDF from {renderer}")
            src.seek(0)
            with pdf_path.open("xb") as dest:
                shutil.copyfileobj(src, dest)
    return renderer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("deck", type=Path)
    parser.add_argument(
        "--pdf", type=Path, help="Export PDF path via PowerPoint (Win) or LibreOffice (macOS/Linux)"
    )
    parser.add_argument("--audit", action="store_true", help="Run static bounds and text-overflow audit")
    parser.add_argument(
        "--fallback-sheet",
        type=Path,
        help="Render Pillow preview contact sheet(s) (works without Office/LibreOffice)",
    )
    parser.add_argument("--pages", type=int, nargs="+", help="1-based slide subset for fallback preview")
    parser.add_argument(
        "--overwrite", action="store_true", help="Allow replacing existing preview sheets"
    )
    args = parser.parse_args()

    if args.audit:
        count, warns = audit_deck(args.deck)
        print(f"Static audit: {count} slides, {len(warns)} warning(s)")
        for w in warns:
            print("  WARN:", w)

    if args.pdf:
        renderer = export_pdf(args.deck, args.pdf)
        if renderer:
            print(f"Exported PDF via {renderer}: {args.pdf}")
        else:
            print("No headless PDF renderer found (PowerPoint COM / LibreOffice unavailable).")
            if not args.fallback_sheet:
                raise SystemExit(2)

    if args.fallback_sheet:
        sheets, font = render_fallback_sheets(
            args.deck, args.fallback_sheet, pages=args.pages, overwrite=args.overwrite
        )
        print(
            f"Rendered {len(sheets)} Pillow preview sheet(s) using font={font}: {[str(p) for p in sheets]}"
        )
        print(
            "Note: Pillow preview checks layout/images/overflow heuristically; final projection check still recommends PowerPoint/Keynote."
        )


if __name__ == "__main__":
    main()
