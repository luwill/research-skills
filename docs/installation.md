# Install Research Skills · 安装说明

[English overview](../README.md) · [中文首页](../README.zh-CN.md) · [Skill reference](skills.md)

## Start with one task · 先选一个任务

Use a fresh clone or a clean source archive. Run the commands below from its root in a macOS or Linux shell. Python 3.11+ is recommended. To check the included draft without installing any skill, follow the [offline example](../examples/proposal/README.md).

建议使用 Python 3.11 或更新版本。在 macOS 或 Linux 终端里进入仓库根目录，选择一个客户端。只想试用引用检查时，可以跳过安装，直接运行[离线示例](../examples/proposal/README.md)。

### Check a downloaded deck · 直接检查下载的 PPTX

From the extracted folder, Python 3.10+ can run this check offline before any installation. Keep the examples with the source archive. The installer copies only skill resources.

在解压后的根目录运行下面的命令，Python 3.10+ 标准库即可。样例保留在解压目录，安装器只复制技能本身。

```bash
python3 -B -S scholar-slides/scripts/check_tables.py examples/paper-audit/medsam/clean.pptx --source examples/paper-audit/medsam/source.csv
python3 -B -S tests/test_paper_tables.py -v
```

The first command should match eight cells. The second tests the [four supplied decks](../examples/paper-audit/README.md). 第一条应匹配 8 项，第二条复核四份样稿。

### Codex

```bash
python3 scripts/install.py --host codex research-proposal --dry-run
python3 scripts/install.py --host codex research-proposal
```

