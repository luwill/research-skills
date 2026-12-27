"""Editable charts, tables, and rich academic slide layouts for conference-talk-slides."""

from math import isfinite
from pathlib import Path

from PIL import Image
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.dml import MSO_THEME_COLOR as Color
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt


def default_cjk_font():
    return "Microsoft YaHei"


def _set_run_font(run, font_name, size_pt, bold=False, color_hex=None):
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    if color_hex:
        run.font.color.rgb = RGBColor.from_string(color_hex)
    rpr = run._r.get_or_add_rPr()
    for existing in rpr.findall("{http://schemas.openxmlformats.org/drawingml/2006/main}ea"):
        rpr.remove(existing)
    ea = OxmlElement("a:ea")
    ea.set("typeface", font_name)
    rpr.append(ea)


def _blend_hex(hex_a, hex_b, weight_a=0.14):
    a = [int(hex_a[i : i + 2], 16) for i in (0, 2, 4)]
    b = [int(hex_b[i : i + 2], 16) for i in (0, 2, 4)]
    out = [round(x * weight_a + y * (1 - weight_a)) for x, y in zip(a, b)]
    return "".join(f"{v:02X}" for v in out)


def _add_rect_pt(slide, x, y, w, h, fill_hex, border_hex=None, border_pt=0.75, rounded=False):
    st = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(st, Pt(x), Pt(y), Pt(w), Pt(h))
    if rounded:
        sh.adjustments[0] = 0.04
    sh.fill.solid()
    sh.fill.fore_color.rgb = RGBColor.from_string(fill_hex)
    if border_hex:
        sh.line.color.rgb = RGBColor.from_string(border_hex)
        sh.line.width = Pt(border_pt)
    else:
        sh.line.fill.background()
    sh.shadow.inherit = False  # python-pptx adds the empty effect list.
    return sh


def add_gradient_bar_pt(slide, x, y, w, h, stops_hex, angle_deg=0):
    """Draw a full native OOXML linear gradient bar (<a:gradFill>) with no outline."""
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(x), Pt(y), Pt(w), Pt(h))
    sh.line.fill.background()
    sh.shadow.inherit = False
    spPr = sh._element.spPr
    ns_a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    for tag in ("solidFill", "gradFill", "noFill", "effectLst"):
        for old in spPr.findall(ns_a + tag):
            spPr.remove(old)
    grad = OxmlElement("a:gradFill")
    grad.set("flip", "none")
    grad.set("rotWithShape", "1")
    gs_lst = OxmlElement("a:gsLst")
    n = max(2, len(stops_hex))
    for idx, hx in enumerate(stops_hex):
        gs = OxmlElement("a:gs")
        gs.set("pos", str(round(idx * 100000 / (n - 1))))
        clr = OxmlElement("a:srgbClr")
        clr.set("val", hx.lstrip("#").upper())
        gs.append(clr)
        gs_lst.append(gs)
    grad.append(gs_lst)
    lin = OxmlElement("a:lin")
    lin.set("ang", str(int(angle_deg * 60000)))
    lin.set("scaled", "1")
    grad.append(lin)
    # Insert right after prstGeom so OOXML schema order is valid for PowerPoint & Keynote
    geom = spPr.find(ns_a + "prstGeom")
    if geom is not None:
        geom.addnext(grad)
    else:
        spPr.append(grad)
    spPr.append(OxmlElement("a:effectLst"))
    return sh


