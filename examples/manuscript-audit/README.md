# Manuscript audit · 论文数字与引用核查

Two short **teaching manuscripts** reuse the [independent figure transcripts](../paper-audit/README.md). The source papers are real. The drafts, reporting checklists and deliberate mistakes are teaching materials. No model was retrained. These cases cover selected results and references, without certifying either paper or its full bibliography.

| Case | Evidence | Error injected in a temporary copy |
| --- | --- | --- |
| [LoRA+ draft](loraplus/paper_draft.md) · [ledger](loraplus/results_ledger.csv) · [citation evidence](loraplus/evidence.json) | [PMLR](https://proceedings.mlr.press/v235/hayou24a.html) p. 8 Fig. 3 · [CSV](../paper-audit/loraplus/source.csv) | MNLI near-equal **85.6%** and full grid **86.5%** switched |
| [MedSAM draft](medsam/paper_draft.md) · [ledger](medsam/results_ledger.csv) · [citation evidence](medsam/evidence.json) | [Nature Communications](https://doi.org/10.1038/s41467-024-44824-z) p. 4 Fig. 4c · [CSV](../paper-audit/medsam/source.csv) | Cervical MR U-Net **0.8488** and MedSAM **0.9363** switched |

Run from the repository root with Python 3.10+ and the standard library. No network or model credentials are needed.

```sh
python3 -B -S examples/manuscript-audit/demo.py
python3 -B -S examples/manuscript-audit/demo.py --json
```

The replay checks 8 source rows, 13 mentions across five contexts and 2 citation links per draft. It tests 16 isolated edits for LoRA+ and 18 for MedSAM. Each must produce the expected finding and a clean restoration. Common failures include a swapped setting, an inconsistent caption, a changed DOI or author, a dropped sign and an unsupported claim.

For an individual report, inspect `results`, `bibliography`, `citations`, `warnings` and `findings`. Change `medsam` to `loraplus` for the other example.

```sh
d=examples/manuscript-audit/medsam
python3 -B -S research-paper/scripts/check_paper.py "$d/paper_draft.md" --strict \
  --ledger "$d/results_ledger.csv" --bib "$d/references.bib" \
  --source-root examples/paper-audit --json
```

### 原始论文与联网复核

本地准备与证据记录哈希相同的 `loraplus.pdf` 和 `medsam.pdf`。原文链接、版本与图像许可见[图表案例](../paper-audit/README.md)。使用 Poppler 的 `pdftotext` 复核原始页码与引用片段。附加的 `originals.py` 按论文单独定义跨页检查，核对 LoRA+ 的加速上限、种子数、序列长度和 MedSAM 的图像掩膜对数、内部与外部验证任务数。

```sh
python3 -B -S examples/manuscript-audit/demo.py --pdf-dir /path/to/papers
```

如需重新查询 PMLR 和 Crossref，在命令末尾加 `--online`。联网只查询干净样例对应的两条公开记录。改错测试全部离线。LoRA+ 使用 PMLR 的正式会议页面，MedSAM 使用 DOI。题名、作者顺序、年份、会议或期刊与标识符分别核对。语义支持来自对原文和图表的人工审核，程序检查引用句、来源位置和结果编号是否仍匹配。正常改写也需要复核。

LoRA+ 的准确率取自学习率网格，子集包含在完整网格内。MedSAM 的 Dice 对应图中单幅图像，不能推广为患者队列的平均表现。图内数字来自独立人工转录，PDF 文本提取不会读取图像像素。

[核查规则与接入说明](../../research-paper/references/EVIDENCE_AUDIT.md)
