"""Check bibliography identity and maintain a reviewed link for each citation."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import unicodedata
from collections import defaultdict

from audit_results import inside
from integrity_gate import NUMERIC_CITE_RE, Finding, read_text
from reference_snapshot import PMLR, clean_id, endpoint, fetch

# Restrict the working bibliography to literal fields. Reject unsupported syntax
# rather than silently accepting partial metadata (including BibTeX macros).
ENTRY = re.compile(r"@([a-zA-Z]+)\s*[({]\s*([^,\s]+)\s*,")
FIELD = re.compile(r"([a-zA-Z][\w-]*)\s*=\s*")
CITE = re.compile(
    r"(?<![a-zA-Z0-9_.@/])@([a-zA-Z0-9_](?:[\w:.#$%&+?<>~/-]*[a-zA-Z0-9_])?)", re.ASCII
)


def bib_entries(text):
    text = re.sub(r"(?m)^\s*%[^\n]*", "", text.lstrip("\ufeff"))
    pos = 0
    while text[pos:].strip():
        start = re.compile(r"\s*").match(text, pos).end()
        entry = ENTRY.match(text, start)
        if not entry:
            raise ValueError(
                f"Unsupported BibTeX near line {text.count(chr(10), 0, start) + 1}"
            )
        end = "}" if "{" in entry[0] else ")"
        key, pos, fields = entry[2], entry.end(), {}
        while True:
            pos = re.compile(r"\s*").match(text, pos).end()
            if text.startswith(end, pos):
                pos += 1
                break
            field = FIELD.match(text, pos)
            if not field or field[1].lower() in fields:
                raise ValueError(f"{key}: malformed or duplicate BibTeX field")
            i = field.end()
            if text[i : i + 1] in ('"', "{"):
                opening = text[i]
                depth, pos = 0, i + 1
                while pos < len(text):
                    char = text[pos]
                    if char == "\\":
                        pos += 2
                        continue
                    if not depth and char == ("}" if opening == "{" else '"'):
                        break
                    depth += int(char == "{") - int(char == "}")
                    pos += 1
                value = text[i + 1 : pos]
                pos += 1
            else:
                digits = re.compile(r"\d+").match(text, i)
                if not digits:
                    raise ValueError(f"{key}: brace or quote literal fields")
                value, pos = digits[0], digits.end()
            fields[field[1].lower()] = " ".join(value.split())
            pos = re.compile(r"\s*").match(text, pos).end()
            if text.startswith(",", pos):
                pos += 1
            elif not text.startswith(end, pos):
                raise ValueError(f"{key}: missing comma or unclosed BibTeX")
        yield key, fields


def text_id(value):
    value = unicodedata.normalize("NFKC", value).casefold().replace(r"\&", "&")
    return " ".join(value.replace("{", "").replace("}", "").split())


def author_id(value):
    parts = value.split(",", 1)
    return text_id(" ".join(reversed(parts)))


def unique_object(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError("Duplicate evidence JSON key")
    return record


def read_evidence(path):
    data = json.loads(read_text(path), object_pairs_hook=unique_object)
    if not isinstance(data, dict) or any(
        not isinstance(data.get(k), dict) for k in ("references", "sources")
    ):
        raise ValueError("Expected evidence JSON with references and sources objects")
    return data


def check_record(key, fields, meta, online, errors):
    if not isinstance(meta, dict):
        raise TypeError(f"Missing metadata for {key}")
    identifier = meta.get("identifier")
    if not isinstance(identifier, str) or meta.get("provider_url") != endpoint(
        identifier
    ):
        raise ValueError(f"{key}: invalid metadata provider")
    if online:
        try:
            remote = fetch(identifier)
        except (ValueError, OSError) as exc:
            errors.append(Finding("reference-unavailable", key, str(exc)))
        else:
            if any(remote[field] != meta.get(field) for field in remote):
                errors.append(
                    Finding(
                        "reference-snapshot-changed",
                        key,
                        "Check against current publication record",
                    )
                )
            meta = remote
    if not all(
        isinstance(meta.get(x), str) and meta[x].strip()
        for x in ("title", "year", "venue")
    ):
        raise ValueError(f"{key}: incomplete metadata")
    if (
        not isinstance(meta.get("authors"), list)
        or not meta["authors"]
        or not all(isinstance(a, str) and a.strip() for a in meta["authors"])
    ):
        raise ValueError(f"{key}: incomplete author record")
    actual = {k: text_id(fields.get(k, "")) for k in ("title", "year")}
    actual["authors"] = [
        author_id(a)
        for a in re.split(" and ", fields.get("author", ""), flags=re.IGNORECASE)
    ]
    actual["venue"] = text_id(fields.get("journal") or fields.get("booktitle", ""))
    expected = {k: text_id(meta[k]) for k in ("title", "year", "venue")}
    expected["authors"] = list(map(author_id, meta["authors"]))
    if PMLR.fullmatch(identifier):
        actual.update(url=fields.get("url", ""), doi=fields.get("doi", ""))
        expected.update(url=identifier, doi="")
    else:
        actual["doi"] = clean_id(fields.get("doi", "")).casefold()
        expected["doi"] = identifier.casefold()
    for name, wanted in expected.items():
        if wanted != actual[name]:
            errors.append(
                Finding(
                    "reference-mismatch",
                    key,
                    f"{name}: {actual[name]!r}, expected {wanted!r}",
                )
            )
    return identifier


def check_pages(key, ref, pdf_dir, errors):
    pages = ref.get("pages", {})
    if (
        not isinstance(pages, dict)
        or not pages
        or not all(
            re.fullmatch("[1-9][0-9]*", n) and isinstance(s, str) and s.strip()
            for n, s in pages.items()
        )
    ):
        raise ValueError(f"{key}: missing page evidence")
    if not pdf_dir:
        return
    pdf = inside(pdf_dir, ref["pdf"])
    if pdf.suffix.lower() != ".pdf" or hashlib.sha256(
        pdf.read_bytes()
    ).hexdigest() != ref.get("sha256"):
        errors.append(Finding("pdf-changed", key, "PDF differs from reviewed version"))
        return
    for page, excerpt in pages.items():
        try:
            run = subprocess.run(
                ["pdftotext", "-layout", "-f", page, "-l", page, str(pdf), "-"],
                capture_output=True,
                check=True,
                timeout=30,
            )
        except subprocess.SubprocessError as exc:
            raise ValueError(f"{key}: cannot read PDF page {page}") from exc
        if text_id(excerpt) not in text_id(run.stdout.decode("utf-8")):
            errors.append(
                Finding("passage-mismatch", key, f"Excerpt absent from PDF page {page}")
            )


def audit_citations(body, draft, bib, evidence, trace, online, pdf_dir, errors, allow):
    entries, ids, verified, cited = {}, {}, [], set()
    refs = evidence["references"]
    records = []
    for key, fields in bib_entries(read_text(bib)):
        if key in entries:
            errors.append(Finding("duplicate-citekey", bib.name, key))
            continue
        entries[key] = fields
        if key not in refs:
            errors.append(
                Finding("reference-unverified", key, "Missing publisher snapshot")
            )
            continue
        ref = refs[key]
        if not isinstance(ref, dict):
            raise TypeError(f"{key}: malformed evidence")
        start = len(errors)
        identifier = check_record(key, fields, ref.get("metadata"), online, errors)
        records.append(
            {
                "citekey": key,
                "identifier": identifier,
                "provider": ref["metadata"]["provider_url"],
                "matched": len(errors) == start,
            }
        )
        if identifier.casefold() in ids:
            errors.append(
                Finding("duplicate-reference", key, ids[identifier.casefold()])
            )
        ids[identifier.casefold()] = key
        check_pages(key, ref, pdf_dir, errors)
    by_line = defaultdict(list)
    for t in trace:
        by_line[t["line"]].append(t)
    for number, line in body:
        keys = {m[1] for m in CITE.finditer(line)}
        loc = f"{draft.name}:{number}"
        if NUMERIC_CITE_RE.search(line):
            errors.append(
                Finding(
                    "citation-style-review",
                    loc,
                    "Use Pandoc citekeys in the working manuscript",
                )
            )
        cited.update(keys)
        for key in sorted(keys):
            if key not in entries:
                errors.append(Finding("citation-without-entry", loc, key))
                continue
            if key not in refs:
                continue
            ref = refs[key]
            supports = ref.get("support", [])
            if not isinstance(supports, list) or not all(
                isinstance(s, dict) for s in supports
            ):
                raise ValueError(f"{key}: malformed support")
            matches = [
                s
                for s in supports
                if s.get("statement") == line.strip() and s.get("status") == "verified"
            ]
            if len(matches) != 1:
                errors.append(
                    Finding(
                        "citation-support-review",
                        loc,
                        f"{key}: new, edited or unreviewed claim, check against original",
                    )
                )
                continue
            link = matches[0]
            locator = link.get("locator", "")
            page = re.fullmatch(r"p\. ([1-9]\d*) (.+)", locator)
            if (
                not page
                or not isinstance(link.get("excerpt"), str)
                or not link["excerpt"].strip()
                or link["excerpt"] not in ref["pages"].get(page[1], "")
            ):
                errors.append(
                    Finding(
                        "citation-locator", loc, f"{key}: passage absent at {locator}"
                    )
                )
                continue
            source_rows = [x for x in by_line[number] if x["citekey"] == key]
            if sorted(link.get("claims", [])) != sorted(
                x["claim"] for x in source_rows
            ) or any(
                not re.search(re.escape(locator) + r"(?![A-Za-z0-9])", x["evidence"])
                for x in source_rows
            ):
                errors.append(
                    Finding(
                        "citation-result-link",
                        loc,
                        f"{key}: source figure or result ID differs",
                    )
                )
                continue
            verified.append(
                {
                    "location": loc,
                    "citekey": key,
                    "locator": locator,
                    "excerpt": link["excerpt"],
                    "statement": line.strip(),
                    "claims": link.get("claims", []),
                }
            )
        for item in by_line[number]:
            if keys and item["citekey"] and item["citekey"] not in keys:
                errors.append(
                    Finding(
                        "wrong-attribution",
                        loc,
                        f"{item['claim']} requires {item['citekey']}",
                    )
                )
    for key in sorted(entries.keys() - cited - allow):
        errors.append(Finding("entry-never-cited", bib.name, f"{key} never cited"))
    for key in sorted({item["citekey"] for item in trace if item["citekey"]} - cited):
        errors.append(Finding("source-not-cited", draft.name, key))
    confirmed = {(item["citekey"], item["statement"]) for item in verified}
    for key in sorted(cited & entries.keys() & refs.keys()):
        for support in refs[key].get("support", []):
            if (
                support.get("status") == "verified"
                and (key, support.get("statement")) not in confirmed
            ):
                errors.append(
                    Finding(
                        "citation-link-stale",
                        key,
                        f"Reviewed line changed or dropped at {support.get('locator', '?')}. Check attribution.",
                    )
                )
    return verified, records
