"""Self-contained, printable trace for check_tables.py. No external resources or JS."""

from html import escape


def _row(cell):
    def field(name):
        return escape(str(cell.get(name, "")))

    def anchor(address):
        return f"s{field('slide')}-t{field('table')}-{address}"

    status = field("status")
    title = {"match": "Match", "review": "Review", "mismatch": "Mismatch"}[status]
    position = f"Slide {field('slide')} · Table {field('table')}" if cell["slide"] else "Deck"
    context = " / ".join(field(k) for k in ("dataset", "split", "version", "setting") if cell.get(k))
    line = ", ".join(map(str, cell.get("source_lines", [])))
    source = f"CSV line {line}" if line else "No unique row"
    if cell.get("source_file"):
        source = f"{field('source_file')} · {source}"
    actual = field("actual") or "—"
    if cell.get("unit") == "percent" and not actual.endswith(("%", "％")):
        actual += "%"
    note = field("reason")
    if cell.get("swap_with"):
        other = field("swap_with")
        note = f'Possible swap with <a href="#{anchor(other)}">{other}</a>'
    elif cell.get("conversion"):
        note = field("conversion").replace("-", " ")
    src = " ".join(field(k) for k in ("source_value", "source_unit") if cell.get(k))
    return f"""
<div class="trace {status}" id="{anchor(field("cell"))}">
  <div><small>{position}</small><b>{field("cell") if cell["cell"] else "—"} · {field("model")} {field("metric")}</b><small>{context}</small></div>
  <div><small>{source}</small><b>{src or "—"}</b><small>{field("source_ref")}</small></div>
  <div><small>On slide</small><b>{actual}</b><small>Expected {field("expected") or "—"}</small></div>
  <div><strong>{title}</strong><small>{note}</small></div>
</div>"""


_STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f6f8fa;color:#172c42;font:16px/1.55 system-ui,sans-serif}
main{max-width:1120px;margin:5vh auto;padding:0 20px}h1{font-size:clamp(26px,5vw,38px);margin:8px 0;line-height:1.2}
header{border-top:4px solid #174b63;padding:22px 0}header>small{letter-spacing:.14em;font-weight:700}
small{display:block;color:#51657a;font-size:14px}b{display:block;margin:4px 0;font-size:17px}
p,header,.trace{overflow-wrap:anywhere}p{margin:8px 0 18px}label{cursor:pointer}
.trace{display:grid;grid-template-columns:1.3fr 1fr .8fr 1fr;gap:22px;padding:19px;background:white;
border-bottom:1px solid #dde5ec;border-left:4px solid var(--ink);font-variant-numeric:tabular-nums}
.trace:target{background:#fff7dc}.match{--ink:#146953}.review{--ink:#955000}.mismatch{--ink:#b43325}
strong{color:var(--ink)}a{color:#055e8c}section{margin:14px 0 22px}
#hide:checked~section .match{display:none}
@media(max-width:720px){.trace{grid-template-columns:1fr 1fr;gap:12px;padding:14px}main{padding:0 12px}}
@media print{main{margin:0;padding:0}.trace{break-inside:avoid}input,label{display:none}}
"""


def render_report(report):
    counts = report["summary"]
    rows = "".join(map(_row, report["cells"]))
    toggle = (
        '<input type="checkbox" id="hide"> <label for="hide">Hide verified cells</label>'
        if counts["matched"] and (counts["mismatched"] or counts["review"])
        else ""
    )
    label = "TABLE AUDIT" if any(c.get("source_file") for c in report["cells"]) else "SCHOLAR SLIDES"
    deck = escape(report["deck"])
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Table audit · {deck}</title><style>{_STYLE}</style>
<main><header><small>RESEARCH SKILLS / {label}</small>
<h1>Table audit · {deck}</h1>
<p>Compared with <bdi>{escape(report["source"])}</bdi> · {report["tables"]} native table(s)</p>
<b>{counts["mismatched"]} mismatched &nbsp; / &nbsp; {counts["swaps"]} possible swap pair(s)
&nbsp; / &nbsp; {counts["review"]} to review &nbsp; / &nbsp; {counts["matched"]} matched</b></header>
{toggle}<section>{rows}</section>
<small>Cell addresses include the header row. The CSV is the reference. Check its provenance before
making edits. Pictures, plots and text boxes are outside this audit. Neither input was changed.</small>
</main></html>"""
