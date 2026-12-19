# sketch-figure Spec 字段与调参手册

## 目录

- [通用字段](#通用字段)
- [语义色 tone 与迷你图标 icon](#语义色-tone-与迷你图标-icon)
- [七种图型字段说明](#七种图型字段说明)
  - [1. evolution_chain](#1-evolution_chain)
  - [2. spacetime](#2-spacetime)
  - [3. log_tape](#3-log_tape)
  - [4. quorum_ring](#4-quorum_ring)
  - [5. matrix_diff](#5-matrix_diff)
  - [6. decision_tree](#6-decision_tree)
  - [7. state_machine](#7-state_machine)
- [错误码与防重叠调参](#错误码与防重叠调参)

---

## 通用字段

所有图型共享以下顶层字段：

| 字段 | 必填 | 说明 |
|---|---|---|
| `type` | 是 | 7 种图型之一 |
| `title` | 是 | 主标题（判断句，首行自动加荧光笔黄底高亮） |
| `subtitle` | 否 | 一句话读图说明 |
| `badge` | 否 | 右上角手绘角标文字；不写时使用该图型默认中文角标，传 `""` 隐藏 |
| `note` | 否 | 底部灰色注释（自动加 `注：` 前缀与手绘分隔线） |
| `width` | 否 | 画布宽度（默认 1040 px；内容偏宽时可增至 1100–1200） |
| `seed_salt` | 否 | 附加随机盐；微调个别抖动轮廓而不影响其它图 |

---

## 语义色 tone 与迷你图标 icon

- **`tone`（8 种）**：`blue`（主角/默认）、`green`（正向/推荐/安全）、`amber`（过渡/警告/便签）、`red`（瓶颈/冲突/反模式）、`purple`（特殊角色/交集/扩展）、`teal`（并列路线）、`slate`（基线/旧方案）、`ink`（中性墨线）。
- **`icon`（6 种）**：`server`（机箱）、`crown`（主节点皇冠）、`clock`（时钟表盘）、`bolt`（闪电/高速）、`crash`（宕机红叉）、`zzz`（GC/休眠停顿）。

---

## 七种图型字段说明

### 1. evolution_chain

- `steps[]`（必填）：每步对象含 `era`（年代/代际标签）、`title`、以及三段因果说明 `problem`（痛点）、`breakthrough`（破局）、`new_pain`（代价）与 `tone`。`cols` 可指定每行列数（默认最多 3 列，超出会自动折行）。
- `branches[]`（可选）：末尾横向分叉卡片，`{title, detail, tone?}`。
- `sticky_notes[]`（可选）：底部贴胶带倾斜便签，`{title?, text, tone?}`。

### 2. spacetime

- `nodes[]`（必填）：泳道列表 `{id, label, role?, tone?, icon?}`。
- `messages[]`（可选）：跨泳道消息 `{from, to, t1, t2, label?, tone?, dashed?, lost?, style?, mono?}`；`lost: true` 或 `style: "drop"` 会在中途画红叉断线；`dashed: true` 或 `style: "dashed"|"slow"` 画虚线。
- `events[]`（可选）：单泳道事件 `{node, t, t2?, label, tone?, kind?, pos?}`，`kind` 支持 `dot`、`commit`（绿色提交圆点）、`gc_pause`（区间停顿条，配合 `t2` 与 `pos: "above"|"below"`）、`crash`（红叉宕机）。
- `partitions[]`（可选）：网络分区闪电墙 `{t1, t2, between: [nodeA, nodeB], label?}`，也兼容 `after_row: int`。
- `callouts[]`（可选）：漫画对话气泡 `{node?, t?, text, side?: "top"|"bottom", tone?}`，顶底两侧均按实际折行动态算高。
- `lane_height`（可选）：单泳道高度（默认 `92`）。所有分区/消息/事件胶囊统一在最顶层自动避障放置，位移较大时自动补细虚引导线。

### 3. log_tape

- `panels[]`（必填，单帧时也可直接在顶层写 `replicas` + `callout`）：按时间或对比排列的帧 `{label?, replicas[], callout?}`。
- `replicas[]`：每行副本 `{label, role?, icon?, tone?, commit_idx?, entries[]}`；左侧副本列宽按文本长度自动适配（152–256 px）。
- `entries[]`：日志槽位 `{idx, term?, cmd, state?}`，`state` 支持 `normal`、`committed`（绿实框）、`uncommitted`（蓝排线）、`conflict`（红排线虚框）、`ghost`（琥珀排线虚框）、`empty`（灰空槽）；较长槽位文字自动微缩字号防越格。

### 4. quorum_ring

- `mode`（可选）：`"quorum"`（默认，法定人数圈选）、`"ring"`（一致性哈希环，支持 `keys[]`）或 `"gossip"`（集群拓扑）。
- `nodes[]`（必填）：`{id, label, tag?, angle?, r_scale?, x?, y?, tone?, icon?}`。有右侧 `side_notes` 时，节点坐标自动收敛在左 66% 区域内。
- `groups[]`（可选）：用有机凸包样条曲线圈住的节点子集 `{label, members: [id...], tone?}`；2 节点分组自动生成带端帽的饱满胶囊包络，不塌缩成细条。
- `edges[]`（可选）：节点间连线 `{from, to, label?, tone?, dashed?, style?, curve?}`。
- `keys[]`（可选，`ring` 模式专用）：环上数据键标记 `{label, angle, target_node?, tone?}`；指定 `target_node` 时绘制虚线引导箭指向目标节点，标签走顶层防撞放置。
- `side_notes[]`（可选）：右侧便签 `{title?, text, tone?}`。
- `body_height`（可选）：拓扑区高度（默认 `440`，节点或圈选较多时可适当加大）。

### 5. matrix_diff

- `columns[]`（必填）：数据列名数组（不含首列名称列；首列标题用 `name_col_title`，宽度用 `name_col_width`）。
- `rows[]`（必填）：`{name, subtitle?, badge?, tone?, cells: [str...]}`。
- `col_weights[]`（可选）：各数据列相对权重数组。

### 6. decision_tree

- `nodes[]`（必填）：图节点列表 `{id, kind?, label, detail?, tone?}`，`kind` 支持 `question`（手绘菱形判断）、`recommend`（推荐结果卡片，别名 `choice`）、`antipattern`（红色虚线反模式卡片，别名 `anti_pattern`）。
- `edges[]`（必填）：有向连线 `{from, to, label?, tone?}`，引擎自动按 BFS 分层排布，边标签在最顶层避开所有节点框。

### 7. state_machine

- `states[]`（必填）：网格摆放的状态节点 `{id, label, sub?, row, col, tone?, icon?}`。
- `transitions[]`（必填）：状态转换箭头 `{from, to, label?, tone?, dashed?, style?, curve?}`；`from == to` 自动画顶部自环。两节点间画双向弧线时，给往返两条边设**同号** `curve`（如均为 `95`）即可分别向左右鼓出不重叠；胶囊标签在最顶层自动避开所有状态框与图标。
- `guards[]`（可选）：底部绿色约束条目列表（自动折行）；`guards_title` 可覆盖默认标题 `核心不变量（Safety Guards）`。
- `row_height`（可选）：网格行高（默认 `155`）。

---

## 错误码与防重叠调参

| 错误码 | 含义 | 推荐修法 |
|---|---|---|
| `E-CANVAS` | 画布宽高比失衡（过扁或过长） | 精简步骤/帧数，或拆分两张图 |
| `E-CLIP` | 文本超出画布安全边距或父容器 | 缩短标题/标签，或增大 `width` |
| `E-OVERLAP` | 渲染后的 SVG 中存在两段 `<text>` 包围盒相交 | 调整 `spacetime` 时间戳 `t1`/`t2` 错开、增大 `lane_height`，精简过长胶囊/单元格文案，或调整 `quorum_ring` / `state_machine` 的 `curve`、节点 `angle` / `x` / `y` |
| `E-XML` / `E-VIEWBOX` / `E-BG` / `E-UNSAFE` | SVG XML 非法、缺 `viewBox`、缺背景 `<rect>` 或含 `<foreignObject>`/`<script>` | 只通过 `sketch.py build` 生成，不要手工掺入 HTML 节点 |
