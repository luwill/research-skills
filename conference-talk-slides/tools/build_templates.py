"""Build the six Research Skills POTX files without opening a starting deck.

Run with --check to compare every package part or --output a-new-directory
to write a fresh set. Inputs are the adjacent Python sources and MIT notice.
SPDX-License-Identifier: MIT
"""

import argparse
import sys
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr
from zipfile import ZIP_DEFLATED, ZipFile

from template_art import DARK, PALETTES, decoration, fill, xfrm
from template_samples import (
    FIELDS,
    OFFICE,
    PKG,
    TITLES,
    archive,
    chart_xml,
    content_types,
    relationships,
    sample_visual,
    workbook,
)

DEST = Path(__file__).resolve().parents[1] / "assets/templates"
NS = (
    'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    f'xmlns:r="{OFFICE}"'
)
NAMES = {
    "cover": "演讲封面",
    "section": "章节过渡",
    "evidence": "证据图与关键读数",
    "figure": "整版研究图",
    "sequence": "并列比较与路径",
    "content": "通用正文",
    "chart": "数据图表",
    "table": "研究表格",
    "process": "研究流程",
}
MAP = (
    '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" '
    'accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" '
    'accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
)
OVERRIDE = "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>"
SANS = "Microsoft YaHei"


def theme(key):
    cn, title, accent, second, tint, *_ = PALETTES[key]
    values = {
        "dk1": "142731",
        "lt1": "FFFFFF",
        "dk2": title,
        "lt2": tint,
        "accent1": accent,
        "accent2": second,
        "accent3": "488995",
        "accent4": "B28259",
        "accent5": "71588E",
        "accent6": "5F793D",
        "hlink": "005F86",
        "folHlink": "6C3F7A",
    }
    colors = "".join(f'<a:{k}><a:srgbClr val="{v}"/></a:{k}>' for k, v in values.items())
    fonts = "".join(
        f'<a:{name}><a:latin typeface="Arial"/><a:ea typeface="{SANS}"/><a:cs typeface="Arial"/>'
        f'<a:font script="Hans" typeface="{SANS}"/></a:{name}>'
        for name in ("majorFont", "minorFont")
    )
    fills = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
    lines = "".join(
        f'<a:ln w="{i}">{fills}<a:prstDash val="solid"/></a:ln>' for i in (6350, 12700, 19050)
    )
    effects = "<a:effectStyle><a:effectLst/></a:effectStyle>"
    return (
        f'<a:theme {NS} name="{cn}"><a:themeElements><a:clrScheme name="{cn}">{colors}</a:clrScheme>'
        f'<a:fontScheme name="{cn}">{fonts}</a:fontScheme><a:fmtScheme name="{cn}">'
        f"<a:fillStyleLst>{fills * 3}</a:fillStyleLst><a:lnStyleLst>{lines}</a:lnStyleLst>"
        f"<a:effectStyleLst>{effects * 3}</a:effectStyleLst><a:bgFillStyleLst>{fills * 3}</a:bgFillStyleLst>"
        "</a:fmtScheme></a:themeElements></a:theme>"
    )


def tree(shapes):
    return (
        '<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/>'
        '</p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>' + shapes + "</p:spTree>"
    )


@dataclass(frozen=True)
class Slot:
    idx: int
    label: str
    box: tuple
    size: float = 16
    color: str = "243647"
    bold: bool = False
    kind: str = "body"
    align: str = "l"
    font: str = SANS

    def shape(self, text=None, as_label=False):
        ph = "" if as_label else f'<p:ph type="{self.kind}" idx="{self.idx}"/>'
        style = (
            f'<a:defRPr sz="{round(100 * self.size)}" b="{int(self.bold)}">{fill(self.color)}'
            f'<a:latin typeface="Arial"/><a:ea typeface="{self.font}"/></a:defRPr>'
        )
        attrs = f'algn="{self.align}" marL="0" indent="0"'
        paras = ""
        for line in (self.label if text is None else text).split("\n"):
            paras += (
                f'<a:p><a:pPr {attrs}><a:buNone/></a:pPr><a:r><a:rPr lang="zh-CN"/>'
                f"<a:t>{escape(line)}</a:t></a:r></a:p>"
            )
        return (
            f'<p:sp><p:nvSpPr><p:cNvPr id="{self.idx + 2}" name={quoteattr(self.label)}/>'
            f"<p:cNvSpPr/><p:nvPr>{ph}</p:nvPr></p:nvSpPr><p:spPr>{xfrm(*self.box)}"
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln></p:spPr>'
            '<p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="ctr">'
            "<a:normAutofit/></a:bodyPr>"
            f"<a:lstStyle><a:lvl1pPr {attrs}><a:buNone/>{style}</a:lvl1pPr></a:lstStyle>"
            f"{paras}</p:txBody></p:sp>"
        )


