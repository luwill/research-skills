"""Compose a native PPTX from a UTF-8 talk brief. Coordinates in the brief are points."""

import argparse
import json
import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from research_layouts import (
    _set_run_font,
    add_chart,
    add_gradient_bar_pt,
    add_pill_pt,
    render_academic_body,
)

ACADEMIC_LAYOUTS = {
    "content",
    "chart",
    "table",
    "process",
    "overview_cards",
    "compare_figures",
    "table_figures",
    "paper_method",
    "paper_results",
}

PALETTES = {
    "ocean": {
        "title": "0F2C59",
        "accent": "145B7A",
        "accent2": "0D8A8A",
        "ink": "1F2D3D",
        "muted": "5B6B7C",
        "tint": "F1F5F9",
        "line": "CBD5E1",
        "ribbon_colors": ["0F2C59", "1B5E8A", "0D8A8A"],
    },
    "indigo": {
        "title": "1E293B",
        "accent": "1D4ED8",
        "accent2": "0891B2",
        "ink": "1F2937",
        "muted": "64748B",
        "tint": "F1F5F9",
        "line": "CBD5E1",
        "ribbon_colors": ["1E293B", "2563EB", "06B6D4"],
    },
    "forest": {
        "title": "0B3B3C",
        "accent": "0F766E",
        "accent2": "14B8A6",
        "ink": "1F2D2E",
        "muted": "556B6C",
        "tint": "F0F7F6",
        "line": "C5DBD9",
        "ribbon_colors": ["0B3B3C", "0F766E", "2DD4BF"],
    },
    "slate_gold": {
        "title": "1B2A4A",
        "accent": "2F5480",
        "accent2": "B68236",
        "ink": "222D3A",
        "muted": "5C6B7A",
        "tint": "F4F6F9",
        "line": "D0D8E2",
        "ribbon_colors": ["1B2A4A", "3B5B8A", "C08A3E"],
    },
}


def resolve_theme(spec_theme=None, palette_name="ocean", enable_ribbon=True):
    pal = PALETTES[palette_name]
    theme = {
        "font": "Microsoft YaHei",
        "background": "FFFFFF",
        "title": pal["title"],
        "accent": pal["accent"],
        "accent2": pal["accent2"],
        "ink": pal["ink"],
        "muted": pal["muted"],
        "tint": pal["tint"],
        "line": pal["line"],
    }
    default_bar = {
        "colors": list(pal["ribbon_colors"]),
        "height_pt": 24.0,
        "text": "",
    }
    if enable_ribbon:
        theme["bottom_bar"] = default_bar

    if spec_theme:
        for k, v in spec_theme.items():
            if k == "bottom_bar":
                if v in (None, False):
                    theme["bottom_bar"] = None
                elif isinstance(v, dict):
                    merged = dict(default_bar)
                    merged.update(v)
                    theme["bottom_bar"] = merged
            else:
                theme[k] = v
    return theme


class Page:
    def __init__(self, slide, theme, frame, scale):
        self.slide, self.theme = slide, theme
        self.x, self.y, self.w, self.h = frame
        self.scale = scale

    def coords(self, x, y, w, h):
        return tuple(Pt(v) for v in (self.x + x * self.w, self.y + y * self.h, w * self.w, h * self.h))

    def box_pt(self, x, y, w, h):
        return (self.x + x * self.w, self.y + y * self.h, w * self.w, h * self.h)

    def text(
        self,
        x,
        y,
        w,
        h,
        value,
        size,
        color="ink",
        bold=False,
        name=None,
        align=PP_ALIGN.LEFT,
        line_spacing=1.18,
    ):
        shape = self.slide.shapes.add_textbox(*self.coords(x, y, w, h))
        shape.name = name or str(value).splitlines()[0][:45]
        tf = shape.text_frame
        tf.word_wrap = True
        tf.auto_size = MSO_AUTO_SIZE.NONE
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Pt(0)
        for index, line in enumerate(str(value).splitlines() or [""]):
            p = tf.paragraphs[0] if index == 0 else tf.add_paragraph()
            p.alignment = align
            p.space_after = Pt(0)
            p.space_before = Pt(0)
            p.line_spacing = line_spacing
            r = p.add_run()
            r.text = line
            _set_run_font(
                r, self.theme["font"], size * self.scale, bold=bold, color_hex=self.theme[color]
            )
        return shape

    def rect(self, x, y, w, h, color):
        s = self.slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, *self.coords(x, y, w, h))
        s.fill.solid()
        s.fill.fore_color.rgb = RGBColor.from_string(self.theme[color])
        s.line.fill.background()
        s._element.spPr.append(OxmlElement("a:effectLst"))
        return s

    def image(self, path, x, y, w, h):
        left, top, width, height = self.coords(x, y, w, h)
        with Image.open(path) as img:
            ratio = min(width / img.width, height / img.height)
            iw, ih = int(img.width * ratio), int(img.height * ratio)
        self.slide.shapes.add_picture(
            str(path), int(left + (width - iw) / 2), int(top + (height - ih) / 2), iw, ih
        )


