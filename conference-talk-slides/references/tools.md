# 原生页面、精准替换、放映校样

以下命令中的脚本路径相对于 skill 目录。Python 库分别为 python-pptx、Pillow、PyMuPDF、lxml。按需要使用本地已有组件。脚本输出使用新路径，以便保留用户文件。Windows 导出工具另需桌面 PowerPoint；其他环境可用已有 LibreOffice 导出 PDF，交付时注明实际渲染器。

要检查数字，先准备与演讲提纲独立的 CSV，并按 [表格核查](table-audit.md) 传入 `--source` 或 `--source-map`。下文的 `--brief` 单独使用时只能核对制稿内容。Pillow 未渲染真实图表或母版效果，需另行检查原生导出。

## 从简报到原生页

以 UTF-8 JSON 生成稿件或供局部替换使用的内容页。例中的数据是教学占位内容；实际制作时用原始材料填写。

```json
{
  "slides": [
    {"layout":"cover", "title":"何时复核模型的测量？", "subtitle":"方法学工作坊 · 教学示例"},
    {"layout":"sequence", "title":"先核对测量条件，再解释差异",
     "context":"同一测量对象的重复观测",
     "rows":[["定位","检查两次观测是否覆盖同一位置。"],["比较","统一分析单位后，再比较差异。"]],
     "takeaway":"将未对齐的样本独立列出。",
     "notes":"向听众展示一个对齐失败的情境，再过渡到下一页。"}
  ]
}
```

`python3 scripts/compose.py brief.json draft.pptx`

上例**默认采用极简学术白板风**（纯白画布 `#FFFFFF` + 底部「深海蓝 `#0F2C59` → 钴蓝 `#1B5E8A` → 医疗青 `#0D8A8A`」线性渐变色带 + 全篇微软雅黑 `Microsoft YaHei`）。可选参数：
- `--palette {ocean,indigo,forest,slate_gold}`：一键切换内置学术渐变色系（默认 `ocean`）；
- `--no-ribbon`：关闭底部渐变色带（仅留纯白画布）；
- `--preset <名称>`：显式使用 6 套内置 `.potx` 模板；
- `--template <文件>`：接入本次会议指定的 `.pptx`/`.potx` 模板（自动抑制底部渐变色带，避免与大会母版冲突）。

- `canvas_pt` 是 PowerPoint 实际页面大小（点），默认 16:9 为 `[960, 540]`。接入大会模板时读取实际尺寸。`frame_pt` 为可用区域 `[左, 上, 宽, 高]`，包含标题和出处，避开会标与底栏。颜色为六位 RGB。
- 正文共有字段为 `title`、可选单行 `context`、一句话 `takeaway`、`tag`（左上角范式胶囊）、`badge`（右上角期刊/单位胶囊）。有研究或素材出处时提供短引 `citation`、完整定位或 URL `source` 和口头解读 `notes`。源文件路径相对于 JSON。顶层可选 `palette`、`show_page_number`（默认开启）与 `footer`。
- **底部渐变色带微调**：在 `theme.bottom_bar` 中只需覆写需要改动的键（如仅写 `{"text": "Coronary CTA Segmentation · 2020–2026"}` 会自动继承默认 `ocean` 渐变色与 `height_pt: 24.0`）；设为 `null` 或 `false` 可关闭底栏。封面支持 `presenter` / `date` / `affiliation` 原生学术信息块，无多余模板边角图案。
- **常规版式**：`evidence`（`image`/`chart`, `caption`, `metric_label`, `metric`, `reading`）、`figure`（`image`, `caption`）、`sequence`（`rows` 1–4 对）、`content`（`text` 字符串或列表）、`cover`（可选 `subtitle`, `presenter`, `date`, `affiliation`, `stats`, `hero_image`, `hero_caption`, `badge`, `footnote`）。
- **深度学术与论文精读版式**（默认白板模式、6 套 `--preset`、`--template` 通用）：
  - `table`：必填 `table` 二维数组，可选 `col_ratios`、`table_font_size`、`highlight_row`（如 `-1` 高亮末行），内置行高钳制防止多行表格溢出。
  - `chart`：支持 `type: "column" | "bar" | "line"`。
  - `overview_cards`：`cards`（2×2 痛点卡）、可选 `roadmap_title` / `roadmap_items`（≥6 项自动双列紧凑排版）、右侧 `image` + `caption`。
  - `compare_figures`：可选 `cards`（2–3 摘要卡）+ `figures`（1–3 张 `{image, caption}`）+ 可选 `figure_ratios`。
  - `table_figures`：顶部 `table`（含列宽/字号/高亮）+ 底部 `figures` 或 `cards`（趋势/结论卡）。
  - `paper_method`（单篇精读第 1 页）：左侧精简文字栏（占宽 `37.5%`，含 `motivation`、`modules`、`innovation`）+ 右侧大架构图区（占宽 `61%`，支持 `image`/`caption` 或 `images` 双图叠放）。
  - `paper_results`（单篇精读第 2 页）：`table_title` + `table`、`setup`、`pros`（医疗青优势框）、`cons`（柔和暖琥珀局限框）、`image`/`caption`；默认 `layout_mode: "auto"` 按结果图宽高比自动切换上下堆叠（宽图 ≥1.85，上方表格区 `45.5%`）或左右分栏（竖/方图 <1.85，左栏 `47.5%`）。