[Codex user skills](https://developers.openai.com/codex/skills/) live in `~/.agents/skills/`. In a new session, type `$` and select `research-proposal`.

新会话中输入 `$`，选择技能后可试用以下提示。

> $research-proposal 请检查 examples/proposal/broken.md 的引用。列出行号和理由，保留原稿。

### Claude Code

```bash
python3 scripts/install.py --host claude research-proposal --dry-run
python3 scripts/install.py --host claude research-proposal
```

[Claude Code personal skills](https://code.claude.com/docs/en/skills) live in `~/.claude/skills/`. In a new session, type `/` and select `research-proposal`.

新会话中输入 `/`，选择技能后可试用以下提示。

> /research-proposal Check the citations in examples/proposal/broken.md. Report the lines and reasons. Leave the draft unchanged.

## Install several skills · 一次安装多个技能

```bash
python3 scripts/install.py --host codex research-paper scholar-slides
python3 scripts/install.py --host claude --all --dry-run
```

Use `--all` instead of individual names for all six. Remove `--dry-run` when ready. Pick one method per installation. Existing targets stop the entire request, including dry runs. If you already have a modified copy, compare it with this release before updating. The installer copies files and prints follow-up commands. It does not run setup scripts or change a client configuration.

用 `--all` 代替技能名称可一次安装六项。去掉 `--dry-run` 才会写入文件。目标目录已存在时，整批安装会停止。已有自定义版本的用户请先比较差异。安装器只复制文件并提示后续命令，依赖需要另行安装，客户端配置保持不变。

## Extra tools · 按需安装依赖

Set the directory for the selected client in your shell. Run only the sections for skills you installed.

在当前终端选择一个安装根目录，再按需执行下面的命令。

```bash
SKILLS="$HOME/.agents/skills"      # Codex
# SKILLS="$HOME/.claude/skills"  # Claude Code
```

**research-proposal · research-paper · medical-imaging-review**

The local writing checks use Python's standard library. Writing with an agent, looking up sources and using Zotero are separate operations. The host may need model access or an authorized connector.

本地写作检查使用 Python 标准库。调用模型写作、在线查证和读取 Zotero 是独立步骤，需要相应服务和权限。

**lit-search**

```bash
(cd "$SKILLS/lit-search" && bash install.sh && uv run lit depths)
```

Requires [uv](https://docs.astral.sh/uv/) and Python 3.11+. The depth summary is local. For a search, pass an absolute project directory via `--runs-root`. The `--model host` screening backend calls `claude -p` even when started from Codex. Check the backend, data access and costs before screening.

需要 uv 和 Python 3.11+。档位说明可本地查看。检索时用 `--runs-root` 指向项目内的绝对路径。筛选参数 `--model host` 会调用 Claude Code，即使当前客户端是 Codex。筛选前请确认后端、数据权限与额度。

**scholar-slides**

```bash
(cd "$SKILLS/scholar-slides" && bash install.sh)
```

Use Python 3.11+, Node.js 18+ and npm. Setup downloads Python and Node packages plus Chromium, then runs tests. For Chinese on Linux, install a CJK font such as Noto Sans CJK. [View sample outputs first](../examples/slides/README.md).

需要 Python 3.11+、Node.js 18+ 和 npm。安装脚本下载 Python 与 Node 依赖、Chromium 并运行自检。Linux 中文环境还需可用的中文字体。可以[先看样例](../examples/slides/README.md)。

Build the bundled five-slide layout example without a source PDF. 以下示例无需另行下载论文或原图。

```bash
(cd "$SKILLS/scholar-slides" && node scripts/build_deck.mjs out/emphasis_demo/deck.json && node scripts/export_pptx.mjs out/emphasis_demo/deck.json out/emphasis_demo/deck/deck.pptx)
```

### conference-talk-slides

To add conference presentations to an existing installation, run the command for your client. The installer leaves existing skill directories untouched.

如果已安装其他技能，选择对应客户端的命令，单独添加大会演讲技能。安装器会保留其他技能及其本地修改。

```bash
python3 scripts/install.py --host codex conference-talk-slides
# For Claude Code
python3 scripts/install.py --host claude conference-talk-slides
```

From the repository root, use the `SKILLS` directory selected above. The first command only checks the example inputs with Python 3.10+. To compose and proof the PowerPoint, install the Python 3.11+ dependencies in the skill directory. No Node.js, model key or office suite is needed for these steps.

在仓库根目录使用前面设置的 `SKILLS` 路径。第一条查表命令只用 Python 3.10+ 标准库。制稿与综合检查需要 Python 3.11+ 和以下依赖，无需 Node、模型密钥或 Office。样例来自仓库，安装器不会把论文材料复制进客户端。

```bash
TALK="$SKILLS/conference-talk-slides"
python3 -B -S "$TALK/scripts/check_tables.py" examples/conference/talk.json --source-map examples/conference/sources.json
python3 -m venv "$TALK/.venv"
"$TALK/.venv/bin/python3" -m pip install -r "$TALK/requirements.txt"
"$TALK/.venv/bin/python3" "$TALK/scripts/compose.py" examples/conference/talk.json conference.pptx
"$TALK/.venv/bin/python3" "$TALK/scripts/proof.py" conference.pptx --audit-only --brief examples/conference/talk.json --source-map examples/conference/sources.json --html conference-trace.html
```

Expect 16 matches. Use new filenames when rerunning. For PDF export use PowerPoint or LibreOffice, and check fonts on the presentation computer. [Full example](../examples/conference/README.md) · [Table formats](../conference-talk-slides/references/table-audit.md)

预期 16 项匹配。再次运行时选择新的输出路径。PDF 导出需要 PowerPoint 或 LibreOffice，请在放映电脑上检查字体和实际画面。会务提供母版时给 `compose.py` 传入 `--template meeting.potx`，自带模板可用 `--preset tideline` 等名称。

## Troubleshooting · 常见问题

- **Already exists** — Inspect the path shown in the error. Select only missing skills if you want to keep an existing copy. 如需保留旧版本，仅指定尚未安装的技能。
- **Skill missing** — Confirm `<skill>/SKILL.md` is directly inside the client’s skills directory. Start a new session. 确认目录没有多嵌套一层，并开启新会话。
- **Setup failed** — Share the OS, client version, failing command and a redacted error in [Issues](https://github.com/luwill/research-skills/issues). 请用合成内容复现，避免提交私有文稿和凭据。
