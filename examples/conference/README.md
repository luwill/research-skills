# One talk, two independent sources · 两篇论文，一份演讲稿

[Brief / 演讲提纲](talk.json) · [Source map / 来源映射](sources.json) · [Source figures and credits / 原图与署名](../paper-audit/README.md) · [Install / 安装](../../docs/installation.md)

The seven-slide Chinese talk asks how a slide can show the right numbers and still tell the wrong story. It uses the LoRA+ learning-rate search and two MedSAM example images. Each paper has its own CSV, transcribed from the original figure. MedSAM's image-level scores describe individual examples. They do not estimate average performance.

这份 7 页中文演讲稿从一个问题出发。分数都能在论文里找到，为什么结论还可能错？第 3 页对照 LoRA+ 的两种搜索设置，第 6 页核对 MedSAM 各模型在两张示例图像上的 Dice。两篇论文共用一场演讲，各自保留独立源表。

| Slide / 页 | Independent evidence / 独立证据 | Check / 核对方式 |
| --- | --- | --- |
| 2–3 | [LoRA+ Fig. 3](../paper-audit/loraplus/figures/fig3.png) · [CSV](../paper-audit/loraplus/source.csv) | 8 Accuracy values including the two MNLI settings |
| 4 | [LoRA+ CSV](../paper-audit/loraplus/source.csv) | Full grid minus Near-equal, in percentage points. The example test checks the chart and its workbook. |
| 5–6 | [MedSAM Fig. 4c](../paper-audit/medsam/figures/fig4c.png) · [CSV](../paper-audit/medsam/source.csv) | 8 Dice values including the model identities on the cervical MR image |

## Replay

[English GIF](swaps-en.gif) · [中文动图](swaps-zh.gif) · [Static view](swaps-en.svg) · [中文静态图](swaps-zh.svg)

[Original PPTX · 可编辑原稿](talk.pptx) · [Source map · 两份源表](sources.json) · [Demo script · 复现脚本](demo.py) · [Template · 光阑](../../conference-talk-slides/references/template-sources.md)

Run the first command to try it in a temporary directory. To inspect the files yourself, use the second command with an unused directory name. Both run offline from the repository root with the Python 3.10+ standard library.

第一条命令在临时目录里完成核查。想保留结果，可以直接用第二条命令，输出目录须为新路径。打开 `audit-demo/swapped.html`，勾选 **Hide verified cells**，点击配对的单元格编号，可跳到另一行。

```bash
python3 -B -S examples/conference/demo.py
python3 -B -S examples/conference/demo.py --out audit-demo
```

