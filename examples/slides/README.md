# Journal club slides · 组会样例

[English](../../README.md) · [简体中文](../../README.zh-CN.md) · [Scholar Slides](../../scholar-slides/)

Four example pages from two English talks. These PNG previews show the layout. When exporting a deck to PowerPoint, Scholar Slides creates native text, tables and notes. Figures and equations remain images.

下面四页来自两份英文汇报。点击预览图可查看原尺寸。导出 PPTX 时，文字、表格与讲稿可编辑，公式和插图保留为图片。

## LoRA+ · Reading a result

[![An editable table in the original deck, transcribed from Figure 3](loraplus-05-verified.png)](loraplus-05-verified.png)

**Slide 5 · Table.** In Figure 3 on PDF page 8, SST2 peaks at 94.0% for near-equal learning rates and 94.7% over the full grid. The previous preview repeated the latter value. 修正版按原图重新核对，SST2 在近等学习率下为 94.0%，完整网格为 94.7%。[Check all eight scores · 逐格溯源](../paper-audit/README.md)

[![The MNLI learning curve with the original axes and legend](loraplus-06.png)](loraplus-06.png)

**Slide 6 · Learning curve.** The cropped panel keeps the axes and legend of Figure 7, PDF page 9. 曲线展示论文报告的 MNLI 实验设置。读图时请保留坐标轴、图例和实验条件。

S. Hayou, N. Ghosh and B. Yu. [LoRA+: Efficient Low Rank Adaptation of Large Models](https://proceedings.mlr.press/v235/hayou24a.html). ICML 2024, PMLR 235, 17783–17806. The table was transcribed and the figure cropped and resized under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [PMLR publication agreement](https://proceedings.mlr.press/pmlr-license-agreement.html).

## MedSAM · Explaining a method

[![The size and coverage of the curated corpus](medsam-03.png)](medsam-03.png)

**Slide 3 · Corpus.** The unit is an image–mask pair. Multiple pairs can come from one patient. See the abstract, discussion and methods on PDF pages 1, 5 and 6. 这里统计的是图像与掩膜配对的数量，不能据此推断独立患者人数。

[![A bounding box identifies the requested target in the source diagram](medsam-04.png)](medsam-04.png)

**Slide 4 · Method.** Cropped and resized from Figure 2b, PDF page 3. The original labels remain in place. 图 2b 展示边界框如何指定目标。讲解时可从输入图像、提示框和分割掩膜三处标注入手。

J. Ma, Y. He, F. Li, L. Han, C. You and B. Wang. [Segment anything in medical images](https://doi.org/10.1038/s41467-024-44824-z). Nature Communications 15, 654 (2024). [Open-access article and license](https://pmc.ncbi.nlm.nih.gov/articles/PMC10803759/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

These educational examples summarize the authors' reports. The original papers and figures retain their own licenses. Inclusion does not imply endorsement. 这些样例用于讲解论文，未重新执行论文实验。论文与原图适用各自的许可条款。