def slots(key, role):
    _, title, accent, _, _, _, ink = PALETTES[key]
    heading = "SimSun" if key in ("folio", "margin") else SANS
    muted = "485B68"
    if role in ("cover", "section"):
        centered = key == "dusk"
        left = 72 if centered else 54
        align = "ctr" if centered else "l"
        width = {
            "aperture": 467,
            "meridian": 462,
            "folio": 480,
            "margin": 630,
            "tideline": 605,
            "dusk": 816,
        }[key]
        subtitle = "E1EBF2" if key in DARK else muted
        return [
            Slot(0, "报告标题", (left, 117, width, 109), 32, ink, True, "title", align, heading),
            Slot(1, "副标题", (left, 225, width, 59), 16, subtitle, False, "subTitle", align),
            Slot(2, "讲者与单位", (left, 64, width, 26), 12, subtitle, align=align),
        ]
    parts = [
        Slot(0, "标题", (50, 30, 860, 51), 24, title, True, "title", font=heading),
        Slot(2, "导语", (50, 78, 860, 31), 13, muted),
        Slot(8, "结论", (50, 438, 860, 36), 14, accent, True),
        Slot(9, "出处", (50, 476, 768, 33), 9, muted),
    ]
    if role == "evidence":
        parts += [
            Slot(3, "证据图", (50, 122, 576, 254), kind="pic"),
            Slot(4, "图注", (50, 379, 576, 43), 11, muted),
            Slot(5, "读数说明", (676, 141, 213, 43), 14, title, True),
            Slot(6, "关键读数", (676, 191, 213, 80), 31, accent, True),
            Slot(7, "解读", (676, 279, 213, 119), 14, title),
        ]
    if role == "figure":
        parts += [
            Slot(3, "研究图", (50, 111, 860, 266), kind="pic"),
            Slot(4, "图注", (50, 381, 860, 40), 12, muted),
        ]
    if role == "content":
        parts.append(Slot(10, "正文", (50, 118, 860, 305), 19))
    if role == "table":
        parts.append(Slot(31, "表格", (50, 126, 860, 285), kind="tbl"))
    if role == "chart":
        parts.append(Slot(30, "图表", (50, 119, 860, 301), kind="chart"))
    if role == "sequence":
        for i in range(4):
            y = 119 + 74 * i
            parts.extend(
                [
                    Slot(20 + 2 * i, "条件", (65, y, 180, 67), 16, accent, True),
                    Slot(21 + 2 * i, "说明", (251, y, 655, 67), 16, title),
                ]
            )
    if role == "process":
        for i in range(3):
            x = 50 + i * 294
            parts.extend(
                [
                    Slot(40 + 2 * i, "步骤", (x, 180, 270, 60), 18, accent, True),
                    Slot(41 + 2 * i, "做法", (x, 239, 270, 128), 16, title),
                ]
            )
    return parts


def layout_pair(key, role):
    """A native layout, and a demonstration slide using that layout."""
    palette = PALETTES[key]
    parts = slots(key, role)
    shapes = decoration(key, role) + "".join(s.shape() for s in parts)
    layout = (
        f'<p:sldLayout {NS} type="cust" preserve="1"><p:cSld name="{NAMES[role]}">'
        f"{tree(shapes)}</p:cSld>{OVERRIDE}</p:sldLayout>"
    )
    demo = {0: TITLES[role], 9: "Research Skills    /    模拟数据，仅用于版式演示", **FIELDS[role]}
    items = "".join(s.shape(demo[s.idx]) for s in parts if s.idx in demo)
    items += sample_visual(role, palette, {s.idx: s.box for s in parts})
    if role == "figure":
        for j, label in enumerate(("甲组", "乙组", "丙组")):
            items += Slot(60 + j, label, (50, 173 + 61 * j, 77, 35), 15, palette[1], True).shape(
                label, True
            )
    return layout, f"<p:sld {NS}><p:cSld>{tree(items)}</p:cSld>{OVERRIDE}</p:sld>"


def master():
    ids = "".join(
        f'<p:sldLayoutId id="{2147483649 + i}" r:id="rId{i + 1}"/>' for i in range(len(NAMES))
    )
    return (
        f"<p:sldMaster {NS}><p:cSld><p:bg><p:bgPr>{fill('FFFFFF')}<a:effectLst/></p:bgPr></p:bg>"
        f"{tree('')}</p:cSld>{MAP}<p:sldLayoutIdLst>{ids}</p:sldLayoutIdLst>"
        "<p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>"
    )


def presentation():
    ids = "".join(f'<p:sldId id="{256 + i}" r:id="rId{i + 2}"/>' for i in range(len(NAMES)))
    return (
        f'<p:presentation {NS}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/>'
        f"</p:sldMasterIdLst><p:sldIdLst>{ids}</p:sldIdLst>"
        '<p:sldSz cx="12192000" cy="6858000" type="screen16x9"/>'
        '<p:notesSz cx="6858000" cy="9144000"/><p:defaultTextStyle/></p:presentation>'
    )


