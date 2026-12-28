"""Render or check the README charts against the replayed result ledger."""

import argparse
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent


def chart(values, zh, mobile):
    def tr(en, cn):
        return cn if zh else en

    width, height = (420, 488) if mobile else (848, 240)
    ink, muted = "#132f43", "#4b6071"
    shapes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        "<title>"
        + tr(
            "Synthetic lookup accuracy by weighting rule",
            "合成检索实验中两种加权方式的命中率",
        )
        + "</title>",
        '<g font-family="Arial, Helvetica, PingFang SC, Microsoft YaHei, sans-serif">',
    ]

    def label(x, y, txt, size, color=ink, weight=400, anchor="start"):
        shapes.append(
            f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-weight="{weight}" font-size="{size}" fill="{color}">{txt}</text>'
        )

    for i, prefix in enumerate(("Q", "T")):
        x, y = (0, 248 * i) if mobile else (428 * i, 0)
        shapes.append(f'<g transform="translate({x} {y})">')
        shapes.append('<rect width="420" height="240" rx="12" fill="#f3f6f8"/>')
        phase = [
            tr("ORIGINAL DRAFT", "初稿"),
            tr("AFTER SIMULATED REVIEW", "模拟审稿后"),
        ][i]
        question = [
            tr("16 queries, equal weight", "16 条查询，每条权重相同"),
            tr("8 titles, equal weight", "8 个题名，每个权重相同"),
        ][i]
        label(22, 31, phase, 16, muted, 700)
        label(22, 65, question, 25, ink, 700)
        for j, (field, name, color) in enumerate(
            [
                ("Title", tr("Title only", "只看题名"), "#2670aa"),
                ("Author", tr("Author first", "先筛作者"), "#9d5821"),
            ]
        ):
            baseline = 106 + 40 * j
            value = values[prefix + field]
            label(22, baseline, name, 19)
            shapes.append(
                f'<rect x="144" y="{baseline - 15}" width="182" height="15" rx="3" fill="#dde5eb"/>'
            )
            shapes.append(
                f'<rect x="144" y="{baseline - 15}" width="{1.82 * float(value):.2f}" height="15" rx="3" fill="{color}"/>'
            )
            label(398, baseline, value + "%", 20, ink, 700, "end")
        shapes.append('<path d="M22 171H398" stroke="#cad7de"/>')
        delta = float(values[prefix + "Diff"])
        sign = "+" if delta > 0 else "−"
        label(22, 211, tr("With filter − without", "先筛作者 − 只看题名"), 18, muted)
        label(
            398,
            213,
            f"{sign}{abs(delta):g}" + tr(" pp", " 个百分点"),
            24,
            "#00675c" if delta > 0 else "#a7352a",
            700,
            "end",
        )
        shapes.append("</g>")
    return "\n".join([*shapes, "</g>", "</svg>", ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Regenerate the four SVGs")
    args = parser.parse_args()
    with (HERE / "showcase/results_ledger.csv").open(
        encoding="utf-8", newline=""
    ) as file:
        values = {row["claim_id"]: row["value"] for row in csv.DictReader(file)}
    for lang in ["en", "zh"]:
        for suffix in ["", "-mobile"]:
            path = HERE / f"weights-{lang}{suffix}.svg"
            svg = chart(values, lang == "zh", bool(suffix))
            if args.write:
                path.write_text(svg, encoding="utf-8")
            elif path.read_text(encoding="utf-8") != svg:
                raise SystemExit(f"Stale chart: {path.name}")


if __name__ == "__main__":
    main()
