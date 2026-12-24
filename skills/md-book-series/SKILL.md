---
name: md-book-series
description: "公开中文 Markdown 电子书系列流水线（GitHub 仓库 + MkDocs 在线版 + editorial-figure SVG）：脚手架、主线篇目、试点篇、写手/审计员派发、审计回填、门禁、索引卷上线及跨书共用工具模板同步。USE WHEN: 新开/续写 Markdown 电子书、派写手或审计、回填 findings、同步多本书的 check_book/hooks/CI。DO NOT USE WHEN: 飞书在线/双版本系列文档、单篇飞书改写或仅单独画图。"
allowed-tools: Bash, Read, Write, Edit, Grep, Glob, Agent, WebFetch, WebSearch
metadata:
  version: "0.1.3"
  display_name: "Markdown 电子书流水线"
  requires_bins: "python3, git, claude"
  requires_skills: "editorial-figure"
---

# md-book-series

> 门禁、配图、站点钩子与 CI 共用模板，书间差异仅在 `book.json`；写手/审计员按篇分工，主编亲自核事实。

## 开新书 & 同步共用工具

```bash
K=~/.claude/skills/md-book-series/scripts
python3 $K/init_book.py <series>/<repo> --spec <workdir>/spec --prefix BK --title System-Handbook \
  --stages 基础原理,工程实践 --github-user <user> --description "一句话简介"
python3 $K/init_book.py <series>/<repo> --spec <workdir>/spec --stubs   # 填好 MAINLINE/CHAPTERS 后
python3 $K/sync_tools.py <repo> [--diff | --yes | --init-config]        # 同步模板或迁移 legacy 仓
```

已有文件不覆盖（`keep`）。`book.json` 控前缀、阶段与阈值（`min_chars`/`max_chars`/`min_figs`/`min_refs`/`min_runbook_items`/`max_inline_bold`/`max_contrast`）。

## 流程（细节命令见 [references/pipeline.md](references/pipeline.md)；派活与验收前过一遍 [references/lessons.md](references/lessons.md)）

| 阶段 | 角色 | 产物 / 命令 |
|---|---|---|
| 主线与篇目 | 主编 | `MAINLINE.md`、`CHAPTERS.md`、`--stubs` |
| 试点一篇 | 写手 1 → 主编逐段审 | 写入 `MAINLINE.md` 第 6 节作样板 |
| 放量写 | 写手（并行 ≤3） | `spawn.py prompt write ...` 或 `spawn.py start write ...` |
| 验收 | 主编 | `check_book.py`、`build_figures.py --check`、`calc/NN.py`、refs 表、通读全文 |
| 审计与回填 | 审计员 → 主编 | `spawn.py start audit ...` → `apply_findings.py <repo> findings/NN.json --dry`（复核后 `--reject` 误报再执行） |
| 索引卷与上线 | 主编 | 清单总表/案例库/算术速查与 `tools/arith.py` → 分支 + PR，CI 绿后等用户确认合入 |

## 硬规矩与限制

1. **子 Agent 产出仅作线索**：公开事故、版本号、关键数字必须主编回原文或 Python 重算；`check_book.py` 与 `apply_findings.py` 不判断事实对错。
2. **案例二分**：【公开事故】点名组织附链接、不补无源数字；其余一律【示意】，无公司名并标算例。
3. **不出现雇主与本机信息**：无公司/内网系统/第一人称经历/家目录路径；雇主禁词放 `~/.config/check-book/banned.txt`（不进仓）。
4. **模板统一维护 & 权限隔离**：共用工具只改本 skill `assets/repo/` 后 `sync_tools.py`；子 Agent 不碰 git（`spawn.py start` 禁给 git/网络写权限）；CI 不现画 SVG（用已提交产物，`build_figures.py` 依赖本机 `LARK_FIGURE`）。
