"""Trace Markdown measurements to independent, keyed CSV records (stdlib only)."""

from __future__ import annotations

import csv
import hashlib
import io
import re
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

from integrity_gate import Finding, read_text

DIMENSIONS = ("model", "dataset", "split", "setting", "metric", "version")
REQUIRED = {"model", "dataset", "split", "metric", "unit", "value"}
LEDGER = REQUIRED | {"claim_id", "source_artifact", "source_locator", "status"}
DIGITS = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+"
SCALAR = re.compile(rf"[+\-−]?(?:{DIGITS})(?:[eE][+\-]?\d+)?")
TOKEN = re.compile(
    rf"(?<![a-zA-Z0-9_.])(?P<count>[nN]\s*[=＝]\s*)?"
    rf"(?P<value>{SCALAR.pattern})(?![0-9_]|\.\d)"
    r"(?:\s*(?P<unit>[%％]|percentage points?|points?|pp\b|ms\b|seconds?\b|mm\b|cm\b|kg\b|mg\b|"
    r"patients?\b|participants?\b|samples?\b|cases?\b|subjects?\b|例|名))?",
    re.IGNORECASE,
)
MARKER = re.compile(r"\s*<!--\s*result:([a-zA-Z0-9_.-]+)\s*-->")
EXCLUDE = re.compile(
    r"\[(?:PENDING|UNVERIFIED)[^\]]*\]|\[[^\[\]]*@[^\[\]]*\]|"
    r"(?<=\])\([^)]*\)|https?://\S+|\b10\.\d{4,9}/\S+|(?<!\w)@[\w.:/-]+"
)
SCOPE = re.compile(
    r"\b(?:mean|median|cohort[- ]wide|averaged|average|all patients)\b|均值|平均|中位数|所有患者",
    re.IGNORECASE,
)
SIGNIFICANCE = re.compile(
    r"\b(?:statistically significant|significantly (?:better|higher|lower|superior|"
    r"outperform\w*|improv\w*))\b|显著(?:优于|提升|降低|提高|改善)",
    re.IGNORECASE,
)
UNITS = {
    "%": "percent",
    "％": "percent",
    "percentage": "percent",
    "proportion": "fraction",
    "point": "points",
    "percentage points": "points",
    "percentage point": "points",
    "pp": "points",
    "second": "s",
    "seconds": "s",
}


def norm(value):
    return " ".join(value.casefold().split())


def unit(raw):
    name = norm(raw)
    if re.fullmatch(r"patients?|participants?|samples?|cases?|subjects?|例|名", name):
        return "count"
    return UNITS.get(name, name)


def decimal(raw):
    if not SCALAR.fullmatch(raw):
        raise ValueError(f"Expected one signed numeric value, got {raw!r}")
    try:
        return Decimal(raw.replace("−", "-").replace(",", ""))
    except InvalidOperation as exc:
        raise ValueError(f"Out of range value {raw!r}") from exc


def identity(row):
    return tuple(norm(row.get(k, "")) for k in DIMENSIONS)


def inside(root, name):
    base = root.resolve()
    path = (base / name).resolve()
    if not name or Path(name).is_absolute() or not path.is_relative_to(base):
        raise ValueError("Expected a relative path inside the evidence directory")
    return path


def rows(text, label, columns):
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), strict=True)
    names = reader.fieldnames or []
    missing = columns.difference(names)
    if missing or len(names) != len(set(names)):
        raise ValueError(f"{label}: duplicate header or missing {sorted(missing)}")
    for row in reader:
        if None in row or None in row.values():
            raise ValueError(f"{label}:{reader.line_num}: malformed CSV row")
        yield reader.line_num, {k: v.strip() for k, v in row.items()}


