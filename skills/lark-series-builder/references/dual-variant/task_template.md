# 子 Agent 任务卡模板

主编给每个调研或写作子 Agent 发一张卡。卡里只放这篇特有的信息，通用规则放在 `research_brief.md`、`write_brief.md` 和 `chart_brief.md` 里，一起附上。

```markdown
# 任务：LLM-69 草稿

- DIR = $LLM_SERIES_HOME/work/drafts/69（facts.md 是唯一事实来源）
- 标题：LLM-69｜工程｜主题：副标题（一句判断，约 20 字，不带年份和破折号）
- 层级：工程
- 图：7 到 10 张，前缀 K，共 N 个：〔图位 K1〕…〔图位 KN〕。每个图位在 charts.md 里写一节，用 svg_kit.py 出 SVG 放进 ```svg 代码块，样式照 references/chart_brief.md；赶时间可以先放 mermaid 草图，发布后重画
- 读者：一句话写清是谁、读完要能做什么
- 不要重复：
  - LLM-05 讲通用 Agent 循环与工具设计
  - LLM-19 讲 MCP 与沙箱
  先在 work/fa/w05.xml、w19.xml 里按关键词确认章节号，重复处只写一两句，用 {{C05}}、{{C19}} 指过去。
- 这篇的重点：按顺序列出 10 到 12 个要回答的问题，一个问题一章
- 数字来源：只用 facts.md 里 VERIFIED、PARTIAL 的条目。厂商数字写明厂商口径。
- 不写：facts.md 的 UNVERIFIED 清单（直接略去，不写“未核实”字样）
- 内部内容：无 / 第 X 章 X.X 节用 {{W}}…{{/W}} 包起来，只进 w 版
- 回报（200 字以内）：build_draft.py 的统计行和 style_profile 的 DRIFT/RED 行，章节列表，删掉的 UNVERIFIED 条目，最需要主编复核的几处说法
```

## 拆分建议

| 角色 | 输入 | 产出 |
|---|---|---|
| 调研 Agent | 主题、资料链接、本卡 | facts.md 的若干节 |
| 写作 Agent | facts.md、本卡、write_brief.md | refs.py、s00..sNN.xml、charts.md |
| 画图 Agent（只在用 SVG 时） | 已发布文档 token、charts.md 中的一节、chart_brief.md | 替换一个〔图位〕 |

多个写作 Agent 分章并行时，每人只写自己的 sNN.xml，refs.py 由主编合并，key 冲突时改名。并完跑一次 `renum_slots.py DIR K` 把图位按阅读顺序重排。
