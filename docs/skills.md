# Skill reference

[English](../README.md) · [简体中文](../README.zh-CN.md) · [Installation](installation.md)

Paths inside each section are relative to that skill.

## Medical Imaging Review Skill

Plan, conduct, and draft a medical imaging AI review whose every claim audits back to first sources — narrative review, method survey, scoping review, or systematic review **with qualitative synthesis only** (meta-analysis / umbrella review are explicitly out of scope and route out to a specialized methods workflow).

### Features

- **Four-route contract** — `narrative` / `method-survey` / `scoping` / `systematic` route tokens frozen at intake; matching reporting standards (PRISMA 2020/ScR, QUADAS-3, CLAIM 2024, TRIPOD+AI, PROBAST-family, SWiM) per route
- **Immutable project contract** — `init_review_project.py` scaffolds a timestamped project (`review_config.yaml`, `REVIEW_CONTEXT.md`, `claim_ledger.csv`, `references.bib`, `manuscript.md`, route-specific checklists) with atomic staging; the route cannot silently change after collection begins
- **Stable citekeys, never mutable numbers** — the working draft cites `[@smith2024model]`; the target journal's numeric/author-date style is rendered only at final formatting
- **claim_ledger discipline** — one atomic claim–source pair per row (26 columns: metric, direction, evidence excerpt, verification status, …); drafting reads the ledger, not model memory
- **Executable audit with honest semantics** — `scripts/audit_manuscript.py` binds manuscript citekeys ↔ `references.bib` ↔ claim ledger; `gate_status` can be `fail` / `warning` / `not_assessed` but **never `pass`** (a clean audit proves nothing was found wrong, not that the review is correct); exit codes 0/1/2
- **Human gates stay human** — screening, charting/extraction, risk-of-bias, and certainty steps are logged with named roles and never auto-passed

### Route-aware workflow

1. Route and configure (intake gate) → 2. Initialize project → 3. Design methods (protocol + search plan frozen before screening) → 4. Collect and register sources → 5. Pass human gates → 6. Synthesize within scope → 7. Draft from verified records → 8. Validate and report status.

### Files

| Path | Description |
|------|-------------|
| `SKILL.md` | Route contract, project contract, workflow, audit usage |
| `references/REVIEW_TYPES.md` | Route routing + per-route artifacts and gates |
| `references/REPORTING_STANDARDS.md` | PRISMA / QUADAS-3 / CLAIM / TRIPOD+AI / SWiM standards fit |
| `references/WORKFLOW.md` | Phase-by-phase workflow guide (Phase -1 … 6) |
| `references/PARADIGM.md` | Optional exemplar style capture → `style_profile.json` (schema 2.0) |
| `references/CITATION_INTEGRITY.md` | Citekey/claim-ledger verification protocol |
| `references/HALLUCINATION_PATTERNS.md` | LLM hallucination indicators to self-check |
| `references/TEMPLATES.md` | Project file templates (ledger schema, gates, style profile) |
| `references/DOMAINS.md` | Domain-specific method categories and datasets |
| `references/MCP_SETUP.md` | Literature connector configuration and fallbacks |
| `references/QUALITY_CHECKLIST.md` | Pre-submission quality checklist |
| `scripts/init_review_project.py` | Project initializer (atomic, refuses existing targets) |
| `scripts/audit_manuscript.py` | Executable manuscript audit (`scripts/mir_audit/` package) |
| `scripts/import_litsearch.py` | Import a lit-search run as an immutable search export + one `search_log.csv` row (refuses re-import or a missing PRISMA total) |
| `tests/` | Fixture test suite locking the audit and initializer contracts |

---

## Conference Talk Slides Skill

Use [conference-talk-slides](../conference-talk-slides/SKILL.md) for invited lectures, conference sessions, multi-paper talks and revisions to an existing PPTX. Start with the event template or the approved deck when one is supplied. Otherwise choose a clean academic layout, one of four palettes or one of six packaged templates.

### From evidence to a talk

1. Plan the argument, audience and speaking time. Keep the locator for each claim alongside the original figure or experimental record.
2. Write a [brief](../examples/conference/talk.json) using editable text, charts, tables, figure captions and notes. Preserve the model, dataset, split and relevant settings in native tables.
3. Check the brief against an independent CSV or a [source map](../examples/conference/sources.json). Generate the presentation and repeat the check on the final PPTX.
4. Inspect the actual projection. After replacing a page, compare untouched pages, verify the new notes and recheck source mappings against the final page order.

