---
name: feishu-doc-rewrite
description: "在线改写一篇已有的飞书文档（或从零写一篇新文档）时的写入与交付工具链：一篇文档一个任务目录，开工先抓快照，参照文档登记在任务自己的来源清单里（搜索结果要用户确认才能引用），写入前查作者有没有在线上改过，块级写入（不用 overwrite，保留画板、图片和评论），交付前过门禁（check_draft + AI 腔检查 + XML 结构检查 + 引用来源检查），给出回滚点。配 PreToolUse hook 拦截 overwrite、zsh 不拆分的 $VAR 和把文档抓进 /tmp。USE WHEN: 用户给一个飞书 docx / wiki 链接要求「优化这篇文档」「改成对外分享稿」「按群消息继续更新文档」「强化主线和文风」「配图配色优化下」，或新写一篇要发到飞书的长文、方案、复盘。DO NOT USE WHEN: 仅只读浏览或摘要文档、试图直接修改同事的文档（只读，分析写在对话里或用户自己的文档）、批量维护一整套飞书系列文档、仅单独画一张配图。"
allowed-tools: Bash, Read, Write, Edit, Grep, Glob
metadata:
  version: "0.3.0"
  display_name: "飞书文档改写"
  requires_bins: "python3, lark-cli"
  requires_skills: "writing-style-optimizer"
---

# feishu-doc-rewrite

> 专注于单篇飞书文档的安全改写与交付防线：保留作者线上改动、保护画板与评论、隔离参照来源、交付前跑齐文风/结构/来源门禁（门禁脚本依赖 `writing-style-optimizer` 的 `check_draft.py`），并输出可回滚凭证。

## 准备（按改动体量分两条路径）

- **轻量局部修改（小改润色、补一两段、单张画板更新）**：不必建完整任务目录或写 `build_*.py`；直接 `doc_snapshot.py . --doc <URL>` 留基线快照 → 基于带 id 快照微调局部 XML → `doc_drift.py` 查漂移 → `doc_patch.py`（dry-run → `--yes`）块级写入并记录回滚 revision。
- **整篇改写 / 对外分享稿 / 多轮迭代**：用 `new_task.py` 建独立任务目录：

```bash
T=~/.claude/skills/feishu-doc-rewrite/scripts
python3 $T/new_task.py <slug> --doc <飞书 URL> --genre share --audience partner --root <work-dir> \
  --ref <用户给的参照 URL> --ref <...> --from <work-dir>/<上游任务>
# --genre: long-form | proposal | postmortem | share | briefing | sop | readme
# --audience: exec | partner（默认）| expert（写入 .docstate.json 并透传给 check_draft）
# --ref 可重复，只放用户给的；--from 用于从另一篇派生（精简版、对外版）；两者都可省
```

生成 `<root>/<slug>/`：`TASK.md`（逐项勾选的清单，命令已填好路径）、`.docstate.json`（漂移基线）、`ref/SOURCES.json`（来源清单）、`snap/ ref/ fig/out/ preview/`，并抓一份原文快照。已有目录补基线用 `python3 $T/doc_snapshot.py . --doc <URL>`；补来源清单用 `python3 $T/sources.py adopt . draft.xml`，再逐篇问用户。

**hook**（一次性）：在工作目录的 `.claude/settings.json` 里登记，拦截 `docs +update --command overwrite`、带多个 flag 的未加引号 `$VAR`，以及把 `docs +fetch / +search` 的输出写进 `/tmp`：

```json
{"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command",
  "command": "python3 ~/.claude/skills/feishu-doc-rewrite/scripts/hooks/guard_lark.py"}]}]}}
```

## 流程

