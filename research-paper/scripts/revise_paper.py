"""Replay an evidence-bound review, apply a checked edit plan and re-audit a new paper."""

from __future__ import annotations

import argparse
import copy
import csv
import difflib
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

from audit_results import inside
from develop_paper import audit, build, digest, dump, fields, index, load, require
from experiment import SOURCE, analyze, csv_write, keys, publish
from integrity_gate import read_text

PLACE = re.compile(r"\{\{((?:setting:)?[A-Za-z][\w.-]*)\}\}", re.ASCII)


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def statistics(args, out):
    if not args.experiment:
        require(not args.data_root, "Provide --experiment with --data-root")
        return [], None
    require(args.data_root, "Supply --data-root for the raw export replay")
    folder = out / "experiment"
    folder.mkdir()
    ledger = analyze(load(args.experiment / "experiment.json"), args.data_root, folder)
    hashes = {}
    for path in sorted(folder.iterdir()):
        hashes[path.name] = checksum(path)
        require(
            hashes[path.name] == checksum(args.experiment / path.name),
            f"Analysis changed: {path.name}",
        )
    return ledger, digest(json.dumps(hashes, sort_keys=True))


def prepare_paper(args, out, extra):
    folder = out / "paper"
    folder.mkdir()
    project = args.project
    sources = args.source_root or project
    evidence = load(out / "reviewed/evidence.json")
    for name in evidence["sources"]:
        path = inside(folder, name)
        require(path.suffix.lower() == ".csv" and not path.exists(), "Source collision")
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(inside(sources, name), path)
    for path in [project / "references.bib", *project.glob("checklist_*.md")]:
        require(
            not path.is_symlink() and path.is_file(), "Expected local project files"
        )
        shutil.copyfile(path, folder / path.name)
    with (project / "results_ledger.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        reader = csv.DictReader(stream, strict=True)
        old = list(reader)
        columns = reader.fieldnames
    require(
        columns and not (folder / "results_ledger.csv").exists(),
        "Missing or colliding ledger",
    )
    if extra:
        name = SOURCE
        n = 1
        while (folder / name).exists():
            n += 1
            name = f"statistics-{n}.csv"
        shutil.copyfile(out / "experiment" / SOURCE, folder / name)
        evidence["sources"][name] = load(out / "experiment/evidence.json")["sources"][
            SOURCE
        ]
        extra = [{**row, "source_artifact": name} for row in extra]
        columns = list(dict.fromkeys([*columns, *extra[0]]))
    dump(folder, "evidence.json", evidence)
    csv_write(folder / "results_ledger.csv", columns, old + extra)
    mapping = {r["claim_id"]: r for r in old + extra}
    require(len(mapping) == len(old) + len(extra), "Result ID collision")
    return mapping


def render_edit(template, match, mapping, key):
    ids = []

    def replace(m):
        ident = m[1]
        if ident == "original":
            return match
        if ident.startswith("setting:"):
            target = ident.split(":")[1]
            require(
                target in mapping and "{{" + target + "}}" in template,
                "Setting needs its result",
            )
            return mapping[target]["setting"]
        require(ident in mapping, f"{key}: unknown result {ident}")
        ids.append(ident)
        row = mapping[ident]
        unit = {"percent": "%", "points": " points"}.get(row["unit"], "")
        return f"{row['value']}{unit}<!--result:{ident}-->"

    replacement = PLACE.sub(replace, template)
    return replacement, ids


def apply_changes(text, actions, changes, mapping):
    """All locations refer to the same frozen input, never to a previous replacement."""
    items = index(changes, "state reply", "replies")
    require(
        set(items) == {a["id"] for a in actions},
        "Address every and only the reviewed issues",
    )
    edits = []
    for action in actions:
        key = action["id"]
        item = items[key]
        keys(item, "id state reply remaining edits")
        status = item["state"]
        require(status in {"addressed", "partial", "open"}, f"{key}: invalid state")
        patches = item["edits"]
        require(
            isinstance(patches, list) and bool(patches) == (status != "open"),
            f"{key}: check edits and state",
        )
        if status != "addressed":
            fields(item, "remaining", key)
        else:
            require(
                not item.get("remaining"),
                f"{key}: pending evidence needs partial status",
            )
        for patch in patches:
            keys(patch, "match replace")
            fields(patch, "match replace", key)
            match = patch["match"]
            template = patch["replace"]
            require(text.count(match) == 1, f"{key}: stale or ambiguous match")
            require(
                "{{original}}" not in match and template.count("{{original}}") <= 1,
                "Invalid original token",
            )
            residue = PLACE.sub("", template)
            require(
                "{{" not in residue and "}}" not in residue and "<!--" not in residue,
                "Malformed edit or marker",
            )
            require(
                not re.search(r"(?<![a-zA-Z0-9])\d", residue),
                f"{key}: supply numeric edits through result placeholders",
            )
            replacement, ids = render_edit(template, match, mapping, key)
            require(match.strip() != replacement.strip(), f"{key}: no change")
            start = text.index(match)
            edits.append(
                {
                    "start": start,
                    "end": start + len(match),
                    "before": match,
                    "after": replacement,
                    "issue": key,
                    "results": ids,
                }
            )
    pieces = []
    cursor = 0
    for edit in sorted(edits, key=lambda e: e["start"]):
        require(cursor <= edit["start"], "Overlapping edits")
        pieces.append(text[cursor : edit["start"]])
        first = sum(s.count("\n") for s in pieces) + 1
        before, after = edit["before"].splitlines(), edit["after"].splitlines()
        changed = []
        for tag, _, _, lo, hi in difflib.SequenceMatcher(
            None, before, after, autojunk=False
        ).get_opcodes():
            if tag != "equal":
                changed.extend(first + i for i in range(lo, hi) if after[i].strip())
        edit["line"] = min(changed, default=first)
        edit["last_line"] = max(changed, default=first)
        pieces.append(edit["after"])
        cursor = edit["end"]
    pieces.append(text[cursor:])
    return "".join(pieces), edits, items


def copy_figures(original, project, paper, reviewed):
    assets = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", original)
    for name in set(assets):
        target = inside(paper, name)
        require(
            target.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"}
            and not target.exists(),
            "Use distinct local image paths",
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(inside(project, name), target)
        preview = inside(reviewed, name)
        require(not preview.exists(), "Duplicate preview name")
        preview.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(target, preview)
    return assets


def revise(args, out):
    reviewed = out / "reviewed"
    reviewed.mkdir()
    summary = build(args, reviewed)
    dump(reviewed, "summary.json", summary)
    require(summary.get("review") == "simulated", "Expected completed mock review")
    original = read_text(reviewed / "revised.md")
    extra, experiment_hash = statistics(args, out)
    mapping = prepare_paper(args, out, extra)
    paper = out / "paper"
    assets = copy_figures(original, args.project, paper, reviewed)
    basis = {
        "manuscript_sha256": digest(original),
        "basis_sha256": summary["basis_sha256"],
        "reviews_sha256": checksum(args.reviews),
        "experiment_sha256": experiment_hash,
        "project_sha256": digest(
            json.dumps(
                {
                    str(f.relative_to(paper)): checksum(f)
                    for f in paper.rglob("*")
                    if f.is_file()
                },
                sort_keys=True,
            )
        ),
    }
    actions = summary["actions"]
    template = {
        **basis,
        "replies": [
            {"id": a["id"], "state": "open", "reply": "", "remaining": "", "edits": []}
            for a in actions
        ],
    }
    dump(out, "changes-template.json", template)
    if not args.changes:
        shutil.rmtree(paper)
        return
    plan = load(args.changes)
    require(
        {k: v for k, v in plan.items() if k != "replies"} == basis,
        "Revision plan targets a different review, experiment or project",
    )
    text, edits, items = apply_changes(original, actions, plan["replies"], mapping)
    require(
        re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text) == assets,
        "Recheck figures separately",
    )
    require(edits and text.strip() != original.strip(), "No manuscript edits")
    dump(paper, "paper_draft.md", text)
    text = read_text(paper / "paper_draft.md")
    config = copy.copy(args)
    config.project = config.source_root = paper
    report = audit(config, paper / "paper_draft.md", paper / "evidence.json", out)
    require(
        set(mapping) == {r["claim"] for r in report["results"]},
        "Unbound measurements after revision",
    )
    dump(
        out,
        "revision.diff",
        "".join(
            difflib.unified_diff(
                original.splitlines(True),
                text.splitlines(True),
                fromfile="reviewed.md",
                tofile="paper_draft.md",
            )
        ),
    )
    lines = [
        "# Response to simulated reviews",
        "",
        "Author-side dispositions only. A new review is required for the edited text.",
        "",
    ]
    results = []
    for a in actions:
        key = a["id"]
        item = items[key]
        related = [e for e in edits if e["issue"] == key]
        links = (
            ", ".join(
                f"L{e['line']}"
                if e["line"] == e["last_line"]
                else f"L{e['line']}–L{e['last_line']}"
                for e in related
            )
            or "—"
        )
        ids = ", ".join(dict.fromkeys(x for e in related for x in e["results"])) or "—"
        lines.extend(
            [
                f"## {key} · {a['role']} · {a['severity']} · {item['state']}",
                "",
                a["request"],
                "",
                a["accept_if"],
                "",
                item["reply"],
                "",
                f"Edited lines {links} · Results {ids}",
                "",
            ]
        )
        if item.get("remaining"):
            lines.extend([item["remaining"], ""])
        results.append(
            {
                **item,
                "accept_if": a["accept_if"],
                "severity": a["severity"],
                "role": a["role"],
            }
        )
    dump(out, "response.md", "\n".join(lines))
    dump(
        out,
        "summary.json",
        {
            **basis,
            "revised_sha256": digest(text),
            "audit": "passed",
            "review": "requires new review",
            "open": [i["id"] for i in results if i["state"] != "addressed"],
            "issues": results,
            "edits": edits,
        },
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in (
        "project",
        "plan",
        "support",
        "reviews",
        "out",
        "source-root",
        "pdf-dir",
        "experiment",
        "data-root",
        "changes",
    ):
        p.add_argument(
            "--" + name,
            type=Path,
            required=name in {"project", "plan", "support", "reviews", "out"},
        )
    args = p.parse_args()
    args.online = False
    try:
        publish(args.out, lambda out: revise(args, out))
        print(
            ("Revised and audited " if args.changes else "Prepared edit plan in ")
            + str(args.out)
        )
    except (
        ValueError,
        OSError,
        TypeError,
        AttributeError,
        KeyError,
        ArithmeticError,
        csv.Error,
    ) as exc:
        print(f"Cannot revise: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
