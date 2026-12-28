"""Replay an offline paper revision on a synthetic catalogue. Python 3.10+."""

import argparse
import csv
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
DEFAULT_SKILL = HERE.parents[1] / "research-paper"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def lookup(catalog, query, hint=None):
    """Unique best positive token Jaccard match, optionally within an author code."""
    tokens = set(query.lower().split())
    scores = {}
    for item in catalog:
        if hint is not None and item["code"] != hint:
            continue
        title = set(item["title"].lower().split())
        scores[item["id"]] = Fraction(len(title & tokens), len(title | tokens))
    best = max(scores.values(), default=0)
    winners = [key for key, score in scores.items() if score == best]
    return winners[0] if best and len(winners) == 1 else "-"


def measure(out):
    catalog = rows(HERE / "catalog.csv")
    queries = rows(HERE / "queries.csv")
    with (out / "observations.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "target",
                "variant",
                "hint",
                "query",
                "title_pick",
                "author_pick",
                "title_hit",
                "author_hit",
                "title_pct",
                "author_pct",
            ]
        )
        for row in queries:
            # The answer key enters only after both rankers have made their picks.
            title = lookup(catalog, row["query"])
            author = lookup(catalog, row["query"], row["hint"])
            key = row["target"]
            t, a = int(title == key), int(author == key)
            writer.writerow(
                [
                    key,
                    row["variant"],
                    row["hint"],
                    row["query"],
                    title,
                    author,
                    t,
                    a,
                    100 * t,
                    100 * a,
                ]
            )


def run(out, skill):
    def call(name, *args, expected_status=0):
        proc = subprocess.run(
            [sys.executable, "-B", "-S", skill / "scripts" / (name + ".py"), *args],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        if proc.returncode != expected_status:
            raise ValueError(proc.stderr.strip() or proc.stdout.strip() or name)
        return proc.stdout

    fingerprints = read_json(HERE / "inputs.json")
    for name in ("catalog.csv", "queries.csv"):
        expected = fingerprints[name]
        if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Input changed: {name}")
    measure(out)
    first = out / "query"
    supplement = out / "title"
    project = out / "draft"
    final = out / "revision"
    call("experiment", "--plan", HERE / "query.json", "--root", out, "--out", first)
    project.mkdir()
    for name in ["statistics.csv", "results_ledger.csv"]:
        shutil.copyfile(first / name, project / name)
    template = Template((HERE / "draft/template.md").read_text(encoding="utf-8"))
    tokens = {}
    for row in rows(first / "results_ledger.csv"):
        key = row["claim_id"]
        unit = {"percent": "%", "points": " percentage points"}[row["unit"]]
        tokens[key] = f"{row['value']}{unit}<!--result:{key}-->"
    (project / "paper_draft.md").write_text(
        template.substitute(tokens), encoding="utf-8"
    )
    for name in ["references.bib", "checklist_demo.md"]:
        shutil.copyfile(HERE / "draft" / name, project / name)
    evidence = read_json(first / "evidence.json")
    evidence["references"] = read_json(HERE / "draft/references.json")
    (project / "evidence.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
    )

    review = [
        "--project",
        project,
        "--plan",
        HERE / "analysis.json",
        "--support",
        HERE / "support.json",
        "--reviews",
        HERE / "reviews.json",
    ]
    call("develop_paper", *review, "--out", out / "review")
    call(
        "experiment", "--plan", HERE / "title.json", "--root", out, "--out", supplement
    )
    call(
        "revise_paper",
        *review,
        "--experiment",
        supplement,
        "--data-root",
        out,
        "--changes",
        HERE / "changes.json",
        "--out",
        final,
    )

    snapshots = {
        "observations.csv": out / "observations.csv",
        "draft.md": project / "paper_draft.md",
        "novelty.md": out / "review/novelty.md",
        "reviewed.md": out / "review/revised.md",
        "review.md": out / "review/review.md",
        "revised.md": final / "paper/paper_draft.md",
        "response.md": final / "response.md",
        "paper_draft.audit.json": final / "paper_draft.audit.json",
    }
    for name in ["statistics.csv", "statistics-2.csv", "results_ledger.csv"]:
        snapshots[name] = final / "paper" / name
    for name, source in snapshots.items():
        if source.read_bytes() != (HERE / "showcase" / name).read_bytes():
            raise ValueError(f"Public example differs from replay: {name}")

    # Change the abstract of a disposable copy. The revised paper stays intact.
    paper = final / "paper"
    text = (paper / "paper_draft.md").read_text(encoding="utf-8")
    abstract, rest = text.split("## Introduction", 1)
    if abstract.count("-35 points<!--result:TDiff-->") != 1:
        raise ValueError("Cannot locate the signed abstract result")
    with tempfile.TemporaryDirectory() as tmp:
        wrong = Path(tmp) / "missing-sign.md"
        wrong.write_text(
            abstract.replace("-35 points", "35 points", 1) + "## Introduction" + rest,
            encoding="utf-8",
        )
        control = json.loads(
            call(
                "check_paper",
                wrong,
                "--ledger",
                paper / "results_ledger.csv",
                "--bib",
                paper / "references.bib",
                "--checklist-dir",
                paper,
                "--evidence",
                paper / "evidence.json",
                "--source-root",
                paper,
                "--strict",
                "--json",
                expected_status=1,
            )
        )
    problems = control["findings"]
    if (
        control["passed"]
        or {item["kind"] for item in problems}
        != {"result-mismatch", "inconsistent-result"}
        or any("TDiff" not in item["detail"] for item in problems)
    ):
        raise ValueError(
            "Expected the sign error to conflict with the source and Results"
        )
    (out / "negative-control.json").write_text(
        json.dumps(problems, indent=2) + "\n", encoding="utf-8"
    )

    values = {
        row["claim_id"]: row["value"]
        for row in rows(final / "paper/results_ledger.csv")
    }
    summary = read_json(final / "summary.json")
    print("Synthetic lookup    TitleOnly    AuthorFirst    Difference (pp)")
    for prefix, label in [("Q", "Per query"), ("T", "Per title")]:
        print(
            f"{label:<20}{values[prefix + 'Title']:>8}%{values[prefix + 'Author']:>14}%"
            f"{float(values[prefix + 'Diff']):>+16g}"
        )
    print(
        f"Audit: {summary['audit']} | Simulated review | Open: {', '.join(summary['open'])} | Snapshots: {len(snapshots)} matched"
    )
    print("Negative control: dropped minus sign caught in a temporary copy")
    for problem in problems:
        print(f"  {problem['location']}  {problem['detail']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--skill", type=Path, default=DEFAULT_SKILL, help="research-paper directory"
    )
    parser.add_argument("--out", type=Path, help="Keep the full run in a new directory")
    args = parser.parse_args()
    try:
        if args.out:
            args.out.mkdir(parents=True, exist_ok=False)
            run(args.out, args.skill)
            print(f"Saved to {args.out}")
        else:
            with tempfile.TemporaryDirectory() as folder:
                run(Path(folder), args.skill)
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"Replay stopped: {error}")


if __name__ == "__main__":
    main()