| 阶段 | 做什么 | 命令 / 产物 |
|---|---|---|
| 读懂 | 读原文，写下目标受众（`exec`/`partner`/`expert`/混合分层）、共享语境与术语边界、读者要做的决定、一句话主张，以及动笔前「舍弃清单（Cut List）」；记下原文的链接、画板、图片数 | `snap/orig_r*.xml` |
| 参照 | 用户给的参照用 `sources.py add` 登记并抓进 `ref/`；自己搜到的用 `--origin search` 登记，进 `ref/candidates/` 等用户点头。在 `ref/NOTES.md` 写要借的叙事、结构、文风（各不超过 3 条，带原文例句）；对照参照方案优化我方文档时，补两栏差集对账（参照补齐的我方盲区 + 我方需保留、不向参照退化的长板） | `sources.py add . <url> [--origin search]` → `approve` / `revoke` |
| 骨架 | 按目标体裁搭好主线骨架（门禁依赖 `writing-style-optimizer` 的 `check_draft.py`）；章标题写成判断句；规划每章配图 | `TASK.md` §1 |
| 草稿 | 用 `build_*.py` 生成 `draft.xml`，可重跑。作者改了线上就改脚本重新生成，不手改线上大段 | `draft.xml` |
| 配图 | 生成 SVG 与本地 PNG 预览并 Read 复核；图里每个数字正文里都有 | `fig/*.json`、`fig/out/` |
| 门禁 | 必须 PASS，亲自读 skim 主线句并按目标受众做读者删减自检（Reader Cut Test） | `python3 $T/doc_gate.py . draft.xml --genre <g> [--audience <a_tier>] --figures fig/ --baseline snap/orig_r*.xml` |
| 写入 | 先查漂移，再 dry-run，再 `--yes`。润色、加图用块级的 `doc_patch.py`；整篇换骨架才用 `doc_rebuild.py` | `doc_drift.py .` → `doc_patch.py . draft.xml` → `--yes` |
| 画板 | 覆盖已有画板（先 dry-run 备份再写入，写后导出飞书渲染图 Read 复核；**覆写后提醒用户刷新页面**；用户已手动调好的画板不再覆写） | `lark-cli whiteboard +update` / 画板写入工具 |
| 复核 | 写入后统一用 `--detail with-ids` 回读全文再跑门禁：核对 `seq="auto"` 且无双编号、表格 `width` 合理、`@文档`/`@人`/`<task/>` 挂载正常、无 `&lt;br/&gt;`、链接与画板数不少于原文 | `doc_snapshot.py . --tag final` → `doc_gate.py` |

脚本参数和退出码见 [references/tools.md](references/tools.md)。

### 来源清单

`ref/SOURCES.json` 记录这篇文档能引用哪些文档，每篇带 `origin`（user 用户给的 / search 搜索召回 / derived 上游任务继承）和 `status`（approved / candidate / revoked）。

- 只有 `approved` 的能进草稿。`doc_gate` 抽出草稿里所有飞书链接和 `<cite type="doc">`：没登记、还是 candidate 的报 MED，撤销过的（本任务或任何上游任务）报 HIGH。
- 搜索召回的文档要用，交付前一次性列给用户确认，再 `approve`；用户说不用就 `revoke --reason`，以后再出现门禁直接红。
- 派生任务用 `new_task.py --from` 或 `sources.py inherit . --from <上游>`：只继承 approved，candidate 不带过来。上游后来撤销的来源，下游门禁实时变红，不用重跑 inherit。
- 草稿里的 Case 编号（`#40`）要能在 approved 参照或原文快照里找到，找不到报 LOW。

**派子 Agent 时**，任务书里写死读取范围，并把 `sources.py list . --paths` 的输出贴进去：

```
只读下面这些参照文件，不扫目录、不读 /tmp、不自己搜索飞书：
<sources.py list . --paths 的输出>
需要别的资料就停下来报告，不要自己找。
```

## 硬规矩

