---
name: feishu-doc-rewrite
description: "单篇飞书文档安全改写与交付工具链：建任务快照、隔离参照来源、写前漂移检测、块级写入（禁 overwrite，保留画板/图片/评论）、跑文风/XML/来源门禁并留回滚点。USE WHEN: 用户给飞书 docx/wiki 链接要求优化、改成对外分享稿、按群消息续写、强化主线/文风/配图，或从零写长文/方案/复盘发到飞书。DO NOT USE WHEN: 仅只读浏览/摘要、改同事文档（只读不写）、批量维护系列文档、仅单独画图。"
allowed-tools: Bash, Read, Write, Edit, Grep, Glob
metadata:
  version: "0.3.0"
  display_name: "飞书文档改写"
  requires_bins: "python3, lark-cli"
  requires_skills: "writing-style-optimizer"
---

# feishu-doc-rewrite

> 单篇飞书文档安全改写与交付防线：保留作者线上改动、保护画板与评论、隔离参照来源、过门禁（依赖 `writing-style-optimizer` 的 `check_draft.py`）并给出回滚凭证。脚本完整参数、PreToolUse hook 安装与 `SOURCES.json` 细则见 [references/tools.md](references/tools.md)。

## 准备（按体量分两条路径）

- **轻量局部改（润色/补一两段/单张画板）**：不必建任务目录；直接 `doc_snapshot.py . --doc <URL>` 留基线 → 按 block id 微调 XML → `doc_drift.py` → `doc_patch.py`（dry-run → `--yes`）并记回滚 revision。
- **整篇改写 / 对外分享稿 / 多轮迭代**：用 `new_task.py` 建任务目录（`$T` = 本 skill 的 `scripts/`）：

```bash
T=~/.claude/skills/feishu-doc-rewrite/scripts
python3 $T/new_task.py <slug> --doc <飞书 URL> --genre share --audience partner --root <workspace> \
  --ref <参照 URL> --from <workspace>/<上游任务>
# --genre: long-form|proposal|postmortem|share|briefing|sop|readme; --audience: exec|partner|expert
```

已有目录补基线：`doc_snapshot.py . --doc <URL>`；补来源清单：`sources.py adopt . draft.xml`。

## 流程

| 阶段 | 核心动作 | 命令 / 产物 |
|---|---|---|
| 读懂 | 读原文，定目标受众、读者决定、一句话主张与「舍弃清单（Cut List）」；清点原链接/画板/图片 | `snap/orig_r*.xml` |
| 参照 | 用户给的 `sources.py add`（approved）；自搜加 `--origin search`（candidate 等确认）。`ref/NOTES.md` 记要借的叙事/结构/文风（各 ≤3 条）；对标参照优化时补两栏差集对账 | `sources.py add/approve/revoke` |
| 骨架 | 按体裁搭骨架（配 `writing-style-optimizer`）；章标题为判断句；规划配图 | `TASK.md` §1 |
| 草稿 | `build_*.py` 生成可重跑 `draft.xml`；线上被改时改脚本重生成 | `draft.xml` |
| 配图 | 生成 SVG 与 PNG 并 Read 复核；图内数字正文必有 | `fig/*.json`、`fig/out/` |
| 门禁 | 必 PASS，亲读 `--skim` 主线句并做 Reader Cut Test（迭代可加 `--quiet-low`） | `python3 $T/doc_gate.py . draft.xml --genre <g> [--audience <a>] --figures fig/ --baseline snap/orig_r*.xml` |
| 写入 | 查漂移 → dry-run → `--yes`；局部改用 `doc_patch.py`，换骨架用 `doc_rebuild.py` | `doc_drift.py .` → `doc_patch.py` / `doc_rebuild.py` |
| 画板 | 覆写已有画板（dry-run 备份 → 写入 → 导出渲染图 Read；**覆写后提醒刷新**；手调过的不再覆写） | `lark-cli whiteboard +update` / `lark-figure` |
| 复核 | 写后 `--detail with-ids` 回读全文再跑 `doc_gate.py` 核对 `seq="auto"`、列宽、引用、链接与画板数 | `doc_snapshot.py . --tag final` → `doc_gate.py` |

**派子 Agent**：必须贴 `sources.py list . --paths`，明示「只读这些文件，不扫目录、不读 `/tmp`、不自搜飞书，缺料即停」。

## 硬规矩

1. **写前查漂移，紧挨写入再查一次**：`doc_drift.py` 非 0 先合并作者改动，作者改动即意图，不覆盖不回改。
2. **禁 `overwrite`**（会丢画板、图片和评论；hook 拦截）。**只改用户自己的文档**，同事文档只读。
3. **门禁红即停**：`doc_gate.py` 非 0 不交付；与作者刻意选择冲突项记 `.docgate_waivers`（`正则 | 原因`）并在交付说明列明。
4. **作者删掉的不加回**（诚实清单、修订记录、延伸参考等）；删除线和未解决评论先问用户再落正文。
5. **数字有出处，正文只呈最终结果**：不补无源数字，不借别篇类比数；不写调试流水账；数字回 `ref/` 原文核对。
6. **来源隔离**：仅 `ref/SOURCES.json` 中 `approved` 文档可引用（未知/candidate 报 MED，revoked 报 HIGH）；正文首次提及即内联链接（优先 `<cite type="doc" doc-id="..."/>`，wiki 加 `file-type="wiki"`；父文档已挂目录时不重复列关联文档）；任务用 `<task task-id="..."/>`，人用 `<cite type="user" user-id="ou_xxx"/>`。不往 `/tmp` 缓存抓取结果。
7. **原生 XML 规范**：新建文档用 `lark-cli docs +create --as user` 建空文档或 `--doc-format xml` 原样导入（跳过通用排版模板）；正文从 `<h2 seq="auto">` 起（不叠手写编号、不把 `<li>` 放进标题）、表宽 ~820px、克制行内 `<code>`。
8. **写入前必对 [references/gotchas.md](references/gotchas.md)**；写后回读并留痕（回滚 revision + 画板备份路径）。

## 交付说明模板

```
改了什么：结构层面 3–5 条
门禁：doc_gate 结果 + skim 主线句原文
豁免：每条 waiver 及原因
来源：sources.py list . 表（单标搜索召回/上游继承）
没核实的：……
线上：revision <n>，链接 x→y，画板 x→y（doc_rebuild 提醒评论已丢）
回滚：docs +history-revert 到 r<n>；画板备份 <path>
```
