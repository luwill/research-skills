# Research Skills

[简体中文](README.zh-CN.md) · [Installation](docs/installation.md) · [Six skills](docs/skills.md) · [Paper demo](examples/paper-cycle/README.md) · [Conference talk](examples/conference/README.md)

Six research skills for **Codex** and **Claude Code**. Search the literature, draft papers and proposals, build editable slides and check the evidence behind them.

## v0.2.0 · One question reverses the ranking

**Does filtering by author help find a paper?** In this **research-paper** example, the filter gets 12 of 16 synthetic queries right. Matching on title alone gets 10. Then a simulated reviewer asks, **“What if every title counted equally?”**

<picture>
  <source media="(max-width: 620px)" srcset="examples/paper-cycle/weights-en-mobile.svg">
  <img src="examples/paper-cycle/weights-en.svg" alt="Filtering by author raises hit rate from 62.5% to 75% per query. With equal weight per title, it lowers hit rate from 85% to 50%." width="848">
</picture>

Two titles account for ten queries, all with correct author hints. The remaining titles include four deliberately wrong hints. With **the same predictions**, the advantage changes from **+12.5 to −35 percentage points**.

[**Follow the case**](examples/paper-cycle/README.md) · [Predictions](examples/paper-cycle/showcase/observations.csv) · [Simulated review](examples/paper-cycle/showcase/review.md) · [Revised paper](examples/paper-cycle/showcase/revised.md) · [Author replies](examples/paper-cycle/showcase/response.md)

Run from the repository root with Python 3.10+ and the standard library.

```bash
python3 -B -S examples/paper-cycle/demo.py
```