- **默认统一字体**：全篇西文与东亚 `<a:ea>` 字体默认均为 `Microsoft YaHei`（微软雅黑），可在 `theme.font` 中显式覆盖；`--overwrite` 允许覆写已有输出（默认独占创建防误覆盖）。

## 使用本次指定的 PPTX 或 POTX

指定大会模板时用 `--template` 给出文件路径。页面尺寸、标题和正文区域取自该模板。

```sh
python3 scripts/compose.py brief.json meeting.pptx --template meeting.potx
python3 scripts/template_profile.py meeting.potx inventory.json
python3 scripts/compose.py brief.json meeting.pptx --template meeting.potx --profile profile.json
```

第一条适合封面与正文均可唯一识别的原生占位符模板。其余两条适合手工绘制、多母版、有多种相似版式的模板。制作人结合模板预览与清单，对每类页选一个合适的示例页或原生版式，写成如下映射。下例的编号、尺寸均需按本次文件填写。输出文件使用新路径。

```json
{
  "roles": {
    "cover": {"sample": 1, "title_id": 13, "subtitle_id": 8, "keep": [7, 11]},
    "body": {"sample": 3, "title_id": 2, "keep": [6], "body_pt": [40, 90, 878, 415]},
    "section": {"master": 1, "layout": 3}
  }
}
```

- `sample`、`master`、`layout` 从 1 开始。完整母版和版式会随输出保留。只有版式、没有示例页时用 `master` 和 `layout`。映射文件可附上清单中的 `sha256`，防止错用到另一个版本。
- `title_id` 和 `subtitle_id` 指样例中的原生文本对象；没有副标题的封面简报省略 `subtitle`。使用原生占位符时可省略对应 ID。`keep` 指需要随页复制的页级装饰 ID。母版或版式上的会标会继承。示例正文、旧讲者和静态页码不列入 `keep`。需要页码时使用目标版式的动态字段并检查实际编号。
- 正文范围默认取内容占位符，可用 `body_id` 指定其中一个或用 `body_pt` 给出实测的 [左、上、宽、高]。深色模板按页型设 `"surface":"dark"`。模板强调色会在可读时用于正文，亦可在映射或页型的 `theme` 中覆盖字色、强调色等。若同一场报告含深浅两种正文版式，给简报中的页指定不同 `role`，并分别映射。
- 高清整图背景、无原生标题对象、动画、链接、图表工作簿等需要复刻时，可在 PowerPoint 中按真实版式建页并放置内容。上述命令以简报新建整场报告；迁移已有成稿还须保留原有图表、注释和动画，不能仅从提取的文本重建。

