"""Small, synthetic teaching example, including its chart sources. MIT."""

from io import BytesIO
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZipInfo

from template_art import Art, emu, fill

OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006"
SHEET = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
CHART = "http://schemas.openxmlformats.org/drawingml/2006/chart"
HEADER = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
BATCHES = ("甲组", "乙组", "丙组")
COUNTS = (4, 2, 1)
TITLES = {
    "cover": "从图表回到原始记录",
    "section": "一   如何复核一张表",
    "evidence": "七处错位中，甲组占四处",
    "figure": "同一批次的错位记录集中在哪里？",
    "sequence": "逐项比对需要保留四个字段",
    "content": "什么情况下需要人工复核？",
    "chart": "三组各抽查二十条记录",
    "table": "七处记录经核对后均已修正",
    "process": "交付前，独立复查最后一个版本",
}
FIELDS = {
    "cover": {1: "科研演讲模板    /    模拟数据"},
    "section": {1: "从抽样到逐格复查"},
    "evidence": {
        2: "每组抽取同样数量的记录，按批次统计错位次数。",
        4: "初次复核发现的错位条数",
        5: "甲组错位记录",
        6: "4 / 20",
        7: "回到甲组的原始记录，逐项确认列名、单位与行号。",
    },
    "figure": {4: "每个方格表示一条模拟记录，深色表示初次复核发现的错位。"},
    "sequence": {
        20: "单位",
        21: "区分小数、百分数和百分点。",
        22: "对象",
        23: "确认图例和结果表使用相同的组别名称。",
        24: "条件",
        25: "写明采样范围与统计口径。",
        26: "位置",
        27: "记录表格行号，保留原始证据。",
    },
    "content": {
        10: "两行出现相同的分数时，仅凭数字无法辨别位置。\n\n"
        "回到原图和记录表核对实验条件，确认后再调整幻灯片。"
    },
    "chart": {2: "在相同分母下，以条数比较各组。", 8: "本例用于演示核对方法。"},
    "table": {2: "重新读入成品，检查改动过的单元格。"},
    "process": {
        40: "01   保留原始记录",
        41: "独立保存经核对的源表，注明版本和日期。",
        42: "02   检查交付文件",
        43: "从可编辑表格读取每行的条件和数字。",
        44: "03   复查受影响行",
        45: "按位置修复并重新比对，记录待确认项。",
    },
}


def archive(parts, compression=0):
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        for name, body in sorted(parts.items()):
            stamp = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            stamp.create_system = 3
            stamp.external_attr = 0o644 << 16
            content = (HEADER + body).encode() if isinstance(body, str) else body
            z.writestr(stamp, content, compress_type=compression)
    return buf.getvalue()


def relationships(*entries):
    body = "".join(
        f'<Relationship Id="rId{i}" Type="{OFFICE}/{kind}" Target="{name}"/>'
        for i, (kind, name) in enumerate(entries, 1)
    )
    return f'<Relationships xmlns="{PKG}/relationships">{body}</Relationships>'


def content_types(mapping):
    out = [
        f'<Types xmlns="{PKG}/content-types">',
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
    ]
    for name, content in mapping.items():
        out.append(f'<Override PartName="/{name}" ContentType="{content}"/>')
    return "".join(out) + "</Types>"


def workbook():
    rows = []
    for r, (label, n) in enumerate([("批次", "错位条数"), *zip(BATCHES, COUNTS)], 1):
        right = (
            f'<c r="B1" t="inlineStr"><is><t>{n}</t></is></c>'
            if r == 1
            else f'<c r="B{r}"><v>{n}</v></c>'
        )
        rows.append(
            f'<row r="{r}"><c r="A{r}" t="inlineStr"><is><t>{label}</t></is></c>{right}</row>'
        )
    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml."
    return archive(
        {
            "[Content_Types].xml": content_types(
                {
                    "xl/workbook.xml": mime + "sheet.main+xml",
                    "xl/worksheets/sheet1.xml": mime + "worksheet+xml",
                }
            ),
            "_rels/.rels": relationships(("officeDocument", "xl/workbook.xml")),
            "xl/workbook.xml": (
                f'<workbook xmlns="{SHEET}" xmlns:r="{OFFICE}"><sheets>'
                '<sheet name="Data" sheetId="1" r:id="rId1"/></sheets></workbook>'
            ),
            "xl/_rels/workbook.xml.rels": relationships(("worksheet", "worksheets/sheet1.xml")),
            "xl/worksheets/sheet1.xml": (
                f'<worksheet xmlns="{SHEET}"><sheetData>{"".join(rows)}</sheetData></worksheet>'
            ),
        }
    )


