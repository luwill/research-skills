"""Inspect a supplied PowerPoint template or reuse its native sample pages/layouts."""

import argparse
import json
import sys
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree as ET
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from research_layouts import default_cjk_font

TITLE = {"TITLE", "CENTER_TITLE", "VERTICAL_TITLE"}
BODY = {"BODY", "OBJECT", "VERTICAL_BODY", "VERTICAL_OBJECT"}
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def open_template(path):
    path = Path(path)
    if path.suffix.lower() == ".pptx":
        return Presentation(path)
    if path.suffix.lower() != ".potx":
        raise ValueError("Use a .pptx or .potx copy of the supplied template")
    data = BytesIO()
    with ZipFile(path) as src, ZipFile(data, "w", ZIP_DEFLATED) as dst:
        for name in src.namelist():
            blob = src.read(name)
            if name == "[Content_Types].xml":
                blob = blob.replace(
                    b"presentationml.template.main+xml", b"presentationml.presentation.main+xml"
                )
            dst.writestr(name, blob)
    data.seek(0)
    return Presentation(data)


def read_profile(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def kind(s):
    return s.placeholder_format.type.name if s.is_placeholder else ""


def box(s):
    values = (s.left, s.top, s.width, s.height)
    return [round(v / 12700, 2) for v in values] if all(v is not None for v in values) else None


def layer(shapes):
    return [
        {
            "id": s.shape_id,
            "name": s.name,
            "type": kind(s) or s.shape_type.name,
            "box_pt": box(s),
            "text": s.text[:64] if s.has_text_frame else "",
        }
        for s in shapes
    ]


def inspect(path):
    path = Path(path)
    d = open_template(path)
    layouts = {}
    masters = []
    for m, master in enumerate(d.slide_masters, 1):
        group = []
        for i, layout in enumerate(master.slide_layouts, 1):
            layouts[layout.part.partname] = (m, i)
            group.append({"layout": i, "name": layout.name, "shapes": layer(layout.shapes)})
        masters.append({"master": m, "shapes": layer(master.shapes), "layouts": group})
    return {
        "sha256": sha256(path.read_bytes()).hexdigest(),
        "canvas_pt": [d.slide_width / 12700, d.slide_height / 12700],
        "masters": masters,
        "samples": [
            {
                "sample": i,
                "master_layout": layouts[s.slide_layout.part.partname],
                "shapes": layer(s.shapes),
            }
            for i, s in enumerate(d.slides, 1)
        ],
    }


def number(items, n, label):
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= len(items):
        raise ValueError(f"Bad {label} index {n!r} (1 through {len(items)})")
    return items[n - 1]


def auto_role(deck, role):
    def fits(s):
        t = {kind(x) for x in s.shapes}
        if role == "cover":
            return bool(t & TITLE) and "SUBTITLE" in t
        return role == "body" and bool(t & TITLE) and sum(kind(x) in BODY for x in s.shapes) == 1

    candidates = [i for i, s in enumerate(deck.slides, 1) if fits(s)]
    if len(candidates) == 1:
        s = deck.slides[candidates[0] - 1]
        if all(x.is_placeholder for x in s.shapes):
            return {"sample": candidates[0]}
    if not len(deck.slides):
        hits = [
            {"master": m, "layout": i}
            for m, ma in enumerate(deck.slide_masters, 1)
            for i, la in enumerate(ma.slide_layouts, 1)
            if fits(la)
        ]
        if len(hits) == 1:
            return hits[0]
    raise ValueError(
        f"Inspect the template and bind the {role} role in a profile (multiple or custom designs)"
    )


def image_refs(el, src, dst):
    for node in el.iter():
        for attr, rid in list(node.attrib.items()):
            if not attr.startswith("{" + REL + "}"):
                continue
            r = src.rels[rid]
            if r.is_external or r.reltype != RT.IMAGE:
                raise ValueError(
                    "Selected decoration has a link, chart or media dependency; use native PowerPoint"
                )
            node.set(attr, dst.relate_to(r.target_part, RT.IMAGE))


def style_text(shape, value):
    if not shape.has_text_frame:
        raise ValueError("Bind a native text shape for a title/subtitle")
    tf = shape.text_frame
    first = tf.paragraphs[0]
    rprops = next(
        (deepcopy(r._r.rPr) for p in tf.paragraphs for r in p.runs if r._r.rPr is not None), None
    )
    pprops = deepcopy(first._p.pPr)
    tf.clear()
    for i, line in enumerate(value.splitlines() or [""]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        if pprops is not None:
            if p._p.pPr is not None:
                p._p.remove(p._p.pPr)
            p._p.insert(0, deepcopy(pprops))
        r = p.add_run()
        if rprops is not None:
            r._r.insert(0, deepcopy(rprops))
        r.text = line


def selected(shapes, settings, key, types, required=True):
    desired = settings.get(key)
    choices = [s for s in shapes if (s.shape_id == desired if desired is not None else kind(s) in types)]
    if len(choices) == 1:
        return choices[0]
    if desired is not None or required or choices:
        raise ValueError(f"Select one {key} by its numeric shape id in the role profile")
    return None


def clone_shape(sh, src, dst):
    e = deepcopy(sh._element)
    for tags in e.xpath(".//p:custDataLst/p:tags"):
        parent = tags.getparent()
        parent.remove(tags)
        if not len(parent):
            parent.getparent().remove(parent)
    image_refs(e, src, dst.part)
    tree = dst.shapes._spTree
    tree.insert_element_before(e, "p:extLst")
    return next(s for s in dst.shapes if s._element is e)


def _extract_hex(root, slot, default, ns):
    node = root.find(f".//a:clrScheme/a:{slot}/*", ns)
    if node is None:
        return default
    # Handle both <a:srgbClr val="RRGGBB"/> and <a:sysClr lastClr="RRGGBB" val="windowText"/>
    for attr in ("val", "lastClr"):
        v = node.get(attr, "")
        if len(v) == 6 and all(ch in "0123456789abcdefABCDEF" for ch in v):
            return v.upper()
    return default


def colors(layout, surface="light"):
    master = layout.slide_master
    theme = next((rel.target_part for rel in master.part.rels.values() if rel.reltype == RT.THEME), None)
    if theme is None:
        return {
            "font": default_cjk_font(),
            "title": "203E5A",
            "accent": "15576A",
            "accent2": "B83B3A",
            "ink": "243846",
            "muted": "506775",
            "line": "BDC9CE",
            "tint": "EDF3F5",
        }
    root = ET.fromstring(theme.blob)
    ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
    accent = _extract_hex(root, "accent1", "15576A", ns)
    accent2 = _extract_hex(root, "accent2", "B83B3A", ns)
    dk2 = _extract_hex(root, "dk2", "203E5A", ns)
    lt2 = _extract_hex(root, "lt2", "EDF2F4", ns)
    font = root.find('.//a:minorFont/a:font[@script="Hans"]', ns)
    fontname = font.get("typeface") if font is not None else None
    # On macOS/Linux avoid forcing Microsoft YaHei unless explicitly requested in brief/profile
    if fontname == "Microsoft YaHei" and not sys.platform.startswith("win"):
        fontname = default_cjk_font()
    dark = surface == "dark"
    ink = "F6F7F9" if dark else "233541"

    def luminance(h):
        a = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
        a = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in a]
        return sum(x * y for x, y in zip(a, (0.2126, 0.7152, 0.0722)))

    bg_hex = "20252D" if dark else "FFFFFF"
    fg, bg = sorted((luminance(accent), luminance(bg_hex)))
    if (bg + 0.05) / (fg + 0.05) < 4.5:
        accent = ink
    return {
        "font": fontname or default_cjk_font(),
        "title": "F6F7F9" if dark else dk2,
        "accent": accent,
        "accent2": accent2,
        "ink": ink,
        "muted": "C2CED4" if dark else "516572",
        "line": "66737D" if dark else "C4CED2",
        "tint": "303944" if dark else lt2,
    }


def copy_body(item, area, theme, slide, canvas, directory, compose):
    donor = compose(
        {"slides": [item], "canvas_pt": canvas, "content_frame_pt": area, "theme": theme}, directory
    ).slides[0]
    for shape in donor.shapes:
        if shape.name == "Talk title":
            continue
        if shape.has_chart:
            from research_layouts import add_chart

            box_pt = [shape.left / 12700, shape.top / 12700, shape.width / 12700, shape.height / 12700]
            add_chart(
                slide,
                item["chart"],
                evidence=item["layout"] == "evidence",
                region_pt=box_pt,
                font_name=theme["font"],
            )
            continue
        element = deepcopy(shape._element)
        for blip in element.xpath(".//a:blip"):
            rid = blip.get(qn("r:embed"))
            blob = donor.part.related_part(rid).blob
            _, target = slide.part.get_or_add_image_part(BytesIO(blob))
            blip.set(qn("r:embed"), target)
        c_nv = element.xpath(".//p:cNvPr")
        if c_nv:
            c_nv[0].set("id", str(slide.shapes._next_shape_id))
        slide.shapes._spTree.insert_element_before(element, "p:extLst")


def copy_background(sample, slide):
    for attr in ("showMasterSp", "showMasterPhAnim"):
        if sample._element.get(attr) is not None:
            slide._element.set(attr, sample._element.get(attr))
    background = sample._element.cSld.find(qn("p:bg"))
    if background is not None:
        copied = deepcopy(background)
        image_refs(copied, sample.part, slide.part)
        slide._element.cSld.insert(0, copied)


def build(path, profile, spec, directory, compose):
    path = Path(path)
    if profile.get("sha256") and profile["sha256"] != sha256(path.read_bytes()).hexdigest():
        raise ValueError("This profile belongs to another template revision; inspect the supplied file")
    deck = open_template(path)
    samples = list(deck.slides)
    old = list(deck.slides._sldIdLst)

    def role_of(item):
        return item.get("role", item["layout"] if item["layout"] in ("cover", "section") else "body")

    roles = {
        k: profile.get("roles", {}).get(k) or auto_role(deck, k)
        for k in {role_of(i) for i in spec["slides"]}
    }
    if not roles:
        raise ValueError("Empty slide list")
    for item in spec["slides"]:
        opt = roles[role_of(item)]
        sample = number(samples, opt["sample"], "sample") if "sample" in opt else None
        if sample is not None:
            layout = sample.slide_layout
        else:
            master = number(deck.slide_masters, opt["master"], "master")
            layout = number(master.slide_layouts, opt["layout"], "layout")
        s = deck.slides.add_slide(layout)
        shapes = list(sample.shapes if sample is not None else s.shapes)
        src = sample.part if sample is not None else s.part
        title = selected(shapes, opt, "title_id", TITLE)
        first = item["layout"] in ("cover", "section")
        subtitle = (
            selected(shapes, opt, "subtitle_id", {"SUBTITLE"})
            if first and item.get("subtitle")
            else None
        )
        if first:
            area = None
        elif opt.get("body_pt"):
            area = opt["body_pt"]
        else:
            area = box(selected(shapes, opt, "body_id", BODY))
            if area is None:
                raise ValueError("Could not resolve inherited body geometry; supply body_pt")
        keep = set(opt.get("keep", []))
        if keep - {sh.shape_id for sh in shapes}:
            raise ValueError("Unknown decoration id")
        for sh in list(s.shapes):
            s.shapes._spTree.remove(sh._element)
        if sample is not None:
            copy_background(sample, s)
        for sh in shapes:
            if sh is title or sh is subtitle or sh.shape_id in keep:
                obj = clone_shape(sh, src, s)
                if sh is title:
                    style_text(obj, item["title"])
                if sh is subtitle:
                    style_text(obj, item["subtitle"])
        if not first:
            surface = opt.get("surface", "light")
            if surface not in ("light", "dark"):
                raise ValueError("surface must be light or dark")
            theme = colors(layout, surface)
            theme.update(profile.get("theme", {}))
            theme.update(opt.get("theme", {}))
            canvas = [deck.slide_width / 12700, deck.slide_height / 12700]
            copy_body(item, area, theme, s, canvas, directory, compose)
        notes = "\n\n".join(t for t in (item.get("notes", ""), item.get("source", "")) if t)
        if notes:
            s.notes_slide.notes_text_frame.text = notes
    for el in old:
        deck.part.drop_rel(el.rId)
        deck.slides._sldIdLst.remove(el)
    for el in deck._element.xpath("./p:custShowLst"):
        el.getparent().remove(el)
    for el in deck._element.xpath(".//*[local-name()='sectionLst']"):
        el.getparent().remove(el)
    deck.core_properties.title = spec["slides"][0]["title"]
    deck.core_properties.subject = ""
    deck.core_properties.keywords = ""
    deck.core_properties.author = spec.get("author", "")
    deck.core_properties.last_modified_by = ""
    return deck


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("template", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--overwrite", action="store_true", help="Allow replacing existing output")
    args = parser.parse_args()
    data = inspect(args.template)
    mode = "w" if args.overwrite else "x"
    with args.output.open(mode, encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
