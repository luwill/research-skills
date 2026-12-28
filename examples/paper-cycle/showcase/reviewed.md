# Does an author hint help recover a title?

*Teaching example with synthetic queries and invented catalogue entries.*

## Abstract

We compared lookup with and without an author filter on a fixed set of queries.
The filter improved accuracy by 12.5 percentage points<!--result:QDiff--> per query.

## Introduction

Hair and colleagues describe ASySD for removing duplicate citations from systematic searches [@hair2023].
Here the task is to retrieve a known title from a short query. For example, “mapping the night sky” could refer to a complete title or to the beginning of a longer one.

## Methods

We wrote sixteen queries for eight titles. Titles A and B each have five variants. Each other title has a single query.
The hints are correct for A, B, G and H and deliberately wrong for C through F.
TitleOnly ranks all entries by the size of the intersection of lowercase word sets divided by the size of their union.
AuthorFirst applies the same rule after restricting candidates to the supplied author code.
A unique, positive top match earns a hit if its identifier equals the target. Ties and zero overlap count as misses.
We subtract the unfiltered hit indicator from the filtered one for each query and report the mean difference in percentage points.

## Results

TitleOnly achieved 62.5%<!--result:QTitle--> per query.
AuthorFirst achieved 75%<!--result:QAuthor--> per query.

## Discussion

The gain of 12.5 percentage points<!--result:QDiff--> per query reflects successes on ambiguous prefixes. A valid hint can exclude the shorter title that would otherwise match every word.

The repeated titles always receive correct hints. A mistaken hint can exclude the intended title even when the query is exact. The apparent advantage may therefore depend on how often the same titles recur.

A new catalogue could separate frequency from hint quality. Hold queries fixed and vary the fraction of incorrect hints within each frequency group. If the advantage disappears with realistic errors, this result would give little reason to deploy the filter.

## Conclusion

For the observed query mix, the filter returned more correct titles.
