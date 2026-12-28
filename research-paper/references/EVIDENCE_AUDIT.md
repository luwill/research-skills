# Evidence audit for a Markdown manuscript

## Minimum workflow

1. Keep original experiment exports or reviewed transcriptions independent of the manuscript. Check figures against the original PDF and retain the source files. Do not fill evidence from the draft or regenerate the reference snapshot to silence an error.
2. Make an evidence directory containing the CSVs, `results_ledger.csv`, `references.bib`, `evidence.json`, the draft and the reporting checklist. When CSVs already live elsewhere, pass their parent via `--source-root`. Only relative CSV paths within that directory are accepted.
3. Check the manuscript after each revision. Use a scratch copy for error injection. Run from the evidence directory with the skill's absolute path in `SKILL`.

```sh
python3 -B -S "$SKILL/scripts/check_paper.py" paper_draft.md --strict \
  --ledger results_ledger.csv --bib references.bib --json
```

The default evidence path is next to the ledger. Override it with `--evidence path/to/evidence.json`. For completed work check the JSON field `mode` is `strict`, resolve every finding and inspect warnings. Exit 0 means the configured checks passed, 1 requires a correction or review, 2 means the audit could not run. The last case prints diagnostics on stderr. A legacy nine-column ledger without evidence only checks numeric membership and keys, with a warning. Never describe a legacy pass as verification.

## Independent results

Use UTF-8 CSV. Required source columns are `model,dataset,split,metric,unit,value`. Include `setting` and `version` in both files whenever they distinguish experiments. If reporting multiple sites or runs encode the distinction in setting. Keep the identity unique. Each row holds a single signed scalar. Add `source` with original page, figure and panel for published numbers. Preserve the original precision and scale.

Example source `test.csv` for a synthetic experiment

```csv
model,dataset,split,metric,unit,value,setting,version
Alpha,CT,External,Dice,fraction,0.812,baseline,v1
```

Example ledger

```csv
claim_id,model,dataset,split,metric,unit,value,setting,version,source_artifact,source_locator,status
R1,Alpha,CT,External,Dice,fraction,0.812,baseline,v1,test.csv,row 2,verified
```

Use one ID per experiment and metric across sections. CSV line numbers include the header and use the last physical line of a multiline record. A locator must resolve to the correct identity, unit and value. Pending data cannot support a verified assertion. Keep unresolved requests in the planning notes or flag them in the draft. Expand dispersion and interval bounds into individually bound scalars. Use separate metric labels and IDs. Old section and claim_text columns may remain as notes.

Compute the source file's SHA-256 with `shasum -a 256 test.csv`. Save the reviewed hash as `evidence.json` alongside a separate references object.

```json
{
  "sources": {
    "test.csv": {"sha256": "<reviewed file digest>", "direction": "higher"}
  },
  "references": {}
}
```

Use `direction` of higher or lower only for a source with that common preference. Use `scope: "example"` for single examples and `citekey` for a published source. A listed source key must occur in the manuscript. A hash pins a reviewed version. It cannot show that a transcription was correct.

## Binding and consistency

- Use the same names in manuscript and source. Include model, dataset and metric locally. Name the split, setting and version where needed. The checker resolves labels before looking at the number. Keep one experiment or one comparison per line. A precise result with sparse context can use `0.812<!--result:R1-->` in the working draft. A conflicting known label still fails. Read the surrounding sentence manually, especially for unfamiliar aliases.
- Use simple pipe tables with a separator row. Explicit columns Model, Dataset, Split, Setting, Version, Metric and Unit lock their corresponding identities. A numeric column may be headed Dice or Accuracy. Keep the scale visible. Markdown captions and prose use the same result IDs as tables. Reference lists and fenced code blocks are excluded.
- Decimals, scientific notation, percentages, common units, counts such as n=250, and numeric table cells are scanned. Bind unmarked plain integers and unusual units explicitly. Preserve signs. A fraction can be displayed as its exact percentage. The checker applies no rounding tolerance. Use exact values in the audited draft.
- Findings identify the source row and conflicting sections. A reciprocal mismatch is only a possible swap. A significance or scope warning needs the test statistic or original sampling unit to be reviewed. Simple named comparisons can be checked when direction is known. Ambiguity, unsupported expressions and indirect claims require a human reading. Review all headings, rendered tables, plots and images against originals before submission.

## Citations

Use literal BibTeX fields, full author names in order, the registered year, venue and title, plus a DOI for Crossref or the canonical article URL for PMLR. Keep the exact publisher metadata as a separate snapshot. Obtain it from an independently identified public record. With network access authorized, these commands query one public identifier each.

```sh
python3 -B -S "$SKILL/scripts/reference_snapshot.py" 10.1038/s41467-024-44824-z
python3 -B -S "$SKILL/scripts/reference_snapshot.py" https://proceedings.mlr.press/v235/hayou24a.html
```

Add one entry under `references` per citekey. Use the returned JSON object for `metadata`. The schematic below omits metadata fields.

```json
{
  "ma2024": {
    "metadata": {},
    "pdf": "medsam.pdf",
    "sha256": "<reviewed PDF digest>",
    "pages": {"4": "The four examples are the lymph node, cervical cancer, fetal head,"},
    "support": [{
      "status": "verified",
      "statement": "The MedSAM external examples include a lymph node and a cervical cancer image [@ma2024].",
      "locator": "p. 4 Fig. 4c",
      "excerpt": "The four examples are the lymph node, cervical cancer, fetal head,",
      "claims": []
    }]
  }
}
```

- Read the original first. Confirm the precise statement, scope, comparator and direction. Only then mark support verified. `pages` holds short, verbatim passages indexed by one-based PDF page number. For numeric claims, list the IDs from this reference in `claims`, and include the same page and figure locator in the independent CSV's source column.
- Use Pandoc citekeys. Each cited line must have a matching reviewed statement for **each** key. Even a legitimate paraphrase requires a new review. A literal match checks that reviewed text has stayed unchanged. The program cannot decide semantic entailment or discover every uncited assertion.
- `--pdf-dir DIR` verifies each PDF digest and checks the saved excerpts against the specified pages with Poppler's `pdftotext -layout`. It does not OCR image labels. Manually transcribe those to the source CSV.
- `--online` rechecks saved identifiers directly with Crossref or PMLR. No manuscript or local records are sent. An unavailable service, different author order, changed publication fields or a conflicting DOI fails the check. Without this option the report says snapshot. Only use trusted records and normal TLS validation. On macOS with an empty Python CA store, prefix the command with `SSL_CERT_FILE=/etc/ssl/cert.pem` if that system bundle exists.
- Other providers, BibTeX macros, conflicts between publication dates or title variants, and abbreviated author lists need manual reconciliation. Keep unsupported references explicitly unverified until reviewed. Metadata alone never establishes support.
