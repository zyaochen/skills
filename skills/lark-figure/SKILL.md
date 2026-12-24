---
name: lark-figure
description: 把一个判断画成编辑部风格的飞书画板配图，模型只写 JSON spec，排版配色走线与 lint 全部由脚本确定性计算并导出渲染图复核。覆盖流程、架构图、时序、闭环、分层、方案对比、柱状、甘特、2×2 矩阵、表格、折线、Roofline、里程碑、拆解树与上下拼图，也用于同风格重画旧图。用户说画图、配图、架构图、流程图、对比图、Roofline、画成飞书画板、重画画板或统一画板风格时使用。不用于类图、思维导图、带 alt/loop 嵌套的时序图（走 Mermaid）及插画或 UI 原型（走 references/freeform.md）。
license: Apache-2.0
compatibility: Python 3.8+（仅标准库）。本地预览和画板自检需要 Node（npx @larksuite/whiteboard-cli）；写入飞书需要 lark-cli 且已 `lark-cli auth login`。
metadata:
  version: "1.6.4"
  language: zh-CN
---

# lark-figure：内容由你写，好看由脚本保证

本技能将编辑部画板风格（浅底圆角画布、判断句主标题、飞书语义色、正交箭头、底部来源）固化在 `scripts/figure.py`。你只写 JSON spec 内容，几何与样式由脚本计算。`$S` 指本技能 `scripts/` 目录。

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
- 需要专属视觉隐喻或标准图型表达受限时，走 `references/freeform.md` 手写 SVG 通道（`--profile render`）。重画旧图原则见 `references/taste.md#8-重画已有的图`。

语义色 `tone`：`base` 灰（默认打底）/ `main` 蓝（主角/推荐）/ `contrast` 橙（对照/备选）/ `good` 绿（正向/达标）/ `risk` 红（瓶颈/风险）/ `extra` 紫（第五类）。同 category 多卡保持同 tone，异 category 才异色；一张图强调不超过 2 处。可选字段：`callout` 与 `footline` 二选一、`legend`、`aspect`（`narrow`/`normal`/`wide`）、`density`（`compact` 仅压 `compare`/`table` 行高）、`title_align`、`frameless`、`chrome: "minimal"`；主题 `--theme default|editorial|ink|<path>`（细则见 `references/taste.md`）。

## 3. 生成并过闸

```bash
python3 $S/figure.py build k1.json -o out/          # 校验 → SVG → lint → whiteboard-cli → PNG → report
```

- 退出码 `0`：**用 Read 打开 `out/k1.png` 复核**主标题判断与版面；逐条读 `notes`（含 `ignored` 说明有字段没画出来）。
- 退出码 `1`：按 `errors` / `lint.findings` / `wb_check` 改 **spec** 重跑（最多 3 轮；严禁手改生成 SVG）。
- 退出码 `2`：Node/npx 缺失时加 `--no-render` 先过 lint 并告知用户。外部 SVG 用 `figure.py lint x.svg --profile render`。

## 4. 放进飞书

一律 `--as user`，写操作前先 dry-run（`put` 不带 `--yes` 即 dry-run）：
- **新插图**：`python3 $S/figure.py wrap out/k1.svg --out out/k1.wb.xml` 生成 `<whiteboard type="svg">…</whiteboard>`（不传 `--out` 则打到 stdout），经 `lark-cli docs +create/+update --doc-format xml` 原样写入。
- **覆写已有画板**：`python3 $S/figure.py put <token> out/k1.svg`（自由图加 `--profile render`）dry-run 后加 `--yes`（自动备份至 `~/.cache/lark-figure/bak/`，回滚用 `restore`）。**覆写后提醒用户刷新飞书页面**；用户已手调过的画板不再覆写。
- **复核**：`python3 $S/figure.py preview <token> -o out/k1.lark.png` 并 Read 确认飞书真实渲染。

交付回报：画板 token / 文档链接、导出图路径、一句话结论、lint 结果（覆写时附刷新提醒）。

## 5. 硬规矩

1. 标题与标签说人话，禁用黑话（契约、夹具、兜底、护栏、门禁、体感、证据窗）和生造缩略词；不加图题“图 3”，不写段落。
2. 数字必须出自材料且与正文一致；无深色底浅色字、渐变、滤镜/阴影、`<marker>` 或外部字体/图片（lint 拦）。
3. 适配飞书 ~820px 正文宽，图高 >1100 或报 `DENSITY` 优先拆图；宽表/多列矩阵主动行列转置；版式清爽，少装饰线框。

## 参考（按需读）

| 文件 | 何时读 |
|---|---|
| [references/taste.md](references/taste.md) | 查排版/配色细则、改 theme 或重画旧图时 |
| [references/spec.md](references/spec.md) | 查 spec 完整字段（或直接跑 `example <type> --fields`） |
| [references/lint.md](references/lint.md) | 查 lint 报错码与改法 |
| [references/freeform.md](references/freeform.md) | 标准图型覆盖不到、手写 SVG 时 |
| [references/publish.md](references/publish.md) | 写入飞书权限/批量替换细节 |
| `examples/*.json` | 各图型可通过样例 |
