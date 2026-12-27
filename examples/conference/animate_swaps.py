"""Render the README GIFs from a local replay. The demo itself does not import Pillow."""

import argparse
import json
import math
import tempfile
from functools import lru_cache
from pathlib import Path

from demo import PAIRS, replay
from PIL import Image, ImageDraw, ImageFont

INK = "#112e42"
MUTED = "#445f71"
PAPER = "#ffffff"
RULE = "#dce5e9"
SEAM = "#eff5f7"
GREEN = ("#00685d", "#dcf5ed", "#058576", "#57e4bf")
RED = ("#a63416", "#ffe9db", "#dd5429", "#ff9970")
BLUE = ("#234ea7", "#e8efff", "#406dd6", "#93bbff")
IDLE = (INK, SEAM, MUTED, "#9db5c3")


# All holds are part of the GIF. Its first frame also works as a static poster.
def timeline():
    yield "result", 1, 1600
    yield "original", 0, 1500
    for event in ("mnli", "dice"):
        yield event, 0, 350
        for i in range(1, 14):
            yield event, i / 14, 60
        yield event, 1, 1100
    for i in range(19):
        yield "audit", i / 18, 70 if i < 18 else 400
    yield "result", 1, 2000
    yield "undo", 0, 300
    for i in range(1, 14):
        yield "undo", i / 14, 60
    yield "restored", 0, 1500


def evidence(rows):
    """Bind the moving labels, slide addresses and 16 status ticks to the audit."""
    groups = []
    for page, a, b in PAIRS:
        pair = []
        for name, other in [(a, b), (b, a)]:
            row = rows[page, name]
            shown = row["actual"] + ("%" if row["unit"] == "percent" else "")
            if (
                row["swap_with"] != other
                or row["status"] != "mismatch"
                or rows[page, other]["expected"] != shown
            ):
                raise ValueError("Expected a reciprocal swap in the PowerPoint replay")
            pair.append(
                {
                    "label": row.get("setting") or row["model"],
                    "cell": name,
                    "slide": page,
                    "source": row["expected"],
                    "copy": shown,
                    "line": row["source_line"],
                    "dataset": row["dataset"],
                    "file": row["source_file"],
                }
            )
        groups.append(pair)
    flags = [r["status"] == "mismatch" for r in rows.values()]
    if len(flags) != 16 or sum(flags) != 4:
        raise ValueError("Unexpected audit totals")
    return {"pairs": groups, "flags": flags}


def filename(lang, mobile):
    return f"swaps-{lang}{'-mobile' if mobile else ''}.gif"


def caption(stage, zh):
    captions = {
        "result": (
            "4 mismatches, 2 possible swaps",
            "4 格错位，2 对疑似互换",
            "Every score in this edited copy appears in the sources.",
            "副本里调换了两对分数，原图中仍能找到全部 16 个数。",
        ),
        "original": (
            "Original slides",
            "核对演讲原稿",
            "The two tables contain 16 scores. Watch these four.",
            "两张表共 16 个分数，先看其中这四格。",
        ),
        "mnli": (
            "Swap the MNLI scores",
            "对调两组学习率的最高分",
            "The subset appears to beat the full grid.",
            "对调后，子集的最高分反而超过了全集。",
        ),
        "dice": (
            "Swap the Dice scores",
            "对调两个模型的 Dice 分数",
            "The model ranking flips on one MR image.",
            "同一张宫颈 MR 上，两个模型的排名颠倒。",
        ),
        "audit": (
            "Check each row",
            "逐行核对实验条件和模型",
            "Compare the PowerPoint copy with both CSVs.",
            "把 PPT 副本里的每一行与独立源表比对。",
        ),
        "undo": (
            "Undo the demo edits",
            "撤销演示中的两次对调",
            "Only the demo copy changes.",
            "只撤销演示脚本对副本做的改动。",
        ),
        "restored": (
            "Rechecked after undo",
            "撤销对调后再次核查",
            "All 16 scores match their original rows.",
            "16 个分数都回到了对应的行。",
        ),
    }
    text = captions[stage]
    return text[int(zh)], text[2 + int(zh)]