def _add_textbox_pt(
    slide,
    x,
    y,
    w,
    h,
    text,
    font_name,
    size_pt,
    color_hex,
    bold=False,
    align=PP_ALIGN.LEFT,
    line_spacing=1.18,
    valign=MSO_ANCHOR.TOP,
    name=None,
):
    tb = slide.shapes.add_textbox(Pt(x), Pt(y), Pt(w), Pt(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.vertical_anchor = valign
    tf.margin_left = tf.margin_right = Pt(2)
    tf.margin_top = tf.margin_bottom = Pt(1)
    lines = str(text).splitlines() or [""]
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        p.space_before = Pt(0)
        p.space_after = Pt(1.5 if idx < len(lines) - 1 else 0)
        r = p.add_run()
        r.text = line
        _set_run_font(r, font_name, size_pt, bold=bold, color_hex=color_hex)
    return tb


def _add_bullets_pt(
    slide, x, y, w, h, items, theme, size_pt=9.2, space_after=3.5, line_spacing=1.18, bullet_hex=None
):
    tb = slide.shapes.add_textbox(Pt(x), Pt(y), Pt(w), Pt(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = Pt(2)
    tf.margin_top = tf.margin_bottom = Pt(1)
    font = theme["font"]
    bhex = bullet_hex or theme["accent"]
    for idx, item in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.line_spacing = line_spacing
        p.space_before = Pt(0)
        p.space_after = Pt(space_after if idx < len(items) - 1 else 0)
        if isinstance(item, (list, tuple)) and len(item) == 2:
            prefix, body = str(item[0]), str(item[1])
            r0 = p.add_run()
            r0.text = "▪ "
            _set_run_font(r0, font, size_pt, bold=True, color_hex=bhex)
            r1 = p.add_run()
            r1.text = prefix
            _set_run_font(r1, font, size_pt, bold=True, color_hex=theme["title"])
            r2 = p.add_run()
            r2.text = body
            _set_run_font(r2, font, size_pt, bold=False, color_hex=theme["ink"])
        else:
            r0 = p.add_run()
            r0.text = "▪ " + str(item)
            _set_run_font(r0, font, size_pt, bold=False, color_hex=theme["ink"])
    return tb


def _add_card_pt(slide, x, y, w, h, title, theme, accent_hex=None, bg_hex="FFFFFF", title_pt=10.5):
    acc = accent_hex or theme["accent"]
    _add_rect_pt(slide, x, y, w, h, bg_hex, border_hex=theme["line"], border_pt=0.75, rounded=True)
    if title:
        _add_rect_pt(slide, x + 8, y + 8, 3.5, title_pt + 3.5, acc)
        _add_textbox_pt(
            slide,
            x + 15,
            y + 6,
            w - 22,
            title_pt + 8,
            title,
            theme["font"],
            title_pt,
            theme["title"],
            bold=True,
            line_spacing=1.1,
        )


def _add_figure_card_pt(slide, x, y, w, h, img_path, caption, theme, border_hex=None):
    _add_rect_pt(
        slide, x, y, w, h, "FFFFFF", border_hex=border_hex or theme["line"], border_pt=0.75, rounded=True
    )
    p = Path(img_path)
    with Image.open(p) as im:
        iw, ih = im.size
    aspect = iw / ih
    pad_x = 7.0
    pad_top = 6.0
    cap_h = 24.0 if caption else 4.0
    avail_w = max(10.0, w - 2 * pad_x)
    avail_h = max(10.0, h - pad_top - cap_h - 4.0)
    if avail_w / avail_h > aspect:
        draw_h = avail_h
        draw_w = draw_h * aspect
    else:
        draw_w = avail_w
        draw_h = draw_w / aspect
    ix = x + (w - draw_w) / 2
    iy = y + pad_top + (avail_h - draw_h) / 2
    slide.shapes.add_picture(str(p), Pt(ix), Pt(iy), Pt(draw_w), Pt(draw_h))
    if caption:
        _add_textbox_pt(
            slide,
            x + 6,
            y + h - cap_h - 1,
            w - 12,
            cap_h,
            caption,
            theme["font"],
            7.8,
            theme["muted"],
            align=PP_ALIGN.CENTER,
            line_spacing=1.12,
            valign=MSO_ANCHOR.MIDDLE,
        )


def add_pill_pt(slide, x, y, w, h, text, bg_hex, text_hex="FFFFFF", font_name=None, font_size=8.2):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Pt(x), Pt(y), Pt(w), Pt(h))
    sh.adjustments[0] = 0.45
    sh.fill.solid()
    sh.fill.fore_color.rgb = RGBColor.from_string(bg_hex)
    sh.line.fill.background()
    sh.shadow.inherit = False  # python-pptx adds the empty effect list.
    tf = sh.text_frame
    tf.word_wrap = False
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Pt(5)
    tf.margin_top = tf.margin_bottom = Pt(1)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = text
    _set_run_font(r, font_name or default_cjk_font(), font_size, bold=True, color_hex=text_hex)
    return sh


def add_chart(slide, data, evidence=False, region_pt=None, font_name=None):
    categories, series = data["categories"], data["series"]
    if not categories or not series:
        raise ValueError("A chart needs categories and at least one data series")
    values = CategoryChartData()
    values.categories = categories
    value_format = data.get("number_format", "General")
    for name, points in series:
        if len(points) != len(categories) or not all(isfinite(v) for v in points):
            raise ValueError("Each chart series needs one finite number per category")
        values.add_series(name, points, number_format=value_format)

    types = {
        "column": XL_CHART_TYPE.COLUMN_CLUSTERED,
        "bar": XL_CHART_TYPE.BAR_CLUSTERED,
        "line": XL_CHART_TYPE.LINE_MARKERS,
    }
    kind = data.get("type", "column")
    if kind not in types:
        raise ValueError("chart.type must be column, bar, or line")
    if region_pt is not None:
        rx, ry, rw, rh = region_pt
        graphic = slide.shapes.add_chart(types[kind], Pt(rx), Pt(ry), Pt(rw), Pt(rh), values)
    elif evidence:
        frame = slide.placeholders[3]
        region = (frame.left, frame.top, frame.width, frame.height)
        frame._element.getparent().remove(frame._element)
        graphic = slide.shapes.add_chart(types[kind], *region, values)
    else:
        graphic = slide.placeholders[30].insert_chart(types[kind], values)

    chart = graphic.chart
    chart.has_title = False
    chart.has_legend = len(series) > 1
    chart.font.name = font_name or default_cjk_font()
    chart.font.size = Pt(11.5)
    chart.font.color.theme_color = Color.DARK_1
    if chart.has_legend:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
    plot = chart.plots[0]
    if kind in ("column", "bar"):
        plot.gap_width = 85
        if all(v >= 0 for _, points in series for v in points):
            chart.value_axis.minimum_scale = 0
        plot.has_data_labels = True
        plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
        plot.data_labels.font.size = Pt(10.5)
        plot.data_labels.font.color.theme_color = Color.DARK_1
        plot.data_labels.number_format = value_format
    chart.value_axis.tick_labels.number_format = value_format
    chart.value_axis.has_major_gridlines = True
    chart.value_axis.major_gridlines.format.line.color.theme_color = Color.LIGHT_2
    palette = (
        Color.ACCENT_1,
        Color.ACCENT_2,
        Color.ACCENT_3,
        Color.ACCENT_4,
        Color.ACCENT_5,
        Color.ACCENT_6,
    )
    for i, s in enumerate(chart.series):
        color = palette[i % len(palette)]
        if kind in ("column", "bar"):
            s.format.fill.solid()
            s.format.fill.fore_color.theme_color = color
            s.format.line.fill.background()
        else:
            s.format.line.color.theme_color = color
            s.format.line.width = Pt(2)


def add_table(
    target, rows, region_pt=None, col_ratios=None, font_size=None, highlight_row=None, theme=None
):
    """Create a styled native PowerPoint table on either a placeholder or a slide region."""
    if not rows or not rows[0] or any(len(r) != len(rows[0]) for r in rows):
        raise ValueError("table must be a rectangular matrix with a header row")
    nrows, ncols = len(rows), len(rows[0])
    if region_pt is not None:
        rx, ry, rw, rh = region_pt
        tshape = target.shapes.add_table(nrows, ncols, Pt(rx), Pt(ry), Pt(rw), Pt(rh))
        table = tshape.table
        total_w = Pt(rw)
        total_h = Pt(rh)
    else:
        total_w = target.width
        total_h = target.height
        table = target.insert_table(nrows, ncols).table

    table.first_row = True
    if col_ratios and len(col_ratios) == ncols:
        rsum = sum(col_ratios)
        for j, cr in enumerate(col_ratios):
            table.columns[j].width = int(total_w * cr / rsum)
    else:
        for j in range(ncols):
            table.columns[j].width = int(total_w / ncols)

    # Smart auto font-size for dense academic tables
    if font_size is None:
        if nrows <= 4 and ncols <= 4:
            font_size = 13.0
        elif nrows <= 6 and ncols <= 6:
            font_size = 9.5
        else:
            font_size = 8.2

    hl_idx = None
    if highlight_row is not None:
        hl_idx = highlight_row if highlight_row >= 0 else (nrows + highlight_row)

    font_name = (theme or {}).get("font") or default_cjk_font()
    use_rgb = theme is not None
    header_hex = (theme or {}).get("title", "0F2C59")
    tint_hex = (theme or {}).get("tint", "F1F5F9")
    accent_hex = (theme or {}).get("accent", "145B7A")
    hl_hex = _blend_hex(accent_hex, "FFFFFF", 0.16)
    ink_hex = (theme or {}).get("ink", "1F2D3D")

    row_h = max(int(Pt(font_size + 3.5)), int(total_h / nrows))
    if row_h * nrows > total_h:
        row_h = max(int(Pt(10)), int(total_h / nrows))
    for i, row in enumerate(rows):
        table.rows[i].height = row_h
        is_hdr = i == 0
        is_hl = hl_idx is not None and i == hl_idx and not is_hdr
        for j, value in enumerate(row):
            cell = table.cell(i, j)
            cell.text = str(value)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = cell.margin_right = Pt(5 if ncols >= 5 else 8)
            cell.margin_top = cell.margin_bottom = Pt(2)
            cell.fill.solid()
            if use_rgb:
                if is_hdr:
                    cell.fill.fore_color.rgb = RGBColor.from_string(header_hex)
                elif is_hl:
                    cell.fill.fore_color.rgb = RGBColor.from_string(hl_hex)
                elif i % 2 == 0:
                    cell.fill.fore_color.rgb = RGBColor.from_string(tint_hex)
                else:
                    cell.fill.fore_color.rgb = RGBColor.from_string("FFFFFF")
            else:
                if is_hdr:
                    cell.fill.fore_color.theme_color = Color.ACCENT_1
                elif i % 2:
                    cell.fill.fore_color.theme_color = Color.LIGHT_2
                else:
                    cell.fill.fore_color.theme_color = Color.LIGHT_1
            for paragraph in cell.text_frame.paragraphs:
                paragraph.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
                paragraph.line_spacing = 1.1
                for run in paragraph.runs:
                    if use_rgb:
                        txt_hex = "FFFFFF" if is_hdr else (header_hex if (is_hl or j == 0) else ink_hex)
                        _set_run_font(
                            run,
                            font_name,
                            font_size,
                            bold=(is_hdr or is_hl or j == 0),
                            color_hex=txt_hex,
                        )
                    else:
                        run.font.name = font_name
                        run.font.size = Pt(font_size)
                        run.font.bold = is_hdr or is_hl
                        run.font.color.theme_color = Color.LIGHT_1 if is_hdr else Color.DARK_1
    return table


def render_academic_body(slide, layout, item, body_box_pt, theme, directory):
    """Render high-density native academic layouts inside body_box_pt=(x, y, w, h)."""
    bx, by, bw, bh = body_box_pt
    f_boost = 0.8 if bh >= 315.0 else 0.0
    font = theme["font"]
    acc = theme["accent"]
    acc2 = theme.get("accent2", "0E7C7B")
    title_hex = theme["title"]
    ink_hex = theme["ink"]
    line_hex = theme["line"]
    soft_acc = _blend_hex(acc, "FFFFFF", 0.08)
    soft_warn = "FDF7EC"
    warn_hex = "9A5B13"
    soft_ok = "EDF7F7"
    ok_hex = "0D7A7A"

    if layout == "content":
        text = item["text"]
        if isinstance(text, list):
            _add_bullets_pt(
                slide,
                bx,
                by + 4,
                bw,
                bh - 8,
                text,
                theme,
                size_pt=13.5,
                space_after=8,
                line_spacing=1.25,
            )
        else:
            _add_textbox_pt(
                slide, bx, by + 4, bw, bh - 8, str(text), font, 14.0, ink_hex, line_spacing=1.28
            )
        return

    if layout == "chart":
        add_chart(
            slide, item["chart"], evidence=False, region_pt=(bx, by + 4, bw, bh - 8), font_name=font
        )
        return

    if layout == "table":
        add_table(
            slide,
            item["table"],
            region_pt=(bx, by + 4, bw, bh - 8),
            col_ratios=item.get("col_ratios"),
            font_size=item.get("table_font_size"),
            highlight_row=item.get("highlight_row"),
            theme=theme,
        )
        return

    if layout == "process":
        steps = item["steps"]
        if not 2 <= len(steps) <= 4 or any(len(s) != 2 for s in steps):
            raise ValueError("process needs 2–4 pairs of [label, description]")
        n = len(steps)
        gap = 14.0
        cw = (bw - gap * (n - 1)) / n
        for i, (label, desc) in enumerate(steps):
            cx = bx + i * (cw + gap)
            bar_col = acc if i % 2 == 0 else acc2
            _add_rect_pt(
                slide,
                cx,
                by + 10,
                cw,
                bh - 20,
                "FFFFFF",
                border_hex=line_hex,
                border_pt=0.8,
                rounded=True,
            )
            _add_rect_pt(slide, cx, by + 10, cw, 5.0, bar_col)
            add_pill_pt(slide, cx + 12, by + 26, 36, 18, f"0{i + 1}", bar_col, "FFFFFF", font, 8.5)
            _add_textbox_pt(
                slide, cx + 12, by + 52, cw - 24, 30, label, font, 13.0, title_hex, bold=True
            )
            _add_textbox_pt(
                slide, cx + 12, by + 88, cw - 24, bh - 118, desc, font, 10.5, ink_hex, line_spacing=1.28
            )
        return

    if layout == "overview_cards":
        # Left 2x2 cards + optional bottom roadmap; Right hero figure/chart
        left_w = bw * 0.505
        gap = 14.0
        right_x = bx + left_w + gap
        right_w = bw - left_w - gap
        cards = item.get("cards", [])
        has_roadmap = bool(item.get("roadmap_items"))
        cards_h = bh * (0.58 if has_roadmap else 1.0)
        cg = 9.0
        cols = 2 if len(cards) >= 3 else max(1, len(cards))
        rows_cnt = (len(cards) + cols - 1) // cols if cards else 1
        cw = (left_w - cg * (cols - 1)) / cols
        ch = (cards_h - cg * (rows_cnt - 1)) / rows_cnt
        pal = [acc, title_hex, ok_hex, acc2]
        for i, card in enumerate(cards):
            r, c = divmod(i, cols)
            cx = bx + c * (cw + cg)
            cy = by + r * (ch + cg)
            c_acc = pal[i % len(pal)]
            c_bg = _blend_hex(c_acc, "FFFFFF", 0.08)
            _add_rect_pt(slide, cx, cy, cw, ch, c_bg, border_hex=line_hex, border_pt=0.7, rounded=True)
            _add_rect_pt(slide, cx, cy, 4.5, ch, c_acc)
            ctitle = card["title"] if isinstance(card, dict) else card[0]
            cbody = card["body"] if isinstance(card, dict) else card[1]
            _add_textbox_pt(
                slide,
                cx + 10,
                cy + 6,
                cw - 15,
                20,
                ctitle,
                font,
                9.6,
                title_hex,
                bold=True,
                line_spacing=1.1,
            )
            _add_textbox_pt(
                slide, cx + 10, cy + 27, cw - 15, ch - 31, cbody, font, 8.2, ink_hex, line_spacing=1.18
            )
        if has_roadmap:
            ry = by + cards_h + 8.0
            rh = bh - cards_h - 8.0
            _add_card_pt(
                slide,
                bx,
                ry,
                left_w,
                rh,
                item.get("roadmap_title", "精读导航"),
                theme,
                accent_hex=title_hex,
                title_pt=9.8,
            )
            ritems = item["roadmap_items"]
            if len(ritems) >= 6:
                mid = (len(ritems) + 1) // 2
                col_w = (left_w - 22) / 2
                _add_bullets_pt(
                    slide,
                    bx + 9,
                    ry + 25,
                    col_w,
                    rh - 29,
                    ritems[:mid],
                    theme,
                    size_pt=8.0,
                    space_after=2.5,
                    line_spacing=1.18,
                    bullet_hex=acc,
                )
                _add_bullets_pt(
                    slide,
                    bx + 13 + col_w,
                    ry + 25,
                    col_w,
                    rh - 29,
                    ritems[mid:],
                    theme,
                    size_pt=8.0,
                    space_after=2.5,
                    line_spacing=1.18,
                    bullet_hex=acc2,
                )
            else:
                _add_bullets_pt(
                    slide,
                    bx + 10,
                    ry + 25,
                    left_w - 18,
                    rh - 29,
                    ritems,
                    theme,
                    size_pt=8.4,
                    space_after=2.5,
                    line_spacing=1.18,
                    bullet_hex=acc,
                )
        _add_figure_card_pt(
            slide, right_x, by, right_w, bh, directory / item["image"], item.get("caption", ""), theme
        )
        return

    if layout == "compare_figures":
        cards = item.get("cards", [])
        figures = item["figures"]
        if not 1 <= len(figures) <= 3:
            raise ValueError("compare_figures needs 1–3 figure entries")
        top_h = 0.0
        if cards:
            top_h = bh * 0.34
            cg = 10.0
            cw = (bw - cg * (len(cards) - 1)) / len(cards)
            pal = [acc, title_hex, ok_hex]
            for i, card in enumerate(cards):
                cx = bx + i * (cw + cg)
                _add_card_pt(
                    slide,
                    cx,
                    by,
                    cw,
                    top_h,
                    card["title"],
                    theme,
                    accent_hex=pal[i % len(pal)],
                    title_pt=9.8,
                )
                body = card["body"]
                if isinstance(body, list):
                    _add_bullets_pt(
                        slide,
                        cx + 10,
                        by + 25,
                        cw - 18,
                        top_h - 28,
                        body,
                        theme,
                        size_pt=8.2,
                        space_after=2.5,
                        line_spacing=1.14,
                        bullet_hex=pal[i % len(pal)],
                    )
                else:
                    _add_textbox_pt(
                        slide,
                        cx + 10,
                        by + 25,
                        cw - 18,
                        top_h - 28,
                        str(body),
                        font,
                        8.4,
                        ink_hex,
                        line_spacing=1.18,
                    )
        fy = by + (top_h + 9.0 if cards else 0.0)
        fh = bh - (top_h + 9.0 if cards else 0.0)
        fg = 12.0
        ratios = item.get("figure_ratios") or [1.0] * len(figures)
        rsum = sum(ratios)
        cur_x = bx
        for i, fig in enumerate(figures):
            fw = (bw - fg * (len(figures) - 1)) * ratios[i] / rsum
            _add_figure_card_pt(
                slide, cur_x, fy, fw, fh, directory / fig["image"], fig.get("caption", ""), theme
            )
            cur_x += fw + fg
        return

    if layout == "table_figures":
        has_figs = bool(item.get("figures"))
        has_cards = bool(item.get("cards"))
        tbl_ratio = item.get("table_height_ratio", 0.48 if has_figs else (0.64 if has_cards else 1.0))
        tbl_h = bh * tbl_ratio
        add_table(
            slide,
            item["table"],
            region_pt=(bx, by, bw, tbl_h),
            col_ratios=item.get("col_ratios"),
            font_size=item.get("table_font_size"),
            highlight_row=item.get("highlight_row"),
            theme=theme,
        )
        bot_y = by + tbl_h + 9.0
        bot_h = bh - tbl_h - 9.0
        if has_figs:
            figs = item["figures"]
            ratios = item.get("figure_ratios") or [1.0] * len(figs)
            rsum = sum(ratios)
            fg = 12.0
            cur_x = bx
            for i, fig in enumerate(figs):
                fw = (bw - fg * (len(figs) - 1)) * ratios[i] / rsum
                _add_figure_card_pt(
                    slide,
                    cur_x,
                    bot_y,
                    fw,
                    bot_h,
                    directory / fig["image"],
                    fig.get("caption", ""),
                    theme,
                )
                cur_x += fw + fg
        elif has_cards:
            cards = item["cards"]
            cg = 10.0
            cw = (bw - cg * (len(cards) - 1)) / len(cards)
            pal = [ok_hex, acc, title_hex, "2E6F95"]
            for i, card in enumerate(cards):
                cx = bx + i * (cw + cg)
                c_acc = pal[i % len(pal)]
                c_bg = _blend_hex(c_acc, "FFFFFF", 0.07)
                _add_rect_pt(
                    slide, cx, bot_y, cw, bot_h, c_bg, border_hex=line_hex, border_pt=0.7, rounded=True
                )
                _add_rect_pt(slide, cx, bot_y, cw, 4.0, c_acc)
                _add_textbox_pt(
                    slide,
                    cx + 9,
                    bot_y + 9,
                    cw - 18,
                    20,
                    card["title"],
                    font,
                    9.2 + f_boost * 0.4,
                    title_hex,
                    bold=True,
                    line_spacing=1.12,
                )
                _add_textbox_pt(
                    slide,
                    cx + 9,
                    bot_y + 30,
                    cw - 18,
                    bot_h - 35,
                    card["body"],
                    font,
                    8.2 + f_boost * 0.4,
                    ink_hex,
                    line_spacing=1.2,
                )
        return

    if layout == "paper_method":
        # Lean text column (37.5%) + large commanding architecture figure (61%)
        left_w = bw * 0.375
        gap = 13.0
        right_x = bx + left_w + gap
        right_w = bw - left_w - gap

        h1 = bh * 0.255
        h2 = bh * 0.515
        h3 = bh - h1 - h2 - 16.0

        _add_card_pt(
            slide,
            bx,
            by,
            left_w,
            h1,
            "① 痛点与动机",
            theme,
            accent_hex=acc,
            title_pt=10.2 + f_boost * 0.5,
        )
        _add_bullets_pt(
            slide,
            bx + 10,
            by + 26,
            left_w - 18,
            h1 - 30,
            item["motivation"],
            theme,
            size_pt=9.0 + f_boost * 0.7,
            space_after=3.5,
            line_spacing=1.22,
            bullet_hex=acc,
        )

        y2 = by + h1 + 8.0
        _add_card_pt(
            slide,
            bx,
            y2,
            left_w,
            h2,
            "② 核心模块",
            theme,
            accent_hex=title_hex,
            title_pt=10.2 + f_boost * 0.5,
        )
        _add_bullets_pt(
            slide,
            bx + 10,
            y2 + 26,
            left_w - 18,
            h2 - 30,
            item["modules"],
            theme,
            size_pt=9.0 + f_boost * 0.7,
            space_after=4.5,
            line_spacing=1.22,
            bullet_hex=title_hex,
        )

        y3 = y2 + h2 + 8.0
        _add_rect_pt(slide, bx, y3, left_w, h3, soft_acc, border_hex=acc, border_pt=0.7, rounded=True)
        _add_rect_pt(slide, bx, y3, 4.5, h3, acc2)
        _add_textbox_pt(
            slide,
            bx + 12,
            y3 + 6,
            left_w - 18,
            18,
            "③ 关键创新",
            font,
            9.6 + f_boost * 0.5,
            title_hex,
            bold=True,
        )
        _add_textbox_pt(
            slide,
            bx + 12,
            y3 + 25,
            left_w - 18,
            h3 - 29,
            item["innovation"],
            font,
            8.9 + f_boost * 0.6,
            ink_hex,
            line_spacing=1.22,
        )

        imgs = item.get("images") or [{"image": item["image"], "caption": item.get("caption", "")}]
        if len(imgs) == 1:
            _add_figure_card_pt(
                slide,
                right_x,
                by,
                right_w,
                bh,
                directory / imgs[0]["image"],
                imgs[0].get("caption", ""),
                theme,
            )
        else:
            fh1 = bh * 0.37
            fh2 = bh - fh1 - 8.0
            _add_figure_card_pt(
                slide,
                right_x,
                by,
                right_w,
                fh1,
                directory / imgs[0]["image"],
                imgs[0].get("caption", ""),
                theme,
            )
            _add_figure_card_pt(
                slide,
                right_x,
                by + fh1 + 8.0,
                right_w,
                fh2,
                directory / imgs[1]["image"],
                imgs[1].get("caption", ""),
                theme,
            )
        return

    if layout == "paper_results":
        img_path = directory / item["image"]
        with Image.open(img_path) as im:
            vaspect = im.width / im.height
        mode = item.get("layout_mode", "auto")
        if mode == "auto":
            mode = "stack" if vaspect >= 1.85 else "side"

        if mode == "stack":
            top_h = bh * 0.455
            bot_y = by + top_h + 9.0
            bot_h = bh - top_h - 9.0
            tl_w = bw * 0.575
            tr_x = bx + tl_w + 11.0
            tr_w = bw - tl_w - 11.0

            _add_card_pt(
                slide,
                bx,
                by,
                tl_w,
                top_h,
                item.get("table_title", "定量对比"),
                theme,
                accent_hex=acc,
                title_pt=9.8 + f_boost * 0.5,
            )
            add_table(
                slide,
                item["table"],
                region_pt=(bx + 8, by + 25, tl_w - 16, top_h - 31),
                col_ratios=item.get("col_ratios"),
                font_size=item.get("table_font_size", 8.2 + f_boost * 0.5),
                highlight_row=item.get("highlight_row", -1),
                theme=theme,
            )

            setup_h = top_h * 0.37
            _add_card_pt(
                slide,
                tr_x,
                by,
                tr_w,
                setup_h,
                "实验设置",
                theme,
                accent_hex=title_hex,
                title_pt=9.6 + f_boost * 0.4,
            )
            _add_textbox_pt(
                slide,
                tr_x + 9,
                by + 23,
                tr_w - 16,
                setup_h - 26,
                item["setup"],
                font,
                8.4 + f_boost * 0.6,
                ink_hex,
                line_spacing=1.18,
            )

            pc_y = by + setup_h + 7.0
            pc_h = top_h - setup_h - 7.0
            pc_w = (tr_w - 8.0) / 2
            _add_rect_pt(
                slide, tr_x, pc_y, pc_w, pc_h, soft_ok, border_hex=ok_hex, border_pt=0.6, rounded=True
            )
            _add_textbox_pt(
                slide,
                tr_x + 8,
                pc_y + 5,
                pc_w - 14,
                16,
                "优势",
                font,
                8.9 + f_boost * 0.5,
                ok_hex,
                bold=True,
            )
            _add_textbox_pt(
                slide,
                tr_x + 8,
                pc_y + 22,
                pc_w - 14,
                pc_h - 25,
                item["pros"],
                font,
                8.3 + f_boost * 0.5,
                ink_hex,
                line_spacing=1.2,
            )

            _add_rect_pt(
                slide,
                tr_x + pc_w + 8.0,
                pc_y,
                pc_w,
                pc_h,
                soft_warn,
                border_hex=warn_hex,
                border_pt=0.6,
                rounded=True,
            )
            _add_textbox_pt(
                slide,
                tr_x + pc_w + 16.0,
                pc_y + 5,
                pc_w - 14,
                16,
                "局限",
                font,
                8.9 + f_boost * 0.5,
                warn_hex,
                bold=True,
            )
            _add_textbox_pt(
                slide,
                tr_x + pc_w + 16.0,
                pc_y + 22,
                pc_w - 14,
                pc_h - 25,
                item["cons"],
                font,
                8.3 + f_boost * 0.5,
                ink_hex,
                line_spacing=1.2,
            )

            _add_figure_card_pt(slide, bx, bot_y, bw, bot_h, img_path, item.get("caption", ""), theme)
        else:
            left_w = bw * 0.475
            gap = 12.0
            right_x = bx + left_w + gap
            right_w = bw - left_w - gap

            th = bh * 0.48
            sh = bh * 0.18
            ph = bh - th - sh - 14.0

            _add_card_pt(
                slide,
                bx,
                by,
                left_w,
                th,
                item.get("table_title", "定量对比"),
                theme,
                accent_hex=acc,
                title_pt=9.8 + f_boost * 0.5,
            )
            add_table(
                slide,
                item["table"],
                region_pt=(bx + 8, by + 25, left_w - 16, th - 31),
                col_ratios=item.get("col_ratios"),
                font_size=item.get("table_font_size", 8.0 + f_boost * 0.5),
                highlight_row=item.get("highlight_row", -1),
                theme=theme,
            )

            sy = by + th + 7.0
            _add_card_pt(
                slide,
                bx,
                sy,
                left_w,
                sh,
                "实验设置",
                theme,
                accent_hex=title_hex,
                title_pt=9.6 + f_boost * 0.4,
            )
            _add_textbox_pt(
                slide,
                bx + 9,
                sy + 23,
                left_w - 16,
                sh - 26,
                item["setup"],
                font,
                8.3 + f_boost * 0.6,
                ink_hex,
                line_spacing=1.18,
            )

            py = sy + sh + 7.0
            pw = (left_w - 8.0) / 2
            _add_rect_pt(slide, bx, py, pw, ph, soft_ok, border_hex=ok_hex, border_pt=0.6, rounded=True)
            _add_textbox_pt(
                slide, bx + 8, py + 6, pw - 14, 16, "优势", font, 8.9 + f_boost * 0.5, ok_hex, bold=True
            )
            _add_textbox_pt(
                slide,
                bx + 8,
                py + 23,
                pw - 14,
                ph - 26,
                item["pros"],
                font,
                8.3 + f_boost * 0.5,
                ink_hex,
                line_spacing=1.2,
            )

            _add_rect_pt(
                slide,
                bx + pw + 8.0,
                py,
                pw,
                ph,
                soft_warn,
                border_hex=warn_hex,
                border_pt=0.6,
                rounded=True,
            )
            _add_textbox_pt(
                slide,
                bx + pw + 16.0,
                py + 6,
                pw - 14,
                16,
                "局限",
                font,
                8.9 + f_boost * 0.5,
                warn_hex,
                bold=True,
            )
            _add_textbox_pt(
                slide,
                bx + pw + 16.0,
                py + 23,
                pw - 14,
                ph - 26,
                item["cons"],
                font,
                8.3 + f_boost * 0.5,
                ink_hex,
                line_spacing=1.2,
            )

            _add_figure_card_pt(
                slide, right_x, by, right_w, bh, img_path, item.get("caption", ""), theme
            )
        return

    raise ValueError(f"Unsupported academic layout: {layout!r}")