def load_results(ledger, root, evidence, errors):
    sources, results, used = {}, {}, {}
    for n, row in rows(read_text(ledger), ledger.name, LEDGER):
        loc = f"{ledger.name}:{n}"
        key, name = row["claim_id"], row["source_artifact"]
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+", key) or key in results:
            raise ValueError(f"{loc}: missing, invalid or duplicate claim_id {key!r}")
        if not all(row[k] for k in LEDGER):
            raise ValueError(f"{loc}: incomplete result")
        if row["status"].casefold() != "verified":
            errors.append(Finding("result-unverified", loc, key))
        if row.get("dispersion"):
            errors.append(
                Finding(
                    "dispersion-review",
                    loc,
                    f"{key}: bind each interval endpoint separately",
                )
            )
        if identity(row) in used:
            errors.append(
                Finding(
                    "duplicate-experiment", loc, f"{key} also in {used[identity(row)]}"
                )
            )
        used[identity(row)] = loc
        row["number"] = decimal(row["value"])
        row["scale"] = unit(row["unit"])
        results[key] = row
        row["direction"] = ""
        info = evidence["sources"].get(name)
        if not info:
            errors.append(Finding("source-unregistered", loc, name))
            continue
        if not isinstance(info, dict):
            raise TypeError(f"Bad source descriptor for {name}")
        row["direction"] = info.get("direction", "")
        if row["direction"] not in ("higher", "lower", ""):
            raise ValueError("Unknown metric direction")
        row["scope"] = info.get("scope", "")
        row["citekey"] = info.get("citekey", "")
        if row["citekey"] and row["citekey"] not in evidence["references"]:
            errors.append(Finding("source-reference-missing", loc, name))
        if name not in sources:
            file = inside(root, name)
            if file.suffix.lower() != ".csv" or not file.is_file():
                raise ValueError(f"Missing or unsupported independent source: {name}")
            if file.samefile(ledger):
                raise ValueError("Ledger cannot be its own source")
            raw = file.read_bytes()
            if hashlib.sha256(raw).hexdigest() != info.get("sha256"):
                errors.append(
                    Finding("source-changed", name, "SHA-256 differs from reviewed CSV")
                )
            data = dict(rows(raw.decode("utf-8"), name, REQUIRED))
            sources[name] = data, Counter(map(identity, data.values()))
        data, counts = sources[name]
        match = re.fullmatch(r"(?:row |L)(\d+)", row["source_locator"], re.IGNORECASE)
        pos = int(match[1]) if match else 0
        source = data.get(pos)
        if source is None:
            errors.append(
                Finding(
                    "source-locator", loc, f"{name}: {row['source_locator']} absent"
                )
            )
            continue
        row["origin"] = f"{name}:{pos}"
        row["note"] = source.get("source", "")
        if counts[identity(source)] != 1:
            errors.append(
                Finding(
                    "source-ambiguous", loc, f"{key}: multiple rows for {row['origin']}"
                )
            )
        for k in DIMENSIONS + ("unit", "value"):
            cast = decimal if k == "value" else unit if k == "unit" else norm
            if cast(row.get(k, "")) != cast(source.get(k, "")):
                errors.append(
                    Finding(
                        "source-mismatch",
                        loc,
                        f"{key} {k}={row.get(k)!r}, {row['origin']} has {source.get(k)!r}",
                    )
                )
        if source.get("status", "verified").casefold() != "verified":
            errors.append(Finding("source-unverified", loc, row["origin"]))
    if not results:
        raise ValueError("Empty result ledger")
    return results


def entities(values):
    options = "|".join(re.escape(s) for s in sorted(values, key=lambda s: (-len(s), s)))
    return (
        re.compile(r"(?<![a-z0-9_])(?:" + options + r")(?![a-z0-9_])", re.IGNORECASE)
        if options
        else None
    )


HEADERS = {
    "模型": "model",
    "数据集": "dataset",
    "划分": "split",
    "指标": "metric",
    "设置": "setting",
    "版本": "version",
    "单位": "unit",
}
SPLIT_NAMES = {
    "外部": "external",
    "内部": "internal",
    "训练集": "train",
    "测试集": "test",
    "验证集": "validation",
}
SPLITS = {
    "external",
    "internal",
    "train",
    "test",
    "validation",
    "development",
    "dev",
    "training",
    "val",
    *SPLIT_NAMES,
}
DIRECTION = re.compile(
    r"\b(?:outperform(?:ed|s)?|(?:better|worse|higher|lower) than|superior to|inferior to)\b|优于|劣于|高于|低于",
    re.IGNORECASE,
)


def check_direction(line, results, vocab, loc, errors):
    """Only assert a direction for simple comparisons with two identifiable arms."""
    match = DIRECTION.search(line)
    if not match:
        return
    dim = "model"
    for field in ("model", "setting"):
        if vocab[field] and len(set(vocab[field].findall(line))) == 2:
            dim = field
            break
    arms = []
    for phrase in (line[: match.start()], line[match.end() :]):
        names = set(vocab[dim].findall(phrase))
        group = [r for r in results.values() if norm(r.get(dim, "")) in names]
        for field in ("dataset", "metric", "split", "version", "setting", "model"):
            if (
                field != dim
                and vocab[field]
                and (values := set(vocab[field].findall(line)))
            ):
                group = [r for r in group if norm(r.get(field, "")) in values]
        if len(group) != 1:
            break
        arms.append(group[0])
    if (
        len(arms) != 2
        or arms[0]["scale"] != arms[1]["scale"]
        or any(
            norm(arms[0].get(k, "")) != norm(arms[1].get(k, ""))
            for k in DIMENSIONS
            if k != dim
        )
        or re.search(r"\b(?:not|never|no)\b|并未|不|未", line)
    ):
        errors.append(
            Finding(
                "comparison-review", loc, "Check comparator and experimental context"
            )
        )
        return
    a, b = arms
    word = match[0]
    if word in ("higher than", "lower than", "高于", "低于"):
        higher = word in ("higher than", "高于")
    elif a["direction"] and a["direction"] == b["direction"]:
        higher = (a["direction"] == "higher") != (
            word in ("worse than", "inferior to", "劣于")
        )
    else:
        errors.append(Finding("comparison-review", loc, "Metric direction missing"))
        return
    if not (a["number"] > b["number"] if higher else a["number"] < b["number"]):
        errors.append(
            Finding(
                "direction-conflict",
                loc,
                f"{a['claim_id']}={a['value']} vs {b['claim_id']}={b['value']}",
            )
        )


