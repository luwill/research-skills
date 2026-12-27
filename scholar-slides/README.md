# scholar-slides

Build journal-club slides and thesis defenses from papers, arXiv links and DOIs with Codex or Claude Code.
For invited talks, conference templates and multi-paper PPTX revisions, use
[conference-talk-slides](../conference-talk-slides/).
Trace claims to source material. Export native text, tables and notes to PowerPoint.
Equations and figures remain images in the PPTX.

Start with [the workflow](SKILL.md), [design notes](docs/) or the [implementation plan](IMPLEMENTATION_PLAN.md).

## Check an existing PowerPoint table

From this directory, compare native Dice and Accuracy cells with a confirmed CSV using only Python 3.10+.

```bash
python3 scripts/check_tables.py talk.pptx --source results.csv --html trace.html
```

For a multi-paper talk, use `--source-map sources.json` in place of `--source results.csv`.
Each trace gives the slide, table, cell, source line and expected value when available.
Possible swaps and unresolved rows require review. The checker leaves both inputs unchanged.
[CSV schema and QA integration](references/table-audit.md) · [LoRA+ and MedSAM decks, source figures and audit reports](../examples/paper-audit/README.md)

## Why it exists

Generic AI-PPT tools optimize the aesthetic ceiling. Academia inverts the priorities: **source
fidelity > polish, evidence > persuasion, editability > flash.** A journal-club deck that renders a
BLEU score as a fuzzy image, silently rounds a p-value, or drops the citation is worse than useless —
it is *wrong*. scholar-slides is built around a non-negotiable integrity gate so that can't happen,
and *then* makes it beautiful.

The moat is the crossing of two axes generic tools can't both hit — see
[`benchmarks/eval/scorecard.md`](benchmarks/eval/scorecard.md):

- **Academic fidelity** (where generic tools structurally lose): numbers grounded in the source,
  KaTeX vector equations, real OOXML tables, real cited figure crops, resolved references,
  `[MISSING]`/`[UNVERIFIED]` flags instead of silent fills — verified end-to-end into the editable PPTX.
- **Design** (where we aim to be competitive): a Nature/Science figure-editor register — one accent,
  a modular type scale on an 8pt grid, figures matted and legible, a scoreable aesthetics rubric.

## Pipeline

```
INPUT → 1.INGEST/DIGEST → [CKPT-1] → 2.DECK-TYPE → 3.OUTLINE → [CKPT-2]
      → 4.PER-SLIDE SPEC → 5.RENDER → 6.SELF-REVIEW (integrity + aesthetics) → [CKPT-3] → 7.EXPORT
```

Deterministic rendering (equations always KaTeX, tables always real, figures always the real crop);
judgment lives in the spec. Three human checkpoints; a deck is "done" only after the CKPT-3 truth
sign-off. Outputs: an interactive reveal.js deck, a vector PDF, an **editable PPTX**, speaker notes
with a bilingual timing estimate, and data-bound charts. Bilingual EN / 中文.

## Worked examples (`out/`)

<p align="center">
  <img src="docs/gallery/glm5-cover.png" width="46%">
  <img src="docs/gallery/glm5-scoreboard-table.png" width="46%"><br>
  <img src="docs/gallery/glm5-pipeline-figure.png" width="46%">
  <img src="docs/gallery/deepseek-conf-cover.png" width="46%">
</p>

| deck (`out/`) | register | what it shows |
|---|---|---|
| `attention` | journal-club | "Attention Is All You Need" — a KaTeX equation + the real BLEU table |
| `deepseek_v32` | journal-club | DeepSeek-V3.2 — figure slides, a 6-model results table, an inline-emphasis critique |
| `deepseek_conf` | conference | the same paper as a big-room cut — full-bleed dark cover, section rhythm, **0% bullets** |
| `glm5` · `glm5_zh` | journal-club | GLM-5 (EN + 中文) — 15-slide decks, ablation + scoreboard tables, a redrawn hero figure |

The repository tracks the deck specifications. Build HTML, PDF and PPTX locally.
Restore the cited crops from the [matching paper editions](benchmarks/README.md) before building. For a first
run after setup, use the self-contained layout demo below.

