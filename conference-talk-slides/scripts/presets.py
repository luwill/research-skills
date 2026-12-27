"""Fill native PowerPoint layouts supplied with all six academic talk presets."""

import sys
from pathlib import Path
from zipfile import BadZipFile

from PIL import Image
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from research_layouts import (
    add_chart,
    add_pill_pt,
    add_table,
    render_academic_body,
)
from template_profile import box, colors, open_template

DEFAULT_PRESETS = ("tideline", "dusk")
PRESETS = (*DEFAULT_PRESETS, "aperture", "folio", "meridian", "margin")
LAYOUTS = {
    "cover": "演讲封面",
    "section": "章节过渡",
    "evidence": "证据图与关键读数",
    "figure": "整版研究图",
    "sequence": "并列比较与路径",
    "content": "通用正文",
}
RESEARCH_LAYOUTS = {"chart": "数据图表", "table": "研究表格", "process": "研究流程"}
EXTENDED_LAYOUTS = {
    "overview_cards",
    "compare_figures",
    "table_figures",
    "paper_method",
    "paper_results",
}
ALL_LAYOUTS = set(LAYOUTS) | set(RESEARCH_LAYOUTS) | EXTENDED_LAYOUTS

FIELDS = {
    "title": 0,
    "subtitle": 1,
    "context": 2,
    "caption": 4,
    "metric_label": 5,
    "metric": 6,
    "reading": 7,
    "takeaway": 8,
    "citation": 9,
    "text": 10,
}
REQUIRED = {
    "evidence": ("caption", "metric_label", "metric", "reading"),
    "figure": ("image", "caption"),
    "sequence": ("rows",),
    "content": ("text",),
    "chart": ("chart",),
    "table": ("table",),
    "process": ("steps",),
    "overview_cards": ("cards", "image"),
    "compare_figures": ("figures",),
    "table_figures": ("table",),
    "paper_method": ("motivation", "modules", "innovation"),
    "paper_results": ("table", "setup", "pros", "cons", "image"),
}


def _remove_placeholder(slide, idx):
    try:
        ph = slide.placeholders[idx]
    except KeyError:
        return
    parent = ph._element.getparent()
    if parent is not None:
        parent.remove(ph._element)


def _set_placeholder_text(ph, text, size_pt=None):
    ph.text = str(text)
    if size_pt is not None:
        for p in ph.text_frame.paragraphs:
            for r in p.runs:
                r.font.size = Pt(size_pt)


def insert_figure(placeholder, path):
    left, top, width, height = placeholder.left, placeholder.top, placeholder.width, placeholder.height
    with Image.open(path) as source:
        scale = min(width / source.width, height / source.height)
        fitted_width, fitted_height = round(source.width * scale), round(source.height * scale)
    picture = placeholder.insert_picture(str(path))
    picture.crop_left = picture.crop_right = picture.crop_top = picture.crop_bottom = 0
    picture.left, picture.top = left + (width - fitted_width) // 2, top + (height - fitted_height) // 2
    picture.width, picture.height = fitted_width, fitted_height


def fill_rows(slide, rows):
    if not 1 <= len(rows) <= 4 or any(len(row) != 2 for row in rows):
        raise ValueError("sequence needs 1–4 pairs of labels and explanations")
    first = slide.placeholders[20]
    last = slide.placeholders[26]
    top, total = first.top, last.top + last.height - first.top
    height = total // len(rows)
    for i in range(4):
        for j in range(2):
            shape = slide.placeholders[20 + i * 2 + j]
            if i >= len(rows):
                shape._element.getparent().remove(shape._element)
                continue
            left, width = shape.left, shape.width
            shape.left, shape.top = left, top + i * height
            shape.width, shape.height = width, height - Pt(4)
            shape.text = rows[i][j]


