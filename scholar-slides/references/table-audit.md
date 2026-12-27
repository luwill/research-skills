# Check a results table against its source

Use a CSV confirmed independently of the slides. Copying the displayed scores back into
a CSV cannot detect their misassignment. Cite the original paper version and table, page,
or experimental record in the optional `source` field. Keep the input and any generated
reports local if they contain unpublished results.

## Input contract

Use UTF-8 with a header row and one row per score. Only `version`, `setting` and `source`
are optional. Use the same identity fields in the CSV and the slides. Include `version`
on both sides for multiple editions or model checkpoints. Include `setting` on both
sides when the same model is evaluated under different experimental conditions.
For example, keep `RoBERTa-base` in the Model column and put `Near-equal` and `Full grid`
in separate rows of a Setting column. Omit that column from both inputs if unused.
If other strata would share the same key, restrict the reference to the confirmed cohort.

```csv
model,dataset,split,version,metric,unit,value,source
Alpha,Circles,test,v1,Dice,fraction,0.913,Table A
Beta,Circles,test,v1,Dice,fraction,0.842,Table A
```

On a `results-table` slide use one header row, one row per distinct combination of
model, dataset, split, version and setting, and one score per metric column. Reordering
rows or columns is fine. Supply all identifiers as text. Case and punctuation matter.
A column may be a string or `{"label":"Dice","unit":"fraction"}`. A value may be a number,
a string, or a `{"v":"0.913","bold":true}` cell. This native PowerPoint example swaps
the two scores from the CSV above.

| Model | Dataset | Split | Version | Dice (fraction) |
| --- | --- | --- | --- | --- |
| Alpha | Circles | test | v1 | 0.842 |
| Beta | Circles | test | v1 | 0.913 |

- The score columns are **Dice** or **Accuracy**. The aliases 模型, 数据集, 划分, 版本, 实验设置,
  准确率 and the CSV headers 指标, 单位, 数值, 出处 are supported.
- State the unit in each metric header, e.g. `Dice (fraction)` or `Accuracy (%)`. A
  percent sign in a cell also identifies its scale. Accepted units are `fraction`,
  `ratio`, `比例` (0–1) and `%`, `percent`, `百分比` (0–100).
- Comparisons are exact after decimal scale conversion. For example, 0.913 equals
  91.3%. Rounding 0.9134 to 0.913 still produces a discrepancy. Inspect the precision
  used in the original table before making changes.

## Run locally

From the skill directory use Python 3.10+ with its standard library. Provide your own
paths. Both inputs are read-only. `--html` creates a new standalone file and refuses
to overwrite an existing path. `--json` writes all traces to stdout.

```bash
python3 scripts/check_tables.py project/deck.json --source scores.csv
python3 scripts/check_tables.py talk.pptx --source scores.csv --html trace.html
python3 scripts/check_tables.py talk.pptx --source scores.csv --json
```

### Use different papers in the same deck

For several papers use `--source-map` in place of a single CSV. Create a UTF-8 JSON
object with 1-based slide numbers as keys. Use `SLIDE:TABLE` to distinguish tables
on the same page. Paths are relative to this file. For example, the first paper
supports all tables on slide 3 and the second supports the first table on slide 6.

```json
{"3":"loraplus/source.csv","6:1":"medsam/source.csv"}
```

```bash
python3 scripts/check_tables.py talk.pptx --source-map sources.json --html trace.html
```

Use explicit paths from a trusted map. Assign each table once and recheck selectors
after moving a slide. A table without a source gets REVIEW. Duplicate, overlapping
or unused selectors fail with exit 2. The report identifies the CSV and the line
for each matched key. The same checker accepts conference briefs with a header-first
matrix on the `table`, `table_figures` and `paper_results` layouts.

### Check a rendered Scholar Slides deck

Rebuild the HTML and pass `--source-table` or `--source-map` last.
This path requires the usual Scholar Slides dependencies.

```bash
node scripts/build_deck.mjs project/deck.json
node scripts/export_pptx.mjs project/deck.json
node scripts/qa_report.mjs project/deck --source-table scores.csv
# For several references, use this command instead of the preceding one.
node scripts/qa_report.mjs project/deck --source-map sources.json
```

Inspect `project/deck/qa_report.json`. The `tableAudit` key covers the JSON spec.
QA also checks that the rendered HTML table matches the spec. When `project/deck/deck.pptx`
exists, `pptxAudit` records a second comparison using the actual PowerPoint cells.
A shared error appears once in the P1 list. If only the PPTX changed, a clean
`tableAudit` and a failing `pptxAudit` tell you where to look.

Without an independent source, these two keys are absent. A missing `pptxAudit` means the
PowerPoint file was never checked. For a renamed file, run the standalone checker on
that copy. The separate `verify_pptx_parity.py` check compares the native table to
the spec in row and column order, including labels, units and displayed precision.

Text grounding still checks other numbers. A verified fraction/percent conversion
exempts only the corresponding cell and token. No OCR is performed.

## Read the trace

- **MATCH** means a unique CSV row supports the displayed score. It does not establish
  the accuracy or completeness of the CSV.
- **MISMATCH** includes the displayed value, expected value on the slide's scale,
  CSV physical line and optional source locator. A possible swap requires a unique,
  reciprocal exchange within one table and one dataset, split and version. Exactly
  one of the model, metric and setting may differ. For example, two accuracy scores
  for the same model under different settings can form a pair.
- **REVIEW** means the identity, unit, cell or table cannot be checked reliably. Check
  duplicate records, unknown versions, missing settings or columns, unsupported
  metrics, ranges, merged cells and mean ± SD manually. Do not infer missing keys
  from captions.

The first header row is row 1, so slide 2, table 1, E2 is its first data row and fifth
column. Slide and table numbers are one-based. The standalone command exits 0 for
all matched, 1 for discrepancies or review, and 2 for invalid input or output errors.

Only native tables are scanned in presentation order. Images, charts, separate text
boxes, captions and missing rows are outside the comparison. A deck without any
native table returns REVIEW. For a mixed deck, inspect those other objects separately.
An audit compares the presented cells to the reference, not every reference row to
the slides. Never silently replace values or infer the cause of a discrepancy.
