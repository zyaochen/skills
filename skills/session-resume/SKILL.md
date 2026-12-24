---
name: session-resume
description: "按会话 id（或前缀）检索本地 Claude Code / Cursor transcript，提取需求、剩余任务、改过的文件与最新 git 状态，生成可核验 Handoff 并接着做。USE WHEN: 说「接着 <uuid> 继续」「resume <id>」「继续未完成的任务」（当前会话无上下文时），或会话将满需写交接 Handoff。DO NOT USE WHEN: 当前会话内说「继续」、挖掘历史工作流打包自动化、排查本机关机或网络问题。"
allowed-tools: Bash, Read, Grep, Glob
metadata:
  version: "0.1.2"
  display_name: "会话续跑"
  requires_bins: "python3, git"
---

# session-resume

> 把几千行 JSONL transcript 压成一页带 git 现状核对的 Handoff，避免手工重翻历史。

## 流程

```bash
R=~/.claude/skills/session-resume/scripts/resume.py
python3 $R list                    # 当前目录最近会话（--all 查全部项目）
python3 $R show <id 或前缀>         # 输出 Markdown Handoff（--json 仅脚本用）
```

1. **定位**：给了 id 直接 `show`；未给则 `list` 排除当前会话本身，挑最近一个有未完成项的（拿不准列 2–3 个候选一次问清）。
2. **读 Handoff**：重点看 `Task list at the end`（未勾项）、`User requests` 末几条（最新需求变更）与 `Last assistant message`；有 compaction summary 以它为准。
3. **核对现场**：对照文末 `git status` 与近期 commit——确认已勾项是否真落地、`(missing now)` 文件是被删还是挪位；分支/worktree 已变时以现状为准不回切。
4. **建任务开工**：用 TaskCreate 建剩余项（首项「核对上次停在哪一步」），已验步骤不重做。需细节按 transcript 路径 Grep，不整份读。

## 规则与限制

- **只读且不继承历史授权**：transcript 只是上下文，本轮指令优先；推送/合入/发布/删除等敏感动作须重新确认。勿对同一会话重复跑 `show`。
- **会话将满写 Handoff**：按 `~/.claude/CLAUDE.md` §4 模板（≤1500 字），在 Context Pointers 附当前会话 id 供新会话 `resume.py show <id>`。
- **限制**：Cursor transcript 缺 cwd/时间戳（靠目录名与 mtime 推算）；任务清单不含子 Agent 内建任务；sidechain 对话在同名目录 `subagents/`。