def _add_bottom_ribbon(
    sl, width, height, bar_cfg, theme, page_num=None, total_slides=None, show_num=False
):
    """Draw a full-bleed horizontal gradient ribbon along the bottom edge (clean academic conference style)."""
    bh = float(bar_cfg.get("height_pt", 24.0))
    colors = bar_cfg.get("colors") or [
        theme.get("title", "0F2C59"),
        theme.get("accent", "1B5E8A"),
        theme.get("accent2", "0D8A8A"),
    ]
    by = height - bh
    add_gradient_bar_pt(sl, 0.0, by, width, bh, colors, angle_deg=0)
    slogan = bar_cfg.get("text", "")
    if slogan:
        tb = sl.shapes.add_textbox(Pt(84), Pt(by + 1), Pt(width - 168), Pt(bh - 2))
        tb.name = "Bottom Ribbon Slogan"
        tf = tb.text_frame
        tf.word_wrap = False
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Pt(0)
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = slogan
        _set_run_font(r, theme["font"], 9.0, bold=False, color_hex="FFFFFF")
    if show_num and page_num is not None and total_slides is not None:
        tb = sl.shapes.add_textbox(Pt(width - 88), Pt(by + 1), Pt(64), Pt(bh - 2))
        tb.name = "Slide Number"
        tf = tb.text_frame
        tf.word_wrap = False
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Pt(0)
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.RIGHT
        r = p.add_run()
        r.text = f"{page_num:02d} / {total_slides:02d}"
        _set_run_font(r, theme["font"], 8.8, bold=True, color_hex="FFFFFF")


