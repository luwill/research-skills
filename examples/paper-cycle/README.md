# What counts as one observation?

[中文说明](#中文说明) · [Draft](showcase/draft.md) → [Simulated review](showcase/review.md) → [Revised paper](showcase/revised.md) → [Replies](showcase/response.md)

Search for **“mapping the night sky”**. Is the intended title *Mapping the Night Sky*, or *Mapping the Night Sky with Paper Lanterns*? Both appear in this invented catalogue. The [first query](queries.csv?plain=1#L2) asks for the longer title. [Another](queries.csv?plain=1#L16) uses the same words for the shorter one.

`TitleOnly` ranks titles by the number of shared words divided by the number of distinct words in either text. `AuthorFirst` first restricts candidates to the supplied author code. Both use lowercase tokens split on whitespace. A tie or zero overlap is a miss. Neither matcher sees the target ID.

## Run the whole case

From the repository root with Python 3.10+ and the standard library, run the command below. It uses temporary files, requires no credentials and works offline.

```bash
python3 -B -S examples/paper-cycle/demo.py
```

To inspect the files, add `--out paper-run` with a **new** directory. To use an installed copy, add `--skill /path/to/research-paper`. The example stays in the source checkout.

| Weighting | TitleOnly | AuthorFirst | AuthorFirst minus TitleOnly |
| --- | ---: | ---: | ---: |
| Every query counts once | 10/16 = 62.5% | 12/16 = 75% | +12.5 percentage points |
| Every title counts once | 85% | 50% | −35 percentage points |

**Why the ranking reverses.** For A and B, the filter turns three misses into hits on each title. For C through F, a wrong hint loses an exact match. G and H succeed either way. Counting queries gives the filter six gains and four losses. Giving each title equal weight yields a difference of **(60 + 60 − 100 − 100 − 100 − 100 + 0 + 0) / 8 = −35** percentage points. [Check all predictions](showcase/observations.csv).

Both summaries describe this deliberately uneven workload. Frequency and hint quality vary together. No population inference or deployment recommendation follows.

## Follow a number through review

| Step | Open the evidence |
| --- | --- |
| Run both matchers | [Catalogue](catalog.csv) · [Queries](queries.csv) · [Code](demo.py) · [Row-level predictions](showcase/observations.csv) |
| Write a limited claim | [Query analysis](query.json) · [Original results](showcase/statistics.csv) · [Initial draft](showcase/draft.md) |
| Develop the argument | [Prior work and evidence](support.json) · [Argument plan](analysis.json) · [Claim assessment](showcase/novelty.md) · [Text under review](showcase/reviewed.md) |
| Challenge the denominator | [Simulated review S1](showcase/review.md) · [Equal-title analysis](title.json) · [New estimates](showcase/statistics-2.csv) |
| Revise and audit | [Edit plan](changes.json) · [Final text](showcase/revised.md) · [Results ledger](showcase/results_ledger.csv) · [Strict audit](showcase/paper_draft.audit.json) · [Replies](showcase/response.md) |

Follow **TDiff** from [the paired estimate](showcase/statistics-2.csv?plain=1#L4) to [the ledger](showcase/results_ledger.csv?plain=1#L7), then to the [abstract](showcase/revised.md#abstract) and [Results](showcase/revised.md#results). The response links the edits to **S1**. The numbered lines in the reviews refer to the pre-edit manuscript. Response lines refer to the revised version.

**M1** adds a correct and an incorrect hint to Results. **S1** changes the abstract, analysis and conclusion. **D4** remains open because a second catalogue is missing. Those are simulated author decisions. The new draft still needs review.

The program runs both matchers and the analysis, audit and revision commands. The [draft template](draft/template.md), [argument](analysis.json), [review comments](reviews.json) and [proposed edits](changes.json) are prepared inputs. The replay checks fingerprints and compares eleven output files with [the checked-in examples](showcase/). It fills the draft from the computed ledger and replays the supplied opinions. To inspect the exact edits, open `paper-run/revision/revision.diff`. Follow the units and row locators in `paper-run/title/statistics.json`.

## What if the minus sign disappears?

After the successful audit, the demo removes the minus sign in the abstract of a temporary copy. The strict checker must catch both the disagreement with the source and the conflict with Results. The saved manuscript stays intact.

```text
missing-sign.md:9   TDiff 35 points vs -35 points at statistics-2.csv:4
missing-sign.md:36  TDiff Results -35 points conflicts with Abstract missing-sign.md:9 35 points
```

## 中文说明

输入 **“mapping the night sky”**，可能要找短题名 G，也可能要找以这几个词开头的长题名 A。[第一个请求](queries.csv?plain=1#L2)要找 A，[另一个请求](queries.csv?plain=1#L16)要找 G。只看题名时，程序用两组单词交集的大小除以并集的大小来排序。先筛作者时，程序把候选项限定在指定作者代号下，再用同一规则排序。并列第一或没有重合词都算未命中。

在仓库根目录执行下面的命令。只用 Python 3.10+ 标准库，默认离线运行，结束时清理临时文件。加上 `--out paper-run` 可保留全部产物，输出目录必须是新目录。

```bash
python3 -B -S examples/paper-cycle/demo.py
```

| 统计口径 | 只看题名 | 先筛作者 | 先筛作者减去只看题名 |
| --- | ---: | ---: | ---: |
| 每条查询等权 | 10/16 = 62.5% | 12/16 = 75% | +12.5 个百分点 |
| 每个题名等权 | 85% | 50% | −35 个百分点 |

**为什么会反转？** A、B 各有 5 条查询，作者提示都正确，各多命中 3 条。C 到 F 各有 1 条查询，错误的作者提示让原本能命中的题名被过滤掉。G 和 H 两种方法都能命中。按查询算，多命中 6 条、损失 4 条。按题名算，差值为 **(60 + 60 − 100 − 100 − 100 − 100 + 0 + 0) / 8 = −35** 个百分点。查询频率和提示正确率是刻意一起改变的，这些数字只描述这份合成样本。

1. 打开[虚构目录](catalog.csv)、[查询](queries.csv)和[逐行预测](showcase/observations.csv)，核对哪一行选错了题名。
2. 从[初稿](showcase/draft.md)读到[贡献判断](showcase/novelty.md)和[送审稿](showcase/reviewed.md)，再看[三条模拟审稿意见](showcase/review.md)。
3. 跟着统计意见 **S1**，从[等权分析](title.json)找到[配对差值 TDiff](showcase/statistics-2.csv?plain=1#L4)，再经[结果台账](showcase/results_ledger.csv?plain=1#L7)追到[摘要](showcase/revised.md#abstract)和[结果段](showcase/revised.md#results)。
4. 对照[逐条回复](showcase/response.md)和[严格核验记录](showcase/paper_draft.audit.json)。**M1** 补齐了成功与失败各一例，**S1** 改写了统计口径和结论。**D4** 要求独立样本，当前仍待补充。修订稿还需重新评审。

初稿的文字模板、论证、评审和修订方案均已预写，初稿中的命中率和差值从结果台账自动填入。脚本实际运行检索、统计、证据核对和修订，逐字节比对 11 份示例输出。完整差异见 `paper-run/revision/revision.diff`，参与计算的原始行号见 `paper-run/title/statistics.json`。

**如果摘要漏了一个负号呢？** 核验通过后，演示会在临时副本中把摘要的 −35 改为 35。检查器必须同时指出第 9 行与统计表第 4 行不符，以及第 36 行与摘要矛盾。原稿和修订稿都不动。保留输出时可查看 `paper-run/negative-control.json`。

## Sources and scope · 材料与范围

The catalogue, queries and author codes were created for this exercise. The background citation concerns deduplication. It supplies no lookup measurements. [Hair et al., BMC Biology (2023)](https://doi.org/10.1186/s12915-023-01686-z) · [Abstract, p. 1](https://link.springer.com/content/pdf/10.1186/s12915-023-01686-z.pdf) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [Crossref metadata](https://api.crossref.org/works/10.1186%2Fs12915-023-01686-z). The [local snapshot](draft/references.json) uses a short excerpt with whitespace normalized. The offline check compares the cited line and [BibTeX](draft/references.bib) with that snapshot. It does not fetch the PDF or evaluate scientific validity.

目录、查询和作者代号均为本例虚构。背景引文只用于说明文献去重任务，与本例命中率无关。离线核对使用题录和摘要短摘录，保留原文措辞，仅整理空白。要处理自己的实验，可接着看[实验与修订指南](../../research-paper/references/EXPERIMENT_REVISION.md)。
