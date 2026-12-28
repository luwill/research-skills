"""Build evidence, novelty, Discussion and simulated review packets on top of check_paper."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from datetime import date
from itertools import combinations
from pathlib import Path
from urllib.parse import urlsplit

from audit_citations import check_pages, read_evidence, unique_object
from audit_results import DIMENSIONS, decimal
from integrity_gate import read_text

ROLES = {
    "methods": "方法与对照",
    "statistics": "统计与可复现性",
    "domain": "领域意义与适用边界",
}
QUESTIONS = {
    "methods": "Which component changed? Challenge the closest comparator, confounding and actual unit of intervention.",
    "statistics": "Identify the independent sampling unit, tuning budget, selection and uncertainty. Check existing analyses first.",
    "domain": "Test the claimed use against a realistic failure case, a task shift and the cost of providing inputs.",
}
MOVES = {"finding", "interpretation", "alternative", "boundary", "test"}
ABSOLUTE = re.compile(
    r"\b(?:the first (?:ever |method|study|work|approach|to|model|architecture|application)|first[- ]ever|for the first time|"
    r"universally|always (?:wins|improves|outperforms)|proves? that|clinically proven|"
    r"guarantees? better|state.of.the.art on all)\b|首次|首个|全面超越|普遍优于|证明了|临床可直接",
    re.IGNORECASE,
)
PLACEHOLDER = re.compile(
    r"^(?:\.{3}|…|todo|tbd|pending|unknown|待补|待填|n/a|<.*>)$", re.IGNORECASE
)
HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+)$", re.MULTILINE)
DISCUSSION = re.compile(
    r"^(?:\d+(?:\.\d+)*[.、]?\s*)?(?:discussion|讨论)(?:\s*[\(&（与和].*)?$",
    re.IGNORECASE,
)


def require(test, message):
    if not test:
        raise ValueError(message)


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load(path):
    return json.loads(read_text(path), object_pairs_hook=unique_object)


def dump(folder, filename, obj):
    text = (
        json.dumps(obj, ensure_ascii=False, indent=2)
        if not isinstance(obj, str)
        else obj.rstrip()
    )
    (folder / filename).write_text(text + "\n", encoding="utf-8")


def fields(obj, required, where):
    require(isinstance(obj, dict), f"{where}: object required")
    for name in required.split():
        value = obj.get(name)
        require(
            isinstance(value, str)
            and value.strip()
            and not PLACEHOLDER.fullmatch(value.strip()),
            f"{where}: missing {name}",
        )


def index(items, required, where):
    require(isinstance(items, list) and items, f"{where}: expected records")
    found = {}
    for item in items:
        fields(item, "id " + required, where)
        key = item["id"]
        require(
            re.fullmatch(r"[a-zA-Z][\w.-]*", key) and key not in found,
            f"{where}: invalid or duplicate ID {key}",
        )
        found[key] = item
    return found


def links(item, field, allowed, optional=False):
    ids = item.get(field, [])
    require(
        isinstance(ids, list)
        and (optional or ids)
        and all(i in allowed for i in ids)
        and len(set(ids)) == len(ids),
        f"{item.get('id', '?')}: missing, duplicate or unknown {field}",
    )
    return ids


def audit(args, draft, evidence, output):
    d = args.project
    cmd = [
        sys.executable,
        "-B",
        "-S",
        str(Path(__file__).with_name("check_paper.py")),
        str(draft),
        "--ledger",
        str(d / "results_ledger.csv"),
        "--bib",
        str(d / "references.bib"),
        "--checklist-dir",
        str(d),
        "--evidence",
        str(evidence),
        "--source-root",
        str(args.source_root or d),
        "--strict",
        "--json",
    ]
    if args.pdf_dir:
        cmd.extend(["--pdf-dir", str(args.pdf_dir)])
    if args.online:
        cmd.append("--online")
    run = subprocess.run(
        cmd, text=True, encoding="utf-8", capture_output=True, check=False
    )
    require(run.returncode in (0, 1), run.stderr or "P0 did not run")
    report = json.loads(run.stdout)
    require(
        report["mode"] == "strict"
        and report["passed"]
        and not run.returncode
        and not report["warnings"],
        f"{draft.name} failed P0: {report['findings'][:3]} {report['warnings'][:1]}",
    )
    dump(output, draft.stem + ".audit.json", report)
    return report


def contrasts(facts):
    """Group only across a single arm dimension. Gaps are descriptive, never tests."""
    output = []
    for axis in ("model", "setting"):
        buckets = defaultdict(list)
        for key, row in facts.items():
            identity = tuple(
                row["experiment"].get(k, "") for k in DIMENSIONS if k != axis
            )
            buckets[identity, row["expected_unit"], row["citekey"]].append(key)
        for group in buckets.values():
            for left, right in combinations(sorted(group), 2):
                a, b = facts[left], facts[right]
                if not all(x["experiment"].get(axis) for x in (a, b)):
                    continue
                gap = decimal(b["expected"]) - decimal(a["expected"])
                unit = "pp" if a["expected_unit"] == "percent" else a["expected_unit"]
                output.append(
                    {
                        "axis": axis,
                        "left": left,
                        "right": right,
                        "difference": str(gap),
                        "unit": unit,
                    }
                )
    return output


def evidence_brief(report, original, out):
    facts = {r["claim"]: r for r in report["results"]}
    pairs = contrasts(facts)
    bundle = {"draft_sha256": digest(original), "facts": facts, "pairs": pairs}
    dump(out, "facts.json", bundle)
    lines = [
        "# 可核查的实验记录",
        "",
        "差值按右侧减左侧计算。仅比较一个标签变化的记录，实验可比性仍需核对。",
        "",
    ]
    for key, row in sorted(facts.items()):
        exp = " · ".join(row["experiment"].values())
        lines.append(
            f"- {key}　{exp}　{row['expected']} {row['expected_unit']}（{row['source']}）"
        )
    lines += ["", "## 可比较的记录", ""]
    for p in pairs:
        lines.append(
            f"- {p['right']} − {p['left']} = {p['difference']} {p['unit']} · {p['axis']}"
        )
    dump(out, "evidence.md", "\n".join(lines))
    return bundle


def check_url(url):
    parsed = urlsplit(url)
    require(
        parsed.scheme == "https"
        and parsed.hostname
        and not parsed.username
        and not re.search(r"[\s()<>]", url),
        "Expected a public HTTPS source URL, encode literal parentheses",
    )


def novelty(plan, facts, anchors, out):
    fields(plan, "title cutoff cutoff_url search_scope", "analysis")
    cutoff = date.fromisoformat(plan["cutoff"])
    check_url(plan["cutoff_url"])
    works = index(
        plan.get("works"),
        "title date url locator known overlap difference",
        "prior work",
    )
    labels = {}
    urls = set()
    lines = [
        f"# {plan['title']} · 创新性分析",
        "",
        f"优先权参照日期为 [{cutoff}]({plan['cutoff_url']})。{plan['search_scope']}",
        "",
        "## 相关工作",
        "",
    ]
    for key, w in works.items():
        check_url(w["url"])
        identity = (
            re.sub(r"v\d+$", "", w["url"].rstrip("/"))
            if "arxiv.org/abs/" in w["url"]
            else w["url"]
        )
        require(
            identity != re.sub(r"v\d+$", "", plan["cutoff_url"]),
            f"{key}: target cannot be its own predecessor",
        )
        require(identity not in urls, f"{key}: duplicate source")
        urls.add(identity)
        prior = date.fromisoformat(w["date"]) < cutoff
        labels[key] = "prior" if prior else "context"
        lines += [
            f"### {key}　[{w['title']}]({w['url']})",
            "",
            f"{w['date']} · {w['locator']} · "
            + ("早期工作" if prior else "同期或后续工作，仅作对照"),
            "",
            w["known"],
            "",
            f"**共同点**　{w['overlap']}",
            "",
            f"**区别**　{w['difference']}",
            "",
        ]
    claims = index(plan.get("claims"), "claim verdict limit test", "claims")
    decisions = {"retain": "保留", "narrow": "收窄", "withdraw": "撤回"}
    lines += ["## 贡献判断", ""]
    for key, c in claims.items():
        refs = links(c, "against", works)
        require(
            any(labels[k] == "prior" for k in refs), f"{key}: no earlier comparison"
        )
        ids = links(c, "results", facts, True) + links(c, "anchors", anchors)
        require(c["verdict"] in decisions, f"{key}: unknown verdict")
        if c["verdict"] == "withdraw":
            require(
                not c.get("defensible"),
                f"{key}: withdrawn claim retains proposed wording",
            )
        else:
            fields(c, "defensible", key)
            require(not ABSOLUTE.search(c["defensible"]), f"{key}: unbounded novelty")
        lines += [
            f"### {key}　{decisions[c['verdict']]} · {c['claim']}",
            "",
            f"**依据**　{', '.join(refs + ids)}",
            "",
            c["limit"],
            "",
            f"**可保留的表述**　{c.get('defensible') or '删除这一论断。'}",
            "",
            f"**区分实验**　{c['test']}",
            "",
        ]
    lines += ["## 原文证据", ""]
    for k, a in anchors.items():
        lines += [f"- {k}　{a['key']} · {a['locator']}　{a['reading']}"]
    dump(out, "novelty.md", "\n".join(lines))
    return labels, claims


def extend_evidence(support, plan, evidence, original, out):
    """Only the separately reviewed registry can contribute new source passages."""
    fields(support, "cutoff cutoff_url", "support")
    for field in ("cutoff", "cutoff_url"):
        require(field not in plan, f"Move {field} to the reviewed source registry")
        plan[field] = support[field]
    for name in ("works", "anchors"):
        for row in plan[name]:
            key = row["id"]
            source = support[name][key]
            require(
                not (row.keys() & source.keys()),
                f"{key}: analysis cannot replace a source field",
            )
            fields(
                source,
                "key locator quote sha256"
                if name == "anchors"
                else "title date url locator known",
                key,
            )
            row.update(source)
    anchors = index(plan["anchors"], "key locator quote reading", "anchors")
    for key, a in anchors.items():
        if a["key"] == "draft":
            line = re.fullmatch(r"L([1-9]\d*)", a["locator"])
            require(
                line
                and int(line[1]) <= len(original.splitlines())
                and a["sha256"] == digest(original)
                and a["quote"] in original.splitlines()[int(line[1]) - 1],
                f"{key}: draft text changed",
            )
            continue
        ref = evidence["references"].get(a["key"])
        match = re.fullmatch(r"p\. ([1-9]\d*) .+", a["locator"])
        require(
            match and ref and ref.get("sha256") == a["sha256"],
            f"{key}: unknown reference or PDF version",
        )
        page = match[1]
        passage = ref["pages"].setdefault(page, a["quote"])
        require(a["quote"] in passage, f"{key}: incompatible page excerpt")
    for row in support.get("support", []):
        fields(row, "anchor statement status", "reviewed support")
        a = anchors[row["anchor"]]
        require(
            row["status"] == "verified" and a["key"] != "draft", "unverified citation"
        )
        evidence["references"][a["key"]]["support"].append(
            {
                "statement": row["statement"],
                "status": "verified",
                "locator": a["locator"],
                "excerpt": a["quote"],
                "claims": row.get("claims", []),
            }
        )
    dump(out, "evidence.json", evidence)
    return anchors


def replace_discussion(original, prose):
    headers = []
    fence = False
    for line in re.finditer(r"^.*$", original, re.MULTILINE):
        if fence:
            if re.fullmatch(
                r" {0,3}" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}\s*",
                line[0],
            ):
                fence = False
        elif marker := re.match(r"^ {0,3}(\x60{3,}|~{3,})", line[0]):
            fence = marker[1]
        elif re.match(r"^ {0,3}(?:=+|-+)\s*$", line[0]) and original[
            : line.start()
        ].rstrip("\n"):
            # A Setext heading can end a Discussion. Do not guess its boundary.
            previous = original[: line.start()].splitlines()[-1]
            if previous.strip() and not previous.startswith("|"):
                headers.append(
                    (
                        line.start() - len(previous) - 1,
                        line.end(),
                        1 if "=" in line[0] else 2,
                        previous.strip(),
                    )
                )
        elif not fence and (h := HEADING.fullmatch(line[0])):
            headers.append((line.start(), line.end(), len(h[1]), h[2].strip()))
    require(not fence, "Unclosed code block")
    starts = [h for h in headers if DISCUSSION.fullmatch(h[3].rstrip("# ").strip())]
    require(len(starts) == 1, "Expected exactly one Discussion or 讨论 heading")
    _, end, level, heading = starts[0]
    require(
        not re.search(r"conclusion|results|结果|结论", heading, re.IGNORECASE),
        "Separate Discussion from combined results or conclusions before replacing it",
    )
    stop = next((h[0] for h in headers if h[0] > end and h[2] <= level), len(original))
    return (
        original[:end]
        + "\n\n"
        + prose
        + "\n"
        + ("\n" if stop < len(original) else "")
        + original[stop:]
    )


def discussion(args, plan, claims, anchors, facts, original, out):
    blocks = index(plan.get("paragraphs"), "text", "discussion")
    covered = set()
    trace = []
    for key, b in blocks.items():
        roles = links(b, "moves", MOVES)
        covered.update(roles)
        claim_ids = links(b, "claims", claims)
        require(
            all(claims[c]["verdict"] != "withdraw" for c in claim_ids),
            f"{key}: withdrawn claim",
        )
        results = links(b, "results", facts, True)
        refs = links(b, "anchors", anchors)
        require(
            set(results)
            <= set().union(*(claims[c].get("results", []) for c in claim_ids)),
            f"{key}: unrelated numbers",
        )
        require(
            set(refs) <= set().union(*(claims[c]["anchors"] for c in claim_ids)),
            f"{key}: unrelated passage",
        )
        text = b["text"]
        require(
            "finding" not in roles or results,
            f"{key}: finding needs a checked measurement",
        )
        require(
            not ABSOLUTE.search(text)
            and not re.search(r"(?m)^\s*(?:#|~~~|\x60{3}|[-=]+$)", text)
            and "\n" not in text
            and "\r" not in text
            and text == text.strip(),
            f"{key}: check claim scope or paragraph structure",
        )
        trace.append(
            {
                "id": key,
                "moves": roles,
                "claims": claim_ids,
                "results": results,
                "anchors": refs,
            }
        )
    require(covered == MOVES, "Discussion lacks " + ", ".join(sorted(MOVES - covered)))
    prose = "\n\n".join(b["text"] for b in blocks.values())
    revised = replace_discussion(original, prose)
    require(
        revised != original and revised.count(prose) == 1,
        "Discussion unchanged or duplicated",
    )
    dump(out, "discussion.md", prose)
    dump(out, "revised.md", revised)
    revised = read_text(out / "revised.md")
    dump(
        out,
        "revision.diff",
        "".join(
            difflib.unified_diff(
                original.splitlines(True),
                revised.splitlines(True),
                fromfile="original.md",
                tofile="revised.md",
            )
        ),
    )
    report = audit(args, out / "revised.md", out / "evidence.json", out)
    start = len(revised[: revised.index(prose)].splitlines()) + 1
    for b in blocks.values():
        end = start + len(b["text"].splitlines())
        observed = {x["claim"] for x in report["results"] if start <= x["line"] < end}
        require(
            observed == set(b.get("results", [])),
            f"{b['id']}: prose differs from named results",
        )
        start = end + 1
    dump(out, "discussion-map.json", trace)
    return blocks, revised


def review_brief(manuscript, basis, out):
    template = {"sha256": digest(manuscript), "basis_sha256": basis, "reviews": []}
    for role, question in QUESTIONS.items():
        template["reviews"].append(
            {
                "role": role,
                "strength": "",
                "issues": [
                    {
                        "id": "",
                        "severity": "",
                        "target": "",
                        "quote": "",
                        "basis": [],
                        "concern": "",
                        "consequence": "",
                        "request": "",
                        "accept_if": "",
                        "response": "",
                    }
                ],
            }
        )
        dump(
            out,
            role + "-brief.md",
            "# Simulated review · "
            + role
            + "\n\n"
            + question
            + "\n\nRead the supplied manuscript and underlying evidence independently. Quote the affected passage. "
            "Explain the consequence and give a checkable remedy. Distinguish missing evidence from negative evidence. "
            "Do not invent experiments, scores or reviewer identities.",
        )
    dump(out, "review-template.json", template)


def peer_review(path, manuscript, basis, blocks, evidence_ids, out):
    packet = load(path)
    require(
        packet.get("sha256") == digest(manuscript),
        "Review is for a different manuscript revision",
    )
    require(
        packet.get("basis_sha256") == basis,
        "Review refers to different evidence or analysis",
    )
    reviews = packet.get("reviews")
    require(
        isinstance(reviews, list)
        and len(reviews) == len(ROLES)
        and {r["role"] for r in reviews} == ROLES.keys(),
        "Expected methods, statistics and domain reviews",
    )
    lines = [
        "# 模拟同行评审",
        "",
        "三种视角针对当前修订稿及对应原文证据。评审意见和回复均为模拟，未提交给期刊。",
        "",
    ]
    actions = []
    seen = set()
    rank = {"major": 0, "minor": 1}
    for r in reviews:
        fields(r, "strength", r["role"])
        lines += [f"## {ROLES[r['role']]}", "", f"**值得保留**　{r['strength']}", ""]
        issues = index(
            r.get("issues"),
            "severity target quote concern consequence request accept_if response",
            "issues",
        )
        for key, i in issues.items():
            require(
                key not in seen and i["concern"] not in seen, f"{key}: duplicate review"
            )
            seen.update((key, i["concern"]))
            require(
                i["severity"] in rank and i["target"] in blocks,
                f"{key}: bad severity or paragraph",
            )
            paragraph = blocks[i["target"]]["text"]
            require(
                i["quote"] in paragraph and manuscript.count(i["quote"]) == 1,
                f"{key}: ambiguous or missing quote",
            )
            links(i, "basis", evidence_ids)
            line = manuscript[: manuscript.index(i["quote"])].count("\n") + 1
            lines += [
                f"### {key} · {i['severity']} · {i['target']} / L{line}",
                "",
                f"> {i['quote']}",
                "",
                f"依据　{', '.join(i['basis'])}",
                "",
                i["concern"],
                "",
                i["consequence"],
                "",
                f"**修改请求**　{i['request']}",
                "",
                f"**验收条件**　{i['accept_if']}",
                "",
                f"**拟回复**　{i['response']}",
                "",
            ]
            actions.append({"role": r["role"], "line": line, **i})
    actions.sort(key=lambda a: (rank[a["severity"]], a["line"]))
    dump(out, "review.md", "\n".join(lines))
    dump(
        out,
        "actions.md",
        "# 待处理的修改请求\n\n"
        + "\n".join(
            f"- [ ] {a['id']} · {a['severity']} · L{a['line']}　{a['request']}"
            for a in actions
        ),
    )
    return actions


def build(args, out):
    project = args.project
    draft = project / "paper_draft.md"
    evidence = project / "evidence.json"
    report = audit(args, draft, evidence, out)
    original = read_text(draft)
    packet = evidence_brief(report, original, out)
    facts = packet["facts"]
    summary = {
        "results": len(facts),
        "pairs": len(packet["pairs"]),
        "input_sha256": digest(original),
        "metadata": report["metadata"],
        "passages": report["passages"],
    }
    if not args.plan:
        template = load(
            Path(__file__).resolve().parents[1] / "assets" / "analysis_template.json"
        )
        dump(
            out,
            "plan-template.json",
            {**template["analysis"], "input_sha256": digest(original)},
        )
        dump(out, "support-template.json", template["support"])
        return summary
    plan = load(args.plan)
    require(
        plan.get("input_sha256") == digest(original),
        "Analysis is for a different draft",
    )
    require(args.support, "Provide reviewed sources with --support")
    approved = load(args.support)
    registry = read_evidence(evidence)
    basis = digest(json.dumps([plan, approved, registry, packet], sort_keys=True))
    anchors = extend_evidence(approved, plan, registry, original, out)
    require(
        not set(anchors).intersection(facts),
        "Evidence IDs and result IDs must be distinct",
    )
    labels, claims = novelty(plan, facts, anchors, out)
    require(
        len(set().union(labels, claims, anchors, facts))
        == sum(map(len, (labels, claims, anchors, facts))),
        "IDs must be unique across evidence, works and claims",
    )
    summary.update(
        works=labels,
        verdicts={k: v["verdict"] for k, v in claims.items()},
        basis_sha256=basis,
    )
    if "paragraphs" not in plan:
        require(not args.reviews, "No Discussion for review")
        errors = []
        for key, ref in registry["references"].items():
            check_pages(key, ref, args.pdf_dir, errors)
        require(not errors, str(errors))
        return summary
    blocks, revised = discussion(args, plan, claims, anchors, facts, original, out)
    review_brief(revised, basis, out)
    summary.update(
        paragraphs=len(blocks), revision_sha256=digest(revised), review="pending"
    )
    if args.reviews:
        actions = peer_review(
            args.reviews,
            revised,
            basis,
            blocks,
            set(facts) | set(anchors) | set(labels) | set(claims),
            out,
        )
        summary.update(review="simulated", actions=actions)
    return summary


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in (
        "project",
        "out",
        "source-root",
        "pdf-dir",
        "plan",
        "support",
        "reviews",
    ):
        p.add_argument("--" + name, type=Path, required=name in ("project", "out"))
    p.add_argument(
        "--online",
        action="store_true",
        help="Recheck the public metadata in each P0 audit",
    )
    args = p.parse_args(argv)
    if not args.plan and (args.support or args.reviews):
        p.error("--support and --reviews require --plan")
    try:
        require(
            not args.out.exists() and not args.out.is_symlink(),
            "Choose a new output directory",
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.out.parent) as temp:
            stage = Path(temp) / "packet"
            stage.mkdir()
            report = build(args, stage)
            dump(stage, "summary.json", report)
            args.out.mkdir()
            shutil.copytree(stage, args.out, dirs_exist_ok=True)
        print(
            f"Created {args.out} ({report['results']} results, {report['pairs']} descriptive contrasts)"
        )
        return 0
    except (ValueError, KeyError, TypeError, OSError, AttributeError) as exc:
        print(f"Cannot build packet: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
