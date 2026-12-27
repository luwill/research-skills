# The right numbers in the wrong rows

[Open the interactive example](index.html) · [中文版演示](index.html#zh) · [中文说明](#中文说明)

Download the folder and open `index.html` locally. Select a row to magnify its original label. Switch between the checked deck and the copy with two deliberately exchanged scores. Both papers are real. We introduced the swaps in the teaching copies. Each deck has the published figure on slide 1, a native PowerPoint table on slide 2 and editable speaker notes on both slides.

| Paper and source | Checked PPTX | Test PPTX | Cell trace on slide 2 |
| --- | --- | --- | --- |
| [LoRA+ · Fig. 3](loraplus/figures/fig3.png) · [CSV](loraplus/source.csv) | [8 matches](loraplus/clean.pptx) · [report](loraplus/clean.html) | [Swap learning rates](loraplus/swapped.pptx) | [E2 ↔ E3](loraplus/swapped.html#s2-t1-E2) · MNLI · 85.6% ↔ 86.5% |
| [MedSAM · Fig. 4c](medsam/figures/fig4c.png) · [CSV](medsam/source.csv) | [8 matches](medsam/clean.pptx) · [report](medsam/clean.html) | [Swap models](medsam/swapped.pptx) | [D7 ↔ D9](medsam/swapped.html#s2-t1-D7) · Cervical MR · 0.8488 ↔ 0.9363 |

[Combine both papers in a seven-slide talk](../conference/README.md) to check separate CSVs against the same PowerPoint. [查看两篇论文合讲、逐表溯源的完整案例](../conference/README.md)。

## Reproduce the audit offline

From the repository or unpacked kit root, run Python 3.10+ with its standard library. No PowerPoint installation, model key or network access is required.

```sh
python3 -B -S tests/test_paper_tables.py -v
```

This runs both formats for both papers, checks each source row and verifies the displayed reports. It succeeds when clean copies pass **and** the checker identifies the intended errors. To inspect a single file, run the checker directly.

```sh
cd examples/paper-audit
python3 ../../scholar-slides/scripts/check_tables.py loraplus/swapped.pptx --source loraplus/source.csv
python3 ../../scholar-slides/scripts/check_tables.py medsam/clean.pptx --source medsam/source.csv
```

The first command returns 1 for six matches, two mismatches and one possible swap. The second returns 0 for eight matches. Try correcting the two highlighted scores in a **copy** of the swapped deck, saving it, and checking that copy. The header counts as row 1. Add `--html my-trace.html` for a new standalone report. The gallery replays selected fields from the actual PPTX reports in [audit.js](audit.js). Recheck edited decks with the CLI.

## What the figures establish

**LoRA+** · In Figure 3 on PDF page 8, read the red labels on each RoBERTa-base heatmap. The x-axis is the learning rate of A and the y-axis is the learning rate of B. For each task take the largest printed accuracy among near-equal rates (1 ≤ ηB/ηA ≤ 1.25) and the largest across the entire grid, which includes the near-equal subset. Results average three seeds. These are reported test grid maxima. No training or independent retest was performed.

For MNLI, [line 2](loraplus/source.csv#L2) gives A = 4e-4, B = 5e-4 and **85.6%**. Line 3 gives A = 5e-5, B = 4e-3 and **86.5%**. A switch makes the subset maximum exceed the full-grid maximum. The model stays the same, so the checker also needs the `Setting` column. The CSV lists ties among the printed labels. On SST2, repeating the full-grid 94.7% in the near-equal row would create a single mismatch. That row should read **94.0%**.

**MedSAM** · Use only the upper two examples of Figure 4c on PDF page 4. Match the yellow DSC labels above the masks to the model names along the bottom. The left block shows lymph node CT and the right shows cervical cancer MR. Each score measures one depicted mask. Neither an average nor a median over patients can be inferred from it. [Lines 7 and 9](medsam/source.csv#L7-L9) assign **0.8488** to U-Net and **0.9363** to MedSAM on the MR image. We preserved four decimal places, including the final zero of 0.3420.

## Reproduce PDF number lookup

The XML table check and the PDF text search answer different questions. The existing text checker found all eight LoRA+ scores in either deck and zero of the eight MedSAM scores. MedSAM embeds these labels in the image. After reading the original figure and including a separate [manual transcript](medsam/figure-labels.txt), all eight were present in both copies. Only checking the row identities catches the swaps. No automatic OCR is involved.

To repeat this stage, use Node.js 20+ and a Python environment with PyMuPDF. From the root, supply local copies of the [LoRA+ PDF](https://raw.githubusercontent.com/mlresearch/v235/main/assets/hayou24a/hayou24a.pdf#page=8) and [MedSAM PDF](https://www.nature.com/articles/s41467-024-44824-z.pdf#page=4).

```sh
python3 scholar-slides/scripts/ingest_pdf.py loraplus.pdf --out loraplus-ingest.json
python3 scholar-slides/scripts/ingest_pdf.py medsam.pdf --out medsam-ingest.json
node examples/paper-audit/trace.mjs loraplus-ingest.json medsam-ingest.json
```

The scan counts score cells once each and excludes repeated headline values. The PDF identifiers below fix the editions used. Crops use one-based PDF pages, rendered at 360 dpi with Poppler `pdftoppm`. Pixel rectangles start at the top left in x, y, width, height order.

| PDF | Page and crop | SHA-256 |
| --- | --- | --- |
| LoRA+ | 8 · 405, 335, 2180, 565 | `b986087c03850ebff1db9f4347afde9d1c4af61fc25a0f06ef49a628a4d35e9f` |
| MedSAM | 4 · 310, 2623, 2353, 635 | `78925a99aaf7f17d728bc1e4e4c262fc234d33f4319d258d9f6b2080b42ded2b` |

## 中文说明

解压后打开 [中文演示](index.html#zh)，切换论文，点击错位行即可放大论文中对应的数值。表头按第 1 行计。两篇论文各取 8 个分数，分别制作正确版和人为错位版。**错位均为演示而设，原论文没有这些对调。** 第 1 页为裁剪后的原图，第 2 页为可编辑表格，两页均含英文讲稿。

- **LoRA+** 的图 3 比较同一个模型在两种学习率搜索范围内的最高测试准确率。MNLI 的近等学习率结果是 85.6%，完整网格为 86.5%。对调后，子集最大值反而超过全集。核查要把实验设置算进去。
- **MedSAM** 的图 4c 上排是两张外部验证示例图。右上角宫颈癌 MR 的 U-Net 和 MedSAM 分别为 0.8488 和 0.9363。单图分数不能代表整个数据集表现。PDF 文本层没有这些数字，源表来自人工读图。
- 在项目或解压包根目录运行 `python3 -B -S tests/test_paper_tables.py -v`，可离线复核全部 JSON 与 PPTX、逐格报告和画面数据。日常使用时，先独立核对 CSV，再检查原生表格。程序无法替你判断源表本身是否抄对。

## Sources and permissions · 署名与许可

- Soufiane Hayou, Nikhil Ghosh and Bin Yu. [LoRA+: Efficient Low Rank Adaptation of Large Models](https://proceedings.mlr.press/v235/hayou24a.html). ICML 2024, PMLR 235, 17783–17806. Figure 3. [PMLR publication agreement](https://proceedings.mlr.press/pmlr-license-agreement.html).
- Jun Ma, Yuting He, Feifei Li, Lin Han, Chenyu You and Bo Wang. [Segment anything in medical images](https://doi.org/10.1038/s41467-024-44824-z). Nature Communications 15, 654 (2024). [Figure 4c](medsam/figures/fig4c.png) · [Article and license](https://pmc.ncbi.nlm.nih.gov/articles/PMC10803759/).

The figures are cropped, resized and magnified, and selected labels are transcribed into new tables. Copies marked “swapped” contain intentional changes for teaching. The papers and figures retain their authors’ rights under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Preserve these credits when sharing. No endorsement is implied. The repository's [MIT license](../../LICENSE) covers the project code.
