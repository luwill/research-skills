# Who won? · 谁的分数更高？

[English home](../../README.md) · [中文首页](../../README.zh-CN.md) · [Input format and limitations](../../scholar-slides/references/table-audit.md)

![CSV, slide and cell-by-cell evidence for two reversed scores](swap.svg)

Every number on the slide is genuine **within this synthetic example**. The two Dice
scores changed rows. Checking for their presence in the source cannot tell which model
earned each score. Inspect the [reference CSV](source.csv), [swapped slide](swapped.json)
and [corrected slide](correct.json). No paper, model or API key is needed.

## Try it offline · 本地运行

From the repository root, with Python 3.10+ and its standard library, run each line separately.

```bash
python3 scholar-slides/scripts/check_tables.py examples/table-audit/swapped.json --source examples/table-audit/source.csv
python3 scholar-slides/scripts/check_tables.py examples/table-audit/correct.json --source examples/table-audit/source.csv
```

The first command should exit with 1. The second should exit with 0.
Add `--html trace.html` to save a new local report or `--json` to stream the full trace.

| Slide 2, table 1 | Shown | Reference | Finding |
| --- | ---: | --- | --- |
| E2 · Alpha Dice | 0.842 | line 2 · 0.913 | Possible swap with E3 |
| E3 · Beta Dice | 0.913 | line 3 · 0.842 | Possible swap with E2 |
| F2 · Alpha Accuracy | 96.3% | line 4 · 0.963 | Match |
| F3 · Beta Accuracy | 95.1% | line 5 · 0.951 | Match |

## Check an actual PowerPoint · 直接检查 PPTX

Run the standalone command on a presentation containing native PowerPoint tables. Use
a CSV you verified independently. No Node or Office installation is needed for this check.

```bash
python3 scholar-slides/scripts/check_tables.py talk.pptx --source results.csv --html report.html
```

To generate the sample PPTX locally, first complete [Scholar Slides setup](../../docs/installation.md).
The export is optional. Use a fresh output path.

```bash
node scholar-slides/scripts/export_pptx.mjs examples/table-audit/swapped.json demo.pptx
python3 scholar-slides/scripts/check_tables.py demo.pptx --source examples/table-audit/source.csv
```

## 如何看结果

上面的合成例子故意把两行 Dice 对调了。表头计为第 1 行，`E2` 代表第 5 列的第一条数据。第 2 页表 1 的两处错误指向同一对单元格，人工确认后再决定如何修改。两项 Accuracy 有明确单位，按小数和百分比换算后相等。

源表用 UTF-8 CSV，每行记录一个指标。幻灯片每行放一个模型，每列放一个指标。表头包括模型、数据集、划分、可选版本和带单位的指标，如 `Dice (fraction)`、`Accuracy (%)`。身份字段用文本，版本在两边都写或都省略。数据集、划分或版本不同的实验不会互相作证。

- **MATCH** 表示唯一对应的源行支持这个数值。请先独立核对源表。
- **MISMATCH** 显示幻灯片上的值、源行以及换成同一单位后的预期值。比较采用精确小数，舍入差异也会显示出来。
- **REVIEW** 表示证据不足。重复源行、合并单元格、缺少单位、无法对应版本等情况都需要人工确认。

检查器不改原文件。图片、图表、独立文本框以及没有展示的原表行不在核查范围内。全是截图的演示文稿会提示没有原生表格。若要纳入 Scholar Slides 导出前检查，见[接入 QA 的步骤](../../scholar-slides/references/table-audit.md)。