def contexts(body):
    """Yield each prose line or Markdown cell, keeping its header and row labels."""
    section, headers = "Body", []
    for i, (number, line) in enumerate(body):
        if line.startswith("#"):
            section = line.lstrip("# ").strip()
        if (
            "|" in line
            and i + 1 < len(body)
            and re.fullmatch(
                r"\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)+\|?\s*", body[i + 1][1]
            )
        ):
            headers = line.strip().strip("|").split("|")
            continue
        if headers and "|" in line:
            if set(line.strip()) <= set(" |:-"):
                continue
            cells = line.strip().strip("|").split("|")
            if len(cells) != len(headers):
                raise ValueError(f"Malformed table row at line {number}")
            fields = {
                HEADERS.get(norm(h), norm(h)): norm(c.strip(" *"))
                for h, c in zip(headers, cells)
            }
            labels = " ".join(s for s in cells if not TOKEN.search(s))
            for col, (header, cell) in enumerate(zip(headers, cells), 1):
                yield (
                    number,
                    f"Table / {section}",
                    col,
                    cell,
                    f"{header} {labels}",
                    fields,
                )
            continue
        headers = []
        label = (
            "Caption / " + section
            if re.match(
                r"^\s*[*_]*(?:fig(?:ure)?\.?\s*\d|图\s*\d|!\[|: )", line, re.IGNORECASE
            )
            else section
        )
        yield number, label, 0, line, "", {}


def resolve(results, vocab, local, line, explicit, fields, pair):
    # No numeric lookup: the claimed value must never decide which row to check.
    candidates = {explicit} & results.keys() if explicit else set(results)
    matched = set()
    for dim, pattern in vocab.items():
        if dim in fields:
            names = {fields[dim]}
        elif not pattern:
            continue
        elif (
            pair
            and len(ordered := list(dict.fromkeys(pattern.findall(line)))) == pair[1]
        ):
            names = {ordered[pair[0]]}
        else:
            names = set(pattern.findall(local)) or set(pattern.findall(line))
        if not names:
            continue
        if len(names) != 1 and not explicit:
            return None
        matched.add(dim)
        if dim == "split":
            names = {SPLIT_NAMES.get(x, x) for x in names}
            candidates = {
                k
                for k in candidates
                if SPLIT_NAMES.get(norm(results[k][dim]), norm(results[k][dim]))
                in names
            }
        else:
            candidates = {
                k for k in candidates if norm(results[k].get(dim, "")) in names
            }
    if not explicit and not {"model", "dataset", "metric"}.issubset(matched):
        return None
    return next(iter(candidates)) if len(candidates) == 1 else None


