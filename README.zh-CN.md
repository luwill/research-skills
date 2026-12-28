# Research Skills

[English](README.md) · [安装说明](docs/installation.md) · [六个技能](docs/skills.md) · [论文案例](examples/paper-cycle/README.md#中文说明) · [大会演讲](examples/conference/README.md)

给 **Codex** 和 **Claude Code** 的六个科研技能，覆盖文献检索、开题、综述、论文写作和学术汇报。从原始实验追到论文结论，也能从 PPT 表格查回原文。

## v0.2.0 · 审稿人换了个问法，排名反过来了

**查论文时，先按作者筛选，命中率会更高吗？** 在这份 **research-paper** 合成案例里，16 条查询中，先筛作者命中 12 条，只看题名命中 10 条。模拟审稿人追问了一句，**“如果让每个题名的权重相同呢？”**

<picture>
  <source media="(max-width: 620px)" srcset="examples/paper-cycle/weights-zh-mobile.svg">
  <img src="examples/paper-cycle/weights-zh.svg" alt="按查询平均，先筛作者让命中率从 62.5% 上升到 75%。按题名等权，命中率从 85% 下降到 50%。" width="848">
</picture>

两个高频题名占了 10 条查询，作者提示全对。其余题名中有 4 条故意配错了作者。**检索结果一条没改**，先筛作者的优势就从 **领先 12.5 个百分点变成落后 35 个百分点**。

[**看完整案例**](examples/paper-cycle/README.md#中文说明) · [逐条预测](examples/paper-cycle/showcase/observations.csv) · [模拟审稿](examples/paper-cycle/showcase/review.md) · [修订稿](examples/paper-cycle/showcase/revised.md) · [逐条回复](examples/paper-cycle/showcase/response.md)

在仓库根目录运行，只需 Python 3.10+ 标准库。

```bash
python3 -B -S examples/paper-cycle/demo.py
```

脚本离线计算结果并填入初稿，按预写的模拟评审和修改方案修订，再[核对数字和引用](examples/paper-cycle/showcase/paper_draft.audit.json)。两条意见已处理，独立验证仍待补充。最后，脚本在副本里故意漏掉一个负号，检验能否同时发现源表不符和全文矛盾。[版本说明](docs/releases/v0.2.0.md#中文说明)

## 16 个分数都能在论文里找到，哪 4 个放错了行？

我们在一份 7 页 PPT 的**副本**里故意调换了两对分数。看检查器怎么按学习率范围核对 LoRA+，再按模型核对 MedSAM。

<picture>
  <source media="(prefers-reduced-motion: reduce) and (max-width: 620px)" srcset="examples/conference/swaps-zh-mobile.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="examples/conference/swaps-zh.svg">
  <source media="(max-width: 620px)" srcset="examples/conference/swaps-zh-mobile.gif">
  <img src="examples/conference/swaps-zh.gif" alt="在演示副本里，第 3 页 E2 和 E3 的 MNLI 准确率 85.6% 与 86.5% 对调，第 6 页 D7 和 D9 的 U-Net 与 MedSAM 单图 Dice 0.8488 与 0.9363 对调。查出 4 格错位，撤销演示改动后 16 格一致。">
</picture>

[看静态图](examples/conference/swaps-zh.svg) · [下载原稿 PPTX](examples/conference/talk.pptx) · [对照两篇论文的原图](examples/paper-audit/README.md#中文说明) · [查看四格明细](examples/conference/README.md#replay)

**离线复现只需一条命令**。在仓库根目录用 Python 3.10+ 运行，不需要第三方库、Office 或模型密钥。

```bash
python3 -B -S examples/conference/demo.py
```

```text
Original   16/16 matched
Swapped    12/16 matched, 4 mismatches, 2 possible swaps
  Slide 3  E2 <-> E3   85.6% <-> 86.5%   loraplus/source.csv lines 2, 3
  Slide 6  D7 <-> D9   0.8488 <-> 0.9363   medsam/source.csv lines 7, 9
Restored   16/16 matched
```

- **LoRA+** · 在 MNLI 上，[近等学习率只占完整网格的一部分](examples/paper-audit/loraplus/source.csv#L2-L3)。对调后，子集的最高准确率反而超过了全集。
- **MedSAM** · [U-Net 和 MedSAM 的 Dice](examples/paper-audit/medsam/source.csv#L7-L9) 互换后，两个模型的排名颠倒了。这两个分数从图中人工转录，只描述同一张宫颈 MR 示例图。

演示脚本撤销自己制造的错位，再次核对，16 格全部匹配。检查自己的演讲稿时，请回到原图确认每一对疑似互换。[用多份源表核查一份 PPT →](examples/conference/README.md)

### 获取仓库

```bash
git clone https://github.com/luwill/research-skills.git
cd research-skills
```

## 把两篇论文讲成一场大会报告

[试做一份 7 页演讲稿](examples/conference/README.md)。LoRA+ 的两行 MNLI 分数来自不同学习率搜索范围，第 3 页把设置和分数放在一起。MedSAM 第 6 页要核对的则是模型和图像。两张表各查各的 CSV，保留各自的实验条件。

在仓库根目录用 Python 3.10+ 运行下方命令，无需额外依赖。预期两张表共 **16 项匹配**。

```bash
python3 -B -S conference-talk-slides/scripts/check_tables.py examples/conference/talk.json --source-map examples/conference/sources.json
```

继续[生成可编辑 PPTX 和溯源报告](examples/conference/README.md)，核查实际交付的文件。提纲比对能发现导出后的改动，独立源表能发现提纲里已经放错行的数字。

[六套内置模板的来源、重建方法与 MIT 许可](conference-talk-slides/references/template-sources.md) · [两篇论文的署名与许可](examples/paper-audit/README.md#sources-and-permissions--署名与许可)

### 逐篇查看原图与独立演示稿

下载后用浏览器打开 `examples/paper-audit/index.html`，点击核查行就能放大原图。每篇论文各有一份正确稿和一份故意错位的副本。这四份短稿的表格都在第 2 页。

| 论文 | 原图 | 正确版 PPTX | 人为错位版 PPTX |
| --- | --- | --- | --- |
| LoRA+ | [图 3](examples/paper-audit/loraplus/figures/fig3.png) | [8 项一致](examples/paper-audit/loraplus/clean.pptx) | [E2 ↔ E3 · 学习率范围互换](examples/paper-audit/loraplus/swapped.pptx) |
| MedSAM | [图 4c](examples/paper-audit/medsam/figures/fig4c.png) | [8 项一致](examples/paper-audit/medsam/clean.pptx) | [D7 ↔ D9 · 模型互换](examples/paper-audit/medsam/swapped.pptx) |

[查看单篇案例和逐格报告](examples/paper-audit/README.md#中文说明)。运行 `python3 -B -S tests/test_paper_tables.py -v` 可复查四份演示稿、提纲和报告。

### 用一个更小的合成例子试跑

[![对比源表、PPT 和逐格核查结果](examples/table-audit/swap.svg)](examples/table-audit/README.md)

```bash
python3 scholar-slides/scripts/check_tables.py examples/table-audit/swapped.json --source examples/table-audit/source.csv
```

这份合成样例会报出第 2 页 E2 和 E3 两处不匹配，提示一对疑似交换。换成 `correct.json` 后，四个分数都能对上。也可以传入自己的 `.pptx` 和核对过的 CSV，检查原生表格里的 Dice 与 Accuracy。[查看输入格式和逐格结果 →](examples/table-audit/README.md)

## 核对开题报告中的引用

一份开题报告写道，“图像生成和分割评分分别遵循两份实验说明 **[1,3]**。”文末列了 **[1]** 和 **[2]**。这里有几处问题？

```bash
python3 research-proposal/scripts/check_proposal.py examples/proposal/broken.md
```

下载仓库后，这一步只需要 Python 标准库，可以离线运行，无需配置模型或 API 密钥。错误稿会以退出码 `1` 结束，报告两处问题。

```text
FAIL [citation-without-entry] broken.md:11: [3] has no entry in the References list
FAIL [entry-never-cited] broken.md References line 20: [2] is listed but never cited in the text
```

打开[错误稿](examples/proposal/broken.md)就能看到，第 11 行引用的 `[3]` 在文末找不到，第 20 行的 `[2]` 又没有被引用。核对内容后发现，第二份说明正是正文提到的 Dice 评分规则。[修正稿](examples/proposal/fixed.md)只把 `[1,3]` 改成了 `[1,2]`。

```bash
python3 research-proposal/scripts/check_proposal.py examples/proposal/fixed.md
```

这次退出码为 `0`。脚本能检查引用关系，文献是否真实、能否支持原文，仍需对照来源判断。[查看完整示例 →](examples/proposal/README.md)

## 从论文到组会汇报

| LoRA+ · 把实验结果重建成表格 | MedSAM · 用论文原图讲解方法 |
| --- | --- |
| [![四项 RoBERTa 任务的准确率对比](examples/slides/loraplus-05-verified.png)](examples/slides/loraplus-05-verified.png) | [![用边界框指定分割目标](examples/slides/medsam-04.png)](examples/slides/medsam-04.png) |
| 数值取自 [Hayou 等人的论文图 3](https://proceedings.mlr.press/v235/hayou24a.html)，可回到原图逐项核对。 | 示意图裁自 [Ma 等人的论文图 2b](examples/slides/README.md#medsam--explaining-a-method)，保留原始标注。 |

[查看四页样例与出处](examples/slides/README.md) · [原论文素材授权 CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

## 选一个适合当前任务的技能

| 我想做什么 | 技能 | 交付物 |
| --- | --- | --- |
| 检索一段时间内的论文 | [lit-search](lit-search/) | DOI 清单、参考文献、覆盖缺口、给定参考集上的召回率 |
| 写开题报告或研究计划 | [research-proposal](research-proposal/) | 提纲、草稿、正文与文末的双向引用检查 |
| 做医学影像 AI 综述 | [medical-imaging-review](medical-imaging-review/) | 综述方案、筛选记录、论点与来源对照表 |
| 把已完成的实验写成论文 | [research-paper](research-paper/) | [端到端案例](examples/paper-cycle/README.md#中文说明) · [实验溯源、全文一致性与引用核验](examples/manuscript-audit/) · [创新性分析、Discussion 与模拟同行评审](examples/paper-development/) · [原始实验接入、配对统计和审稿后修订](research-paper/references/EXPERIMENT_REVISION.md) |
| 准备组会、论文精读或答辩 | [scholar-slides](scholar-slides/) | HTML、PDF、可编辑文字和表格的 PPTX，以及讲稿 |
| 做大会报告或受邀讲座 | [conference-talk-slides](conference-talk-slides/SKILL.md) | 可编辑 PPTX、会务模板、指定页修订和逐表溯源 |

做综述可以先用 **lit-search** 收集文献，再把结果交给 **medical-imaging-review** 做定性综合。需要精读单篇论文或导出 HTML 时用 **scholar-slides**，PowerPoint 中公式和插图保留为图片。要整合多篇研究、套大会模板或只改指定几页时用 **conference-talk-slides**。两者都能独立查表。

需要制作可编辑的大会报告时，可以[单独安装 conference-talk-slides](docs/installation.md#conference-talk-slides)。

## 安装到常用客户端

在仓库根目录选择对应命令，建议使用 Python 3.11 或更新版本。

| 客户端 | 安装命令 | 在新会话中试用 |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/skills/) | `python3 scripts/install.py --host codex research-paper` | `$research-paper 对照 scores.csv 核对论文初稿里的数字。` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `python3 scripts/install.py --host claude research-paper` | `/research-paper 对照 scores.csv 核对论文初稿里的数字。` |

安装器只复制选中的技能，发现同名目录时会停止。加 `--dry-run` 可先查看目标路径。文献检索和幻灯片工具需要[额外配置](docs/installation.md)，部分流程会使用外部服务并可能消耗额度。

## 如何解读检查结果

五个写作与演示技能共用[引用和证据规则](docs/citation-integrity-core.md)。检索技能 **lit-search** 单独报告搜索过程和覆盖边界。即使某个数字能在原论文里找到，也可能被填到了另一个模型名下。汇报前请对照原表确认行列含义。

遇到问题，欢迎用合成样例[提交 Issue](https://github.com/luwill/research-skills/issues/new)，附上命令、预期结果和实际输出。请勿上传未公开稿件、密钥或患者资料。

[MIT 许可证](LICENSE) · [第三方素材与署名](examples/slides/README.md) · [Lit Search 数据使用说明](lit-search/LICENSE) · [v0.2.0 发布说明](docs/releases/v0.2.0.md#中文说明) · [更新日志](CHANGELOG.md) · [CI](https://github.com/luwill/research-skills/actions/workflows/ci.yml)