The offline demo computes the results, fills the draft, replays the prepared review and edits, then [audits the revision](examples/paper-cycle/showcase/paper_draft.audit.json). Two requests are addressed. Independent validation stays open. Finally, it [drops a minus sign in a temporary copy](examples/paper-cycle/README.md#what-if-the-minus-sign-disappears) to test both source tracing and consistency. [Release notes](docs/releases/v0.2.0.md)

## All 16 scores appear in the papers. Which four are in the wrong rows?

We deliberately swapped two pairs of scores in a **copy** of a seven-slide talk. Watch what happens when the checker matches each LoRA+ score to its learning-rate setting and each MedSAM score to its model.

<picture>
  <source media="(prefers-reduced-motion: reduce) and (max-width: 620px)" srcset="examples/conference/swaps-en-mobile.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="examples/conference/swaps-en.svg">
  <source media="(max-width: 620px)" srcset="examples/conference/swaps-en-mobile.gif">
  <img src="examples/conference/swaps-en.gif" alt="A deliberate swap in a seven-slide PPTX puts 85.6% and 86.5% on the wrong MNLI rows on slide 3 (E2, E3). Slide 6 swaps Dice scores 0.8488 and 0.9363 for U-Net and MedSAM (D7, D9). The audit finds 4 mismatches. Undoing the demo edits restores 16 matches.">
</picture>

[Static view](examples/conference/swaps-en.svg) · [Original PPTX](examples/conference/talk.pptx) · [Check the source figures](examples/paper-audit/README.md) · [Inspect the four cells](examples/conference/README.md#replay)

**Run it offline** from the repository root with Python 3.10+. The demo uses the standard library. No Office installation, account or API key is required.

```bash
python3 -B -S examples/conference/demo.py
```

```text
Original   16/16 matched
Swapped    12/16 matched, 4 mismatches, 2 possible swaps
  Slide 3  E2 <-> E3   85.6% <-> 86.5%   loraplus/source.csv lines 2, 3
  Slide 6  D7 <-> D9   0.8488 <-> 0.9363   medsam/source.csv lines 7, 9
Restored   16/16 matched
```

- **LoRA+** · On MNLI, the [near-equal learning rates](examples/paper-audit/loraplus/source.csv#L2-L3) form a subset of the full grid. Swapping the maxima makes the subset look better than the full search.
- **MedSAM** · A swap reverses the ranking of [U-Net and MedSAM](examples/paper-audit/medsam/source.csv#L7-L9) on one cervical MR image. The scores were read by hand from the figure. They describe that image alone.

The demo undoes its own edits and checks the restored copy. For your own slides, verify each flagged pair against the source before making a correction. [Audit a talk with multiple sources →](examples/conference/README.md)

### Get the repository

```bash
git clone https://github.com/luwill/research-skills.git
cd research-skills
```

## Present several papers in one editable talk

[Build a seven-slide conference talk](examples/conference/README.md) with separate CSVs for LoRA+ and MedSAM. The model name alone cannot explain the MNLI scores. Slide 3 keeps the learning-rate settings alongside each value. Slide 6 uses a different schema to identify the model and image.

Try the brief offline with Python 3.10+ and no installed dependencies. Expect **16 matches across two tables**.

```bash
python3 -B -S conference-talk-slides/scripts/check_tables.py examples/conference/talk.json --source-map examples/conference/sources.json
```

[Build and check the final PPTX](examples/conference/README.md) to catch edits after export. The brief check verifies what was copied. The independent source check can detect values already swapped in the brief.

[Six template designs, source code and MIT terms](conference-talk-slides/references/template-sources.md) · [Paper credits and figure permissions](examples/paper-audit/README.md#sources-and-permissions--署名与许可)

### Inspect each paper separately

Open `examples/paper-audit/index.html` after downloading the repository to magnify each source label. Each paper also has two shorter decks. In these four files the table is on slide 2.

| Paper | Source | Checked PowerPoint | Deliberate swap |
| --- | --- | --- | --- |
| LoRA+ | [Figure 3](examples/paper-audit/loraplus/figures/fig3.png) | [8 matches](examples/paper-audit/loraplus/clean.pptx) | [E2 ↔ E3 · learning-rate ranges](examples/paper-audit/loraplus/swapped.pptx) |
| MedSAM | [Figure 4c](examples/paper-audit/medsam/figures/fig4c.png) | [8 matches](examples/paper-audit/medsam/clean.pptx) | [D7 ↔ D9 · models](examples/paper-audit/medsam/swapped.pptx) |

[See the per-paper reports](examples/paper-audit/README.md). Run `python3 -B -S tests/test_paper_tables.py -v` to check all four decks, their briefs and reports.

### Try a smaller synthetic example

Both Dice scores appear in the source CSV. The slide assigns each to the wrong model.

[![Source rows, slide and cell trace for two swapped scores](examples/table-audit/swap.svg)](examples/table-audit/README.md)

```bash
python3 scholar-slides/scripts/check_tables.py examples/table-audit/swapped.json --source examples/table-audit/source.csv
```

Expect two mismatches on slide 2 and one possible swap. Replace `swapped.json` with `correct.json` for four matches. Use a native `.pptx` with a confirmed CSV to check your own Dice or Accuracy scores. [See supported headers and output →](examples/table-audit/README.md)

## Try a citation check

A proposal cites **[1,3]** for image generation and Dice scoring. The bibliography contains **[1]** and **[2]**. Can you spot both problems?

```bash
python3 research-proposal/scripts/check_proposal.py examples/proposal/broken.md
```

This example uses only the Python standard library. It runs offline after cloning. The broken draft **should exit with 1**.

```text
FAIL [citation-without-entry] broken.md:11: [3] has no entry in the References list
FAIL [entry-never-cited] broken.md References line 20: [2] is listed but never cited in the text
```

[Read the two entries](examples/proposal/broken.md). The second describes Dice scoring, so [the corrected version](examples/proposal/fixed.md) cites `[1,2]`. Run it to see the check pass.

```bash
python3 research-proposal/scripts/check_proposal.py examples/proposal/fixed.md
```

The checker can tell whether the numbers line up. You still need to read the sources to decide whether they support the claim. [Walk through the example →](examples/proposal/README.md)

## From paper to journal club

| LoRA+ · Rebuild a results table | MedSAM · Explain a method |
| --- | --- |
| [![Accuracy across four RoBERTa tasks](examples/slides/loraplus-05-verified.png)](examples/slides/loraplus-05-verified.png) | [![How a bounding box prompts the segmentation model](examples/slides/medsam-04.png)](examples/slides/medsam-04.png) |
| Follow the table back to [Hayou et al., Fig. 3](https://proceedings.mlr.press/v235/hayou24a.html). | The diagram is cropped from [Ma et al., Fig. 2b](examples/slides/README.md#medsam--explaining-a-method). |

[See four slides and their sources](examples/slides/README.md) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

## Choose a skill

| I want to… | Skill | What I get |
| --- | --- | --- |
| Find papers in a time window | [lit-search](lit-search/) | DOI list, references, coverage gaps and recall against a supplied reference set |
| Plan a study | [research-proposal](research-proposal/) | A proposal outline, draft and two-way citation check |
| Review imaging AI studies | [medical-imaging-review](medical-imaging-review/) | Review protocol, screening records and a ledger linking claims to sources |
| Write up completed experiments | [research-paper](research-paper/) | [End-to-end demo](examples/paper-cycle/) · [Trace results and citations](examples/manuscript-audit/) · [Assess novelty, write the Discussion and simulate peer review](examples/paper-development/) · [Analyze raw experiments and revise after review](research-paper/references/EXPERIMENT_REVISION.md) |
| Explain a paper at journal club or a defense | [scholar-slides](scholar-slides/) | HTML, PDF and PPTX with editable text, tables and speaker notes |
| Prepare a conference talk or invited lecture | [conference-talk-slides](conference-talk-slides/SKILL.md) | Editable PPTX, event templates, slide revisions and per-table evidence |

For a review, start with **lit-search** and hand the corpus to **medical-imaging-review** for qualitative synthesis. For paper walkthroughs, **scholar-slides** keeps equations and figures as images in PowerPoint. For an event master, multiple papers or targeted PowerPoint revisions, choose **conference-talk-slides**. Either skill can audit native tables on its own.

[Install just conference-talk-slides](docs/installation.md#conference-talk-slides) to add editable talks to your existing setup.

## Install a skill

From the repository root, run the command for your client. Python 3.11+ is recommended.

| Client | Command | Ask in a new session |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/skills/) | `python3 scripts/install.py --host codex research-paper` | `$research-paper Check the numbers in my draft against scores.csv.` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `python3 scripts/install.py --host claude research-paper` | `/research-paper Check the numbers in my draft against scores.csv.` |

The installer copies selected skills to your user directory and refuses to overwrite an existing copy. Add `--dry-run` to preview. Search and slide workflows have [additional setup steps](docs/installation.md). Some use external services and may consume credits.

## What the checks cover

All five writing/rendering skills share [citation and evidence rules](docs/citation-integrity-core.md). The sixth, **lit-search**, reports how the literature was retrieved. Coverage depends on available sources. A number can appear in a paper and still be attributed to the wrong model. Review the original table before presenting.

[Report a reproducible issue](https://github.com/luwill/research-skills/issues/new) with a small synthetic input, your command and the expected result. Keep private manuscripts, credentials and patient data out of reports.

[MIT license](LICENSE) · [Third-party materials and credits](examples/slides/README.md) · [Lit Search data terms](lit-search/LICENSE) · [v0.2.0 release notes](docs/releases/v0.2.0.md) · [Changelog](CHANGELOG.md) · [CI](https://github.com/luwill/research-skills/actions/workflows/ci.yml)