def package(key):
    notice = (DEST / "LICENSE").read_text(encoding="utf-8").strip()
    meta = (
        f'<cp:coreProperties xmlns:cp="{PKG}/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<dc:title>Research Skills · {PALETTES[key][0]}</dc:title>"
        "<dc:creator>Research Skills contributors</dc:creator>"
        "<dc:description>For the Research Skills template and its synthetic samples only. "
        "Inserted materials retain their own rights and licenses.\n\n"
        f"{escape(notice)}</dc:description></cp:coreProperties>"
    )
    base = "application/vnd.openxmlformats-officedocument."
    pres = base + "presentationml."
    props = "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties"
    types = {
        "ppt/presentation.xml": pres + "template.main+xml",
        "ppt/slideMasters/slideMaster1.xml": pres + "slideMaster+xml",
        "ppt/theme/theme1.xml": base + "theme+xml",
        "docProps/core.xml": "application/vnd.openxmlformats-package.core-properties+xml",
    }
    parts = {
        "_rels/.rels": relationships(
            ("officeDocument", "ppt/presentation.xml"),
            ("metadata/core-properties", "docProps/core.xml"),
        ).replace(OFFICE + "/metadata/core-properties", props),
        "docProps/core.xml": meta,
        "ppt/presentation.xml": presentation(),
        "ppt/_rels/presentation.xml.rels": relationships(
            ("slideMaster", "slideMasters/slideMaster1.xml"),
            *(("slide", f"slides/slide{i}.xml") for i in range(1, len(NAMES) + 1)),
        ),
        "ppt/theme/theme1.xml": theme(key),
        "ppt/slideMasters/slideMaster1.xml": master(),
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": relationships(
            *(
                ("slideLayout", f"../slideLayouts/slideLayout{i}.xml")
                for i in range(1, len(NAMES) + 1)
            ),
            ("theme", "../theme/theme1.xml"),
        ),
    }
    for i, role in enumerate(NAMES, 1):
        layout = f"ppt/slideLayouts/slideLayout{i}.xml"
        slide = f"ppt/slides/slide{i}.xml"
        parts[layout], parts[slide] = layout_pair(key, role)
        types[layout] = pres + "slideLayout+xml"
        types[slide] = pres + "slide+xml"
        parts[f"ppt/slideLayouts/_rels/slideLayout{i}.xml.rels"] = relationships(
            ("slideMaster", "../slideMasters/slideMaster1.xml")
        )
        links = [("slideLayout", f"../slideLayouts/slideLayout{i}.xml")]
        if role in ("evidence", "chart"):
            k = 1 if role == "evidence" else 2
            chart = f"ppt/charts/chart{k}.xml"
            data = f"ppt/embeddings/data{k}.xlsx"
            links.append(("chart", f"../charts/chart{k}.xml"))
            parts[chart] = chart_xml(PALETTES[key][2], k == 1)
            parts[data] = workbook()
            types[chart] = base + "drawingml.chart+xml"
            types[data] = base + "spreadsheetml.sheet"
            parts[f"ppt/charts/_rels/chart{k}.xml.rels"] = relationships(
                ("package", f"../embeddings/data{k}.xlsx")
            )
        parts[f"ppt/slides/_rels/slide{i}.xml.rels"] = relationships(*links)
    parts["[Content_Types].xml"] = content_types(types)
    return archive(parts, ZIP_DEFLATED)


def contents(path):
    with ZipFile(path) as z:
        if len(set(z.namelist())) != len(z.namelist()):
            raise ValueError("Duplicate package part")
        return {key: z.read(key) for key in z.namelist()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--check", action="store_true", help="compare the shipped templates with a clean build"
    )
    mode.add_argument("--output", type=Path, help="create files in a new directory")
    args = p.parse_args()
    if args.output:
        try:
            args.output.mkdir(parents=True, exist_ok=False)
        except OSError as exc:
            p.error(str(exc))
    elif {f.name for f in DEST.iterdir() if f.name != ".DS_Store"} != {
        "LICENSE",
        *(name + ".potx" for name in PALETTES),
    }:
        sys.exit("Unexpected template inventory")
    for key in PALETTES:
        data = package(key)
        name = key + ".potx"
        if args.check:
            if contents(DEST / name) != contents(BytesIO(data)):
                sys.exit("Template differs from generated source: " + name)
            print("Verified", name)
        else:
            (args.output / name).write_bytes(data)
            print("Created", name)
    if args.output:
        (args.output / "LICENSE").write_bytes((DEST / "LICENSE").read_bytes())


if __name__ == "__main__":
    main()