def ease(x):
    return x * x * (3 - 2 * x)


def group_state(stage, t, group):
    """Progress from each original row to its partner, color and visible trace."""
    if stage in {"original", "restored"}:
        return 0, GREEN, 1
    if stage == "undo":
        return 1 - ease(t), BLUE, 0
    if stage in {"mnli", "dice"}:
        active = int(stage == "dice")
        if active == group:
            return ease(t), BLUE, 0
        return int(group < active), IDLE, 0
    if stage == "audit":
        p = max(0, min(1, 2 * t - group))
        return 1, RED if p > 0 else IDLE, ease(p)
    return 1, RED, 1


@lru_cache(maxsize=96)
def face(path, size):
    return ImageFont.truetype(path, size)


class Canvas:
    def __init__(self, data, fonts, lang, mobile):
        self.pairs = data["pairs"]
        self.flags = data["flags"]
        self.fonts = fonts
        self.zh = lang == "zh"
        self.mobile = mobile
        self.width, self.height = (660, 642) if mobile else (960, 510)
        self.source, self.copy, self.cell = (245, 470, 609) if mobile else (455, 702, 865)
        self.dy = 82 if mobile else 70
        self.top = (196, 428) if mobile else (183, 332)
        self.footer = 564 if mobile else 442
        self.scale = 2

    def tr(self, en, zh):
        return zh if self.zh else en

    def rect(self, bounds, fill, radius=0):
        self.draw.rounded_rectangle(
            tuple(round(x * self.scale) for x in bounds),
            radius * self.scale,
            fill=fill,
        )

    def line(self, points, color, width=2):
        self.draw.line(
            [(round(x * self.scale), round(y * self.scale)) for x, y in points],
            color,
            width=round(width * self.scale),
            joint="curve",
        )

    def label(self, x, y, text, size, color=INK, *, center=False, bold=False, limit=None):
        family = (
            "cjk" if any("\u4e00" <= c <= "\u9fff" for c in text) else "bold" if bold else "text"
        )
        while True:
            font = face(self.fonts[family], size * self.scale)
            w = self.draw.textlength(text, font=font) / self.scale
            if limit is None or w <= limit:
                break
            size -= 1
            if size < 16:
                raise ValueError(f"Label does not fit: {text}")
        x = x - w / 2 if center else x
        if not 0 <= x <= self.width - w:
            raise ValueError(f"Clipped label: {text}")
        # Align strings on the same baseline even as digits move between rows.
        bx = font.getbbox("中" if family == "cjk" else "H0")
        self.draw.text(
            (round(x * self.scale), round(y * self.scale - (bx[1] + bx[3]) / 2)),
            text,
            font=font,
            fill=color,
        )

    def mark(self, cx, cy, state):
        pen = state[2]
        self.rect((cx - 12, cy - 12, cx + 12, cy + 12), pen, 12)
        if state == RED:
            for d in (1, -1):
                self.line([(cx - 5, cy - 5 * d), (cx + 5, cy + 5 * d)], PAPER, 2.5)
        elif state == GREEN:
            self.line([(cx - 6, cy), (cx - 1, cy + 5), (cx + 6, cy - 5)], PAPER, 2.5)
        else:
            self.line([(cx - 5, cy), (cx + 5, cy)], PAPER, 2.5)

    def header(self, stage, t):
        m = self.mobile
        title, tip = caption(stage, self.zh)
        done = stage in {"result", "original", "restored"}
        result = stage == "result"
        color = RED if result else GREEN if done else BLUE
        self.rect((0, 0, self.width, 99), INK)
        for i in range(4):
            x, y = (23 if m else 30) + 12 * (i % 2), 17 + 12 * (i // 2)
            self.rect((x, y, x + 9, y + 9), color[3] if i in (1, 2) else PAPER, 2)
        self.label(55 if m else 64, 28, "RESEARCH SKILLS   /   PPTX DEMO", 17, "#cfe2ee", bold=True)
        left = 23 if m else 29
        self.label(left, 67, title, 32 if m else 35, PAPER, bold=True, limit=434 if m else 637)
        x = self.width - (177 if m else 254)
        n = len(self.flags) - sum(self.flags) if result else len(self.flags)
        status = (
            self.tr(f"{n}/16 matched", f"{n}/16 一致")
            if done
            else self.tr(
                "CSV vs PPTX" if stage == "audit" else "Demo copy",
                "CSV 与 PPTX" if stage == "audit" else "演示副本",
            )
        )
        self.label(
            x + (78 if m else 111),
            38,
            status,
            24 if m else 26,
            color[3],
            center=True,
            bold=True,
            limit=163 if m else 226,
        )
        for i, bad in enumerate(self.flags):
            start = x + i * (10 if m else 14)
            shade = (RED if bad and result else GREEN)[3] if done else "#496278"
            if stage == "audit" and i < t * len(self.flags):
                shade = (RED if bad else GREEN)[3]
            self.rect((start, 65, start + (7 if m else 10), 76), shade, 2)
        self.rect((0, self.footer, self.width, self.height), SEAM)
        accent = color[2]
        self.rect((left, self.footer + 22, left + 5, self.height - 22), accent, 2)
        self.label(
            left + 21,
            (self.footer + self.height) / 2,
            tip,
            26 if m else 25,
            INK,
            limit=self.width - left * 2 - 21,
        )

    def headings(self):
        if self.mobile:
            return
        self.rect((0, 99, self.width, 145), SEAM)
        for x, title in [
            (30, self.tr("Paper", "论文")),
            (205, self.tr("Row", "条件或模型")),
            (self.source, self.tr("Source", "论文原图")),
            (self.copy, self.tr("PPTX copy", "演示稿副本")),
            (self.cell, self.tr("Slide / cell", "页码 / 格")),
        ]:
            self.label(x, 122, title, 20, MUTED, center=x > 300, limit=133)

    def trace(self, group, state, progress):
        if not progress:
            return
        x0, x1 = self.source + 79, self.copy - 84
        y0 = self.top[group]
        for i in (0, 1):
            y = y0 + i * self.dy
            pts = []
            distance = (1 - 2 * i) * self.dy if state == RED else 0
            for j in range(41):
                phase = progress * j / 40
                pts.append((x0 + (x1 - x0) * phase, y + distance * ease(phase)))
            x, end = pts[-1]
            self.line(pts, PAPER, 10)
            self.line(pts, state[2], 3)
            if progress == 1:
                self.line([(x - 8, end - 6), (x, end), (x - 8, end + 6)], state[2], 3)
            else:
                self.rect((x - 5, end - 5, x + 5, end + 5), state[2], 5)

    def pair(self, group, stage, t):
        progress, state, trace = group_state(stage, t, group)
        a, b = self.pairs[group]
        page = a["slide"]
        name, fig = ("LoRA+", "3") if group == 0 else ("MedSAM", "4c")
        dataset = a["dataset"] if not self.zh or group == 0 else "宫颈 MR"
        y0 = self.top[group]
        m = self.mobile
        if m:
            self.rect((0, y0 - 96, self.width, y0 - 40), SEAM)
            self.label(
                21,
                y0 - 68,
                name + " · " + ("MNLI" if not group else "MR"),
                22,
                INK,
                bold=True,
                limit=164,
            )
            self.label(
                self.source, y0 - 68, self.tr("Fig. " + fig, "图 " + fig), 23, MUTED, center=True
            )
            self.label(
                self.copy,
                y0 - 68,
                self.tr(f"Slide {page}", f"第 {page} 页"),
                23,
                MUTED,
                center=True,
            )
            self.label(self.cell, y0 - 68, self.tr("Cell", "格"), 22, MUTED, center=True)
        else:
            if group:
                self.rect((26, 289, self.width - 26, 290), RULE)
            self.label(29, y0 + 4, name, 29, bold=True, limit=156)
            self.label(29, y0 + 41, dataset, 21, MUTED)
            self.label(29, y0 + 70, self.tr("Fig. " + fig, "图 " + fig), 19, MUTED)
            self.rect((181, y0 - 17, 182, y0 + 85), RULE)

        for i, cell in enumerate([a, b]):
            y = y0 + i * self.dy
            row = cell["label"]
            if self.zh:
                row = {"Near-equal": "近等学习率", "Full grid": "完整网格"}.get(row, row)
            self.label(21 if m else 205, y, row, 27 if m else 26, limit=146 if m else 156)
            self.label(
                self.source,
                y,
                cell["source"],
                35 if m else 36,
                GREEN[0],
                bold=True,
                center=True,
                limit=142,
            )
            where = cell["cell"] if m else f"{page} / {cell['cell']}"
            self.label(
                self.cell, y, where, 26 if m else 22, INK, center=True, limit=57 if m else 82
            )
            if not m:
                self.mark(927, y, state if trace == 1 else IDLE)

        self.trace(group, state, trace)
        # Separate the chips horizontally before they pass one another.
        bend = math.sin(math.pi / 2 * min(1, progress / 0.14, (1 - progress) / 0.14))
        vertical = max(0, min(1, (progress - 0.08) / 0.84))
        for i, cell in enumerate([a, b]):
            x = self.copy + (2 * i - 1) * bend * (56 if m else 62)
            y = y0 + self.dy * (vertical if i == 0 else 1 - vertical)
            half = 76 - (26 if m else 22) * bend
            self.rect((x - half, y - 27, x + half, y + 27), state[1], 10)
            self.label(
                x,
                y,
                cell["source"],
                round(36 - 11 * bend),
                state[0],
                center=True,
                bold=True,
                limit=2 * half - 10,
            )

    def frame(self, stage, t):
        size = (self.width, self.height)
        im = Image.new("RGB", tuple(s * self.scale for s in size), PAPER)
        self.draw = ImageDraw.Draw(im)
        self.header(stage, t)
        self.headings()
        for g in range(2):
            self.pair(g, stage, t)
        return im.resize(size, Image.Resampling.LANCZOS)


def render(canvas, path, data):
    # Keep a shared palette and unchanged pixels across the whole loop.
    steps = list(timeline())
    keys = [
        canvas.frame(s, t)
        for s, t in [("result", 1), ("original", 0), ("mnli", 1), ("dice", 0.5), ("audit", 0)]
    ]
    swatch = Image.new("RGB", (canvas.width, canvas.height * len(keys)))
    for i, img in enumerate(keys):
        swatch.paste(img, (0, i * canvas.height))
    palette = swatch.quantize(224, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    frames = [
        canvas.frame(stage, t).quantize(palette=palette, dither=Image.Dither.NONE)
        for stage, t, _ in steps
    ]
    frames[0].save(
        path,
        format="GIF",
        save_all=True,
        append_images=frames[1:],
        duration=[ms for _, _, ms in steps],
        loop=0,
        disposal=1,
        optimize=True,
        comment=json.dumps(data, sort_keys=True).encode("ascii"),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True, help="new directory for the four GIFs")
    for face, help_text in [
        ("text", "Latin semibold font"),
        ("bold", "Latin bold font"),
        ("cjk", "Simplified Chinese font with Latin letters and digits"),
    ]:
        p.add_argument("--" + face, required=True, type=Path, help=help_text + " (TTF or OTF)")
    args = p.parse_args()
    fonts = {k: str(getattr(args, k)) for k in ("text", "bold", "cjk")}
    with tempfile.TemporaryDirectory() as folder:
        data = evidence(replay(Path(folder)))
    args.output.mkdir(parents=True, exist_ok=False)
    for lang in ("en", "zh"):
        for mobile in (False, True):
            target = args.output / filename(lang, mobile)
            render(Canvas(data, fonts, lang, mobile), target, data)
            print(target.name, target.stat().st_size, "bytes", flush=True)


if __name__ == "__main__":
    main()