| Slide · cell / 页与格 | Row / 实验条件 | Source / 源表 | Edited / 错位稿 | Restored / 恢复后 |
| --- | --- | ---: | ---: | ---: |
| 3 · E2 | MNLI · Near-equal | [85.6%](../paper-audit/loraplus/source.csv#L2) | 86.5% | 85.6% |
| 3 · E3 | MNLI · Full grid | [86.5%](../paper-audit/loraplus/source.csv#L3) | 85.6% | 86.5% |
| 6 · D7 | Cervical MR · U-Net | [0.8488](../paper-audit/medsam/source.csv#L7) | 0.9363 | 0.8488 |
| 6 · D9 | Cervical MR · MedSAM | [0.9363](../paper-audit/medsam/source.csv#L9) | 0.8488 | 0.9363 |

The demo verifies 16 cells in the actual PPTX, makes two deliberate swaps in a copy and expects the checker to exit 1. It reverses the same edits and compares every uncompressed part with the original. Success means the errors were detected and the original content recovered. The auditor reports possible pairs and leaves the decision to the reader.

原稿 16 格匹配。错位副本只交换这四个原生表格值，另 12 格仍匹配。脚本撤回已知改动后，复查 16 格并逐项比对压缩包内的内容。演示成功时退出码为 0。对用户自己的稿件，检测器只提示疑似互换，修订前仍需人工核实。

The retained directory contains `swapped-for-demo.pptx`, `restored.pptx`, `original.html`, `swapped.html` and `restored.html`. The source deck stays unchanged. Run `python3 -B -S examples/conference/draw_swaps.py` to compare the four static diagrams with a fresh audit.

## Run from the repository root · 从仓库根目录运行

Use Python 3.10+ to check the brief without installing packages. This step runs offline. 先用标准库核对提纲，两张表应匹配 16 项。

```bash
python3 -B -S conference-talk-slides/scripts/check_tables.py examples/conference/talk.json --source-map examples/conference/sources.json
```

To build the editable deck, use Python 3.11+ and a fresh virtual environment. The first installation needs the Python packages. Save outputs to unused paths. 以下命令生成可编辑 PPTX，在最终文件上重新查表，并创建离线报告。已有环境可直接从制稿命令开始。

```bash
python3 -m venv conference-talk-slides/.venv
conference-talk-slides/.venv/bin/python3 -m pip install -r conference-talk-slides/requirements.txt
conference-talk-slides/.venv/bin/python3 conference-talk-slides/scripts/compose.py examples/conference/talk.json talk.pptx --preset aperture
conference-talk-slides/.venv/bin/python3 conference-talk-slides/scripts/proof.py talk.pptx --audit-only --brief examples/conference/talk.json --source-map examples/conference/sources.json --html trace.html
```

Expect `16 matched, 0 mismatched, 0 to review`. Open `trace.html` to inspect the file, CSV line, figure locator and displayed score. `--audit-only` checks the native file and estimated bounds. Inspect the actual projection in PowerPoint. Charts, text boxes and images are outside the general table checker. The chart on slide 4 is tested separately in this example.

打开 `trace.html` 可查来源文件、行号、原图位置和显示值。提纲一致性、独立源表核查和实际放映画面分开验收。通用查表工具只读原生表格。示例测试另行核对第 4 页图表及内嵌工作簿的四个差值。

## Try the failure case · 验证错位

In a copy of the PPTX, exchange the values in E2 and E3 on page 3, and D7 and D9 on page 6. Save the copy as `edited.pptx`. Use a new report name. 第 3 页交换 85.6 和 86.5，第 6 页交换 0.8488 和 0.9363，其他字段不动。下方命令应退出 1，定位 4 格、2 对可能互换。

```bash
python3 -B -S conference-talk-slides/scripts/check_tables.py edited.pptx --source-map examples/conference/sources.json --html edited-trace.html
```

For an automated reproduction, the [integration test](../../conference-talk-slides/tests/test_conference.py) creates a wrong brief, proves its PPTX matches that brief, detects the independent discrepancies and restores just the two table slides. 全自动复现下面的测试无需手动改稿，所有中间文件都在临时目录中。

```bash
conference-talk-slides/.venv/bin/python3 -m pip install pytest
conference-talk-slides/.venv/bin/python3 -m pytest -q conference-talk-slides/tests/test_conference.py
```

## Sources and permissions · 来源与许可

The deck uses the [MIT-licensed Aperture template](../../conference-talk-slides/references/template-sources.md). The figure crops, resized images and transcribed scores retain their [authors’ credits](../paper-audit/README.md) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The README illustrations redraw the four edited scores from the audit reports. Keep the figure credits in the speaker notes when sharing a copy. See the original figures in [Hayou et al., ICML 2024](https://proceedings.mlr.press/v235/hayou24a.html) and [Ma et al., Nature Communications 2024](https://doi.org/10.1038/s41467-024-44824-z). Only the teaching copies contain these deliberate swaps.

图 3 与图 4c 的裁剪、缩放、人工转录和首页对调示意均用于讲解。请随演示稿保留讲者备注中的原作者、论文链接与 CC BY 4.0 许可。两处对调均为本项目人为设置，原论文没有这些错位。

## Rebuild the animation · 重绘首页动图

The [renderer](animate_swaps.py) uses the [same offline replay](demo.py) as the command above. It starts with the detected swaps so a paused GIF still shows both pairs. It then replays the edits on the right, traces the mismatches and undoes those edits. The 16 indicators follow the table cells in report order. The diagrams show only the four affected rows. No screenshots or paper figures are embedded in the GIFs.

动图首帧直接显示错位结果。回放时左侧的原图读数固定，右侧只移动 PPT 副本里的数字。上方 16 个小格按报告顺序显示核查状态。动图选取了其中 4 行，不包含论文图片。关闭动画时可直接查看静态图。

Viewing the GIFs and running the demo require no fonts or rendering packages. To redraw them, use Python 3.11+, Pillow 11+ and local font files. We rendered these copies with Inter SemiBold, Inter Bold and Noto Serif SC Bold. No font files ship with the demo. Run from the repository root, replacing the font paths with your own. The output directory must be new.

下方命令仅供重绘使用。进入仓库根目录，用本机字体路径替换示例路径。生成目录须为新目录。字体与渲染环境不同会影响字形，实际核查数据应保持一致。

```bash
python3 -B examples/conference/animate_swaps.py --output rebuilt-gifs \
  --text fonts/Inter-SemiBold.otf --bold fonts/Inter-Bold.otf \
  --cjk fonts/NotoSerifSC-Bold.ttf
```

The CI tests decode every frame and compare the embedded row data with a fresh audit. To refresh the [four static diagrams](draw_swaps.py), run `python3 -B -S examples/conference/draw_swaps.py --output rebuilt-svg`.