| Tool | Use |
| --- | --- |
| `scripts/compose.py` | Build a native slide deck with an optional `--template` or `--preset`. |
| `scripts/figure.py` and `scripts/template_profile.py` | Crop a supplied PDF and inspect a conference master. |
| `scripts/check_tables.py` | Trace native cells to confirmed rows with Python's standard library. |
| `scripts/proof.py` | Check editable objects against a brief and independently compare tables when given `--source` or `--source-map`. |
| `scripts/replace_pages.py` | Replace selected plain pages of the same size. Complex donors including charts need native editing. |
| `scripts/render.py` | Export PDF through PowerPoint on Windows or LibreOffice, or generate a rough contact sheet with Pillow. |

[Installation](installation.md#conference-talk-slides) · [Two-paper example](../examples/conference/README.md) · [Evidence rules](../conference-talk-slides/references/integrity.md)

---

## Research Proposal Skill

Generate high-quality academic research proposals — PhD applications, research plans, 研究计划书 / 开题报告 — following Nature Reviews-style academic writing conventions.

### Features

- **Structured 5-phase workflow** with a **write-with-verify** content stage: Requirements → Literature (+verification gate) → Outline (approval red line) → Content (section-by-section) → Output
- **Citation-integrity guardrails**: every reference verified to exist (DOI/PMID/arXiv or Zotero) with author and year matching the source — unverifiable entries are flagged, never fabricated
- **Executable citation gate**: `scripts/check_proposal.py` reconciles in-text citations ↔ References both ways (APA author-year or GB/T 7714 `[N]`), fails on mixed styles instead of half-checking, and catches placeholders, AI tells and leftover scaffold instructions (shares its core, byte-identical, with research-paper)
- **Multi-source literature integration**: WebSearch, Zotero MCP, arXiv, PubMed (with tool-portable fallbacks)
- **Bilingual support**: English and Chinese (中文)
- **Domain adaptation**: STEM (incl. computational / ML / AI-for-Science), Humanities, Social Sciences
- **Academic writing style**: prose-based, evidence-calibrated language; reference count follows the argument (no padding quota)

### Workflow

1. Gather requirements (topic, domain, language, word count)
2. Collect literature from multiple sources
3. Generate outline for user approval
4. Write full proposal based on approved outline
5. Output Markdown with quality checklist

### Files

| Path | Description |
|------|-------------|
| `SKILL.md` | Main skill definition and 5-phase workflow |
| `references/STRUCTURE_GUIDE.md` | Section-by-section writing guide |
| `references/DOMAIN_TEMPLATES.md` | STEM vs Humanities differences |
| `references/WRITING_STYLE_GUIDE.md` | Nature Reviews academic writing style |
| `references/CITATION_INTEGRITY.md` | Reference verification protocol (5 rules, author-year style) |
| `references/QUALITY_CHECKLIST.md` | Quality verification checklist |
| `references/LITERATURE_WORKFLOW.md` | Literature collection workflow |
| `assets/proposal_scaffold_en.md` | English template scaffold |
| `assets/proposal_scaffold_zh.md` | Chinese template scaffold |

### Output

- Target: 2,000-4,000 words (default ~3,000) for a PhD proposal; 开题报告 follows the institution's required length (常见 10,000–30,000 字)
- References: count follows the argument (typically 25–50; no minimum, no padding), each verified
- 3-5 figure suggestions
- Markdown format (convertible to DOCX/PDF via pandoc)

---

## Research Paper Skill

Draft an **original research article** (IMRaD, conference style, or 中文期刊) from work that is
already done. Two disciplines distinguish it from the proposal/review skills:

- **Results-first.** Methods and Results are written from the user's actual materials
  (result tables, metrics, figures); anything not supplied is flagged `[PENDING]`, never
  filled with a plausible number. A `results_ledger.csv` maps every load-bearing number in
  the draft back to its source artifact, and the Phase 5 gates reconcile them.
- **Reporting-checklist bound.** Study type selects a binding checklist at intake
  (CLAIM 2024 / TRIPOD+AI / STROBE / STARD / venue reproducibility statement); absent-but-
  required items resolve as reporting, disclosure, or a user-accepted gap — never silence.

Citation discipline is the repository's shared five-rule core in journal-style form
([docs/citation-integrity-core.md](./citation-integrity-core.md)); the related-work
corpus can be built by **lit-search** and consumed directly.

Run the [strict audit](../research-paper/references/EVIDENCE_AUDIT.md) against the
working Markdown with `--strict --json`. It checks repeated measurements against
independent CSV rows, publication metadata against reviewed records, and each
cited statement against its reviewed passage. PDF and online checks are explicit.
[Replay LoRA+ and MedSAM](../examples/manuscript-audit/README.md) offline.

The [scientific argument workflow](../research-paper/references/SCIENTIFIC_ARGUMENT.md)
compares dated prior work, develops the Discussion against counterexamples and
simulates methods, statistical and domain reviews. The writing agent supplies
the reasoning. The local tool checks IDs, source support, the actual revised draft
and the revision targeted by each review. [Run both worked examples](../examples/paper-development/).

[Analyze experiments and revise after review](../research-paper/references/EXPERIMENT_REVISION.md)
from local CSV, JSON and JSONL exports. Choose row or unit weighting, pair observations
within a row and explicitly opt into resampling at the independent-unit level.
The revision command replays the review, inserts ledger values into planned edits,
checks the full text again and separates open requests from addressed ones.
[Replay a complete paper revision](../examples/paper-cycle/README.md) from a synthetic
catalogue. The same predictions favor different methods when the unit changes.

---

## Scholar Slides Skill

Prepare a journal club, thesis defense or detailed walkthrough from a paper, arXiv link, DOI or topic. Trace figures, equations and results back to the source. Check crops and numerical context before presenting. The editable PowerPoint version keeps formulas and figures as images.

### Features

- **Rendering** — KaTeX vector equations, real `<table>`/OOXML tables, cited figure crops; number tokens checked against the source text
- **Integrity QA gate** — number grounding, `[MISSING]`/`[UNVERIFIED]` flags instead of silent fills, PPTX-parity regression, a scoreable aesthetics rubric
- **Two registers** — journal-club (组会, reading-first) and conference (big-room), via a token-based theme system
- **Bilingual** — English default, full 中文 / CJK support
- **Zotero-first citations** with Crossref / arXiv / DOI fallback

### Outputs

- Interactive reveal.js deck (with browser speaker view)
- One-page-per-slide **vector PDF**
- **Editable PPTX** (native text, bullets, tables, speaker notes; equations/figures as flagged images)
- Speaker notes with a bilingual talk-time estimate

### Install and run

```bash
bash install.sh   # from the installed scholar-slides directory
```

Prereqs: **Python 3.11+, Node 18+.** For Chinese decks on Linux: `sudo apt-get install fonts-noto-cjk` (macOS/Windows already have CJK fonts).

### Known limitation

Figure localization is layout-dependent — ~95–100% on single-column / arXiv / Nature-style papers, ~75% on dense IEEE/TPAMI two-column pages. Low-confidence crops are **flagged for you to confirm**, never silently wrong. Stress-tested across cross-layout papers with 0 crashes; on the corpus checked in under `out/*/figures.json` the figure localization rate is reproducibly **60/61 ≈ 98.4%**. See [scholar-slides/README.md](../scholar-slides/README.md) for the full story.

Design rationale and the 6-repo landscape survey behind this skill live in [the design notes](../scholar-slides/docs/).

---

## Lit Search Skill

Search a defined time window across several sources. The report records pagination, citation expansion and saturation. Recall against a supplied reference set describes that set only. Coverage of the wider literature remains uncertain.

### Features

- **Recall is measured, not claimed** — gold-set recall, out-of-window leakage controls, per-source unique contribution, snowball saturation curve, PRISMA counts that *refuse to render* when they don't add up
- **Says what it did NOT do** — sources declared but never contacted, unimplemented sources, skipped citation closure: each appears in `coverage_report.md` with a computed reason. "No gaps" is written out as a conclusion, never implied by a blank section
- **Annotates quality, never filters** — CCF grade / journal metric / citation percentile decide *order*, not inclusion. A threshold would conflate "not evaluated" with "low quality" (measured: cutting at 4.0 dropped 340 papers that had *no metric at all*)
- **Reaches closed publishers' metadata** — Elsevier 95.6% / Springer 80.4% / IEEE 98.7% abstract coverage via OpenAlex + PubMed. It does **not** bypass paywalls
- **Human adjudication flows back in** — screening disagreements and boundary dates re-import with reviewer, timestamp, reason, and the prior verdict preserved
- **Three depth tiers** with cost and wall-clock stated *before* you run (`lit depths`)

### Outputs

`dois.md` (full DOI list, sectioned by quality tier, evidence per entry) · `references.md` (same order, GB/T 7714 / APA / IEEE / Nature / AMA) · `references.bib` (with `--bibtex`) · `PRISMA.md` · `coverage_report.md` · `human_queue.csv`

### Install and run

```bash
bash install.sh   # from the installed lit-search directory
uv run lit depths                                # scale, time and cost per tier
```

Prereqs: **[uv](https://docs.astral.sh/uv/) + Python 3.11+.** Run `lit depths` without an API key. The host screening backend (`--model host`) invokes the local Claude Code CLI, even when you start in Codex. Model and data services can consume credits.

Keep run artifacts out of the skill folder — always pass `--runs-root /your/project/runs`; a systematic run reaches hundreds of MB.

### Not bundled, on purpose

Journal ranking data (JCR quartiles, 中科院分区) is commercially licensed and the CCF catalogue is copyrighted — supply your own via `--ccf`. Without a catalogue the tool marks conferences "unrated" rather than guessing a grade: **a fabricated CCF-A looks exactly like a real one.**
