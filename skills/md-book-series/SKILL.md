---
name: md-book-series
description: "写一本公开的中文 Markdown 电子书（GitHub 仓库 + MkDocs 在线版，一篇一个 Markdown，配 lark-figure 引擎生成的 SVG）：脚手架、主线与篇目、试点篇、写手与审计员子 Agent 的任务书和派发、审计回填、门禁、索引卷和上线；也用于把已有书稿仓库的共用工具同步到最新模板。USE WHEN: 用户说「新开一本电子书」「再写一本专题书」「按电子书流水线写」「给这本书派写手 / 审计」「回填审计 findings」「同步各本书的 check_book / hooks / CI」，或在 Markdown 电子书仓库里写新篇、校准旧篇。DO NOT USE WHEN: 飞书在线系列文档或双版本系列维护、单篇飞书文档改写、仅单独画一张配图。"
allowed-tools: Bash, Read, Write, Edit, Grep, Glob, Agent, WebFetch, WebSearch
metadata:
  version: "0.1.3"
  display_name: "Markdown 电子书流水线"
  requires_bins: "python3, git, claude"
  requires_skills: "lark-figure"
---

# md-book-series

> 仓库里的门禁、配图构建、站点钩子和 CI 保持统一模板，书与书的差别只放在 `book.json`；写手和审计员按篇分工，主编亲自核事实。工具负责格式和对账，事实只能靠主编读原文。

## 开一本新书

```bash
K=~/.claude/skills/md-book-series/scripts
python3 $K/init_book.py <series>/<repo> --spec <workdir>/spec --prefix BK --title System-Handbook \
    --stages 基础原理,工程实践 --github-user <user> --description "一句话简介"
# 填 spec/MAINLINE.md（第 4 节锁定文件名与 H1）和 spec/CHAPTERS.md，然后：
python3 $K/init_book.py <series>/<repo> --spec <workdir>/spec --stubs
```

已有文件一律不覆盖（打印 `keep`）。`book.json` 管前缀、阶段和门禁阈值（`min_chars`、`max_chars`、`min_figs`、`min_refs`、`min_runbook_items`、`max_inline_bold`、`max_contrast`）。

## 流程

| 阶段 | 谁做 | 产物 / 命令 |
|---|---|---|
| 主线与篇目 | 主编 | `MAINLINE.md`、`CHAPTERS.md`、`--stubs` |
| 试点一篇 | 写手 1 个 → 主编逐段审 | 写进 `MAINLINE.md` 第 6 节当样板 |
| 放量写 | 写手，同时最多 3 个 | `spawn.py prompt write ...` 交给 Agent 工具，或 `spawn.py start write ...` |
| 验收 | 主编 | `check_book.py`、`build_figures.py --check`、`calc/NN.py`、refs 表、读全文 |
| 审计 | 审计员 | `spawn.py start audit ...` → `findings/NN.json` |
| 回填 | 主编 | `apply_findings.py <repo> findings/NN.json --dry`，复核后 `--reject` 误报再执行 |
| 索引卷 | 主编 | 清单总表与案例库、算术速查与 `tools/arith.py` |
| 上线 | 主编 | 分支 + PR，CI 绿后等用户说合入；合入后复查线上 |

每一步的命令和检查项见 [references/pipeline.md](references/pipeline.md)。

## 硬规矩

1. **子 Agent 的产出只当线索。** 写手会编引用、把示意写成公开事故、写错版本号；审计员会误报。公开事故、版本号、关键数字由主编打开原文或用 python 重算后才算数。
2. **门禁绿只是下限。** `check_book.py` 查格式、引用对账、图注、禁词，不查事实。
3. **案例分两类。** 【公开事故】点名组织并附复盘链接，复盘没写的数字不补；其余一律【示意】，不出现公司名，数字标明是算例。
4. **共用工具不在单本书里改。** 改本 skill 的 `assets/repo/` 模板，再用 `sync_tools.py` 同步到各本书。
5. **不出现雇主和本机信息。** 不写公司、内部系统、第一人称工作经历、家目录路径；雇主相关禁词放 `~/.config/check-book/banned.txt`，不进仓库。
6. **子 Agent 不碰 git。** 写手只写任务书列出的路径；提交、推送、PR 由主编做，合入等用户点头。

派活和验收前把 [references/lessons.md](references/lessons.md) 对一遍。

## 维护已有的书

```bash
python3 $K/sync_tools.py <repo>          # same / differs (+a -b) / missing / legacy
python3 $K/sync_tools.py <repo> --diff   # 看差异
python3 $K/sync_tools.py <repo> --yes    # 写入模板版本；check_book 输出有变化会打印差异并以 1 退出
python3 $K/sync_tools.py <repo> --init-config   # legacy 仓库：从旧常量写出 book.json
```

`legacy` 表示这本书的 `check_book.py` 还把前缀和阈值写在常量里，迁移办法见 pipeline.md 末节。

## 已知限制

- `build_figures.py` 依赖本机的 lark-figure 引擎（`LARK_FIGURE` 指向 `figure.py`）；CI 不构建图，只用已提交的 SVG。
- 模板里的任务书、门禁规则和站点样式默认面向中文工程手册风格（公开来源、操作清单），别的题材要先改 `assets/spec/` 和 `book.json`。
- `spawn.py start` 起的是独立的 `claude -p` 进程，不受主会话的工具权限约束，只能靠 `--allowedTools` 白名单；不要给它加 git 或网络写操作。
- `apply_findings.py` 只做字符串替换和护栏检查，判断不了审计结论本身对不对。
