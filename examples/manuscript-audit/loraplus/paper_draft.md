# Reading the LoRA+ learning-rate grid

## Abstract

RoBERTa-base on MNLI test reached 86.5% accuracy in the full grid.

## Introduction

The LoRA+ heatmaps report test accuracy averaged over three random seeds [@hayou2024].

## Methods

For each task, we compared the largest red test accuracy in the near-equal learning-rate subset with the largest in the whole grid. The subset belongs to the grid.

## Results

For RoBERTa-base on MNLI test, near-equal accuracy peaked at 85.6% and full grid accuracy at 86.5% [@hayou2024].

| Model | Dataset | Split | Setting | Accuracy |
| --- | --- | --- | --- | --- |
| RoBERTa-base | MNLI | test | Near-equal | 85.6% |
| RoBERTa-base | MNLI | test | Full grid | 86.5% |
| RoBERTa-base | QQP | test | Near-equal | 88.5% |
| RoBERTa-base | QQP | test | Full grid | 89.1% |
| RoBERTa-base | SST2 | test | Near-equal | 94.0% |
| RoBERTa-base | SST2 | test | Full grid | 94.7% |
| RoBERTa-base | QNLI | test | Near-equal | 90.9% |
| RoBERTa-base | QNLI | test | Full grid | 92.1% |

Figure 1. RoBERTa-base on MNLI test, full grid accuracy of 86.5% marks the peak.

## Discussion

The near-equal accuracy of 85.6% for RoBERTa-base on MNLI test comes from a restricted search. Grid maxima cannot establish a gain on an independent retest.
