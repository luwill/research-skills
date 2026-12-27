# 核对大会演讲里的结果表

从实际交付的 PPTX 读取 PowerPoint 原生表格。也支持提纲中 `table`、`table_figures`、`paper_results` 版式的二维表格。纯核查只依赖 Python 3.10+ 标准库。以下命令在技能目录运行，项目路径按实际位置替换。

## 单篇与多篇

单份源表适用于所有表格共享同一组身份字段和实验来源的报告。

```bash
python3 scripts/check_tables.py /project/talk.pptx --source /project/scores.csv --html /project/trace.html
```

多篇报告使用独立的 UTF-8 JSON 文件。键是从 1 开始的页码，或 `页码:表序号`。下面第 3 页使用第一篇论文的数据，第 6 页第 1 张表使用第二篇的数据。相对路径从 JSON 所在目录解析。

```json
{
  "3": "loraplus/source.csv",
  "6:1": "medsam/source.csv"
}
```

每张表只绑定一份 CSV。同页同源可只写页码。同页多源逐表指定。缺少映射的表进入 REVIEW。重复、交叠、越界和无表的页码均报错。调页后重新核对映射。只使用你确认过的来源文件和映射。

```bash
python3 scripts/check_tables.py /project/brief.json --source-map /project/sources.json --json
python3 scripts/proof.py /project/talk.pptx --audit-only --brief /project/brief.json --source-map /project/sources.json --html /project/trace.html
python3 scripts/check_tables.py /project/talk.pptx --source-map /project/sources.json --json
```

已有 PDF 时可把它放在 PPTX 参数之后，将 `--audit-only` 换成 `--audit`。局部修订的 `--map` 只限制提纲比对，独立核查始终读取整份 PPTX。`--html` 只创建新文件。请给每轮选择不同的报告路径。

## 字段与精度

每个分数各占一行，数据由论文原表、原图标签或已确认的实验记录独立转录。保留来源位置。下列虚构示例展示了两种实验设置。

```csv
model,dataset,split,setting,metric,unit,value,source
Example,SetA,test,base,Accuracy,percent,85.6,Table A
Example,SetA,test,wide,Accuracy,percent,86.5,Table A
```

| Model | Dataset | Split | Setting | Accuracy (%) |
| --- | --- | --- | --- | --- |
| Example | SetA | test | base | 85.6 |
| Example | SetA | test | wide | 86.5 |

- 必填字段为 `model,dataset,split,metric,unit,value`，可选字段为 `version,setting,source`。涉及版本或实验设置时，幻灯片和 CSV 两侧都要有该字段并填完整。不同论文的字段可以不同。不要拼表后补空列。
- 表头也支持模型、数据集、划分、版本、实验设置、准确率。身份列使用文本，精确匹配。首行为表头，第二行第一列为 A2。
- 可核对 Dice 和 Accuracy。用 `Dice (fraction)`、`Accuracy (%)` 明示量纲。支持 0–1 比例和 0–100 百分数的十进制精确换算，不猜单位或自动四舍五入。
- 退出码 0 表示展示的可核对数值全部匹配。1 表示 MISMATCH 或 REVIEW。2 表示输入或写入报告出错。MISMATCH 提供原始行号和期望值，仅对同一表、同一数据集、划分和版本下可唯一确定的双向互换提示 possible swap。
- 重复键、缺列、合并单元格、无法解释的单位或其他指标需复核。此检查不做 OCR，不自动发现 CSV 中未展示的行，也不检查图表、正文和备注里的所有数字。按 [核查规则](integrity.md) 回到相应原图与记录。