## 取真实图版

```sh
# 1) 先生成带归一化 0.1..0.9 与 PDF 点坐标网格的定位预览图
python3 scripts/figure.py paper.pdf 8 page8_grid.png --grid --scale 1.8
# 2) 按归一化坐标或 PDF 点坐标精确裁切，并自动去白边
python3 scripts/figure.py paper.pdf 8 panel.png --norm-box 0.12 0.07 0.89 0.37 --scale 3.5 --trim
python3 scripts/figure.py paper.pdf 8 panel_pt.png --box 327 141 523 311 --scale 3 --trim
```

页码从 1 开始；`--norm-box` 为 `[0..1]` 归一化坐标，`--box` 为旋转后可见 PDF 页中的 PDF 点坐标（略微越界自动钳制到页面边界）。`--trim` 自动裁去四周多余白边并保留 `--pad`（默认 10 px）留白。查看图像、轴和图注后才选用。若原 PDF 内嵌图像即是完整面板，优先提取原始图像；若图形为 PDF 矢量，高倍渲染保证清晰。

## 更换已定稿中的少数页

`python3 scripts/replace_pages.py approved.pptx donor.pptx revision.pptx --map 11:1 15:2`

左边是底稿放映页码，右边是供体页码。供体可以由 compose 生成，也可以是同尺寸、局部样式显式设置的原生文本、表格、线条和嵌入图片页。目标的页面身份、母版、版式、页级背景和其他页均保留。目标页的**整棵形状树会重排**，其中包含原页面上的会标、页码或按钮时须在供体中复现，或者直接在原页就地改对象。供体备注存在时覆盖该页讲稿，否则沿用原讲稿。

含图表工作簿、OLE、链接图片、动画或依赖版式占位符的供体应改用 PowerPoint 原生编辑；工具会拒绝其支持范围之外的主要依赖。需要向没有正文备注框的目标页新增讲稿时，先在工作副本中用 PowerPoint/python-pptx 创建备注，或直接用原生编辑完成修订。一次非连续插页或整稿迁移不要伪装成页码替换。

**在定稿中插页**。按插入点选取相邻的同版式正文页，记录旧页 ID 与新位置，把供体内容放入新增页。含复杂对象时优先用原生 PowerPoint 操作。对 16:9 但内部尺寸不同的文件，先调整供体画布并重新布局。

## 用最终文件做放映校样（跨平台）

```sh
# 跨平台导出 PDF + 版面越界/文本溢出静态审计（Windows 调 PowerPoint COM；macOS/Linux 调 LibreOffice）
python3 scripts/render.py revision.pptx --pdf revision.pdf --audit
python3 scripts/proof.py revision.pptx revision.pdf --brief brief.json --audit --sheet review.png

# 若当前机器无 PowerPoint / LibreOffice，可先做离线保真验证 + 全篇字体检查 + 静态防溢出审计 + Pillow 视觉拼版
python3 scripts/proof.py revision.pptx --audit-only --brief brief.json --expect-font "Microsoft YaHei" --sheet review_sheet.jpg
```

Windows PowerShell 亦保留 `& ./scripts/render.ps1 -Deck ./revision.pptx -Pdf ./revision.pdf`。同页数、同顺序的定向修改还能与**同一渲染器、字体、导出条件**下的底稿 PDF 逐页比对：

`python3 scripts/proof.py revision.pptx revision.pdf --before approved.pdf --changed 11 15`

默认检查 PPTX/PDF 页数、版面越界与中文换行溢出预警；提供 `--brief` 时校验全部 14 种版式的可编辑文本、原生表格/图表数据、所有嵌入图片与源文件的 **SHA-256 字节一致**，以及备注来源完整性。无原生 PDF 渲染器时使用 `--audit-only` 并明确告知用户仍建议在 PowerPoint / Keynote 中做最终放映确认。
