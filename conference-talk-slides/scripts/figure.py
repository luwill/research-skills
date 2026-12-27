"""Render or crop a region of a source PDF with optional coordinate grid and auto whitespace trim."""

import argparse
from io import BytesIO
from pathlib import Path

if __package__:
    from .pdf_backend import load_pymupdf
else:
    from pdf_backend import load_pymupdf
from PIL import Image, ImageChops, ImageDraw


def _trim_white(im, pad=10):
    bg = Image.new(im.mode, im.size, (255, 255, 255))
    diff = ImageChops.difference(im, bg)
    bbox = diff.getbbox()
    if not bbox:
        return im
    x0 = max(0, bbox[0] - pad)
    y0 = max(0, bbox[1] - pad)
    x1 = min(im.width, bbox[2] + pad)
    y1 = min(im.height, bbox[3] + pad)
    return im.crop((x0, y0, x1, y1))


def _draw_grid(im, page_rect):
    draw = ImageDraw.Draw(im)
    w, h = im.size
    for i in range(1, 10):
        x = int(w * i / 10)
        y = int(h * i / 10)
        pt_x = round(page_rect.x0 + page_rect.width * i / 10)
        pt_y = round(page_rect.y0 + page_rect.height * i / 10)
        draw.line([(x, 0), (x, h)], fill=(220, 60, 60), width=1)
        draw.line([(0, y), (w, y)], fill=(50, 115, 220), width=1)
        draw.text((x + 3, 4), f".{i} ({pt_x}pt)", fill=(190, 0, 0))
        draw.text((4, y + 3), f".{i} ({pt_y}pt)", fill=(0, 55, 190))
    return im


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("page", type=int, help="1-based PDF page")
    parser.add_argument("output", type=Path)
    crop = parser.add_mutually_exclusive_group()
    crop.add_argument(
        "--box", nargs=4, type=float, metavar=("X0", "Y0", "X1", "Y1"), help="Crop box in PDF points"
    )
    crop.add_argument(
        "--norm-box",
        nargs=4,
        type=float,
        metavar=("X0", "Y0", "X1", "Y1"),
        help="Normalized 0..1 crop box",
    )
    parser.add_argument(
        "--scale", type=float, default=3.0, help="Render zoom factor (default: 3.0 ≈ 216 dpi)"
    )
    parser.add_argument(
        "--grid",
        action="store_true",
        help="Overlay 0.1..0.9 normalized and PDF-point grid for locating crops",
    )
    parser.add_argument(
        "--trim", action="store_true", help="Auto-trim outer white border after cropping"
    )
    parser.add_argument(
        "--pad", type=int, default=10, help="Padding in pixels kept around trimmed content"
    )
    parser.add_argument(
        "--overwrite", action="store_true", help="Allow overwriting an existing output image"
    )
    args = parser.parse_args()

    fitz = load_pymupdf()
    with fitz.open(args.pdf) as pdf:
        if not 1 <= args.page <= len(pdf) or args.scale <= 0:
            parser.error("Invalid page or scale")
        page = pdf[args.page - 1]
        r = page.rect
        if args.norm_box:
            nx0, ny0, nx1, ny1 = args.norm_box
            if not (0 <= nx0 < nx1 <= 1.001 and 0 <= ny0 < ny1 <= 1.001):
                parser.error("norm-box values must satisfy 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1")
            rect = fitz.Rect(
                r.x0 + max(0.0, nx0) * r.width,
                r.y0 + max(0.0, ny0) * r.height,
                r.x0 + min(1.0, nx1) * r.width,
                r.y0 + min(1.0, ny1) * r.height,
            )
        elif args.box:
            # Clamp minor rounding overshoot smoothly to page bounds
            raw = fitz.Rect(args.box)
            rect = raw & r
            if rect.is_empty or rect.width < 2 or rect.height < 2:
                parser.error(f"Invalid crop; page is {r}")
        else:
            rect = r

        pix = page.get_pixmap(matrix=fitz.Matrix(args.scale, args.scale), clip=rect, alpha=False)
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        if args.grid:
            im = _draw_grid(im, rect)
        elif args.trim:
            im = _trim_white(im, pad=max(0, args.pad))

        buf = BytesIO()
        im.save(buf, format="PNG", optimize=True)
        mode = "wb" if args.overwrite else "xb"
        with args.output.open(mode) as f:
            f.write(buf.getvalue())
        print(f"page {args.page}; box {tuple(round(v, 1) for v in rect)}; {im.width}x{im.height} pixels")


if __name__ == "__main__":
    main()