1. **写之前查漂移，紧挨着写入再查一次。** `doc_drift.py` 非 0 就先把作者的改动并进草稿。作者的改动就是意图，不覆盖、不改回去。
2. **不用 `overwrite`。** 它会丢画板、图片和评论。
3. **门禁红就是红。** `doc_gate.py` 非 0 不交付。和作者刻意选择冲突的条目写进 `.docgate_waivers`（`正则 | 原因`），并在交付说明里列出。
4. **作者删掉的不加回来**，包括诚实清单、修订记录、延伸参考；被删的参考文档正文也不再引用；线上的删除线内容和未解决评论先和用户确认再写入正文结论。
5. **数字有出处。** 原文和数据里没有的数字不补，类比用的数字也不能从别的文档借；推断写明是推断。正文只呈最终结果与当前阶段状态，不写调试过程和失误流水账。门禁不查事实，数字要回到 `ref/` 里的原文核对。
6. **引用的文档在正文首次提到处内联链接**（优先 `<cite type="doc" doc-id="..."/>`，知识库加 `file-type="wiki"`；父文档已挂载子文档目录时，主/子文档末尾不重复列“关联文档”），只在文末列出算没链接；任务挂 `<task task-id="..."/>`，提到协作人用 `<cite type="user" user-id="ou_xxx"/>`。
7. **只改用户自己的文档。** 同事的文档只读，分析写在对话里或用户自己的文档里。
8. **写操作留痕与回读。** 写入后统一用 `--detail with-ids` 回读全文自检；覆写画板后提醒用户刷新飞书页面，用户手调过的画板不再覆写；交付时给出回滚 revision 和画板备份路径。
9. **只引用来源清单里 approved 的文档。** 搜索召回的、别的任务缓存里的、上游草稿里带过来的，都要先过用户这一关。文档抓取只落在任务目录里，不用 `/tmp` 做跨任务缓存，hook 会拦。
10. **新建文档原样导入 XML，遵守飞书原生结构。** 从零写新文档时，直接用 `lark-cli docs +create --as user --title "..."` 建空文档或 `--doc-format xml` 原样导入已过门禁的 `draft.xml`，正文从 `<h2 seq="auto">` 起（不叠手写编号、不把 `<li>` 放进标题）、表格按 ~820px 正文宽分配列宽、克制行内 `<code>`，避免被通用排版模板二次改写骨架与块结构。

写入前把 [references/gotchas.md](references/gotchas.md) 对一遍：块级替换的标签、代码块格式、cite 标题、新建文档的格式降级都在里面。

## 交付说明

```
改了什么：结构层面 3–5 条
门禁：doc_gate 结果 + skim 主线句原文
豁免：每条 waiver 及原因
来源：sources.py list . 的表格（搜索召回、上游继承的要单独点出来）
没核实的：……
线上：revision <n>，链接 x→y，画板 x→y（用了 doc_rebuild 的，提醒块级评论已丢）
回滚：docs +history-revert 到 r<n>；画板备份 <path>
```

## 已知限制

- 结构与渲染缺陷（`<pre>` 缺 `<code>`、字面 `&lt;br/&gt;`、`seq="auto"` 叠加手写双编号、标题内嵌 `<li>`）、来源清单、缺失超链接与漂移检查为硬门禁（`HIGH`/`MED`）；`ai_tone.py` 修辞计数、正文 `<h1>`、缺 `seq="auto"`、行内 `<code>` 滥用、820px 列宽建议、纯文本 `@人`/任务号均为 `LOW` 提示，不卡死合理特例。
- 其余脚本细节与边界（纯文本漂移、顶层资源搬运、Case 编号范围等）见 [references/tools.md](references/tools.md)。

## 随包脚本与模板

- 任务初始化与模板：`scripts/new_task.py`、`assets/TASK.md`
- 飞书读写共享层与快照/漂移：`scripts/lark.py`、`scripts/doc_snapshot.py`、`scripts/doc_drift.py`
- 块级写入与整篇重构：`scripts/doc_patch.py`、`scripts/doc_rebuild.py`
- 来源清单、门禁与护栏：`scripts/sources.py`、`scripts/doc_gate.py`、`scripts/ai_tone.py`、`scripts/hooks/guard_lark.py`