def _render_cover_blank(sl, item, theme, width, height, scale, directory):
    """Render a clean, timeless academic whiteboard cover (or split hero cover if hero_image is given)."""
    bar_cfg = theme.get("bottom_bar")
    has_hero = bool(item.get("hero_image"))
    margin_x = width * 0.075
    avail_w = (width * 0.48) if has_hero else (width - 2 * margin_x)

    # Subtle top gradient accent bar (clean, dignified, zero clip-art)
    accent_stops = (bar_cfg.get("colors") if isinstance(bar_cfg, dict) else None) or [
        theme["accent2"],
        theme["title"],
    ]
    add_gradient_bar_pt(sl, margin_x, height * 0.21, 96.0, 4.5, accent_stops, angle_deg=0)

    if item.get("badge"):
        tb = sl.shapes.add_textbox(Pt(margin_x), Pt(height * 0.145), Pt(avail_w), Pt(22))
        tf = tb.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Pt(0)
        p = tf.paragraphs[0]
        r = p.add_run()
        r.text = item["badge"]
        _set_run_font(r, theme["font"], 10.5 * scale, bold=True, color_hex=theme["accent2"])

    # Main commanding title
    title_y = height * 0.255
    title_h = height * 0.27
    tb = sl.shapes.add_textbox(Pt(margin_x), Pt(title_y), Pt(avail_w), Pt(title_h))
    tb.name = "Talk title"
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Pt(0)
    for idx, ln in enumerate(str(item["title"]).splitlines() or [""]):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.line_spacing = 1.16
        r = p.add_run()
        r.text = ln
        _set_run_font(
            r, theme["font"], (34 if has_hero else 38) * scale, bold=True, color_hex=theme["title"]
        )

    # Subtitle
    cur_y = title_y + title_h + 6.0
    if item.get("subtitle"):
        sub_tb = sl.shapes.add_textbox(Pt(margin_x), Pt(cur_y), Pt(avail_w), Pt(56))
        stf = sub_tb.text_frame
        stf.word_wrap = True
        stf.margin_left = stf.margin_right = stf.margin_top = stf.margin_bottom = Pt(0)
        for idx, ln in enumerate(str(item["subtitle"]).splitlines() or [""]):
            p = stf.paragraphs[0] if idx == 0 else stf.add_paragraph()
            p.line_spacing = 1.28
            r = p.add_run()
            r.text = ln
            _set_run_font(r, theme["font"], 15.0 * scale, bold=False, color_hex=theme["muted"])
        cur_y += 64.0

    # Clean hairline rule before Presenter & Date block
    meta_lines = []
    if item.get("presenter"):
        meta_lines.append(("汇报人", item["presenter"]))
    if item.get("date"):
        meta_lines.append(("日   期", item["date"]))
    if item.get("affiliation"):
        meta_lines.append(("单   位", item["affiliation"]))

    if meta_lines:
        rule_y = max(cur_y + 10.0, height * 0.67)
        rule = sl.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Pt(margin_x), Pt(rule_y), Pt(min(avail_w, 460.0)), Pt(0.9)
        )
        rule.fill.solid()
        rule.fill.fore_color.rgb = RGBColor.from_string(theme["line"])
        rule.line.fill.background()
        rule._element.spPr.append(OxmlElement("a:effectLst"))

        mtb = sl.shapes.add_textbox(Pt(margin_x), Pt(rule_y + 12.0), Pt(avail_w), Pt(92))
        mtf = mtb.text_frame
        mtf.word_wrap = True
        mtf.margin_left = mtf.margin_right = mtf.margin_top = mtf.margin_bottom = Pt(0)
        for idx, (k, v) in enumerate(meta_lines):
            p = mtf.paragraphs[0] if idx == 0 else mtf.add_paragraph()
            p.space_after = Pt(5)
            p.line_spacing = 1.2
            r0 = p.add_run()
            r0.text = f"{k}｜"
            _set_run_font(r0, theme["font"], 12.0 * scale, bold=True, color_hex=theme["accent"])
            r1 = p.add_run()
            r1.text = str(v)
            _set_run_font(r1, theme["font"], 12.0 * scale, bold=False, color_hex=theme["ink"])

    if item.get("stats") and not meta_lines:
        stats = item["stats"][:3]
        sy = height * 0.68
        gap = 12.0
        cw = min(170.0, (avail_w - gap * (len(stats) - 1)) / len(stats))
        for idx, st in enumerate(stats):
            num, desc = (st["value"], st["label"]) if isinstance(st, dict) else (st[0], st[1])
            cx = margin_x + idx * (cw + gap)
            box_sh = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Pt(cx), Pt(sy), Pt(cw), Pt(64))
            box_sh.adjustments[0] = 0.06
            box_sh.fill.solid()
            box_sh.fill.fore_color.rgb = RGBColor.from_string(theme["tint"])
            box_sh.line.color.rgb = RGBColor.from_string(theme["line"])
            box_sh.line.width = Pt(0.75)
            box_sh._element.spPr.append(OxmlElement("a:effectLst"))
            tb = sl.shapes.add_textbox(Pt(cx + 9), Pt(sy + 8), Pt(cw - 18), Pt(50))
            tf = tb.text_frame
            tf.word_wrap = True
            p0 = tf.paragraphs[0]
            r0 = p0.add_run()
            r0.text = str(num)
            _set_run_font(r0, theme["font"], 16.5 * scale, bold=True, color_hex=theme["title"])
            p1 = tf.add_paragraph()
            p1.space_before = Pt(2)
            r1 = p1.add_run()
            r1.text = str(desc)
            _set_run_font(r1, theme["font"], 8.6 * scale, bold=False, color_hex=theme["muted"])

    if item.get("footnote"):
        ftb = sl.shapes.add_textbox(Pt(margin_x), Pt(height - 54.0), Pt(avail_w), Pt(24))
        ftf = ftb.text_frame
        ftf.word_wrap = True
        ftf.margin_left = ftf.margin_right = ftf.margin_top = ftf.margin_bottom = Pt(0)
        p = ftf.paragraphs[0]
        r = p.add_run()
        r.text = item["footnote"]
        _set_run_font(r, theme["font"], 9.0 * scale, bold=False, color_hex=theme["muted"])

    if has_hero:
        from research_layouts import _add_figure_card_pt

        hx = margin_x + avail_w + 24.0
        hw = width - hx - margin_x * 0.7
        hh = height - (
            44.0 + (float(bar_cfg.get("height_pt", 24.0)) if isinstance(bar_cfg, dict) else 0.0)
        )
        _add_figure_card_pt(
            sl, hx, 24.0, hw, hh, directory / item["hero_image"], item.get("hero_caption", ""), theme
        )


