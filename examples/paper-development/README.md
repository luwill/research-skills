# From evidence to a defensible Discussion

[LoRA+](https://proceedings.mlr.press/v235/hayou24a.html) and [MedSAM](https://doi.org/10.1038/s41467-024-44824-z) are published papers. These case studies revise the [two teaching manuscripts](../manuscript-audit/) using selected results from the original PDFs. Each case contains an analysis of prior work, an English Discussion and simulated peer review in Chinese. All reviewer comments and proposed replies are illustrative.

From the repository root, choose a **new** output directory. The default replay needs only Python 3.10+ and the standard library.

```sh
python3 -B -S examples/paper-development/demo.py --out /tmp/paper-replay
```

For PDF verification, append `--pdf-dir /path/to/papers` and provide the reviewed versions of `loraplus.pdf` and `medsam.pdf` plus Poppler's `pdftotext`. The [figure cases](../paper-audit/README.md) give source links and transcription details. Optional `--online` only rechecks P0 publisher metadata. The versioned prior-work records are selected and reviewed separately. The command never generates new opinions or sends a manuscript to a model.

| Case | Prior work and approved evidence | Argument and prose | Three review perspectives |
| --- | --- | --- | --- |
| LoRA+ | [Sources](loraplus/support.json) | [Plan](loraplus/analysis.json) | [Reviews](loraplus/reviews.json) |
| MedSAM | [Sources](medsam/support.json) | [Plan](medsam/analysis.json) | [Reviews](medsam/reviews.json) |

Each output folder contains `evidence.md`, `novelty.md`, `discussion.md`, `revised.md`, `revision.diff`, `review.md` and `actions.md`. Compare `paper_draft.audit.json` with `revised.audit.json` to inspect the two strict audits. For another manuscript, follow the [scientific argument workflow](../../research-paper/references/SCIENTIFIC_ARGUMENT.md).

## 中文说明

两份案例都用原文中的具体证据来限制主张。分析与评审由写作助手完成。离线脚本复验引用、数字、段落和评审版本，生成可读的 Markdown 文件。复跑不会修改原稿。

- **LoRA+** 对照 LoRA、LoRA-FA 和秩稳定缩放方法。完整网格包含相近学习率子集，两个最大值的差距不足以证明固定比值可以跨任务迁移。评审提出冻结 A 的替代对照、选型预算和初始化差异。
- **MedSAM** 对照 SAM、SAM.MD 和多数据集评测，并把晚一天公开的 Medical SAM Adapter 单列为同期工作。正文区分单图重叠、患者层面的差异和实际标注效率。评审关注提示条件、患者配对、操作顺序和终稿质量。
- 每篇得到三项贡献判断、四段 Discussion、三种模拟评审视角与四条待处理意见。原始版本、出版版本和适用范围分别记录。检索限于列出的定向比较，全文优先权与临床价值仍需独立评估。
