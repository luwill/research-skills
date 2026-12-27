# 学术演讲默认色系与可选模板

## 默认样式：极简学术白板 + 底部渐变色带

未指定 `--template` 或 `--preset` 时，`compose.py` 默认生成 **极简学术白板风** PPTX：
- **纯白画布**（`#FFFFFF`），无右上角模板贴图，留足高清论文原图与表格空间；
- **学术白板封面**：顶部短渐变装饰条 + 主/副标题 + 原生「汇报人 / 日期 / 单位」信息块；
- **底部原生渐变色带**：24 pt 全宽 `<a:gradFill>` 线性渐变底栏，居中白色标语 + 右侧白色页码；
- **统一字体**：全篇所有文本与表格统一写入 **微软雅黑（`Microsoft YaHei`）**（含 `<a:ea>`）。

内置 4 套可直接用 `--palette`（或 `brief.json` 的 `"palette"` 字段）切换的学术渐变色系：

| `--palette` | 渐变色带（左 → 中 → 右） | 主色 / 强调色 | 适用情境 |
|---|---|---|---|
| `ocean`（**默认**） | `#0F2C59 → #1B5E8A → #0D8A8A`（深海蓝 → 钴蓝 → 医疗青） | `#0F2C59` / `#145B7A` / `#0D8A8A` | 医学影像、AI 算法、临床研究、综合学术报告 |
| `indigo` | `#1E293B → #2563EB → #06B6D4`（深靛灰 → 宝蓝 → 冰河青） | `#1E293B` / `#1D4ED8` / `#0891B2` | 计算机视觉、机器学习、大模型与工程架构报告 |
| `forest` | `#0B3B3C → #0F766E → #2DD4BF`（墨松绿 → 翡翠青 → 浅青） | `#0B3B3C` / `#0F766E` / `#14B8A6` | 生命科学、生物信息、公共卫生与医学会议 |
| `slate_gold` | `#1B2A4A → #3B5B8A → #C08A3E`（石墨深蓝 → 雾霾蓝 → 暖金） | `#1B2A4A` / `#2F5480` / `#B68236` | 大会主旨报告、基金答辩、高规格临床顶会 |

如需关闭底部色带，可传 `--no-ribbon` 或在 `theme` 中设 `"bottom_bar": null`；也可在 `theme.bottom_bar.colors` 中传入任意自定义 2–4 色六位 RGB 列表。

---

## 可选内置 `.potx` 模板（`--preset`）

通过 `--preset <名称>` 选用以下 6 套模板。图形可在母版中编辑，模板不含外部图片或字体文件。[查看素材来源、MIT 许可和离线重建方法](template-sources.md)。

| 模板文件 | 设计 | 适用情境 |
|---|---|---|
| [汀线](../assets/templates/tideline.potx) | 青绿山脊、河岸和落日，正文右上角有三道水波。 | 临床综述、综合论坛、跨学科受邀报告 |
| [江映](../assets/templates/dusk.potx) | 暮色山水封面配居中白字，正文下方有一条从橙红过渡到紫色的细线。 | 年会主旨、学术论坛、跨学科受邀报告 |
| [光阑](../assets/templates/aperture.potx) | 深蓝封面与九片光阑，正文用一组镜缘弧和浅蓝读数栏。 | 影像、仪器、算法与方法学 |
| [书页](../assets/templates/folio.potx) | 酒红封面配扇形纸页，宋体标题与细书眉组成专著式版面。 | 专家讲座、研究回顾及以文献为主线的演讲 |
| [经纬](../assets/templates/meridian.potx) | 紫色封面绘制曲面网格，正文保留窄侧线与图表留白。 | 方法报告、数据分析、研究进展 |
| [白序](../assets/templates/margin.potx) | 白底宋体、灰紫叠层页角、窄书眉，正文大面积留白。 | 专题研讨、论文答辩、文献综述 |

## 在 PowerPoint 中使用 `.potx`

双击 POTX 即可基于模板新建演示文稿。通过「开始 → 新建幻灯片」选取版式。图文证据页有独立的图片、说明、读数、结论和引文占位符。手工替换论文图时使用「裁剪 → 适应」，核对坐标轴与图例是否完整。页边装饰可在「视图 → 幻灯片母版」的对应版式中修改。标题与正文使用微软雅黑，书页和白序的标题使用宋体。

每套包含 9 张可改写示例页及 9 种原生版式，另有 5 种扩展版式由脚本基于通用正文排版。演示使用模拟数据。图表可用「编辑数据」修改内嵌工作簿，表格直接逐格改写，流程图的步骤标题和解释可独立编辑。

## 从简报生成 PPTX

```sh
# 推荐默认：极简学术白板 + 深海蓝→钴蓝→医疗青渐变底栏 + 微软雅黑
python3 scripts/compose.py brief.json talk.pptx

# 切换其他内置学术渐变色系（indigo / forest / slate_gold）
python3 scripts/compose.py brief.json talk.pptx --palette forest

# 显式指定内置 .potx 模板（tideline / aperture / folio / dusk / meridian / margin）
python3 scripts/compose.py brief.json talk.pptx --preset aperture
```

**默认白板模式与全部六套 `.potx` 预设统一支持全部 14 种版式**：

- **基础与演讲版式**：`cover`（支持可选 `stats` 统计筹码）、`section`、`evidence`（支持 `image` 或原生 `chart`）、`figure`、`sequence`、`content`（支持段落或项目符号列表）。
- **科研数据与流程版式**：`chart`（支持 `column` / `bar` / `line`）、`table`（支持可选 `col_ratios`、`table_font_size`、`highlight_row` 高亮行）、`process`（支持 2–4 步流程）。
- **深度综述与论文精读版式**：`overview_cards`（左侧痛点卡片 + 导航 + 右侧统计图）、`compare_figures`（顶部摘要卡 + 1–3 张并排高清原图）、`table_figures`（顶部对比表 + 底部多图或趋势卡片）、`paper_method`（单篇论文精读 1/2：痛点/模块/创新 + 架构原图）、`paper_results`（单篇论文精读 2/2：定量对比表 + 消融/优缺点 + 按原图宽高比自动切换 `stack`/`side` 布局的 3D 可视化图）。

```json
[
  {"layout":"chart", "title":"三个批次的差异", "chart":{"type":"bar", "categories":["一","二","三"],"series":[["复核前",[12,9,10]],["复核后",[5,4,3]]]}},
  {"layout":"table", "title":"分母与读数", "col_ratios":[2,1], "highlight_row":-1, "table":[["批次","样本量"],["第一批",100],["汇总",260]]},
  {"layout":"process", "title":"研究流程", "steps":[["抽样","确定范围"],["复核","统一标准"],["汇总","比较结果"]]}
]
```
