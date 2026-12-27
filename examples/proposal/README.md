# 开题报告引用检查 / Proposal citation check

从仓库根目录依次运行以下命令。只需 Python 3 标准库，可离线运行。

Run each command from the repository root. The check works offline with the Python 3 standard library.

## 1. 找出错号 / Find the mismatch

```sh
python3 research-proposal/scripts/check_proposal.py examples/proposal/broken.md
```

[错误稿](broken.md) 预期退出码为 `1`。正文引用了文末没有的 `[3]`，却漏引了文末的 `[2]`。

[The broken draft](broken.md) exits with `1`. The text cites a missing entry `[3]` and leaves entry `[2]` uncited.

## 2. 核对并修正 / Verify and fix

正文描述图像生成和分割评分。文末 `[1]` 是图像生成规则，`[2]` 是 Dice 评分规则，所以[修正稿](fixed.md)只把 `[1,3]` 改成了 `[1,2]`。

Entry `[1]` covers image generation and `[2]` covers Dice scoring. Both match the methods in the text, so [the corrected draft](fixed.md) changes only `[1,3]` to `[1,2]`.

```sh
python3 research-proposal/scripts/check_proposal.py examples/proposal/fixed.md
```

预期退出码为 `0`，输出 `no mechanical findings`。两份实验说明均为虚构的教学材料。实际写作时，仍需核实来源及其是否支持正文。

Expect exit code `0` and `no mechanical findings`. Both references are fictional teaching materials. For real proposals, verify each source and whether it supports the claim.
