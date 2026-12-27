"""Redraw the bilingual README illustrations from the actual offline demo."""

import argparse
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

from demo import HERE, PAIRS, replay


def diagram(rows, zh, mobile=False):
    def tr(english, chinese):
        return chinese if zh else english

    title = tr("Two deliberate row swaps in a PowerPoint copy", "在演示稿副本中故意交换两对分数")
    width, height = (420, 288) if mobile else (848, 302)
    shapes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f"<title>{title}</title>",
        '<rect width="100%" height="100%" fill="#f6f9fb"/>',
        '<g font-family="Arial, Helvetica, PingFang SC, Microsoft YaHei, sans-serif">',
    ]

    def label(x, y, value, size=21, weight=400, ink="#17354b", anchor="start"):
        shapes.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'fill="{ink}" text-anchor="{anchor}">{escape(value)}</text>'
        )

    if mobile:
        shapes.append('<rect x="272" y="0" width="94" height="288" fill="#fff0e6"/>')
        name_x, source_x, edit_x, cell_x = 12, 180, 319, 392
        number, info, gap, left, right = 20, 17, 45, 225, 266
    else:
        shapes.extend(
            [
                '<rect width="848" height="54" fill="#102e46"/>',
                '<rect x="570" y="54" width="151" height="248" fill="#fff0e6"/>',
                '<path d="M0 178 H848" stroke="#cddbe1" stroke-width="2"/>',
            ]
        )
        name_x, source_x, edit_x, cell_x = 205, 416, 645, 785
        number, info, gap, left, right = 28, 21, 54, 485, 558
        for x, text in [
            (26, tr("Paper", "论文")),
            (205, tr("Row", "实验条件或模型")),
            (416, tr("Source", "论文原图")),
            (645, tr("Edited PPTX", "错位稿")),
            (785, tr("Slide / cell", "页码 / 格")),
        ]:
            label(x, 35, text, 18, 600, "#ffffff", "middle" if x > 300 else "start")
    for group, (page, top, bottom) in enumerate(PAIRS):
        a, b = rows[page, top], rows[page, bottom]
        if not (
            a["swap_with"] == bottom
            and b["swap_with"] == top
            and a["source_file"] == b["source_file"]
            and a["dataset"] == b["dataset"]
        ):
            raise ValueError("A reported pair has changed")
        y = 54 + group * 124
        paper = "LoRA+" if page == 3 else "MedSAM"
        if mobile:
            y = group * 144
            shapes.append(f'<rect width="420" height="40" y="{y}" fill="#102e46"/>')
            topic = "MNLI" if page == 3 else tr("MR", "宫颈 MR")
            label(12, y + 26, f"{paper} · {topic}", 15, 600, "white")
            fig = "3" if page == 3 else "4c"
            label(source_x, y + 26, tr(f"Fig. {fig}", f"原图 {fig}"), 16, 500, "white", "middle")
            label(
                340,
                y + 26,
                tr(f"Edited slide {page}", f"错位稿第 {page} 页"),
                16,
                600,
                "white",
                "middle",
            )
        else:
            label(26, y + 44, paper, 25, 700)
            label(
                26, y + 76, a["dataset"] if not zh or page == 3 else "宫颈 MR", 19, 400, "#3e5b71"
            )
            label(
                26,
                y + 101,
                tr("Fig. 3", "图 3") if page == 3 else tr("Fig. 4c", "图 4c"),
                17,
                400,
                "#49667a",
            )
        for i, c in enumerate((a, b)):
            baseline = y + (76 if mobile else 44) + gap * i
            item = c.get("setting") or c["model"]
            if zh:
                item = {"Near-equal": "近等学习率", "Full grid": "完整网格"}.get(item, item)
            label(name_x, baseline, item, info, 500)
            label(source_x, baseline, c["expected"], number, 700, "#00665d", "middle")
            label(
                edit_x,
                baseline,
                c["actual"] + ("%" if c["unit"] == "percent" else ""),
                number,
                700,
                "#a2380c",
                "middle",
            )
            where = c["cell"] if mobile else f"{page} / {c['cell']}"
            label(cell_x, baseline, where, info, 600, "#233e56", "middle")
            start = baseline - (6 if mobile else 9)
            end = start + (gap if i == 0 else -gap)
            bend = 18 if mobile else 32
            curve = f"M{left} {start} C{left + bend} {start} {right - bend} {end} {right} {end}"
            for color, width in [("#f6f9fb", 10), ("#537488", 3)]:
                shapes.append(
                    f'<path d="{curve}" fill="none" stroke="{color}" stroke-width="{width}"/>'
                )
            shapes.append(
                f'<path d="M{right - 7} {end - 5} L{right + 3} {end} L{right - 7} {end + 5} Z" fill="#537488"/>'
            )
    return "\n".join([*shapes, "</g>", "</svg>", ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        help="write to a new directory instead of checking the committed figures",
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        rows = replay(Path(folder))
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False)
    for lang in ["en", "zh"]:
        for mobile in (False, True):
            file = f"swaps-{lang}{'-mobile' if mobile else ''}.svg"
            svg = diagram(rows, lang == "zh", mobile)
            if args.output:
                (args.output / file).write_text(svg, encoding="utf-8", newline="\n")
            elif (HERE / file).read_text(encoding="utf-8") != svg:
                parser.error(f"{file} is out of sync with the PPTX audit")
            print(file, "OK")


if __name__ == "__main__":
    main()
