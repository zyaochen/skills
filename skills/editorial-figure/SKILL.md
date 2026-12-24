---
name: editorial-figure
description: 把一个判断画成编辑部风格的纯 SVG 技术配图，模型只写 JSON spec，排版配色走线与 lint 全部由脚本确定性计算并导出 PNG 复核。适用于 Markdown、博客、MkDocs 电子书、GitHub README、PPT 与技术文档；如需写入飞书画板则组合 lark-doc-publish。覆盖流程、架构图、时序、闭环、分层、方案对比、柱状、甘特、2×2 矩阵、表格、折线、Roofline、里程碑、拆解树与上下拼图。用户说画图、配图、架构图、流程图、对比图、Roofline、重画旧图或统一图表风格时使用。不用于手绘涂鸦风（走 sketch-figure）、类图或带 alt/loop 的时序图（走 Mermaid）及插画或 UI 原型（走 references/freeform.md）。
license: Apache-2.0
compatibility: Python 3.8+（仅标准库）。本地 PNG 预览需要 Chrome/Chromium 或 rsvg-convert（传 --no-render 可仅出纯 SVG）。
metadata:
  version: "2.0.0"
  language: zh-CN
---

# editorial-figure：内容由你写，好看由脚本保证

本技能将编辑部图表风格（浅底圆角画布、判断句主标题、语义色板、正交箭头、底部来源）固化在 `scripts/figure.py`，完全平台无关，输出确定性纯 SVG 与本地 PNG 预览。你只写 JSON spec 内容，几何与样式由脚本计算。`$S` 指本技能 `scripts/` 目录。

> 若目标平台是飞书画板（`wrap`/`put`/`preview`/`restore`），请在 `build` 产出的 SVG 经 Read 复核通过后，交由 `lark-doc-publish` 的 `scripts/wb_publish.py` 安全写入。

## 1. 先想清楚一句话

每张图只讲一个判断，写入 `title`（≤ 24 汉字，必须是结论句，如“排队占了 60% 的时间”，禁用“XX 流程图/概览”）；`subtitle` 一句说明读法；`source` 标出处（无外部来源写“来源：本文整理”）。说不出判断就先读原文或问用户，绝不补造原文没有的模块或数字。

## 2. 选图型与写 spec

```bash
python3 $S/figure.py types                          # 看全量 15 种图型与参数
python3 $S/figure.py example <type> > k1.json       # 取可通过样例当起点
python3 $S/figure.py example <type> --fields        # 查该图型字段名与上限
```

按“表达的关系”选型，只改内容不改结构（不手写坐标/色值/字号）；几个高频防混点：
- 有分叉/汇合用 `graph`（≤12 节点），纯直线步骤用 `flow`，时间先后调用用 `sequence`，首尾闭环用 `cycle`。
- 多可选方案挑优用 `compare`（最多 1 张 `primary: true`）；纯属性/约束取 min 用 `table` + `highlight_row`。
- 趋势用 `line`，离散版本/事件用 `milestones`，并行时间重叠用 `timeline`，算术强度上限用 `roofline`。
- 图型详表、拼图 `stack`、色系 `tone` 与可选主题 `--theme editorial|ink` 见 [references/spec.md](references/spec.md)。
- 视觉美学与“重画旧图”四步原则见 [references/taste.md](references/taste.md)。

## 3. 编译、自检与本地复核

```bash
python3 $S/figure.py build k1.json -o out/          # 生成 out/k1.svg、k1.png、k1.report.json
python3 $S/figure.py build k1.json -o out/ --no-render  # 仅产纯 SVG 与 lint 报告
python3 $S/figure.py lint custom.svg --profile render   # 手写/自定义色板 SVG 过渲染安全检查
```

- 返回码 `0` 且 `report.json` 中 `lint.ok == true` 后，**必须用 `Read` 看 `out/k1.png`**（检查文字截断、元素重叠、数字与正文一致、视觉焦点是否清晰）。
- 报错码 `1` 读 `errors`/`lint` 提示改 spec 重跑，禁止手工改生成后的 SVG 坐标。
- 完整 lint 规则见 [references/lint.md](references/lint.md)；仅当 15 种标准图型无法表达（概念隐喻、剖面解剖、比例流向、自由信息图）时，才按 [references/freeform.md](references/freeform.md) 手写 SVG 并用 `--profile render` 验收。
