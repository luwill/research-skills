# From experiment exports to a checked revision

Use the installed skill's absolute path as `SKILL`. Run with Python 3.10+ and the standard library. The commands work offline. Keep raw data in place. Each output directory must be new.

## 1. Declare a measurement before reading the draft

Identify the endpoint, sign of the contrast, analysis population, sampling unit and repeat key from the experimental design. Record exclusions and planned analyses in the study notes. Use de-identified evaluation exports. The tool records file paths, row positions, hashes and aggregate results. Avoid identifiers in filenames, selectors, labels and free text.

Try this invented example in an empty directory. Save as `scores.csv`.

```csv
unit,visit,base,new
a,x,0.6,0.8
a,y,0.5,0.6
b,x,0.8,0.7
```

Save as `plan.json`.

```json
{
  "dataset": "SyntheticVisits", "split": "dev", "version": "v1",
  "sources": [{"id":"runs", "file":"scores.csv", "rows":3}],
  "analyses": [{
    "id":"Delta", "source":"runs", "model":"Paired contrast",
    "metric":"Score change", "setting":"All visits", "unit":"scalar",
    "aggregate":"paired_mean", "value":{"difference":["new","base"]},
    "unit_key":"unit", "repeat_key":"visit", "expected_rows":3, "expected_units":2
  }]
}
```

```sh
python3 -B -S "$SKILL/scripts/experiment.py" --plan plan.json --root . --out stats
```

The first unit contributes a mean change of 0.15, the second −0.10. Each gets equal weight, giving 0.025. Inspect `statistics.md`, `statistics.json` and `statistics.csv` against the inputs. For a first draft, put the generated CSV, `results_ledger.csv` and `evidence.json` together in a fresh project. Add reviewed references using the [citation workflow](EVIDENCE_AUDIT.md). When supplementing a reviewed paper, keep `stats` separate.

- An input selects a file relative to `--root`. Paths cannot escape it. A JSON array gives multiple records. A single object gives one record. Use `"path":"detail.volumes"` to select nested records. JSONL takes one object per line. Dotted fields can name list positions. CSV fields are strings. Empty measurements, nonfinite numbers and invalid denominators stop the run. Supply clean numerical fields without unit suffixes.
- `experiment.json` in the output pins every input SHA-256 and row count. Review this snapshot against the original run manifest when available. Replay with this pinned file. Unpinned plans establish a new baseline. They cannot identify a changed source on the first run.
- One analysis reads one source. `where` compares field values exactly, e.g. `{"arm":"candidate"}`. Use `include` for a binary expression, e.g. `{"above":["gap",0]}`. Declare `expected_rows` after filtering. A field name, numerical constant, or binary expression can supply a value. Supported operations are difference (left minus right), ratio, absolute_error, above and below. No code execution or positional joins. Align methods by verified keys into a wide table before treating them as pairs.
- Row summaries support `count` (omit value), `sum`, `mean`, `sd` (sample), `median`, `min` and `max`. A mean of per-row ratios and a pooled ratio answer different questions. Define the intended denominator explicitly. `unit_mean` first averages repeats within a unit. `paired_mean` averages within-row differences the same way. Both require `unit_key`. Declare `repeat_key` for multiple rows per unit. Duplicate keys fail. Check missing visits and unbalanced follow-up against the protocol. Folds and repeated predictions from the same subjects cannot establish independent samples.
- Declare output scale as count, scalar, fraction, percent or points. Only percent scales the estimate by 100. Points assume the input already uses that scale. `digits` controls displayed decimal places, default six. Compute decisions before rounding. Source locators appear separately in `statistics.json`. These exports and their ledger share a calculation. They are not two independent measurements.

## 2. Optional inference

Only for independent units with a defensible sampling frame, add these fields to a unit-level analysis. For observational differences, justify any sign-exchangeability assumption separately. Omit both sign_flip and the p ID when it is unjustified.

```json
"inference": {"independent":true, "seed":823, "draws":10000,
              "confidence":0.95, "sign_flip":"symmetric"},
"emit": {"estimate":"Delta","lower":"DeltaLo","upper":"DeltaHi","p":"DeltaP"}
```

The seeded percentile bootstrap samples independent unit means with replacement, preserving paired differences. Endpoints use linear interpolation. An exact two-sided sign-flip test enumerates all sign patterns of the unit differences and counts absolute means at least as large as observed. It requires paired data and at most 18 units. No multiple-testing adjustment is implied. State sample size, estimand, resampling scheme, assumptions and identified limitations. For tiny or selected samples, prefer descriptive sensitivity analyses. An eligibility flag cannot verify independence. Do not turn a p-value alone into a significance claim.

## 3. After simulated review

Use the original project and the same files that produced the [simulated reviews](SCIENTIFIC_ARGUMENT.md). Run from the directory containing those files. Add the original `--source-root` or `--pdf-dir` if needed. Omit both experiment arguments for a prose-only revision.

```sh
prepare_revision() {
  python3 -B -S "$SKILL/scripts/revise_paper.py" --project project \
    --plan analysis.json --support support.json --reviews reviews.json \
    --experiment stats --data-root . "$@"
}
prepare_revision --out prepare
```

Read `prepare/reviewed/review.md` and its cited text. Fill a copy of `prepare/changes-template.json` named `changes.json`. Keep all fingerprints. The agent writes the edits and replies after checking each request. The program replays and applies them. An individual reply can look like this:

```json
{
  "id":"S1", "state":"partial",
  "reply":"We added the paired estimate with equal weight per unit.",
  "remaining":"An independent replication is still needed.",
  "edits":[{"match":"We evaluated paired predictions.",
            "replace":"{{original}} The mean within-unit change was {{Delta}}."}]
}
```

- Use each issue exactly once. Use `open` with a remaining task and no edits, `partial` with edits and remaining work, or `addressed` with edits and no remaining work. A written reply does not complete an experiment. Keep at least one actual change for revision.
- Match a unique literal span in the reviewed manuscript. All edits target that same version and must be disjoint. Use `{{original}}` to keep the span. Refer to a ledger ID for numbers. Use `{{setting:Delta}}` with its value to insert an exact setting label. Include all newly computed results. The citation audit freezes the entire physical line containing a citation. Add unrelated prose on a separate line. Re-audit changed citations and figures separately before rebuilding a review. The tool accepts local Markdown figures in PNG, JPEG, GIF or WebP format.
- Edits can address Methods, Abstract or other sections even if the reviewer quoted Discussion. Inspect every diff for meaning and coverage. In particular, check whether a change mentions the appropriate arm and denominator. Avoid ambiguous statistical labels shared with unrelated prose.

```sh
prepare_revision --changes changes.json --out revision
```

The command re-computes the statistics, verifies the review against the frozen evidence, applies the plan, and runs the strict checker on `revision/paper/paper_draft.md`. Inspect `revision.diff`, `response.md`, `paper_draft.audit.json` and `summary.json`. Open includes partially addressed requests. The new manuscript has its own hash. The previous reviews remain tied to their original text. For another review, start the scientific argument workflow on `revision/paper` and read the new draft before writing any new assessment.
