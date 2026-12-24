---
name: doc-source-gate
description: "平台无关的文档来源隔离与交付质量门禁（同时支持 Markdown 与飞书 DocxXML）：维护单任务 ref/SOURCES.json 来源白名单（approved/candidate/revoked，支持本地文件/URL/飞书链接与跨任务继承），串联 writing-style-optimizer（主线 --skim、图表对账、受众密度）、ai_tone 去 AI 腔、引用完整性检查与 .docgate_waivers 豁免机制。USE WHEN: 对长文、技术方案、复盘、博客或分享稿做来源隔离与交付前硬门禁。DO NOT USE WHEN: 仅轻量润色几句话、纯画图（用 editorial-figure / sketch-figure）或飞书底层块级写回（组合 lark-doc-publish）。"
allowed-tools: Bash, Read, Write, Edit, Grep, Glob
metadata:
  version: "1.0.0"
  display_name: "文档来源隔离与交付门禁"
  requires_bins: "python3"
  requires_skills: "writing-style-optimizer"
---

# doc-source-gate

> 平台无关的写作交付防线：隔离每篇文档的参照来源（防止历史缓存/未确认搜索结果串台污染正文），并在交付前用一套统一门禁（`writing-style-optimizer` + `ai_tone.py` + `sources.py` + `.docgate_waivers`）验收 Markdown 或 DocxXML 草稿。如需把文档或画板写回飞书，组合调用 `lark-doc-publish`。

## 1. 来源隔离（`ref/SOURCES.json`）

```bash
G=~/.claude/skills/doc-source-gate/scripts

# 注册参照材料（本地 Markdown/文本文件、通用 URL 或飞书 URL）
python3 $G/sources.py add . ./notes.md --origin user --title "基线材料"
python3 $G/sources.py add . <URL> --origin user          # 用户给定 -> approved
python3 $G/sources.py add . <URL> --origin search        # 自搜召回 -> candidate（等用户确认）
python3 $G/sources.py approve . <token>...               # 用户确认后放行
python3 $G/sources.py revoke . <token> --reason "口径过期"  # 永久拉黑（派生任务实时继承）
python3 $G/sources.py inherit . --from <上游任务目录>       # 继承上游 approved 与 revoked
python3 $G/sources.py adopt . draft.md                   # 旧任务补登草稿中已有链接为 candidate
python3 $G/sources.py list . [--paths]                   # 输出交付来源表 / 子 Agent 只读白名单
```

- **派子 Agent 必贴 `sources.py list . --paths`**，明示只读这些文件，不扫目录、不读 `/tmp`。

## 2. 交付质量门禁（支持 `.md` 与 `.xml`）

```bash
python3 $G/doc_gate.py . draft.md --genre share --audience partner --figures fig/ [--baseline snap/orig.md]
python3 $G/doc_gate.py . draft.xml --genre proposal --audience exec --figures fig/ --baseline snap/orig_r1.xml [--quiet-low]
python3 $G/ai_tone.py draft.md                           # 单独跑去 AI 腔扫描
```

- **红即停**：存在未豁免的 `HIGH`/`MED` 退出码为 `1`，禁止交付；与作者刻意选择冲突的条目记入 `<task>/.docgate_waivers`（每行 `正则 | 原因`）并在交付说明中列明。
- **亲读 `--skim`**：门禁输出的主线速读句必须自己通读成短文，确认章节推进成立。
- `.md` 草稿自动跳过飞书 XML 专属格式检查；`.xml` 草稿自动叠加原生 DocxXML 结构与列宽检查。