def chart_xml(accent, horizontal):
    def points(vals):
        return "".join(f'<c:pt idx="{i}"><c:v>{n}</c:v></c:pt>' for i, n in enumerate(vals))

    kind, cat, val = ("bar", "l", "b") if horizontal else ("col", "b", "l")
    return (
        f'<c:chartSpace xmlns:c="{CHART}" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="{OFFICE}">'
        '<c:lang val="zh-CN"/><c:chart><c:autoTitleDeleted val="1"/><c:plotArea><c:layout/>'
        f'<c:barChart><c:barDir val="{kind}"/><c:grouping val="clustered"/>'
        '<c:ser><c:idx val="0"/><c:order val="0"/>'
        '<c:tx><c:strRef><c:f>Data!$B$1</c:f><c:strCache><c:ptCount val="1"/><c:pt idx="0">'
        "<c:v>错位条数</c:v></c:pt></c:strCache></c:strRef></c:tx>"
        f"<c:spPr>{fill(accent)}<a:ln><a:noFill/></a:ln></c:spPr>"
        '<c:cat><c:strRef><c:f>Data!$A$2:$A$4</c:f><c:strCache><c:ptCount val="3"/>'
        f"{points(BATCHES)}</c:strCache></c:strRef></c:cat>"
        "<c:val><c:numRef><c:f>Data!$B$2:$B$4</c:f><c:numCache><c:formatCode>0</c:formatCode>"
        f'<c:ptCount val="3"/>{points(COUNTS)}</c:numCache></c:numRef></c:val></c:ser>'
        '<c:dLbls><c:dLblPos val="outEnd"/><c:showLegendKey val="0"/><c:showVal val="1"/><c:showCatName val="0"/><c:showSerName val="0"/></c:dLbls><c:gapWidth val="100"/>'
        '<c:axId val="1"/><c:axId val="2"/></c:barChart>'
        '<c:catAx><c:axId val="1"/><c:scaling><c:orientation val="minMax"/></c:scaling>'
        f'<c:delete val="0"/><c:axPos val="{cat}"/><c:crossAx val="2"/><c:crosses val="autoZero"/></c:catAx>'
        '<c:valAx><c:axId val="2"/><c:scaling><c:orientation val="minMax"/><c:max val="5"/><c:min val="0"/></c:scaling>'
        f'<c:delete val="0"/><c:axPos val="{val}"/><c:majorGridlines/><c:numFmt formatCode="0" sourceLinked="0"/>'
        '<c:crossAx val="1"/><c:crosses val="autoZero"/><c:majorUnit val="1"/></c:valAx></c:plotArea>'
        '<c:plotVisOnly val="1"/></c:chart><c:externalData r:id="rId1"><c:autoUpdate val="0"/></c:externalData></c:chartSpace>'
    )


def table_xml(title, tint):
    cells = [("批次", "抽查条数", "初次错位", "复查后错位")]
    cells.extend((b, 20, n, 0) for b, n in zip(BATCHES, COUNTS))
    cells.append(("合计", 60, sum(COUNTS), 0))
    grid = "".join(f'<a:gridCol w="{emu(215)}"/>' for _ in range(4))
    rows = []
    for i, row in enumerate(cells):
        ink = title if i else "FFFFFF"
        bg = (tint if i % 2 == 0 else "FFFFFF") if i else title
        row_xml = "".join(
            '<a:tc><a:txBody><a:bodyPr/><a:lstStyle/><a:p><a:pPr algn="ctr"/>'
            f'<a:r><a:rPr lang="zh-CN" sz="1700" b="{int(i in (0, 4))}">{fill(ink)}'
            '<a:latin typeface="Arial"/><a:ea typeface="Microsoft YaHei"/></a:rPr>'
            f"<a:t>{escape(str(v))}</a:t></a:r></a:p></a:txBody>"
            f'<a:tcPr anchor="ctr">{fill(bg)}</a:tcPr></a:tc>'
            for v in row
        )
        rows.append(f'<a:tr h="{emu(57)}">{row_xml}</a:tr>')
    return (
        '<a:tbl><a:tblPr firstRow="1"/><a:tblGrid>'
        + grid
        + "</a:tblGrid>"
        + "".join(rows)
        + "</a:tbl>"
    )


def frame(content, is_table, box):
    uri = "http://schemas.openxmlformats.org/drawingml/2006/table" if is_table else CHART
    x, y, w, h = map(emu, box)
    return (
        '<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="70" name="模拟数据"/>'
        "<p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr><p:xfrm>"
        f'<a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></p:xfrm>'
        f'<a:graphic><a:graphicData uri="{uri}">{content}</a:graphicData></a:graphic></p:graphicFrame>'
    )


def sample_visual(role, palette, boxes):
    _, title, accent, _, tint, *_ = palette
    if role in ("evidence", "chart"):
        element = f'<c:chart xmlns:c="{CHART}" r:id="rId2"/>'
        return frame(element, False, boxes[3 if role == "evidence" else 30])
    if role == "table":
        return frame(table_xml(title, tint), True, boxes[31])
    if role == "figure":
        a = Art()
        for j, hits in enumerate(({1, 5, 8, 11}, {4, 8}, {13})):
            assert len(hits) == COUNTS[j]
            for i in range(20):
                a.block(
                    f"{BATCHES[j]} {i + 1}",
                    (133 + i * 39, 174 + j * 61, 33, 33),
                    accent if i in hits else tint,
                )
        return a.xml()
    return ""
