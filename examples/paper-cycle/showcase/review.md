# 模拟同行评审

三种视角针对当前修订稿及对应原文证据。评审意见和回复均为模拟，未提交给期刊。

## 方法与对照

**值得保留**　The matching rules use exactly the same queries.

### M1 · major · D2 / L33

> A mistaken hint can exclude the intended title

依据　E1, E2

A reader cannot see whether failures occur on ambiguous or exact inputs.

Metadata errors may be mistaken for a weakness of token overlap.

**修改请求**　Trace a success and a failure to their queries and candidate lists.

**验收条件**　Give target, competing title and the effect of the hint for both cases.

**拟回复**　We can inspect a repeated prefix and an exact title with a stale hint.

## 统计与可复现性

**值得保留**　The paired direction is explicit.

### S1 · major · D2 / L33

> how often the same titles recur

依据　QDiff, E1, C1

Frequent titles with valid hints dominate the query average.

A reader could mistake the gain for a property of a typical title.

**修改请求**　Give every target equal weight and update the abstract and conclusion.

**验收条件**　Define both averages, report both rates and the signed difference, and explain any reversal.

**拟回复**　We will average paired differences within each title before averaging across titles.

## 领域意义与适用边界

**值得保留**　The manuscript proposes a test that could change the deployment decision.

### D4 · major · D3 / L35

> A new catalogue could separate frequency from hint quality.

依据　E2, C1

The deliberately corrupted hints have no measured real-world error rate.

The exercise cannot establish which method to ship.

**修改请求**　Repeat on an independent catalogue with observed hint quality.

**验收条件**　Show paired results on new material and report hint errors by frequency group.

**拟回复**　There is no independent sample in this teaching exercise. Keep this request open.
