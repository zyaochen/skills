# 画图规范

系列里所有画板统一成一种样式：浅底圆角画布、左上角加粗主标题、一句副标题、色板内的面板或条形、底部来源小字。样板是 LLM-26 至 39 和 LLM-65 至 68 的画板。`wb_style.py check` 是验收标准，新画板和改过的画板都要过。下面的数值和色值是 config `board` 的默认值，`svg_kit.py`、`wb_style.py` 都从那里读，改样式改 config，不改脚本。

默认 mermaid 渲染出来是黑边框、无主标题、尺寸随内容，和这套样式不一致，不能直接留在发布版里。mermaid 只用来起草结构，发布前按第 3 节重画成 SVG。

## 目录

- [1. 数量和位置](#1-数量和位置)
- [2. 视觉规范](#2-视觉规范)
- [3. 怎么画](#3-怎么画)
- [4. charts.md 的格式](#4-chartsmd-的格式)
- [5. 并行画图](#5-并行画图)

## 1. 数量和位置

- 一篇 7 到 10 张（LLM-17 至 39 是 7 到 15 张，中位 8）。导读里放一张总览，其余放在它解释的那段之后，大约一章一张。
- 每张图只讲一个判断，判断写在主标题上，例如“池子一旦被抽干，p90 从 74 秒涨到 205 秒”，不要只写“沙箱冷启动对比”。
- 图里不写“图 3”这种图题，正文已有上下文。数字必须出自 facts.md，并且和正文一致。

## 2. 视觉规范

### 画布

- 宽 1200，高 480 到 960，常用 560 到 800。数据密集的宽表、长榜单可以超出，`check` 只给 `~SIZE` 提示，预览确认不溢出即可。
- 外框是圆角 16 的矩形，底色 #FAFBFD，描边 #DEE0E3。
- 主标题放在 x=40、y≈58，字号 28（26 到 30），加粗，颜色 #1F2329。标题一行放不下时先缩短文字，再降到 26。
- 副标题在 y≈92，字号 14，颜色 #646A73，一句话说明怎么读这张图，比如“对数横轴，橙色是厂商自报”。
- 来源小字在底部往上 24 的位置，字号 12，颜色 #646A73，以“来源：”开头，写论文名、表号或厂商页面。没有外部来源时写“来源：本文整理”。

### 色板

色板和 `wb_style.py` 的 `FAMILY`、`NEUTRAL` 一致，色板以外的颜色 `check` 报 PALETTE。

| 色系 | 深字（只给文字和细线） | 主色（条形、强调） | 边框 | 浅底 |
|---|---|---|---|---|
| 蓝 | #245BDB | #3370FF | #82A7FC | #E1EAFF / #F0F4FF |
| 绿 | #2EA121 | #34C724 | #8EE085 | #E4FAE1 |
| 橙 | #D46B08 | #FF8800 | #FFBA6B | #FFF1E0 / #FFF5EB |
| 红 | #D83931 | #F54A45 | #F98E8B | #FEF1F1 |
| 紫 | #6425D0 | #7F3BF5 | #AD82F7 | #F2ECFF |

中性色：正文 #1F2329，次要文字 #646A73，连线和箭头 #8F959E，弱分隔 #BBBFC4 / #C9CDD4，边框 #DEE0E3，条形底槽和浅灰面板 #EFF0F1 / #F2F3F5 / #F5F6F7，画布 #FAFBFD，面板白 #FFFFFF。

用色约定：本文主角用蓝，对照组用橙，正向结论用绿，风险和不可用用红，第五类才用紫。基线和背景信息用灰。一张图最多三个色系。

### 字号

主标题 26 到 30 加粗，面板小标题 18 到 20 加粗，正文 14 到 16，注释、轴标签和来源 12 到 13。中文字宽按 1em 估，英文和数字按 0.58em 估，文字框留足宽度。

### 构图

- 面板用浅底加同色系边框，圆角 12。要并列对比时用白底加色边。
- 连线用正交折线 `<polyline>`，箭头用 `<polygon>` 手画三角，不依赖 marker。
- 条形图的条形用主色，后面垫一条 #F2F3F5 的底槽，数值标在条形右端，字号 13，颜色 #646A73。
- 不用深色底配浅色字，渲染器可能把浅色字画成黑色。标签一律浅底深字。

### SVG 限制

- 禁用 `<filter>`、`<radialGradient>`、`<pattern>`、`<clipPath>`、`<mask>`、`<image>`、`<script>`，以及 skew 和 matrix 变换、外部字体。`<linearGradient>` 少用。
- 文字全用 `<text>`。中文书写，技术术语保留英文原文。公式用 Unicode 写（√dₖ、QKᵀ、Σ、≈、×、→），不用 LaTeX。
- 文字里不能出现 `<`，也不能出现 `&lt;`，文档层会把它还原成 `<` 截断 SVG。小于号写全角“＜”或“小于”，`&amp;` 也尽量避免。

## 3. 怎么画

### 用 svg_kit 出图

`scripts/svg_kit.py` 把上面的画布、标题、副标题、来源、面板、箭头和条形封装好了，配色只能从色板里取：

```python
import sys; sys.path.insert(0, '<skill>/scripts')
from svg_kit import Board
b = Board('推理成本拆成三段：预填、解码、排队', '三块各有各的瓶颈，优化手段不能混用', h=560, src='来源：论文名 表 2')
b.panel(40, 130, 340, 180, 'blue', '预填 Prefill', ['算力受限', '长 prompt 时占大头'])
b.arrow([(380, 220), (430, 220)])
b.bars(40, 350, [('预填', 32, 'blue'), ('解码', 51, 'orange')], w=640, label_w=200, unit='%')
open('k1.svg', 'w').write(b.svg())
```

`svg_kit` 没有的图形（矩阵、时间线、分层架构）可以手写 SVG，规范照第 2 节。

### 新文档

- 分段草稿：正文写 `<p>〔图位 K1〕</p>`，charts.md 对应一节可以放 ```svg 代码块（定稿）或 ```mermaid 代码块（草图）。`build_draft.py` 编译时，svg 换成 `<whiteboard type="svg">`，mermaid 换成 `<whiteboard type="mermaid">`。
- doclib 源稿：定稿用 `d.SVG(svg_text)`，草图用 `d.WB(mermaid_src)`。
- 出图后先跑 `python3 $S/wb_style.py lint k*.svg`：借 lark-figure 的 render lint 查字压字、字出框、线穿字、小字，有 E 退出 1。找不到 lark-figure 时退出 2，在 config `paths.lark_figure_scripts` 或环境变量 `LARK_FIGURE_SCRIPTS` 指向它的 `scripts/` 目录。
- 发布后跑 `python3 $S/fetch.py wNN pNN` 和 `python3 $S/wb_style.py check wNN pNN`。报 MERMAID 的画板用 `wb_style.py put TOKEN k1.svg` 原位重画，token 不变，文档块不用动。

### 已发布文档

```bash
python3 $S/wb_style.py check w55 p55           # 逐张报 MERMAID / TITLE / PALETTE / NOSRC / ~SIZE
python3 $S/wb_style.py fix w55 p55 --dry       # 先看会改几处
python3 $S/wb_style.py fix w55 p55             # 颜色收进色板，主标题拉到 28；原 raw 备份在 work/wb/bak/
python3 $S/wb_style.py lint k1.svg            # 重画的 SVG 先过 render lint
python3 $S/wb_style.py put TOKEN k1.svg        # 构图问题（MERMAID、缺标题、缺来源）重画后原位覆盖；有 render lint E 时拒绝，--force 跳过
python3 $S/wb_style.py preview w55 3           # 导出第 3 张预览图，用 Read 看
```

- `fix` 只做无损改动：颜色映射到同色系亮度最近的一档，文字色不会落到浅底档；主标题字号 18 到 25 的拉到 28，放不下时拉到 26。
- 重画时内容照原图的元素和数字，只换样式。原图的数字和正文不一致时，以 facts.md 为准，同时改正文。
- 每次 `put` 或 `fix` 后导出预览看一眼：文字溢出、重叠、截断、连线穿字的，改 SVG 再 put，最多 3 轮。
- `no_edit` 里的文档只查不改。失败写 `work/wb/.STOP`，这时停下报告。

## 4. charts.md 的格式

每个图位一节，按正文阅读顺序排。图位增删或挪位置后跑 `python3 $S/renum_slots.py DIR K` 重排编号。

````markdown
# 图表说明（3 个图位，K1–K3，按正文阅读顺序）

所有数字出自 facts.md 的 VERIFIED 条目，并与正文一致。配色：本文主角蓝，对照组橙，基线灰。

## 〔图位 K1〕图的简称
- 位置：第 1 章 1.3 节，“……”这一段之后
- 图型：流程 / 横向条形 / 分组对比 / 矩阵
- 主标题：一句判断
- 副标题：怎么读这张图
- 内容：每个元素、每个数字、颜色分组
- 来源：论文名 + 表号

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 560">…</svg>
```
````

## 5. 并行画图

多个画图 Agent 并行时，每个 Agent 只处理一个图位或一张画板。

- 已有画板用 `wb_style.py put TOKEN` 原位覆盖，不碰文档块。
- 还是占位段落的图位，先 fetch 文档（`--scope keyword --keyword "〔图位 K1〕"`，带右括号精确匹配），再用 `block_replace` 把它换成 `<whiteboard type="svg">…</whiteboard>`。从返回的 `new_blocks` 拿 token，导出预览检查。结束前再 fetch 一次，确认这个位置只有一张画板。
- 只能替换自己的占位段落，只能删除自己插入的画板。报 block 不存在或 revision 冲突时，重新 fetch 再试。lark-cli 只用 `--as user`。跨账号时在 `lark-cli` 后加任务卡指定的 `--profile`。
- 回报：画板 token、预览图路径、一句话描述图的内容、`wb_style.py check` 的结果。失败时写卡在哪一步，附错误原文。