def _add_cover_stats(slide, stats, theme, layout):
    """Add compact KPI stat chips cleanly below subtitle on a preset cover without colliding with hero art."""
    sub_box = None
    for ph in slide.placeholders:
        if ph.placeholder_format.idx == 1:
            sub_box = box(ph)
            break
    if sub_box is None:
        return
    sx, sy, sw, sh = sub_box
    top = sy + sh + 16.0
    if top + 64.0 > 522.0:
        top = 448.0
    chips = stats[:3]
    gap = 10.0
    cw = min(155.0, (sw - gap * (len(chips) - 1)) / len(chips))
    ch = 62.0
    # Detect dark cover (e.g. aperture / dusk / meridian have dark covers)
    dark_cover = any(
        "深" in sh.name or "底色" in sh.name for sh in layout.shapes if not sh.is_placeholder
    )
    bg_hex = "1A365D" if dark_cover else "FFFFFF"
    border_hex = theme["accent2"] if dark_cover else theme["line"]
    num_hex = "FFFFFF" if dark_cover else theme["title"]
    lbl_hex = "C8DCF0" if dark_cover else theme["muted"]

    for i, st in enumerate(chips):
        num, desc = (st["value"], st["label"]) if isinstance(st, dict) else (st[0], st[1])
        cx = sx + i * (cw + gap)
        rect = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Pt(cx), Pt(top), Pt(cw), Pt(ch))
        rect.adjustments[0] = 0.08
        rect.fill.solid()
        rect.fill.fore_color.rgb = RGBColor.from_string(bg_hex)
        rect.line.color.rgb = RGBColor.from_string(border_hex)
        rect.line.width = Pt(0.8)
        rect.shadow.inherit = False  # python-pptx adds the empty effect list.
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(cx), Pt(top), Pt(cw), Pt(3.5))
        bar.fill.solid()
        bar.fill.fore_color.rgb = RGBColor.from_string(theme["accent2"] if i % 2 else theme["accent"])
        bar.line.fill.background()
        bar._element.spPr.append(OxmlElement("a:effectLst"))

        tb = slide.shapes.add_textbox(Pt(cx + 8), Pt(top + 8), Pt(cw - 16), Pt(ch - 12))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.auto_size = MSO_AUTO_SIZE.NONE
        p0 = tf.paragraphs[0]
        r0 = p0.add_run()
        r0.text = str(num)
        r0.font.name = theme["font"]
        r0.font.size = Pt(15)
        r0.font.bold = True
        r0.font.color.rgb = RGBColor.from_string(num_hex)
        p1 = tf.add_paragraph()
        p1.space_before = Pt(2)
        r1 = p1.add_run()
        r1.text = str(desc)
        r1.font.name = theme["font"]
        r1.font.size = Pt(8.2)
        r1.font.color.rgb = RGBColor.from_string(lbl_hex)


def _add_slide_number(slide, idx, total, theme):
    tb = slide.shapes.add_textbox(Pt(838), Pt(482), Pt(72), Pt(22))
    tb.name = "Slide Number"
    tf = tb.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Pt(0)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.RIGHT
    r = p.add_run()
    r.text = f"{idx:02d} / {total:02d}"
    r.font.name = theme["font"]
    r.font.size = Pt(8.5)
    r.font.bold = True
    r.font.color.rgb = RGBColor.from_string(theme["muted"])


def load_preset(name, records):
    folder = Path(__file__).resolve().parents[1] / "assets" / "templates"
    for i, item in enumerate(records, 1):
        role = item["layout"]
        if role not in ALL_LAYOUTS:
            raise ValueError(f"Slide {i}: unsupported preset layout {role!r}")
    if name is not None:
        return open_template(folder / (name + ".potx"))
    # Prefer DEFAULT_PRESETS in order; all presets now support all layouts via 通用正文 fallback.
    reasons = []
    for candidate in DEFAULT_PRESETS:
        try:
            deck = open_template(folder / (candidate + ".potx"))
        except (FileNotFoundError, BadZipFile) as error:
            reasons.append(f"{candidate}: {error}")
            continue
        if "通用正文" in {layout.name for layout in deck.slide_layouts}:
            return deck
        reasons.append(f"{candidate}: missing 通用正文 layout")
    raise ValueError("No suitable default template. " + " / ".join(reasons))


