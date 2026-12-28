# Scientific argument workflow

The writing agent does the reading, scientific reasoning and drafting. The script supplies checked measurements, compares like-labelled rows, builds the documents and detects broken evidence links. Use the requested subset. A single review or Discussion request does not require building a directory of extra deliverables.

## 1. Establish a defensible contribution

Start with the narrowest falsifiable claim. Describe the intervention, comparator, outcome, unit of analysis and scope. Keep claims about mechanism, engineering utility and generalization separate.

- Record the public version date of the work you are positioning and the version actually read. For an unpublished study record the literature cutoff explicitly. Do not invent a public date. If there is no public record, give a bounded manual comparison instead of asserting priority.
- Search for the baseline, a work that already does the most similar thing, and the strongest competing explanation. Follow references and alternative names. Record the search scope and any inaccessible sources. Check dates on the actual versions. Later work can challenge interpretation or present relevance. It cannot establish an earlier disclosure.
- For each comparator state what it already achieved, what is shared, which intervention differs and which variables changed together. Cite the exact page, figure or versioned abstract. If only the abstract is available, restrict the claim to it. Distinguish an implementation difference from demonstrated scientific value.
- For each contribution choose retain, narrow or withdraw. Show the strongest counterargument and propose a discriminating experiment. Retain a claim only where the supplied evidence bears on its actual scope. Withdrawn wording must disappear from the manuscript. A search over a few papers does not establish global priority.

## 2. Write the Discussion

Write the requested section as continuous prose. Avoid a paragraph-by-paragraph imitation of the Results. Before drafting, write down the inference that each result permits and the inference it excludes.

1. **Finding.** Lead with an interpretable contrast whose experimental identity and denominator are known. Identify whether it describes one observation, a distribution, a grid maximum or a prespecified estimate. Avoid implying independent samples for nested searches or paired data.
2. **Interpretation.** Relate the finding to the closest prior mechanism. Explain what would have to be true for this account to hold. Cite primary evidence for empirical assertions. A mechanism inferred from an outcome remains a hypothesis.
3. **Alternative.** Describe an explanation that could produce the same pattern, such as search budget, correlated observations, initialization, prompt quality or selection. Explain why the available data do or do not distinguish it.
4. **Boundary.** Use a specific exception, failure mode, absent control or population mismatch. Explain how it changes a recommendation. A selected image cannot estimate a cohort effect. A shortened annotation time cannot establish independently assessed quality.
5. **Test.** Derive contrasting predictions for the proposed mechanisms. State what is held fixed, what varies, what is measured and which result would weaken the claim. Use prospective or conditional wording for unperformed analyses.

Read the revised section once as a skeptical editor. Remove unused superlatives and causal wording that exceeds the design. Check the abstract and conclusion again. Flag any stronger statements elsewhere instead of silently rewriting them. Keep proposed studies, missing evidence and replies outside the completed-results record.

## 3. Simulate peer review

Label every output **simulated**. Give each perspective the same frozen paper and source materials. First read each perspective separately without prior verdicts, then compare and merge overlapping concerns. These are analytical roles, not independent human reviewers. Do not predict acceptance, impersonate actual reviewers or send a report to a journal.

| Perspective | Specific questions |
| --- | --- |
| Methods | Did the nearest alternative already implement this? Isolate the effect of the changed component. Which competing intervention could explain it? |
| Statistics and reproducibility | What was selected on which split? What is paired, nested or repeated? Does uncertainty reflect the sampling unit? Check whether the requested test is already reported. |
| Domain | Does the benchmark match how inputs are obtained? What failure matters most? Does an operational benefit transfer beyond the depicted setting? |

For each concern quote the affected passage, cite a local evidence ID, state why the conclusion could change, and give the smallest useful correction plus a testable acceptance criterion. Separate claims needing new experiments from those fixable by narrowing language. Include a supported strength per perspective. Major issues threaten a conclusion. Minor issues clarify presentation or scope. If no substantive concern survives, say so in prose. Do not manufacture objections to satisfy a template. Draft replies in conditional or future tense and keep actions open until the work is done.

