"""Read explicit local experiment exports and compute traceable, unit-aware statistics."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import itertools
import json
import math
import random
import re
import statistics
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

from audit_citations import unique_object
from audit_results import inside, load_results
from develop_paper import dump, fields, index, load, require

SOURCE = "statistics.csv"
COLUMNS = ["model", "dataset", "split", "metric", "unit", "value", "setting", "version"]
LEDGER = ["claim_id", *COLUMNS, "source_artifact", "source_locator", "status"]


def keys(obj, allowed):
    require(
        isinstance(obj, dict) and set(obj) <= set(allowed.split()),
        f"Unexpected fields in {allowed}",
    )


def number(value):
    require(type(value) in (str, float, int), "Expected numeric measurement")
    try:
        result = float(value)
    except ValueError:
        raise ValueError("Missing or invalid measurement") from None
    require(math.isfinite(result), "Nonfinite measurement")
    return result


def lookup(obj, path):
    for part in path.split("."):
        if isinstance(obj, list) and part.isdecimal():
            require(int(part) < len(obj), f"Missing field {path}")
            obj = obj[int(part)]
        else:
            require(isinstance(obj, dict) and part in obj, f"Missing field {path}")
            obj = obj[part]
    return obj


def records(raw, suffix, path):
    text = raw.decode("utf-8-sig")
    if suffix == ".csv":
        require(not path, "CSV has no nested record path")
        reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
        names = reader.fieldnames
        require(
            names and len(set(names)) == len(names) and all(s.strip() for s in names),
            "Bad CSV header",
        )
        for row in reader:
            require(None not in row and None not in row.values(), "Malformed CSV row")
            yield f"row {reader.line_num}", row
    elif suffix == ".jsonl":
        require(not path, "JSONL uses one record per line")
        for i, line in enumerate(text.splitlines(), 1):
            yield f"line {i}", json.loads(line, object_pairs_hook=unique_object)
    else:
        require(suffix == ".json", "Expected CSV, JSON or JSONL")
        obj = json.loads(text, object_pairs_hook=unique_object)
        items = lookup(obj, path) if path else obj
        if isinstance(items, dict):
            yield path or "$", items
        else:
            require(isinstance(items, list), "Expected JSON records")
            for i, item in enumerate(items):
                yield f"{path or '$'}[{i}]", item


def read_sources(plan, root):
    files = index(plan["sources"], "file", "sources")
    data = {}
    seen = set()
    for label, desc in files.items():
        keys(desc, "id file path sha256 rows")
        path = inside(root, desc["file"])
        require(
            path.is_file() and (path, desc.get("path")) not in seen,
            f"{label}: missing or repeated input",
        )
        seen.add((path, desc.get("path")))
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        require(desc.setdefault("sha256", sha) == sha, f"{label}: source changed")
        rows = list(records(raw, path.suffix.lower(), desc.get("path", "")))
        require(
            rows and all(isinstance(r, dict) for _, r in rows),
            f"{label}: missing or invalid records",
        )
        require(
            desc.setdefault("rows", len(rows)) == len(rows),
            f"{label}: row count changed",
        )
        data[label] = rows
    return data


def value(row, expr):
    if isinstance(expr, str):
        return number(lookup(row, expr))
    if isinstance(expr, dict):
        require(len(expr) == 1, "Expected a single operation")
        op, terms = next(iter(expr.items()))
        require(isinstance(terms, list) and len(terms) == 2, "Expected two operands")
        x, y = (value(row, t) for t in terms)
        if op == "ratio":
            require(y > 0, "Nonpositive denominator")
            return number(x / y)
        if op == "difference":
            return number(x - y)
        if op == "absolute_error":
            return number(abs(x - y))
        if op == "below":
            return float(x < y)
        if op == "above":
            return float(x > y)
        raise ValueError("Unknown operation")
    return number(expr)


def observation_id(row, path):
    token = lookup(row, path)
    require(type(token) in (str, int) and str(token).strip(), "Missing sampling key")
    return str(token).strip()


def percentile(sorted_values, q):
    x = q * (len(sorted_values) - 1)
    i = int(x)
    return sorted_values[i] + (x - i) * (sorted_values[math.ceil(x)] - sorted_values[i])


def inference(options, units, paired):
    keys(options, "independent seed draws confidence sign_flip")
    require(
        options.get("independent") is True and len(units) >= 2,
        "Independent units must be confirmed",
    )
    seed = options["seed"]
    draws = options["draws"]
    confidence = number(options.get("confidence", 0.95))
    require(
        type(seed) is int
        and type(draws) is int
        and 1000 <= draws <= 100000
        and 0 < confidence < 1,
        "Invalid resampling settings",
    )
    rng = random.Random(seed)
    n = len(units)
    if "sign_flip" in options:
        require(
            paired and options["sign_flip"] == "symmetric" and n <= 18,
            "Sign flips need paired symmetric differences and at most 18 units",
        )
    distribution = sorted(math.fsum(rng.choices(units, k=n)) / n for _ in range(draws))
    tail = (1 - confidence) / 2
    result = {
        "lower": percentile(distribution, tail),
        "upper": percentile(distribution, 1 - tail),
    }
    if "sign_flip" in options:
        observed = abs(math.fsum(units))
        extreme = sum(
            abs(math.fsum(s * v for s, v in zip(signs, units))) >= observed
            for signs in itertools.product((-1, 1), repeat=n)
        )
        result["p"] = extreme / (2**n)
    return result


def summarize(spec, data):
    keys(
        spec,
        "id source where include expected_rows model metric unit setting digits aggregate value unit_key repeat_key expected_units inference emit",
    )
    fields(spec, "source model metric unit setting aggregate", spec["id"])
    rows = data[spec["source"]]
    locators = []
    groups = defaultdict(dict)
    agg = spec["aggregate"]
    for field in ("expected_rows", "expected_units"):
        if field in spec:
            require(
                type(spec[field]) is int and spec[field] > 0,
                "Expected positive integer cardinality",
            )
    for field in ("unit_key", "repeat_key"):
        if field in spec:
            fields(spec, field, spec["id"])
    unit = spec.get("unit_key")
    repeat = spec.get("repeat_key")
    paired = agg == "paired_mean"
    require("expected_units" not in spec or unit, "Unit count needs a unit key")
    clustered = agg in ("unit_mean", "paired_mean")
    require(not repeat or unit, "A repeat needs a unit")
    require(not clustered or unit, "Declare the independent unit")
    require(
        "inference" not in spec or clustered, "Inference requires a unit-level mean"
    )
    require(
        agg
        in (
            "mean",
            "min",
            "max",
            "sum",
            "median",
            "sd",
            "count",
            "unit_mean",
            "paired_mean",
        ),
        "Unknown statistic",
    )
    require(
        not paired
        or isinstance(spec["value"], dict)
        and set(spec["value"]) == {"difference"},
        "Use within-row paired differences",
    )
    require(agg != "count" or "value" not in spec, "Count uses selected rows")
    filters = spec.get("where", {})
    require(isinstance(filters, dict), "Expected exact-match filters")
    for locator, row in rows:
        selected = {k: lookup(row, k) for k in filters}
        if any(
            type(selected[k]) is not type(v) or selected[k] != v
            for k, v in filters.items()
        ):
            continue
        if "include" in spec:
            gate = value(row, spec["include"])
            require(gate in (0, 1), "Selection must be binary")
            if not gate:
                continue
        k = observation_id(row, unit) if unit else locator
        t = observation_id(row, repeat) if repeat else ""
        require(t not in groups[k], f"{spec['id']}: duplicate unit/repeat")
        groups[k][t] = 1 if agg == "count" else value(row, spec["value"])
        locators.append(locator)
    require(
        len(locators) > 0 and spec["expected_rows"] == len(locators),
        f"{spec['id']}: check selected row count",
    )
    require(
        spec.get("expected_units", len(groups)) == len(groups),
        f"{spec['id']}: check unit count",
    )
    flat = [x for g in groups.values() for x in g.values()]
    values = (
        [statistics.mean(groups[k].values()) for k in sorted(groups)]
        if clustered
        else flat
    )
    if agg == "sd":
        require(len(values) > 1, "Sample SD needs two observations")
    fn = {
        "mean": statistics.mean,
        "median": statistics.median,
        "sd": statistics.stdev,
        "min": min,
        "max": max,
        "count": len,
        "sum": math.fsum,
        "unit_mean": statistics.mean,
        "paired_mean": statistics.mean,
    }[agg]
    stats = {"estimate": number(fn(values))}
    if "inference" in spec:
        stats.update(inference(spec["inference"], values, paired))
    return {
        "statistics": stats,
        "selected_rows": len(flat),
        "units": len(groups) if unit else None,
        "weighting": "equal unit" if clustered else "equal row",
        "source": spec["source"],
        "locators": locators,
    }


def csv_write(path, headers, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=headers, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def analyze(plan, root, out):
    keys(plan, "dataset split version sources analyses")
    fields(plan, "dataset split version", "experiment")
    data = read_sources(plan, root)
    rows = []
    ledger = []
    details = {}
    report = [
        "# Experiment statistics",
        "",
        "Each estimate uses the selection and weighting in experiment.json. Intervals resample whole units. No multiplicity adjustment.",
        "",
    ]
    for key, spec in index(plan["analyses"], "source", "analyses").items():
        detail = details[key] = summarize(spec, data)
        stats = detail["statistics"]
        aliases = spec.get("emit", {"estimate": key})
        require(
            set(aliases) == set(stats) and aliases["estimate"] == key,
            "Bind each statistic separately",
        )
        digits = spec.get("digits", 6)
        require(type(digits) is int and 0 <= digits <= 15, "Invalid precision")
        require(
            spec["unit"] in ("scalar", "count", "fraction", "percent", "points"),
            "Unknown scale",
        )
        report.extend(
            [
                f"## {key} · {spec['model']} · {spec['metric']}",
                "",
                f"{spec['aggregate']} · {detail['selected_rows']} rows · {detail['weighting']} · units {detail['units'] or 'unspecified'}",
                "",
            ]
        )
        if "inference" in spec:
            cfg = spec["inference"]
            report.extend(
                [
                    f"Percentile bootstrap {float(cfg.get('confidence', 0.95)):.2%}, draws {cfg['draws']}, seed {cfg['seed']}. Independence is analyst-declared. Inspect unit count before interpretation.",
                    "",
                ]
            )
        for name, x in stats.items():
            ident = aliases[name]
            require(
                isinstance(ident, str)
                and ident != "original"
                and re.fullmatch(r"[A-Za-z][\w.-]*", ident, re.ASCII),
                "Invalid result ID",
            )
            scale = spec["unit"] if name != "p" else "fraction"
            label = (
                spec["metric"]
                + {
                    "estimate": "",
                    "upper": " upper endpoint",
                    "lower": " lower endpoint",
                    "p": " two-sided sign-flip p",
                }[name]
            )
            if scale == "count":
                require(x.is_integer() and x >= 0, "Invalid count")
            if scale == "percent":
                x = number(x * 100)
            formatted = (
                f"{x:.{digits}f}".rstrip("0").rstrip(".") if digits else f"{x:.0f}"
            )
            if formatted == "-0":
                formatted = "0"
            if name == "p":
                require(float(formatted) > 0, "Increase p-value precision")
            common = {
                "model": spec["model"],
                "dataset": plan["dataset"],
                "split": plan["split"],
                "version": plan["version"],
                "setting": spec["setting"],
                "metric": label,
                "unit": scale,
                "value": formatted,
            }
            require(
                all(
                    v.strip() == v and "\n" not in v and "\r" not in v
                    for v in common.values()
                ),
                "Invalid experiment label",
            )
            rows.append(
                {
                    **common,
                    "source": f"{spec['source']} / {key}.{name} in statistics.json",
                }
            )
            ledger.append(
                {
                    **common,
                    "claim_id": ident,
                    "source_artifact": SOURCE,
                    "source_locator": f"row {1 + len(rows)}",
                    "status": "verified",
                }
            )
            report.append(f"- {ident} · {name} = {formatted} {scale}")
        report.append("")
    require(
        set(data) == {d["source"] for d in details.values()}, "Unused experiment input"
    )
    dump(out, "experiment.json", plan)
    dump(out, "statistics.json", details)
    dump(out, "statistics.md", "\n".join(report))
    csv_write(out / SOURCE, [*COLUMNS, "source"], rows)
    csv_write(out / "results_ledger.csv", LEDGER, ledger)
    evidence = {
        "sources": {
            SOURCE: {"sha256": hashlib.sha256((out / SOURCE).read_bytes()).hexdigest()}
        },
        "references": {},
    }
    dump(out, "evidence.json", evidence)
    errors = []
    load_results(out / "results_ledger.csv", out, evidence, errors)
    require(not errors, f"Invalid statistics: {errors[:1]}")
    return ledger


def publish(out, func):
    require(not out.exists() and not out.is_symlink(), "Choose a new output directory")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as directory:
        stage = Path(directory) / "result"
        stage.mkdir()
        func(stage)
        require(not out.exists() and not out.is_symlink(), "Output already exists")
        stage.rename(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "root", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        publish(args.out, lambda stage: analyze(load(args.plan), args.root, stage))
        print(f"Verified experiment records in {args.out}")
    except (
        ValueError,
        OSError,
        TypeError,
        AttributeError,
        KeyError,
        ArithmeticError,
        csv.Error,
    ) as exc:
        print(f"Cannot import experiment: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
