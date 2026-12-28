# [Title: method + task + distinguishing claim]

**Authors/Affiliations:** [per venue]
**Corresponding author / ORCID:** […]
**Funding / Conflicts / Data availability:** […]

## Abstract (≤ [venue limit] words)

[Background: 1 sentence — the task and the decision at stake.]
[Gap: 1 sentence — the specific shortcoming of existing approaches.]
[Method: 2-3 sentences — what this work does, key design choices.]
[Results: 2-3 sentences — primary numbers from results_ledger (R1, R2).]
[Implication: 1 sentence — what this enables; hedged to evidence.]

**Keywords:** [4-6, specific]

## 1. Introduction

[Concrete opening: task, modality, stakes — no scene-setting boilerplate.]
[State of the art and its specific shortcoming (cited, falsifiable gap).]
[This work: "We propose X, which …" matching the title.]
[Contributions: state the closest prior method, what changed and which result tests the difference.]

## 2. Methods

### 2.1 Data
[Sources, licensing/consent, preprocessing; split discipline (unit = patient/study, not slice); external test set or its absence.]

### 2.2 [Method / Model]
[Design in reproducible detail; architecture choices with rationale.]

### 2.3 Training / Evaluation protocol
[Hyperparameters, seeds/variance, baselines, metrics, statistics.]

## 3. Results

[Ordered to answer Introduction's claims in sequence; primary outcome first.]
[Each table/figure narrated: what it shows, what to notice.]
[All numbers from results_ledger.csv — dispersion/CI where available. No interpretation here.]

## 4. Discussion

[Principal findings restated with numbers.]
[Comparison with cited prior work: agree/disagree and why.]
[Mechanism and rival explanation: predict how they would diverge under one controlled test.]
[Boundary: identify a counterexample and the population or task outside the evidence.]
[Future work: 1 short paragraph.]

## 5. Conclusion

[1 short paragraph; no new claims.]

## References

[Working draft: cite `[@citekey]` from references.bib; render the venue style with pandoc --citeproc at the end. Every entry verified to exist.]
