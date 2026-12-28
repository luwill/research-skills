# Quality Checklist

Split into **mechanical gates** (paste command output as evidence — a gate
without output is unchecked) and **judgment items** (anchored). The results
ledger reconciliation is the paper-specific gate that has no counterpart in
the proposal skill: your own numbers are the fabrication risk here.

## Mechanical gates

- [ ] **Executable gate** exits 0 (paste its output): covers the four gates
      below — numbers ↔ ledger, `[@citekey]` ↔ `references.bib`, placeholder /
      AI-tell patterns, checklist dispositions:
      `python3 <skill_dir>/scripts/check_paper.py paper_draft.md --ledger results_ledger.csv --bib references.bib --strict --json`
      The manual commands below remain the fallback without Python and the
      explanation of what each check means.
- [ ] Placeholder gate returns 0 hits, or every `[UNVERIFIED]`/`[PENDING]` is
      explicitly disclosed and never presented as real:
      `grep -nE "xxx|XXXX|\[TBD\]|\[PENDING|\[UNVERIFIED[^]]*\]|10\.xxxx|doi:10\.[a-z]+/x" paper_draft.md`
- [ ] AI-tell gate returns 0 hits (regex in SKILL.md Phase 5).
- [ ] **Reporting-checklist artifact**: `checklist_<name>.md` exists next to the draft
      and every table row carries a disposition (REPORTING_CHECKLISTS 规定的两列
      表：条目 → 位置或处置；空第二列 = 未处置):
      ```bash
      ls checklist_*.md && python3 - <<'PY'
      import glob, re, sys
      bad = []
      for path in sorted(glob.glob("checklist_*.md")):
          for n, line in enumerate(open(path, encoding="utf-8"), 1):
              row = line.strip()
              if re.match(r"^-\s*\[ \]", row):
                  bad.append(f"{path}:{n} unchecked box: {row[:40]}")
                  continue
              if not row.startswith("|") or set(row) <= {"|", "-", ":", " "}:
                  continue  # 只看表格数据行
              cells = [c.strip() for c in row.strip("|").split("|")]
              if len(cells) >= 2 and cells[0] and (
                  not cells[1] or cells[1] in {"[ ]", "TBD", "xxx"}
              ):
                  bad.append(f"{path}:{n} no disposition: {cells[0][:40]}")
      print("\n".join(bad) or "all checklist rows disposed")
      sys.exit(1 if bad else 0)
      PY
      ```

- [ ] **results_ledger reconciliation**: every number in the manuscript's own
      prose — Abstract, Methods (n=, doses, hyperparameters), Results, and
      Discussion restatements — appears in `results_ledger.csv` with the same
      value; every ledger row backing a claim is actually cited in the text.
      Inspect the JSON trace for the source row, experimental key, scale and
      location of every occurrence. Check headings and caption scope manually.
      A set of numbers cannot catch swapped attributions.
- [ ] Citation reconciliation: in-text ↔ bibliography 1:1 both directions
      (see CITATION_INTEGRITY.md).
- [ ] Abbreviation list complete: every abbreviation defined at first use.
- [ ] Abstract word count within the venue limit — English `wc -w`;
      **Chinese counts characters, not whitespace words**: `wc -m`
      (`wc -w` reads a 19-character Chinese sentence as 2 "words").

## results_ledger.csv (built in Phase 2, checked in Phase 5)

Follow the [evidence audit](EVIDENCE_AUDIT.md) schema. Give each result one
stable ID and bind repeated mentions to that ID. Use a verified source export
and confirm that every line carrying a citation has a reviewed evidence link.
A legacy ledger requires migration before claiming full audit coverage.

## Judgment items (anchored scoring)

- **5** — a domain expert reading only this section would not reorder, delete,
  or caveat anything; every claim carries evidence; all gates pass.
- **4** — at most one paragraph needs reweighting or one claim a stronger
  source; gates pass.
- **3** — does its job, but a supervisor would return it with specific line
  comments; gates pass.
- **2** — structural problem (results don't support the claims as ordered;
  any mechanical gate fails).
- **1** — missing/boilerplate content, or **any fabricated-or-untraceable
  number** (caps the whole paper at 1 regardless of other strengths).

| Dimension | Weight |
|---|---|
| Claims ↔ evidence (Results ordering & support) | 25% |
| Methods reproducibility | 20% |
| Reporting-checklist completeness | 20% |
| Writing style / cohesion | 15% |
| Discussion & limitations honesty | 10% |
| Title/abstract fidelity | 10% |

Minimum: nothing below 3 with named anchor evidence; weighted average ≥ 3.5;
all mechanical gates pass.
