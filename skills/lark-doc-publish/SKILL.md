---
name: lark-doc-publish
description: "飞书文档与画板统一安全传输层（与 writing-style-optimizer、doc-source-gate、editorial-figure 组合）：建任务快照、线上漂移检查、块级安全写入（禁 overwrite，保留画板/图片/评论）、画板安全覆写与备份回滚（wrap/put/preview/restore）、串行防限流抓取与 PreToolUse 防护 hook。USE WHEN: 改写或发布飞书 docx/wiki 文档、把 SVG 写入飞书画板、批量串行抓飞书文档或回滚文档/画板版本。DO NOT USE WHEN: 纯本地 Markdown 写作/门禁（用 writing-style-optimizer + doc-source-gate）、仅画通用 SVG 图（用 editorial-figure / sketch-figure）、批量系列维护（用 lark-series-builder / lark-dual-series）或只读同事文档。"
allowed-tools: Bash, Read, Write, Edit, Grep, Glob
metadata:
  version: "1.0.0"
  display_name: "飞书文档与画板安全传输"
  requires_bins: "python3, lark-cli"
  requires_skills: "writing-style-optimizer, doc-source-gate"
---

# lark-doc-publish

> 飞书文档与画板的**唯一安全传输与写回协议层**。写作结构走 `writing-style-optimizer`，来源隔离与交付门禁走 `doc-source-gate`，画图走 `editorial-figure`；本 skill 只管飞书侧的快照、漂移检测、块级写回、画板覆写备份与防 `overwrite` hook。脚本细则见 [references/tools.md](references/tools.md)、XML 坑位见 [references/gotchas.md](references/gotchas.md)、画板写入见 [references/whiteboard.md](references/whiteboard.md)。

## 1. 文档安全改写与发布（`$P` = 本 skill `scripts/`，`$G` = `doc-source-gate/scripts/`）

```bash
P=~/.claude/skills/lark-doc-publish/scripts
G=~/.claude/skills/doc-source-gate/scripts

# 整篇改写建任务目录（轻量改可直接 doc_snapshot.py . --doc <URL>）
python3 $P/new_task.py <slug> --doc <飞书 URL> --genre share --audience partner --root <workspace> \
  --ref <参照 URL> --from <workspace>/<上游任务>

# 交付前必过通用门禁（doc-source-gate）
python3 $G/doc_gate.py . draft.xml --genre share --audience partner --figures fig/ --baseline snap/orig_r*.xml

# 写入前查漂移 -> dry-run -> --yes（局部用 doc_patch.py，换骨架用 doc_rebuild.py）
python3 $P/doc_drift.py .
python3 $P/doc_patch.py . draft.xml            # dry-run
python3 $P/doc_patch.py . draft.xml --yes      # 确认后落笔
python3 $P/doc_snapshot.py . --tag final       # 写后 --detail with-ids 回读再跑一次 doc_gate.py
```

## 2. 飞书画板安全写入（`wb_publish.py`）

由 `editorial-figure`（或 `sketch-figure` / 手写 SVG）产出并经本地 `Read` 复核后：

```bash
python3 $P/wb_publish.py wrap out/k1.svg -o out/k1.wb.xml            # 新建画板：包成 <whiteboard type="svg">
python3 $P/wb_publish.py wb-check out/k1.svg -o out/k1.wb.png        # 可选：whiteboard-cli 溢出自检
python3 $P/wb_publish.py put <TOKEN> out/k1.svg                      # 覆写已有画板：默认 dry-run
python3 $P/wb_publish.py put <TOKEN> out/k1.svg --yes                # 自动备份 raw 至 ~/.cache/lark-figure/bak/ 后写入
python3 $P/wb_publish.py preview <TOKEN> -o out/k1.lark.png          # 导出飞书真实渲染图并用 Read 复核
python3 $P/wb_publish.py restore <TOKEN> ~/.cache/lark-figure/bak/<file>.json --yes  # 随时回滚
```

## 3. 批量串行抓取（防 99991400 限流）

```bash
bash $P/fetch_docs.sh <outdir> <url-or-token>...
```

## 硬规矩

1. **写前查漂移，紧挨写入再查一次**：线上作者改动即意图，先吸收进草稿，绝不覆盖不回改。
2. **禁 `overwrite`**（会丢画板、图片和评论；配套 PreToolUse hook `scripts/hooks/guard_lark.py` 强制拦截）。**只改用户自己的文档**，同事文档只读。
3. **画板覆写纪律**：手调过的画板不再覆写；覆写前必 dry-run 并留备份；**覆写后交付时提醒用户刷新页面**。
4. **原生 XML 规范**：新建文档用 `lark-cli docs +create --as user` 或 `--doc-format xml` 原样导入（跳过通用模板）；正文从 `<h2 seq="auto">` 起，表宽 ~820px；写前必核对 [references/gotchas.md](references/gotchas.md)。
5. **交付留痕**：给回滚 revision（`docs +history-revert`）、画板备份路径与链接/画板前后数量对比。