def build_preset(name, spec, directory):
    records = spec["slides"]
    if not records:
        raise ValueError("slides must contain at least one page")
    deck = load_preset(name, records)
    layouts = {layout.name: layout for layout in deck.slide_layouts}
    original = list(deck.slides._sldIdLst)
    total = len(records)
    show_page_num = spec.get("show_page_number", True)

    for i, item in enumerate(records, 1):
        role = item["layout"]
        for field in ("title", *REQUIRED.get(role, ())):
            if not item.get(field):
                raise ValueError(f"Slide {i}: {role} needs {field}")
        if role == "paper_method" and not (item.get("image") or item.get("images")):
            raise ValueError(f"Slide {i}: paper_method needs image or images")

        # Determine native layout vs universal 通用正文 composition
        native_name = LAYOUTS.get(role) or RESEARCH_LAYOUTS.get(role)
        use_custom_body = (
            role in EXTENDED_LAYOUTS
            or (native_name not in layouts)
            or (
                role == "table"
                and any(k in item for k in ("col_ratios", "table_font_size", "highlight_row"))
            )
            or (role == "process" and len(item.get("steps", [])) != 3)
            or (role == "content" and isinstance(item.get("text"), list))
        )
        chosen_layout = layouts["通用正文"] if use_custom_body else layouts[native_name]
        slide = deck.slides.add_slide(chosen_layout)
        theme = colors(chosen_layout, "light")
        theme.update(spec.get("theme", {}))

        # Fill header/footer/text placeholders & remove unused optional placeholders cleanly
        filled_indices = set()
        custom_body_skip = {"text", "caption", "metric_label", "metric", "reading"}
        for key, index in FIELDS.items():
            if use_custom_body and key in custom_body_skip:
                continue
            if item.get(key):
                try:
                    placeholder = slide.placeholders[index]
                except KeyError as exc:
                    raise ValueError(f"Slide {i}: field {key!r} is unavailable in {role}") from exc
                if key == "title" and role in EXTENDED_LAYOUTS and len(str(item[key])) > 24:
                    _set_placeholder_text(placeholder, item[key], size_pt=21)
                elif (
                    key == "context"
                    and role in EXTENDED_LAYOUTS
                    or key == "takeaway"
                    and role in EXTENDED_LAYOUTS
                ):
                    _set_placeholder_text(placeholder, item[key], size_pt=10.5)
                elif key == "citation":
                    _set_placeholder_text(placeholder, item[key], size_pt=8.5)
                else:
                    placeholder.text = str(item[key])
                filled_indices.add(index)

        # Clean up unused optional placeholders (prevents "单击此处添加文本" residue!)
        optional_indices = (1, 2, 4, 8, 9)
        for opt_idx in optional_indices:
            if opt_idx not in filled_indices:
                _remove_placeholder(slide, opt_idx)

        # Optional top category tag & right venue badge pills on body slides (placed cleanly above title)
        if role not in ("cover", "section"):
            if item.get("tag"):
                eff = sum(1.12 if ord(ch) > 127 else 0.6 for ch in item["tag"])
                pw = max(78.0, eff * 7.8 + 20.0)
                add_pill_pt(
                    slide,
                    50.0,
                    9.5,
                    pw,
                    16.5,
                    item["tag"],
                    theme["accent"],
                    "FFFFFF",
                    theme["font"],
                    7.5,
                )
            if item.get("badge"):
                eff = sum(1.1 if ord(ch) > 127 else 0.6 for ch in item["badge"])
                bw = max(90.0, eff * 7.5 + 18.0)
                # Keep clear of top-right corner arcs (which sit around x=800..915)
                badge_x = min(785.0 - bw, 908.0 - bw)
                add_pill_pt(
                    slide,
                    badge_x,
                    9.5,
                    bw,
                    16.5,
                    item["badge"],
                    theme["tint"],
                    theme["title"],
                    theme["font"],
                    7.4,
                )

        if role == "cover":
            if item.get("stats"):
                _add_cover_stats(slide, item["stats"], theme, chosen_layout)
        elif use_custom_body:
            body_ph = slide.placeholders[10]
            bx, by, bw, bh = box(body_ph)
            _remove_placeholder(slide, 10)
            # If context wasn't supplied, reclaim a bit of top space cleanly
            if not item.get("context"):
                delta = 26.0
                by = max(96.0, by - delta)
                bh += delta
            # Always keep body comfortably above template's built-in 结论分隔线 (y=431 pt)
            max_bottom = 426.0
            if by + bh > max_bottom:
                bh = max_bottom - by
            else:
                bh = max(bh, max_bottom - by)
            render_academic_body(slide, role, item, (bx, by, bw, bh), theme, directory)
        else:
            if role == "evidence" and bool(item.get("chart")) == bool(item.get("image")):
                raise ValueError(f"Slide {i}: evidence needs exactly one image or chart")
            if role in ("evidence", "figure") and item.get("image"):
                insert_figure(slide.placeholders[3], directory / item["image"])
            if role == "chart" or (role == "evidence" and item.get("chart")):
                add_chart(slide, item["chart"], evidence=(role == "evidence"), font_name=theme["font"])
            elif role == "table":
                add_table(
                    slide.placeholders[31],
                    item["table"],
                    col_ratios=item.get("col_ratios"),
                    font_size=item.get("table_font_size"),
                    highlight_row=item.get("highlight_row"),
                    theme=theme,
                )
            elif role == "process":
                steps = item["steps"]
                if len(steps) != 3 or any(len(step) != 2 for step in steps):
                    raise ValueError("process needs three pairs of labels and explanations")
                for j, (label, description) in enumerate(steps):
                    slide.placeholders[40 + 2 * j].text = label
                    slide.placeholders[41 + 2 * j].text = description
            elif role == "sequence":
                fill_rows(slide, item["rows"])

        if show_page_num and role not in ("cover", "section"):
            _add_slide_number(slide, i, total, theme)

        notes = "\n\n".join(value for value in (item.get("notes"), item.get("source")) if value)
        if notes:
            slide.notes_slide.notes_text_frame.text = notes

    for slide_id in original:
        deck.part.drop_rel(slide_id.rId)
        deck.slides._sldIdLst.remove(slide_id)
    deck.core_properties.title = records[0]["title"]
    deck.core_properties.author = spec.get("author", "")
    return deck