```bash
node scripts/build_deck.mjs out/emphasis_demo/deck.json
node scripts/export_pptx.mjs out/emphasis_demo/deck.json out/emphasis_demo/deck/deck.pptx
```

## Themes

`meta.theme` selects a visual flavor over a shared `base-theme.css`: `journal-club` (default,
reading-first) or `conference` (big-room, punchier). A theme is a thin token-override file — the
payoff of the design-token architecture.

## Install

```bash
./install.sh          # .venv + npm + the Chromium binary; verifies with the test suites
```

Prereqs: **Python 3.11+, Node 18+.** Latin text and math ship with the deck; for **Chinese decks on
Linux** install a CJK font once — `sudo apt-get install fonts-noto-cjk` (macOS/Windows already have
PingFang/Songti/YaHei). `install.sh` lists the manual steps if you'd rather run them yourself.

## Run it

```bash
# ingest a paper → digest bundle (Python venv)
./.venv/bin/python3 scripts/prepare_source.py paper.pdf --out-dir out/<name>
# after authoring out/<name>/deck.json:
node scripts/build_deck.mjs   out/<name>/deck.json out/<name>/deck      # reveal.js + print HTML
node scripts/render_deck.mjs  out/<name>/deck/deck.print.html pdf out/<name>/deck/deck.pdf
node scripts/export_pptx.mjs  out/<name>/deck.json out/<name>/deck/deck.pptx
node scripts/qa_report.mjs    out/<name>/deck                            # integrity + aesthetics gate
```

## Quality gates & tests

```bash
node --test tests/*.mjs                          # Node unit tests
./.venv/bin/python3 -m pytest                     # Python unit + integration tests
node scripts/run_benchmark.mjs                   # regress the whole corpus (QA + PPTX parity + layout-mix)
./.venv/bin/python3 scripts/verify_pptx_parity.py <deck.json> <deck.pptx>   # PPTX preserves the spec natively
```

The PDF integration tests run the command-line tools in fresh processes with deprecations
treated as errors. They check the exit status as well as the output. During the first PyMuPDF
import, [pdf_backend.py](scripts/pdf_backend.py) accounts for the specific missing-module
warnings from three [SWIG types](https://github.com/pymupdf/PyMuPDF/issues/4434).
The caller's warning filters are restored after import. Keep warning reporting enabled.

## Known limitations (the honest edge)

- **Figure localization is layout-dependent.** On single-column / arXiv / Nature-style papers, bbox
  detection runs ~95–100%; on dense IEEE/TPAMI two-column pages with many small sub-figures it drops
  to ~75% and the region-grow can over-capture. Crucially, low-confidence assets are **flagged for
  you to confirm at CKPT-1** — never silently wrong — and a mis-crop is a one-line manual fix.
  Stress-tested across cross-layout papers with **0 crashes**; on the corpus checked in under
  `out/*/figures.json` the figure localization rate is reproducibly **60/61 ≈ 98.4%** (recount
  with `python3 - <<'PY'` over those files; tables are excluded by design, see below).
- **Tables are rebuilt as data, not cropped** — by design (they become real OOXML / `<table>`), so a
  table without a figure bbox is expected, not a failure.
- **Scanned PDFs need OCR first** (not built). **Zotero citations** are an agent-runtime MCP step;
  headless / no-network falls back to Crossref/arXiv, and anything unresolved becomes `[UNVERIFIED]`.

## Status

Pipeline stages 1–5 complete; the aesthetics program is through **M5** (design-system tokens →
figure pipeline → theme architecture + conference theme → content-adaptive layout metric →
PPTX-parity regression + benchmark harness → two-axis scorecard). Missing source figures
stop a build. If Chromium is unavailable for an equation, the CLI flags the PPTX as a
draft and exits 1. Re-run [QA](references/table-audit.md) after edits to check the final file.
Next: external blind eval, growing the benchmark toward 15+ papers. Deferred: Beamer
export, OCR for scanned PDFs. See [`IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md).
