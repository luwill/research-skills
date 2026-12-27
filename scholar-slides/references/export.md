# Export — PDF (primary), editable PPTX, Beamer

**Status: live (PDF Stage 2, PPTX Stage 5).** Beamer is opt-in/deferred.

## Primary: vector PDF (projection)
```
node scripts/render_deck.mjs out/<stem>/deck/deck.html pdf        # one-page-per-slide vector PDF
node scripts/render_deck.mjs out/<stem>/deck/deck.html png slides # per-slide PNGs (for QA)
```
Text and equations stay selectable/vector. Speaker notes are NOT printed (hidden in print.css).

## Editable PPTX (co-authors / advisors mark up in PowerPoint or Keynote)
```
node scripts/export_pptx.mjs out/<stem>/deck.json out/<stem>/deck/deck.pptx
```
Built **from the deck.json spec** with pptxgenjs (not by scraping HTML), so what's editable is
genuinely native:
- **Native, editable**: titles, bullets, agenda, critique text, references, and **real OOXML
  tables** (baselines/units/best-bold preserved as table cells, not a picture). **Speaker notes**
  are native PowerPoint notes.
- **Rasterized (the honest degradation, always flagged)**: figures are images (they already are),
  and **equations are rendered to images** (KaTeX → transparent PNG). To change an equation or a
  figure, edit the `deck.json` + the reveal/PDF version and re-export.
- Simple inline math uses editable Unicode, for example `$O(n^2)$` → O(n²),
  `$h_{t-1}$` → hₜ₋₁ and `$1/\sqrt{d_k}$` → 1/√(dₖ). Unsupported commands or
  indices stay as literal TeX. Use an equation slide for complex expressions.
  Check font fallback and Chinese punctuation in the target PowerPoint viewer.
- Set `meta.language` to `zh` or `zh-CN` for Simplified Chinese. The exporter tags
  bullet lists, discussion questions, critique text, equation notes and table cells
  so PowerPoint can apply Chinese line-breaking rules. For Traditional Chinese,
  use `zh-TW` or `zh-HK`.

Validate an export with `python-pptx`: confirm native text frames, a real `table`, embedded
pictures, and notes per slide.

## Beamer / LaTeX (opt-in, deferred)
For theory/stats talks wanting reference-grade math + `biblatex`, the same digest + deck spec can
target a Beamer `.tex` renderer (planned). Until then, use the PDF/PPTX paths.

## Reproducibility
`deck.json`, the figure crops, `bib.json`, `notes.md`, and `pptx_assets/` persist on disk, so a
single slide can be re-rendered/re-exported without re-running the pipeline.

## Verify the exported copy

Restore cited figure files before building. The HTML and PPTX exporters check for
missing or empty files and invalid PNG headers before writing the deck. Use relative paths
such as `figures/plot.png`. Supported extensions are PNG, JPEG, GIF and SVG. Only
referenced images are copied on a fresh build. Use a clean output directory for sharing.

If Chromium cannot render an equation, the PPTX includes a visible LaTeX draft.
The export command exits 1. Restore Chromium and render again before delivery.

```bash
./.venv/bin/python3 scripts/verify_pptx_parity.py project/deck.json project/deck/deck.pptx
node scripts/qa_report.mjs project/deck --source-table results.csv
```

Parity compares the slide count, native text and notes, picture presence, equation
image count, and the shape and contents of each results table. Headers, units and
cell coordinates matter. An edited E2 and E3 cannot satisfy each other. A picture
count cannot establish that a figure came from the correct edition of a paper.
Check the crops visually and use the [CSV audit](table-audit.md) for source values.

Keep `expected_texts()` in sync with the exporter's native-text contract in `export_pptx.buildSlide`.
