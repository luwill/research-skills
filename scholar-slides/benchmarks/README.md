# scholar-slides regression benchmark

A small corpus of real papers built end-to-end, re-run through every gate on each change so a fix
that helps one deck cannot silently regress another. This is the guard behind the "world-class *and*
minimal-manual-edits" goal: quality is measured on a corpus, not on the one deck in front of you.

## Run it

```bash
node scripts/run_benchmark.mjs
```

The runner checks existing outputs. Use a fresh source tree with the benchmark specs,
the Python and Node dependencies, and Chromium. An installed skill includes only the
self-contained `out/emphasis_demo` example. PDFs and rendered decks are excluded.
Use local copies of the editions listed in the [manifest](manifest.json).

| Deck | Paper | Source assets |
| --- | --- | --- |
| attention | [1706.03762v7](https://arxiv.org/abs/1706.03762v7) | Figures 1–3. Figure 3 is on page 13 of the preprint. |
| deepseek_v32, deepseek_conf | [2512.02556v1](https://arxiv.org/abs/2512.02556v1) | Both use the reviewed bounds in `out/deepseek_v32`. |
| glm5, glm5_zh | [2602.15763v1](https://arxiv.org/abs/2602.15763v1) | Both use `out/glm5` for crops and the chart derived from Figure 2. |
| xlstm | [2405.04517v2](https://arxiv.org/abs/2405.04517v2) | Figure 9 shows inference speed. The Parity bar chart uses eight selected means from Figure 4. |
| zh_smoke | [Cao et al., Nature Medicine 29, 3033–3043 (2023)](https://doi.org/10.1038/s41591-023-02640-w) | Use the published PDF, including the RW1 results on page 3039 and Figure 5c. The Chinese summary, PPV equation and critique adapt the paper for discussion. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). |

In a fresh source copy, run `bash install.sh` from `scholar-slides/` to prepare
the Python environment, locked Node dependencies and Chromium. For Chinese slides,
check that a CJK font is available to the rendering process. Put each of the five
local PDFs in `papers/` using the names below.
Keep the checked-in `figures.json` files. Rerunning figure detection over them would
replace manual crop boundaries. For new papers use `prepare_source.py --out-dir`
in a separate directory.

```bash
set -e
py=./.venv/bin/python3
build_example() {
  dir="out/$1"
  "$py" scripts/ingest_pdf.py "$2" --out "$dir/ingest.json"
  if [ -n "$3" ]; then
    src="out/$3"
    "$py" scripts/crop_figure.py "$2" "$src/figures.json" --out-dir "$dir/figures" --dpi 200
    if [ "$dir" != "$src" ]; then
      cp "$src/figures.json" "$dir/figures.json"
    fi
    for chart in "$src"/figures/*.spec.json; do
      [ -f "$chart" ] || continue
      name=$(basename "$chart" .spec.json)
      "$py" scripts/make_chart.py "$chart" "$dir/figures/$name.png"
    done
  fi
  node scripts/build_deck.mjs "$dir/deck.json"
  node scripts/render_deck.mjs "$dir/deck/deck.html"
  node scripts/export_pptx.mjs "$dir/deck.json"
}
build_example attention     papers/1706.03762v7.pdf attention
build_example deepseek_v32  papers/2512.02556v1.pdf deepseek_v32
build_example deepseek_conf papers/2512.02556v1.pdf deepseek_v32
build_example glm5          papers/2602.15763v1.pdf glm5
build_example glm5_zh       papers/2602.15763v1.pdf glm5
build_example xlstm         papers/2405.04517v2.pdf xlstm
build_example zh_smoke      papers/s41591-023-02640-w.pdf ""
node scripts/run_benchmark.mjs
```

The seven specs produce 88 slides. The saved [visual reviews](../references/aesthetics-review.md)
describe one rendering. A different PDF revision, crop, chart library or rendering asset
can invalidate a review. Recheck the PNGs before refreshing it. The dashboard leaves
`aes/24` blank if the review is absent, stale or incomplete.

The benchmark prints one row per deck.

| gate | what it proves | tool |
|------|----------------|------|
| **integrity QA** | numbers grounded in the source, layout lock, no overflow / broken image / KaTeX error | `qa_report.mjs` |
| **PPTX parity** | native text, ordered cells, captions, speaker notes and picture counts match the spec. Top-level content frames stay on the slide | `verify_pptx_parity.py` |
| **layout-mix** | bullet-ratio and longest same-layout run (the figure-editor register wants < ~1/3 bullets) | `qa.layoutMix` |

The frame check uses unrotated top-level bounds with half a point of tolerance.
Check wrapping, fonts and the appearance of the exported slides in a viewer too.

The command exits nonzero for a missing spec, a failed QA run, P0, a missing PPTX or a parity failure. P1 requires review. P2 and P3 are reported as advisories.

## Reading the dashboard

- `gate`: PASS / REVIEW (P1 — acknowledge at CKPT-3) / BLOCK (P0, missing PPTX or failed parity).
- `pptx-parity`: `ok` / `N ISSUES` / `no-pptx` (deck wasn't exported).
- `bullets`: pure-bullet-slide ratio. > ~33% is a smell — prefer figures / tables / redrawn charts.
- `talk`: estimated speaking time (bilingual rate model).

## The current set (seed)

Seven decks across register and language (see `manifest.json`): the Attention/Transformer
paper (equation + real BLEU table); DeepSeek-V3.2 as a journal-club deck and a conference re-cut
(0% bullets, section rhythm, dark dividers); GLM-5 in English and 中文 (CJK); an xLSTM deck
(4 hero figures, native parity re-plot), and a five-slide Chinese journal-club example on
PANDA. The latter tests CJK punctuation, a displayed equation, a critique and questions.
It draws the unadjusted PPV for PDAC identification from RW1. The case does not mix
lesion detection with PDAC identification. An [open-access copy](https://pmc.ncbi.nlm.nih.gov/articles/PMC10719100/)
is available. Use the publisher PDF when checking page numbers.

The older `out/pancreatic*` decks mentioned in historical evaluations are retired.
The new example uses no patient images. The source PDF and extracted text stay local.

## Seed policy (toward a fully reproducible corpus)

Record the paper ID, edition, source URL and any associated license in the manifest.
Check the figure numbers and page locations against that exact edition. Keep PDFs and
crops local unless redistribution has been explicitly cleared. Commit the deck spec,
reviewed crop metadata and any data needed to regenerate a chart. Verify the chart labels
against the original figure before rerunning the benchmark.

## Growing toward 15+

Add cross-discipline papers so the harness exercises every archetype and both languages. Target a
spread: **CV, NLP, medical, theory (proof/equation-heavy), biology**. For each new paper:

1. `./.venv/bin/python3 scripts/prepare_source.py paper.pdf --out-dir out/<name>` (ingest → figures → bundle).
2. Author `out/<name>/deck.json`; `node scripts/build_deck.mjs` + `render_deck.mjs pdf` + `export_pptx.mjs`.
3. Add a `{name, dir, field, register, note}` row to `manifest.json`.
4. `node scripts/run_benchmark.mjs` — the new deck must reach PASS (or a documented REVIEW) with
   clean PPTX parity before it counts as part of the benchmark.

Bias the additions toward papers that stress a weak spot: equation-dense proofs (KaTeX), scanned /
two-column PDFs (ingestion), many-panel figures (panel extraction), and data-rich tables (redraw).
