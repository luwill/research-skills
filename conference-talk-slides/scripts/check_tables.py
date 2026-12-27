"""Trace native research table cells to user-confirmed CSV rows. Never edit either input."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

from pptx_tables import read_pptx
from table_report import render_report

REQUIRED_DIMENSIONS = ("model", "dataset", "split")
OPTIONAL_DIMENSIONS = ("version", "setting")
DIMENSIONS = REQUIRED_DIMENSIONS + OPTIONAL_DIMENSIONS
HEADERS = {
    "模型": "model",
    "数据集": "dataset",
    "划分": "split",
    "版本": "version",
    "实验设置": "setting",
    "指标": "metric",
    "数值": "value",
    "单位": "unit",
    "出处": "source",
}
METRICS = {"dice": "Dice", "accuracy": "Accuracy", "准确率": "Accuracy"}
UNITS = {
    "fraction": "fraction",
    "ratio": "fraction",
    "比例": "fraction",
    "%": "percent",
    "percent": "percent",
    "百分比": "percent",
}


def clean(value):
    return " ".join(str(value if value is not None else "").split())


def header(value):
    key = clean(value).casefold()
    return HEADERS.get(key, key)


def metric_header(label):
    # The native PPTX exporter flattens {label, unit} to "label (unit)".
    match = re.fullmatch(r"([^()（）]+?)(?:\s*[(（]([^()（）]+)[)）])?", clean(label))
    if not match:
        return None, None
    name, unit = match.groups()
    return METRICS.get(name.strip().casefold()), clean(unit).casefold().replace("％", "%")


def number(text, unit):
    # Never infer a scale from the magnitude, or silently round a reported score.
    value = clean(text).replace("％", "%")
    if value.endswith("%"):
        if unit and UNITS.get(unit) != "percent":
            raise ValueError("conflicting percent sign and unit")
        value, unit = value[:-1].strip(), "%"
    scale = UNITS.get(unit)
    if not scale:
        raise ValueError("missing or unsupported unit")
    if not re.fullmatch(r"(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", value) or len(value) > 24:
        raise ValueError("expected a single decimal score")
    n = Decimal(value)
    if scale == "percent":
        n /= 100
    if not 0 <= n <= 1:
        raise ValueError("score outside the declared scale")
    return n, scale


def display(n, scale):
    value = n * 100 if scale == "percent" else n
    text = format(value.normalize(), "f")
    return text + ("%" if scale == "percent" else "")


def key(row):
    # A blank setting in a CSV must never match a slide that omits the column.
    return tuple(row.get(k) for k in (*DIMENSIONS, "metric"))


def read_source(path):
    index = defaultdict(list)
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, strict=True)
        fields = [header(v) for v in next(reader, [])]
        missing = {*REQUIRED_DIMENSIONS, "metric", "unit", "value"} - set(fields)
        if missing or not all(fields) or len(set(fields)) != len(fields):
            raise ValueError(
                "CSV needs unique headers model,dataset,split,metric,unit,value "
                "and optional version,setting,source"
            )
        extra = set(fields) - {*DIMENSIONS, "metric", "unit", "value", "source"}
        if extra:
            raise ValueError("unmapped CSV fields: " + ", ".join(sorted(extra)))
        next_line = reader.line_num + 1
        for values in reader:
            start_line, next_line = next_line, reader.line_num + 1
            if not values:
                continue
            if len(values) != len(fields):
                raise ValueError(f"CSV line {reader.line_num} has the wrong number of fields")
            row = dict(zip(fields, map(clean, values)))
            if not all(row[k] for k in (*REQUIRED_DIMENSIONS, "version", "metric") if k in fields):
                raise ValueError(f"CSV line {reader.line_num} has an empty identity field")
            row["metric"] = METRICS.get(row["metric"].casefold(), row["metric"])
            row["line"] = start_line
            index[key(row)].append(row)
    if not index:
        raise ValueError("no source rows")
    return index


def read_deck(path):
    if path.suffix.lower() == ".pptx":
        return read_pptx(path)
    if path.suffix.lower() != ".json":
        raise ValueError("supply deck.json or a .pptx file")
    deck = json.loads(path.read_text(encoding="utf-8-sig"), parse_float=Decimal)
    if not isinstance(deck, dict) or not isinstance(deck.get("slides"), list):
        raise TypeError("deck.json needs a slides array")
    tables = []
    for page, slide in enumerate(deck["slides"], 1):
        if not isinstance(slide, dict):
            raise TypeError(f"invalid slide {page}")
        layout = slide.get("layout")
        conference = layout in ("table", "table_figures", "paper_results")
        if "table" not in slide and not conference and layout != "results-table":
            continue
        t = slide.get("table")
        if conference:
            # compose.py uses a matrix, with row 1 as the visible header.
            if not isinstance(t, list) or not t or any(not isinstance(row, list) for row in t):
                tables.append({"slide": page, "table": 1, "error": "missing table matrix"})
                continue
            if any(isinstance(v, (list, dict, bool)) or v is None for row in t for v in row):
                tables.append({"slide": page, "table": 1, "error": "unsupported table cell"})
                continue
            t = {"columns": t[0], "rows": t[1:]}
        elif layout != "results-table":
            tables.append({"slide": page, "table": 1, "error": "table outside a supported layout"})
            continue
        if not isinstance(t, dict):
            tables.append({"slide": page, "table": 1, "error": "missing table structure"})
            continue
        if not isinstance(t.get("columns"), list):
            tables.append({"slide": page, "table": 1, "error": "missing table headers"})
            continue
        columns = []
        for col in t["columns"]:
            if isinstance(col, dict):
                unit = f" ({col['unit']})" if col.get("unit") else ""
                col = clean(col.get("label")) + unit
            columns.append(clean(col))
        rows = t.get("rows")
        if not isinstance(rows, list) or any(not isinstance(r, list) for r in rows):
            raise ValueError(f"invalid table rows on slide {page}")
        values = [[v.get("v") if isinstance(v, dict) else v for v in r] for r in rows]
        # JavaScript stringifies numeric identifiers (e.g. 1.0 as 1) during export.
        # Require text keys so the two files cannot silently refer to different source rows.
        if any(
            not isinstance(v, str)
            for row in values
            for col, v in zip(columns, row)
            if header(col) in DIMENSIONS
        ):
            tables.append(
                {
                    "slide": page,
                    "table": 1,
                    "error": "use text for model, dataset, split, version and setting",
                }
            )
            continue
        if any(isinstance(v, Decimal) and len(v.as_tuple().digits) > 15 for row in values for v in row):
            tables.append({"slide": page, "table": 1, "error": "store high-precision numbers as text"})
            continue
        tables.append({"slide": page, "table": 1, "columns": columns, "rows": values})
    return tables


def address(row, col):
    letters = ""
    while col:
        col, digit = divmod(col - 1, 26)
        letters = chr(65 + digit) + letters
    return letters + str(row)


def compare(cell, index):
    candidates = index.get(key(cell), [])
    cell["source_lines"] = [row["line"] for row in candidates]
    if not candidates:
        return "no source for this exact model, dataset, split, version, setting and metric"
    if len(candidates) != 1:
        return "duplicate source rows"
    src = candidates[0]
    cell.update(
        source_line=src["line"],
        source_ref=src.get("source", ""),
        source_value=src["value"],
        source_unit=src["unit"],
    )
    try:
        if not src["unit"]:
            return "missing source unit"
        expected, origin = number(src["value"], src["unit"].casefold().replace("％", "%"))
    except ValueError as exc:
        return f"source: {exc}"
    try:
        actual, scale = number(cell["actual"], cell["unit"])
    except ValueError as exc:
        return f"slide: {exc}"
    cell.update(
        unit=scale,
        expected=display(expected, scale),
        conversion=f"{origin}-to-{scale}" if origin != scale else None,
        status="match" if actual == expected else "mismatch",
        # Canonical values are also useful when checking potential swaps.
        fraction=display(actual, "fraction"),
        source_fraction=display(expected, "fraction"),
    )
    return ""


def check_table(table, index):
    location = {"slide": table["slide"], "table": table["table"]}
    review = dict(location, cell=None, status="review")
    if table.get("error"):
        return [dict(review, reason=table["error"])]
    columns, rows = table["columns"], table["rows"]
    names = list(map(header, columns))
    if not columns or not rows or any(len(r) != len(columns) for r in rows):
        return [dict(review, reason="empty or irregular table")]
    if (
        not all(names)
        or any(names.count(k) != 1 for k in REQUIRED_DIMENSIONS)
        or any(names.count(k) > 1 for k in OPTIONAL_DIMENSIONS)
    ):
        reason = "need unique Model, Dataset, Split and optional Version and Setting headers"
        return [dict(review, reason=reason)]
    dims = {name: i for i, name in enumerate(names) if name in DIMENSIONS}
    metrics = {i: metric_header(c) for i, c in enumerate(columns) if i not in dims.values()}
    if not metrics:
        return [dict(review, reason="missing metric headers")]
    counts = Counter(name for name, unit in metrics.values())
    ids = [{name: clean(row[i]) for name, i in dims.items()} for row in rows]
    occurrences = Counter(key(identity) for identity in ids)
    cells = []
    for ri, (row, identity) in enumerate(zip(rows, ids)):
        for ci, (metric, unit) in metrics.items():
            cell = dict(
                location,
                **identity,
                status="review",
                cell=address(ri + 2, ci + 1),
                field=f"table[{ri}][{ci}]",
                metric=metric or columns[ci],
                unit=unit,
                actual=clean(row[ci]),
            )
            if not metric:
                reason = "unsupported metric header"
            elif counts[metric] > 1:
                reason = "duplicate metric columns"
            elif not all(identity.values()):
                reason = "incomplete row identity"
            elif occurrences[key(identity)] > 1:
                reason = "duplicate slide rows"
            else:
                reason = compare(cell, index)
            if reason:
                cell["reason"] = reason
            cells.append(cell)
    mark_swaps(cells)
    return cells


def mark_swaps(cells):
    """Only label unique reciprocal pairs in the same table and evaluation context."""
    groups = defaultdict(list)
    for c in cells:
        if c["status"] == "review":
            continue
        context = (c["dataset"], c["split"], c.get("version"))
        # Vary just one of model, metric or setting. Never exchange across versions.
        groups[context, "model", c["metric"], c.get("setting")].append(c)
        groups[context, "metric", c["model"], c.get("setting")].append(c)
        if "setting" in c:
            groups[context, "setting", c["model"], c["metric"]].append(c)
    partners = defaultdict(list)
    for group in groups.values():
        by_value = defaultdict(list)
        shown = Counter(c["fraction"] for c in group)
        for c in group:
            by_value[c["source_fraction"]].append(c)
        for c in group:
            other = by_value[c["fraction"]]
            if (
                c["status"] == "mismatch"
                and shown[c["fraction"]] == shown[c["source_fraction"]] == 1
                and len(other) == 1
                and len(by_value[c["source_fraction"]]) == 1
                and other[0]["fraction"] == c["source_fraction"]
            ):
                partners[c["cell"]].append(other[0]["cell"])
    for c in cells:
        targets = partners[c["cell"]]
        if len(targets) == 1 and partners[targets[0]] == [c["cell"]]:
            c["swap_with"] = targets[0]


def detail(c):
    text = f"table {c['table']}" if c["table"] else "deck"
    if c["cell"]:
        identity = " / ".join(c[k] for k in (*DIMENSIONS, "metric") if c.get(k))
        text += f" {c['cell']} {identity}: {c['actual']}"
    if c.get("source_file"):
        text += f" · {c['source_file']}"
    if c.get("source_lines"):
        text += " · CSV line " + ", ".join(map(str, c["source_lines"]))
    if c.get("source_ref"):
        text += f" ({c['source_ref']})"
    if c.get("expected"):
        text += f" · expected {c['expected']}"
        if c.get("conversion"):
            text += f" (source {c['source_value']} {c['source_unit']})"
    if c.get("swap_with"):
        text += f" · possible swap with {c['swap_with']}"
    if c.get("reason"):
        text += " · " + c["reason"]
    return text


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate source map entry: {key}")
        result[key] = value
    return result


def mapped_sources(path, tables):
    """Resolve 1-based slide or slide:table selectors without guessing or merging sources."""
    bindings = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_keys)
    if not isinstance(bindings, dict) or not bindings:
        raise ValueError('Expected a nonempty JSON object, e.g. {"3":"paper-a.csv","6:1":"paper-b.csv"}')
    locations = {(t["slide"], t["table"]) for t in tables}
    mapped = {}
    for selector, filename in bindings.items():
        if not re.fullmatch(r"[1-9][0-9]*(?::[1-9][0-9]*)?", selector):
            raise ValueError(f"Invalid source map key {selector!r}: use SLIDE or SLIDE:TABLE")
        if not isinstance(filename, str) or Path(filename).suffix.lower() != ".csv":
            raise ValueError(f"Expected a CSV path for {selector}")
        page, _, number = selector.partition(":")
        targets = [
            loc for loc in locations if loc[0] == int(page) and (not number or loc[1] == int(number))
        ]
        if not targets:
            raise ValueError(f"No table for source map entry {selector}. Check the presentation order.")
        for loc in targets:
            if loc in mapped:
                raise ValueError(f"Overlapping source map entries for slide {loc[0]} table {loc[1]}")
            mapped[loc] = filename
    return mapped


def audit(deck, source=None, *, source_map=None):
    if (source is None) == (source_map is None):
        raise ValueError("Supply exactly one of --source and --source-map")
    tables = read_deck(deck)
    cells = []
    if source_map is None:
        index = read_source(source)
        for table in tables:
            cells.extend(check_table(table, index))
    else:
        files = mapped_sources(source_map, tables)
        indexes = {}
        for table in tables:
            location = table["slide"], table["table"]
            name = files.get(location)
            if name is None:
                cells.append(
                    {
                        "slide": location[0],
                        "table": location[1],
                        "cell": None,
                        "status": "review",
                        "reason": "no CSV assigned in source map",
                    }
                )
                continue
            csv_path = source_map.parent / name
            if csv_path not in indexes:
                if not csv_path.is_file():
                    raise ValueError(f"Missing or invalid CSV for slide {location[0]}: {name}")
                indexes[csv_path] = read_source(csv_path)
            for cell in check_table(table, indexes[csv_path]):
                # Keep relative paths so two papers named source.csv remain distinguishable.
                cell["source_file"] = Path(name).name if Path(name).is_absolute() else name
                cells.append(cell)
    if not cells:
        cells = [
            {
                "slide": None,
                "table": None,
                "cell": None,
                "status": "review",
                "reason": "no native tables found; images and text boxes are not checked",
            }
        ]
    for c in cells:
        c["detail"] = detail(c)
    tally = Counter(c["status"] for c in cells)
    summary = {
        "matched": tally["match"],
        "mismatched": tally["mismatch"],
        "review": tally["review"],
        "swaps": sum("swap_with" in c for c in cells) // 2,
    }
    return {
        "deck": deck.name,
        "source": (source_map or source).name,
        "tables": len(tables),
        "summary": summary,
        "cells": cells,
    }


def add_source_options(parser, *, required):
    group = parser.add_mutually_exclusive_group(required=required)
    group.add_argument("--source", type=Path, help="one independently verified CSV for all tables")
    group.add_argument("--source-map", type=Path, help="JSON mapping SLIDE or SLIDE:TABLE to CSV paths")
    parser.add_argument("--html", type=Path, help="save a new offline table report")


def run_audit(parser, deck, args, *, as_json=False):
    try:
        report = audit(deck, args.source, source_map=args.source_map)
        if args.html:
            html = render_report(report)
            with args.html.open("x", encoding="utf-8") as output:
                output.write(html)
    except (OSError, ValueError, TypeError, csv.Error) as exc:
        parser.error(str(exc))
    totals = report["summary"]
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for c in report["cells"]:
            location = f"slide {c['slide']} " if c["slide"] else ""
            print(f"{c['status'].upper()} {location}{c['detail']}")
        print(
            "{matched} matched, {mismatched} mismatched, {review} to review, "
            "{swaps} possible swap pair(s)".format(**totals)
        )
    return int(bool(totals["mismatched"] or totals["review"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("deck", type=Path, help="deck.json, talk brief, or an exported .pptx")
    add_source_options(parser, required=True)
    parser.add_argument("--json", action="store_true", help="emit machine-readable results")
    args = parser.parse_args()
    return run_audit(parser, args.deck, args, as_json=args.json)


if __name__ == "__main__":
    sys.exit(main())