def audit_results(body, draft, results, errors):
    vocab = {
        dim: entities({norm(row[dim]) for row in results.values() if row.get(dim)})
        for dim in DIMENSIONS
    }
    vocab["split"] = entities(SPLITS | {norm(r["split"]) for r in results.values()})
    trace, seen = [], {}
    for number, section, col, cell, labels, fields in contexts(body):
        loc = f"{draft.name}:{number}" + (f" col {col}" if col else "")
        clean = EXCLUDE.sub(lambda m: " " * len(m[0]), cell)
        if not col:
            check_direction(norm(clean), results, vocab, loc, errors)
        if SIGNIFICANCE.search(clean):
            errors.append(
                Finding(
                    "inference-review",
                    loc,
                    "Review significance against a reported test",
                )
            )
        markers = {m.start() for m in MARKER.finditer(clean)}
        if clean.count("<!--result:") > len(markers):
            errors.append(Finding("orphan-marker", loc, "Invalid result marker"))
        tokens = [
            t
            for t in TOKEN.finditer(clean)
            if (
                MARKER.match(clean, t.end())
                or t["count"]
                or t["unit"]
                or re.search(r"[.eE]", t["value"])
                or (col and clean.strip(" *\t") == t["value"])
                or re.search(
                    r"(?:accuracy|dice|auc|score|scored|reached|准确率|得分)(?:\s+(?:of|was|is))?[\s=＝为:：]*$",
                    clean[: t.start()],
                    re.IGNORECASE,
                )
            )
        ]
        paired = len(tokens) > 1 and re.search(
            r"\brespectively\b|分别", clean, re.IGNORECASE
        )
        for index, token in enumerate(tokens):
            raw = token["value"]
            marker = MARKER.match(clean, token.end())
            if marker:
                markers.discard(marker.start())
            context = norm(f"{clean} {labels}")
            before, after = clean[: token.start()], clean[token.end() :]
            sep = r"\s+(?:and|versus|vs\.?|while|whereas|but)\s+|[,;，；。]|(?<=\.)\s+|以及|而"
            local = norm(
                re.split(sep, before, flags=re.IGNORECASE)[-1]
                + " "
                + re.split(sep, after, maxsplit=1, flags=re.IGNORECASE)[0]
                + " "
                + labels
            )
            claim = resolve(
                results,
                vocab,
                local,
                context,
                marker[1] if marker else "",
                fields,
                (index, len(tokens)) if paired else None,
            )
            if not claim:
                errors.append(
                    Finding(
                        "result-unbound",
                        loc,
                        f"{token[0]}: missing, ambiguous or conflicting labels",
                    )
                )
                continue
            row = results[claim]
            scale = unit(token["unit"] or ("count" if token["count"] else ""))
            if "unit" in fields:
                if scale and unit(fields["unit"]) != scale:
                    errors.append(
                        Finding("unit-conflict", loc, "Unit column differs from value")
                    )
                scale = unit(fields["unit"])
            if not scale and col and ("%" in labels or "％" in labels):
                scale = "percent"
            if not scale and row["scale"] in ("fraction", "scalar", "count"):
                scale = row["scale"]
            actual = decimal(raw)
            displayed_scale = scale
            if scale == "percent" and row["scale"] == "fraction":
                actual = Decimal(
                    (
                        actual.as_tuple().sign,
                        actual.as_tuple().digits,
                        actual.as_tuple().exponent - 2,
                    )
                )
                scale = "fraction"
            item = {
                "location": loc,
                "line": number,
                "section": section,
                "claim": claim,
                "experiment": {k: row[k] for k in DIMENSIONS if row.get(k)},
                "actual": raw,
                "unit": displayed_scale,
                "expected": row["value"],
                "expected_unit": row["scale"],
                "source": row.get("origin", ""),
                "evidence": row.get("note", ""),
                "citekey": row.get("citekey", ""),
                "matched": (actual, scale) == (row["number"], row["scale"]),
            }
            trace.append(item)
            if row.get("scope") == "example" and SCOPE.search(context):
                errors.append(
                    Finding(
                        "scope-review",
                        loc,
                        f"{claim}: single example, check any aggregate claim",
                    )
                )
            if not item["matched"]:
                errors.append(
                    Finding(
                        "result-mismatch",
                        loc,
                        f"{claim} {raw} {displayed_scale or '?'} vs {row['value']} {row['scale']} at {item['source']}",
                    )
                )
            previous = seen.setdefault(claim, (actual, scale, loc, section))
            if previous[:2] != (actual, scale):
                errors.append(
                    Finding(
                        "inconsistent-result",
                        loc,
                        f"{claim} {section} {raw} {displayed_scale} conflicts with {previous[3]} {previous[2]} {previous[0]} {previous[1]}",
                    )
                )
        if markers:
            errors.append(
                Finding(
                    "orphan-marker",
                    loc,
                    "Result marker must immediately follow its value",
                )
            )
    for key in sorted(results.keys() - seen.keys()):
        errors.append(Finding("unused-result", draft.name, key))
    detect_swaps(trace, results, errors)
    return trace


def detect_swaps(trace, results, errors):
    bad = defaultdict(list)
    for t in trace:
        if not t["matched"] and t["unit"] == t["expected_unit"]:
            row = results[t["claim"]]
            group = (
                t["section"],
                *[norm(row[k]) for k in ("dataset", "split", "metric")],
                t["unit"],
            )
            bad[group, decimal(t["actual"]), decimal(t["expected"])].append(t)
    for (group, left, right), items in bad.items():
        others = bad.get((group, right, left), [])
        if left < right and len(items) == len(others) == 1:
            a, b = items[0], others[0]
            if a["claim"] != b["claim"]:
                errors.append(
                    Finding(
                        "possible-swap",
                        a["location"],
                        f"{a['claim']} <-> {b['claim']} at {b['location']} ({left}, {right})",
                    )
                )
