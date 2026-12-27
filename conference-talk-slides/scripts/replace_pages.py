"""Replace selected slide canvases using same-size native donor pages. No global PPTX round trip."""

import argparse
import hashlib
import posixpath as pp
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree as X

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PK = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
NS = {"p": P, "a": A, "r": R}


def rels_path(part):
    return pp.join(pp.dirname(part), "_rels", pp.basename(part) + ".rels")


def resolve(part, target):
    return pp.normpath(pp.join(pp.dirname(part), target)).lstrip("/")


def get_xml(z, part):
    return X.fromstring(z.read(part))


def dump(node):
    return X.tostring(node, xml_declaration=True, encoding="UTF-8", standalone=True)


def slide_order(z):
    name = "ppt/presentation.xml"
    pres = get_xml(z, name)
    targets = {el.get("Id"): resolve(name, el.get("Target")) for el in get_xml(z, rels_path(name))}
    dims = pres.find("p:sldSz", NS)
    return [targets[e.get(f"{{{R}}}id")] for e in pres.findall("p:sldIdLst/p:sldId", NS)], (
        dims.get("cx"),
        dims.get("cy"),
    )


def notes_body(z, slide, rels):
    nr = next((e for e in rels if e.get("Type").endswith("/notesSlide")), None)
    if nr is None:
        return None, None, None
    part = resolve(slide, nr.get("Target"))
    root = get_xml(z, part)
    bodies = root.xpath('.//p:sp[p:nvSpPr/p:nvPr/p:ph[@type="body"]]/p:txBody', namespaces=NS)
    if len(bodies) != 1:
        raise ValueError(f"Nonstandard notes layout in {part}; use native PowerPoint editing")
    return part, root, bodies[0]


def transplant(base, donor, pairs):
    order, size = slide_order(base)
    sources, other_size = slide_order(donor)
    if size != other_size:
        raise ValueError("Canvas dimensions differ; align the donor to the base first")
    changes = {}
    ct = get_xml(base, "[Content_Types].xml")
    mime_map = {n.get("Extension").lower(): n.get("ContentType") for n in ct if n.get("Extension")}
    donor_ct = get_xml(donor, "[Content_Types].xml")
    donor_types = {
        n.get("Extension").lower(): n.get("ContentType") for n in donor_ct if n.get("Extension")
    }
    update_types = False
    for old, new in pairs:
        if not 1 <= old <= len(order) or not 1 <= new <= len(sources):
            raise ValueError(f"Out-of-range page mapping {old}:{new}")
        part, dp = order[old - 1], sources[new - 1]
        slide, ds = get_xml(base, part), get_xml(donor, dp)
        rels, dr = get_xml(base, rels_path(part)), get_xml(donor, rels_path(dp))
        if slide.xpath(".//p:timing|.//p:control|.//p:oleObj|.//p:contentPart", namespaces=NS) or any(
            "comment" in e.get("Type", "").lower() for e in rels
        ):
            raise ValueError(
                f"Page {old} has animations, embedded objects or comments; edit its existing shapes natively"
            )
        tree = slide.find("p:cSld/p:spTree", NS)
        dt = ds.find("p:cSld/p:spTree", NS)
        if ds.find("p:timing", NS) is not None or ds.xpath(
            ".//p:ph|.//p:oleObj|.//p:control", namespaces=NS
        ):
            raise ValueError(
                "Use a plain donor with explicit-format shapes; placeholders and interactive objects need a native editor"
            )
        content = [
            deepcopy(el) for el in dt if X.QName(el).localname not in {"nvGrpSpPr", "grpSpPr", "extLst"}
        ]
        by_id = {e.get("Id"): e for e in dr}
        allocated = {e.get("Id") for e in rels}
        mapped = {}
        for el in content:
            for node in el.iter():
                for attr, value in list(node.attrib.items()):
                    if not attr.startswith("{" + R + "}"):
                        continue
                    if value not in mapped:
                        de = by_id[value]
                        if not de.get("Type").endswith("/image") or de.get("TargetMode") == "External":
                            raise ValueError(
                                "Donor uses media, charts, hyperlinks or other dependencies; edit this page natively"
                            )
                        path = resolve(dp, de.get("Target"))
                        blob = donor.read(path)
                        ext = pp.splitext(path)[1].lower().lstrip(".")
                        mime = donor_types.get(ext)
                        if not mime or not mime.startswith("image/"):
                            raise ValueError(f"Unsupported donor image type: {path}")
                        if ext in mime_map and mime_map[ext] != mime:
                            raise ValueError(f"Conflicting media type for {ext}")
                        if ext not in mime_map:
                            X.SubElement(ct, f"{{{CT}}}Default", Extension=ext, ContentType=mime)
                            mime_map[ext] = mime
                            update_types = True
                        media = "ppt/media/talk-" + hashlib.sha256(blob).hexdigest() + "." + ext
                        changes[media] = blob
                        k = 1
                        while f"rIdTalk{k}" in allocated:
                            k += 1
                        mapped[value] = rid = f"rIdTalk{k}"
                        allocated.add(rid)
                        X.SubElement(
                            rels,
                            f"{{{PK}}}Relationship",
                            Id=rid,
                            Type=de.get("Type"),
                            Target=pp.relpath(media, pp.dirname(part)),
                        )
                    node.set(attr, mapped[value])
        for el in list(tree):
            if X.QName(el).localname not in {"nvGrpSpPr", "grpSpPr", "extLst"}:
                tree.remove(el)
        end = next((i for i, e in enumerate(tree) if X.QName(e).localname == "extLst"), len(tree))
        for i, el in enumerate(content):
            tree.insert(end + i, el)
        changes[part], changes[rels_path(part)] = dump(slide), dump(rels)
        _, _, new_body = notes_body(donor, dp, dr)
        if new_body is not None:
            np, nroot, old_body = notes_body(base, part, rels)
            if old_body is None or new_body.xpath(".//@r:id|.//@r:embed|.//@r:link", namespaces=NS):
                raise ValueError(
                    f"Page {old}: create a native notes body first, or use plain donor notes"
                )
            old_body.getparent().replace(old_body, deepcopy(new_body))
            changes[np] = dump(nroot)
    if update_types:
        changes["[Content_Types].xml"] = dump(ct)
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "donor", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--map", nargs="+", required=True, metavar="BASE:DONOR")
    args = parser.parse_args()
    pairs = [tuple(map(int, item.split(":"))) for item in args.map]
    if any(len(pair) != 2 for pair in pairs) or len({p[0] for p in pairs}) != len(pairs):
        parser.error("Use one BASE:DONOR mapping per target page")
    with ZipFile(args.base) as b, ZipFile(args.donor) as d:
        changes = transplant(b, d, pairs)
        data = BytesIO()
        with ZipFile(data, "w", ZIP_DEFLATED) as out:
            for name in b.namelist():
                out.writestr(name, changes.pop(name) if name in changes else b.read(name))
            for name, content in changes.items():
                out.writestr(name, content)
    with args.output.open("xb") as f:
        f.write(data.getbuffer())
    print(f"Replaced {len(pairs)} page(s) in {args.output}")


if __name__ == "__main__":
    main()