def compose(spec, directory, palette="ocean", no_ribbon=False):
    deck = Presentation()
    width, height = spec.get("canvas_pt", [960, 540])
    deck.slide_width, deck.slide_height = Pt(width), Pt(height)
    # Disable bottom ribbon automatically when composing body-only shapes into an external --template
    enable_ribbon = (not no_ribbon) and ("content_frame_pt" not in spec)
    pal_name = spec.get("palette") or palette
    if pal_name not in PALETTES:
        raise ValueError(f"Unsupported palette {pal_name!r}; choose from {list(PALETTES)}")
    theme = resolve_theme(spec.get("theme"), palette_name=pal_name, enable_ribbon=enable_ribbon)
    bar_cfg = theme.get("bottom_bar") if isinstance(theme.get("bottom_bar"), dict) else None
    bar_h = float(bar_cfg.get("height_pt", 24.0)) if bar_cfg else 0.0

    default_frame = (
        width * 0.046,
        16.0 if bar_cfg else height * 0.055,
        width * 0.908,
        (height - bar_h - 22.0) if bar_cfg else height * 0.895,
    )
    frame = spec.get("frame_pt", default_frame)
    x, y, w, h = frame
    if min(w, h) <= 0 or min(x, y) < 0 or x + w > width + 0.01 or y + h > height + 0.01:
        raise ValueError("frame_pt must fit within canvas_pt")

    slides_spec = spec["slides"]
    if not slides_spec:
        raise ValueError("slides must contain at least one page")
    total_slides = len(slides_spec)
    footer_text = spec.get("footer", "")
    show_page_num = spec.get("show_page_number", True)
    scale = height / 540.0

    for i, item in enumerate(slides_spec, 1):
        sl = deck.slides.add_slide(deck.slide_layouts[6])
        if theme.get("background"):
            sl.background.fill.solid()
            sl.background.fill.fore_color.rgb = RGBColor.from_string(theme["background"])
        page = Page(sl, theme, frame, scale)
        layout = item["layout"]

        if layout == "cover":
            _render_cover_blank(sl, item, theme, width, height, scale, directory)
            if bar_cfg:
                _add_bottom_ribbon(sl, width, height, bar_cfg, theme, show_num=False)
        elif layout == "section":
            accent_stops = (bar_cfg.get("colors") if isinstance(bar_cfg, dict) else None) or [
                theme["title"],
                theme["accent"],
                theme["accent2"],
            ]
            add_gradient_bar_pt(sl, x, y + h * 0.24, 96.0, 4.5, accent_stops, angle_deg=0)
            page.text(0, 0.30, 0.98, 0.29, item["title"], 38, "title", True, "Talk title")
            if item.get("subtitle"):
                page.text(0, 0.62, 0.96, 0.16, item["subtitle"], 18, "muted")
            if bar_cfg:
                _add_bottom_ribbon(
                    sl,
                    width,
                    height,
                    bar_cfg,
                    theme,
                    page_num=i,
                    total_slides=total_slides,
                    show_num=show_page_num,
                )
        else:
            # Clean academic header (zero template corner clutter!)
            if "content_frame_pt" not in spec and bar_cfg:
                # Exact calibrated point grid matching QICC clean academic proportions on 960x540
                mx = x
                mw = w
                if item.get("tag"):
                    eff = sum(1.12 if ord(ch) > 127 else 0.6 for ch in item["tag"])
                    pw = max(78.0, eff * 7.8 + 20.0)
                    add_pill_pt(
                        sl,
                        mx,
                        13.0,
                        pw,
                        16.5,
                        item["tag"],
                        theme["accent2"],
                        "FFFFFF",
                        theme["font"],
                        7.6,
                    )
                if item.get("badge"):
                    eff = sum(1.1 if ord(ch) > 127 else 0.6 for ch in item["badge"])
                    bw = max(86.0, eff * 7.5 + 18.0)
                    add_pill_pt(
                        sl,
                        mx + mw - bw,
                        13.0,
                        bw,
                        16.5,
                        item["badge"],
                        theme["tint"],
                        theme["title"],
                        theme["font"],
                        7.5,
                    )

                title_y = 33.0 if (item.get("tag") or item.get("badge")) else 20.0
                ttb = sl.shapes.add_textbox(Pt(mx), Pt(title_y), Pt(mw), Pt(32.0))
                ttb.name = "Talk title"
                ttf = ttb.text_frame
                ttf.word_wrap = True
                ttf.vertical_anchor = MSO_ANCHOR.MIDDLE
                ttf.margin_left = ttf.margin_right = ttf.margin_top = ttf.margin_bottom = Pt(0)
                tp = ttf.paragraphs[0]
                tp.line_spacing = 1.12
                tr = tp.add_run()
                tr.text = str(item["title"])
                t_size = 21.5 if len(str(item["title"])) > 28 else 23.0
                _set_run_font(tr, theme["font"], t_size * scale, bold=True, color_hex=theme["title"])

                body_y = title_y + 34.0
                if item.get("context"):
                    ctb = sl.shapes.add_textbox(Pt(mx), Pt(body_y), Pt(mw), Pt(22.0))
                    ctf = ctb.text_frame
                    ctf.word_wrap = True
                    ctf.vertical_anchor = MSO_ANCHOR.MIDDLE
                    ctf.margin_left = ctf.margin_right = ctf.margin_top = ctf.margin_bottom = Pt(0)
                    cp = ctf.paragraphs[0]
                    cp.line_spacing = 1.15
                    cr = cp.add_run()
                    cr.text = str(item["context"])
                    _set_run_font(cr, theme["font"], 10.6 * scale, bold=False, color_hex=theme["muted"])
                    body_y += 26.0

                has_takeaway = bool(item.get("takeaway"))
                has_citation = bool(item.get("citation") or footer_text)
                ribbon_top = height - bar_h
                if has_takeaway and has_citation:
                    rule_y = ribbon_top - 66.0
                elif has_takeaway:
                    rule_y = ribbon_top - 42.0
                elif has_citation:
                    rule_y = ribbon_top - 28.0
                else:
                    rule_y = ribbon_top - 10.0

                body_h = rule_y - body_y - 8.0
                body_box = (mx, body_y, mw, body_h)

                if layout == "evidence":
                    if item.get("chart"):
                        add_chart(
                            sl,
                            item["chart"],
                            evidence=False,
                            region_pt=(mx, body_y, mw * 0.54, body_h * 0.84),
                            font_name=theme["font"],
                        )
                    else:
                        from research_layouts import _add_figure_card_pt

                        _add_figure_card_pt(
                            sl,
                            mx,
                            body_y,
                            mw * 0.54,
                            body_h,
                            directory / item["image"],
                            item.get("caption", ""),
                            theme,
                        )
                    rx = mx + mw * 0.57
                    rw = mw * 0.43
                    rcard = sl.shapes.add_shape(
                        MSO_SHAPE.RECTANGLE, Pt(rx), Pt(body_y), Pt(rw), Pt(body_h)
                    )
                    rcard.fill.solid()
                    rcard.fill.fore_color.rgb = RGBColor.from_string(theme["tint"])
                    rcard.line.fill.background()
                    rcard._element.spPr.append(OxmlElement("a:effectLst"))
                    from research_layouts import _add_textbox_pt

                    _add_textbox_pt(
                        sl,
                        rx + 18,
                        body_y + 18,
                        rw - 36,
                        30,
                        item["metric_label"],
                        theme["font"],
                        15.5,
                        theme["accent"],
                        bold=True,
                    )
                    _add_textbox_pt(
                        sl,
                        rx + 18,
                        body_y + 56,
                        rw - 36,
                        62,
                        item["metric"],
                        theme["font"],
                        32,
                        theme["accent"],
                        bold=True,
                    )
                    _add_textbox_pt(
                        sl,
                        rx + 18,
                        body_y + 128,
                        rw - 36,
                        body_h - 142,
                        item["reading"],
                        theme["font"],
                        14.5,
                        theme["ink"],
                        line_spacing=1.28,
                    )
                elif layout == "figure":
                    from research_layouts import _add_figure_card_pt

                    _add_figure_card_pt(
                        sl,
                        mx,
                        body_y,
                        mw,
                        body_h,
                        directory / item["image"],
                        item.get("caption", ""),
                        theme,
                    )
                elif layout == "sequence":
                    rows = item["rows"]
                    if not 1 <= len(rows) <= 4:
                        raise ValueError(f"page {i}: sequence needs 1–4 rows")
                    step = body_h / len(rows)
                    from research_layouts import _add_rect_pt, _add_textbox_pt

                    for j, (label, body) in enumerate(rows):
                        top = body_y + step * j
                        _add_rect_pt(sl, mx, top, mw, 0.8, theme["line"])
                        _add_textbox_pt(
                            sl,
                            mx,
                            top + 6,
                            mw * 0.27,
                            step - 12,
                            label,
                            theme["font"],
                            15,
                            theme["accent"],
                            bold=True,
                            valign=MSO_ANCHOR.MIDDLE,
                        )
                        _add_textbox_pt(
                            sl,
                            mx + mw * 0.29,
                            top + 6,
                            mw * 0.71,
                            step - 12,
                            body,
                            theme["font"],
                            13.5,
                            theme["ink"],
                            valign=MSO_ANCHOR.MIDDLE,
                        )
                elif layout in ACADEMIC_LAYOUTS:
                    render_academic_body(sl, layout, item, body_box, theme, directory)
                else:
                    raise ValueError(f"page {i}: unsupported layout {layout}")

                # Clean hairline divider + Takeaway + Citation above gradient bottom ribbon
                if has_takeaway or has_citation:
                    hr = sl.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(mx), Pt(rule_y), Pt(mw), Pt(0.8))
                    hr.fill.solid()
                    hr.fill.fore_color.rgb = RGBColor.from_string(theme["line"])
                    hr.line.fill.background()
                    hr._element.spPr.append(OxmlElement("a:effectLst"))
                ty = rule_y + 5.0
                if has_takeaway:
                    from research_layouts import _add_textbox_pt

                    _add_textbox_pt(
                        sl,
                        mx,
                        ty,
                        mw,
                        31.0,
                        item["takeaway"],
                        theme["font"],
                        11.2,
                        theme["accent"],
                        bold=True,
                        line_spacing=1.18,
                        valign=MSO_ANCHOR.MIDDLE,
                    )
                    ty += 33.0
                if has_citation:
                    from research_layouts import _add_textbox_pt

                    cit = item.get("citation") or footer_text
                    _add_textbox_pt(
                        sl,
                        mx,
                        ty,
                        mw,
                        20.0,
                        cit,
                        theme["font"],
                        8.5,
                        theme["muted"],
                        bold=False,
                        line_spacing=1.12,
                        valign=MSO_ANCHOR.MIDDLE,
                    )

                _add_bottom_ribbon(
                    sl,
                    width,
                    height,
                    bar_cfg,
                    theme,
                    page_num=i,
                    total_slides=total_slides,
                    show_num=show_page_num,
                )
            else:
                # Standard blank / --template copy_body mode
                has_top_bar = bool(item.get("tag") or item.get("badge"))
                if has_top_bar and "content_frame_pt" not in spec:
                    tx, ty, tw, _ = page.box_pt(0, 0, 1, 1)
                    if item.get("tag"):
                        eff = sum(1.12 if ord(ch) > 127 else 0.6 for ch in item["tag"])
                        pw = max(78.0, eff * 8.2 + 22.0)
                        add_pill_pt(
                            sl,
                            tx,
                            ty - 2,
                            pw,
                            17,
                            item["tag"],
                            theme["accent"],
                            "FFFFFF",
                            theme["font"],
                            7.8,
                        )
                    if item.get("badge"):
                        eff = sum(1.1 if ord(ch) > 127 else 0.6 for ch in item["badge"])
                        bw = max(92.0, eff * 7.8 + 20.0)
                        add_pill_pt(
                            sl,
                            tx + tw - bw,
                            ty - 2,
                            bw,
                            17,
                            item["badge"],
                            theme["tint"],
                            theme["title"],
                            theme["font"],
                            7.5,
                        )
                    page.text(
                        0,
                        0.042,
                        1,
                        0.095,
                        item["title"],
                        22,
                        "title",
                        True,
                        "Talk title",
                        line_spacing=1.12,
                    )
                    body_top_rel = 0.145
                else:
                    page.text(
                        0, 0, 1, 0.14, item["title"], 26, "title", True, "Talk title", line_spacing=1.12
                    )
                    body_top_rel = 0.15

                if "content_frame_pt" in spec:
                    bx, by, bw, bh = spec["content_frame_pt"]
                    if (
                        min(bw, bh) <= 0
                        or min(bx, by) < 0
                        or bx + bw > width + 0.01
                        or by + bh > height + 0.01
                    ):
                        raise ValueError("content_frame_pt must fit within the canvas")
                    virtual_height = bh / 0.85
                    page = Page(sl, theme, (bx, by - 0.15 * virtual_height, bw, virtual_height), scale)
                    body_top_rel = 0.15

                if item.get("context"):
                    page.text(
                        0,
                        body_top_rel,
                        1,
                        0.065,
                        item["context"],
                        11.5 if layout in ACADEMIC_LAYOUTS else 16,
                        "muted" if layout in ACADEMIC_LAYOUTS else "accent",
                        bold=(layout not in ACADEMIC_LAYOUTS),
                        line_spacing=1.15,
                    )
                    content_y_rel = body_top_rel + 0.072
                else:
                    content_y_rel = body_top_rel + 0.01

                has_takeaway = bool(item.get("takeaway"))
                has_citation = bool(item.get("citation") or footer_text or show_page_num)
                bottom_limit = 0.842 if has_takeaway else (0.93 if has_citation else 0.98)

                if layout == "evidence":
                    if item.get("chart"):
                        add_chart(
                            sl,
                            item["chart"],
                            evidence=False,
                            region_pt=page.box_pt(0, 0.25, 0.54, 0.46),
                            font_name=theme["font"],
                        )
                    else:
                        page.image(directory / item["image"], 0, 0.25, 0.54, 0.46)
                    page.text(0, 0.72, 0.54, 0.09, item["caption"], 12.5, "muted")
                    page.rect(0.58, 0.25, 0.42, 0.56, "tint")
                    page.text(0.60, 0.28, 0.38, 0.10, item["metric_label"], 16, "accent", True)
                    page.text(0.60, 0.40, 0.38, 0.16, item["metric"], 31, "accent", True)
                    page.text(0.60, 0.57, 0.38, 0.22, item["reading"], 16)
                elif layout == "figure":
                    page.image(directory / item["image"], 0, 0.24, 1, 0.48)
                    page.text(0, 0.73, 1, 0.09, item["caption"], 13.5, "muted")
                elif layout == "sequence":
                    rows = item["rows"]
                    if not 1 <= len(rows) <= 4:
                        raise ValueError(f"page {i}: sequence needs 1–4 rows")
                    avail = bottom_limit - content_y_rel - 0.02
                    step = avail / len(rows)
                    for j, (label, body) in enumerate(rows):
                        top = content_y_rel + step * j
                        page.rect(0, top, 1, 0.002, "line")
                        page.text(0, top + 0.01, 0.27, step - 0.02, label, 17, "accent", True)
                        page.text(0.29, top + 0.01, 0.71, step - 0.02, body, 15.5)
                elif layout in ACADEMIC_LAYOUTS:
                    body_box = page.box_pt(0, content_y_rel, 1.0, bottom_limit - content_y_rel - 0.012)
                    render_academic_body(sl, layout, item, body_box, theme, directory)
                else:
                    raise ValueError(f"page {i}: unsupported layout {layout}")

                if has_takeaway:
                    page.rect(0, 0.842, 1, 0.002, "line")
                    page.text(
                        0,
                        0.854,
                        1,
                        0.075,
                        item["takeaway"],
                        12.5 if layout in ACADEMIC_LAYOUTS else 15.5,
                        "accent",
                        True,
                    )
                if item.get("citation") or footer_text:
                    cit = item.get("citation") or footer_text
                    page.text(0, 0.94, 0.86 if show_page_num else 1.0, 0.055, cit, 9.0, "muted")
                if show_page_num and "content_frame_pt" not in spec:
                    page.text(
                        0.88,
                        0.94,
                        0.12,
                        0.055,
                        f"{i:02d} / {total_slides:02d}",
                        9.0,
                        "title",
                        True,
                        align=PP_ALIGN.RIGHT,
                    )

        notes = "\n\n".join(t for t in (item.get("notes", ""), item.get("source", "")) if t)
        if notes:
            sl.notes_slide.notes_text_frame.text = notes
    deck.core_properties.title = slides_spec[0]["title"]
    deck.core_properties.author = spec.get("author", "")
    return deck


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief", type=Path)
    parser.add_argument("output", type=Path)
    from presets import PRESETS, build_preset

    visual = parser.add_mutually_exclusive_group()
    visual.add_argument("--template", type=Path, help="This run's PowerPoint template (.pptx or .potx)")
    visual.add_argument("--preset", choices=PRESETS, help="Use a bundled .potx academic talk preset")
    visual.add_argument(
        "--blank",
        action="store_true",
        help="Clean academic whiteboard mode (now the default when no --template/--preset is given)",
    )
    parser.add_argument(
        "--palette",
        choices=tuple(PALETTES),
        default="ocean",
        help="Built-in academic gradient palette for whiteboard mode (default: ocean)",
    )
    parser.add_argument(
        "--no-ribbon", action="store_true", help="Disable the bottom gradient ribbon in whiteboard mode"
    )
    parser.add_argument(
        "--profile", type=Path, help="Bindings to this template's samples/layouts and body regions"
    )
    parser.add_argument(
        "--overwrite", action="store_true", help="Allow overwriting an existing output file"
    )
    args = parser.parse_args()
    spec = json.loads(args.brief.read_text(encoding="utf-8-sig"))
    if args.profile and not args.template:
        parser.error("--profile needs --template")
    if args.template:
        from template_profile import build, read_profile

        profile = read_profile(args.profile) if args.profile else {}
        deck = build(args.template, profile, spec, args.brief.parent, compose)
    elif args.preset:
        deck = build_preset(args.preset, spec, args.brief.parent)
    else:
        deck = compose(spec, args.brief.parent, palette=args.palette, no_ribbon=args.no_ribbon)
    mode = "wb" if args.overwrite else "xb"
    with args.output.open(mode) as f:
        deck.save(f)
    print(f"Saved {len(deck.slides)} slide(s) to {args.output}")


if __name__ == "__main__":
    main()