## 4. Reproducible local workflow

Use a P0 project with `paper_draft.md`, `results_ledger.csv`, `references.bib`, `evidence.json` and the reporting checklist. Follow [the evidence audit](EVIDENCE_AUDIT.md). Work on a copy. Set `SKILL` to the installed directory and `P` to the project. Each output path must be new. Append `--source-root DIR` if CSV paths resolve elsewhere. Append `--pdf-dir DIR` for the original PDF check. The default uses reviewed offline snapshots. Only `--online` sends public identifiers to the P0 metadata providers. Prior-work abstracts require separate reading.

```sh
python3 -B -S "$SKILL/scripts/develop_paper.py" --project "$P" --out brief
```

Read `brief/evidence.md` and `facts.json`. Differences are right minus left. Percentages give percentage points. Rows must have the same source key, unit, dataset, split, metric, version and all but one arm label. Candidate pairs are descriptive. Do not infer significance, paired samples or equal computation from the labels.

Make working copies of `support-template.json` and `plan-template.json`. The agent fills them. Keep reviewed evidence separate from the proposed analysis.

- **support.json** records `cutoff` (ISO date), `cutoff_url` and `works` keyed by W IDs. Each work needs a title, dated version, HTTPS URL, locator and checked summary in `known`. The URL is a link, not proof that it was read. Use the registered publication or version record.
- **anchors** in support.json map E IDs to `key`, `locator`, `quote` and `sha256`. Use the bibliography key, a locator such as `p. 7 Theorem 1`, a short verbatim text fragment and the same verified PDF digest as P0. Existing page extracts must contain the quoted text. For the author's own Methods, use key `draft`, locator `L12`, an exact quote from that line and the input digest. A draft anchor cannot verify an external citation.
- **analysis.json** keeps the original digest, study title, search scope, agent interpretations of E IDs, and overlap and differences for W IDs. The claims have C IDs, proposed wording, `against` works, result IDs, anchor IDs, a limitation and a discriminating test. Choose `retain`, `narrow` or `withdraw` in `verdict`. Leave `defensible` empty on withdrawal. For a novelty-only run omit the paragraphs field.
- **paragraphs** use distinct D IDs. Assign one or more moves per paragraph. Cover finding, interpretation, alternative, boundary and test across the section. Bind each paragraph to live C IDs and related anchors. List exactly the result IDs restated there. Keep each paragraph on one physical line. The script replaces a single standalone Discussion or 讨论 section in a new file. Separate combined sections manually in a working copy first. Inspect the diff for omitted subsections.
- **support** in support.json contains additional independently checked citation links. Each has an E ID in `anchor`, the exact reviewed line in `statement`, `status` of verified and a `claims` list of the cited measurement IDs. Read the cited source before recording a link. Never approve proposed wording through a bulk copy. Keep the original registry unchanged. A stale P0 link requires explicit reconciliation in a working copy.

```sh
python3 -B -S "$SKILL/scripts/develop_paper.py" --project "$P" \
  --plan analysis.json --support support.json --out revision
```

Read `novelty.md`, `discussion.md`, `revision.diff` and the strict audit of `revised.md`. For a review, read the three role briefs and complete a copy of `review-template.json` after checking the actual revision. Preserve both digests. Give each issue a unique ID, severity, target paragraph, exact unique quote, supporting IDs, concern, consequence, request, acceptance test and proposed reply. Keep objections outside manuscript text.

```sh
python3 -B -S "$SKILL/scripts/develop_paper.py" --project "$P" \
  --plan analysis.json --support support.json --reviews reviews.json --out reviewed
```

Report `review.md` and the prioritized `actions.md`. The review binds to this manuscript, evidence and analysis. Re-read after a change. Passing structural checks establishes traceability and consistency within the checked material. Evaluate the intellectual contribution, prior-work coverage and plausibility of every causal argument separately.
