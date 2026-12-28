# Changelog

## v0.2.0 · 2026-12-28

[Release notes · 发布说明](docs/releases/v0.2.0.md) · [Offline demo · 离线复跑](examples/paper-cycle/README.md)

### Write and revise a paper from experimental evidence

- Import CSV, JSON and JSONL exports in **research-paper**. Pin source rows and hashes, compare paired measurements and choose how to weight repeated observations.
- Trace numbers across a manuscript and check citations against reviewed publication records and passages. [Replay the evidence audits](examples/manuscript-audit/README.md).
- Compare prior work, develop the Discussion and simulate review from three perspectives. [Read the worked examples](examples/paper-development/README.md).
- Recompute requested analyses, apply planned revisions, and check the new draft. Inspect the diff and track open requests separately in [the example response](examples/paper-cycle/showcase/response.md).

## v0.1.0 · 2026-12-27

[Release notes · 发布说明](docs/releases/v0.1.0.md)

### Prepare conference presentations

- Removed `paper-slide-deck` from the repository and installer. For editable talks, [install conference-talk-slides](docs/installation.md#conference-talk-slides). The installer leaves existing local copies untouched.
- Build editable slides, use a supplied event master or six bundled templates, and revise selected pages. The PowerPoint writer avoids duplicate effect lists. PDF export uses a separate temporary directory.
- [Check two papers in a single talk](examples/conference/README.md). Both slide skills accept an independent CSV or `--source-map` for different pages and tables. Missing mappings require review. Conference proof checks the final PPTX even with a partial brief comparison.
- Rebuild the six native PowerPoint templates from [project source](conference-talk-slides/references/template-sources.md). Each ships with the MIT notice, editable vector artwork and synthetic chart data.
- [Replay both deliberate swaps](examples/conference/README.md#replay) on the seven-slide PowerPoint with only the Python standard library. The English and Chinese READMEs show both pairs in a looping GIF drawn from that audit. Each has a narrow-screen layout, a static alternative and a text transcript.

### Check the last copy of a talk

- Compare native PowerPoint tables or a deck JSON file with a reference CSV using Python 3.10+ and the standard library. Reports include the slide, table, cell, CSV line, expected value and possible reciprocal swaps. [See the input format](scholar-slides/references/table-audit.md).
- Run [LoRA+ and MedSAM](examples/paper-audit/README.md) offline. The four teaching decks pair published figures with native tables and speaker notes. Each deliberately edited copy exchanges two scores. The MedSAM labels were transcribed manually.
- Run `qa_report.mjs --source-table` with the deck directory and a CSV to check the spec, rendered HTML and, when present, `deck.pptx`. Reports preserve each trace and count a shared error once.
- Compare table headers, units and cells in order during PPTX parity checks. The checker now catches a score moved after export, even when the slide still contains every original number.

### Build and verify

- CLI entry points work in installation paths containing spaces, Unicode and `#`. Browser checks load local assets on a loopback origin. Figure descriptions fall back to captions or citations instead of local paths.
- Missing, empty or malformed PNG crops stop the build before the current HTML or PPTX is replaced. Manually reviewed crop bounds retain their margins. A missing equation renderer leaves visible LaTeX drafts and a nonzero CLI status. A missing PPTX blocks the benchmark.
- The [benchmark guide](scholar-slides/benchmarks/README.md) records the required paper editions. Updates cover the Transformer training costs and references, DeepSeek and GLM crops, the GLM-5 score comparison, and the xLSTM Parity chart data.

- Rebuilt seven decks from five source papers. The Chinese PANDA example now covers a result, its denominator and the limits of the comparison. DeepSeek and GLM-5 figures have more room for labels.
- Render checks measure text around inline emphasis and the actual painted image area. [Visual reviews](scholar-slides/references/aesthetics-review.md) are tied to the rendered inputs. QA reports stale reviews and recomputes low-score warnings.
- Multi-equation PPTX slides reserve space for the note and footer. Parity checks flag content frames outside the slide.

### Install and try

- [Installation](docs/installation.md) supports the six skills on Codex and Claude Code. Dry runs, conflict detection and rollback protect existing directories. A missing table-checker dependency stops installation before files are copied.
- The [proposal example](examples/proposal/README.md) demonstrates an unresolved citation and an unused bibliography entry. The [Chinese guide](README.zh-CN.md) and the [English guide](README.md) link to the same exercises.

### Scope

The reference CSV must be checked against the paper independently. Native table checks do not read screenshots or charts, prove that the reference is correct, or validate a scientific conclusion. The offline checks need no model credentials. Rendering and search have [separate prerequisites](docs/installation.md).
