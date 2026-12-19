---
name: sketch-figure
description: "生成 Excalidraw / 手账涂鸦风的纯原生手绘 SVG 技术配图：零第三方依赖（仅 Python 标准库）、确定性双笔触抖动、斜线排线阴影、暖白点阵纸底（GitHub / MkDocs 深浅色通吃）、倾斜便签、漫画对话气泡与手绘迷你图标；自带防截断/防重叠几何 linter 与 headless Chrome 2x PNG 预览。覆盖 7 种图型：evolution_chain（演进因果链）、spacetime（时序漫话）、log_tape（日志/流水纸带）、quorum_ring（环形拓扑与圈选）、matrix_diff（手账对照矩阵）、decision_tree（选型决策树）、state_machine（状态机涂鸦）。USE WHEN: 用户要求「画一张手绘风图」「Excalidraw 风格配图」「活泼一点的笔记涂鸦图」「给博客/电子书/GitHub README/MkDocs 配手绘 SVG」「把演进链/时序/日志变化/拓扑/状态机画成手绘图」。DO NOT USE WHEN: 需要规整的飞书官方蓝白编辑部风格图表并直接写入飞书画板。"
license: Apache-2.0
compatibility: "Python 3.10+（仅标准库）。--preview 导出 2x PNG 需要本机已安装 Google Chrome / Chromium。"
allowed-tools: Bash, Read, Write, Edit, Grep, Glob
metadata:
  version: "0.2.0"
  display_name: "手绘风纯 SVG 配图引擎"
  requires_bins: "python3"
---

# sketch-figure：零依赖手绘风纯 SVG 配图引擎

> 面向电子书、博客、GitHub README、MkDocs 与技术分享的 Excalidraw / 笔记手账风格配图。模型只写结构化 JSON spec，双笔触抖动、排线阴影、中英文混排折行与防重叠检查全部由确定性 Python 引擎完成，输出 100% 字节可复现、零 `<foreignObject>` / `<script>` 的纯 SVG。

`$S` 指本技能的 `scripts/` 目录。

## 1. 选图型（7 种）

先跑 `python3 $S/sketch.py types` 查看全表，按要表达的关系选型：

| 图型 | 适用场景 | 典型元素 |
|---|---|---|
| `evolution_chain` | 技术演进、旧痛点 → 破局 → 新痛点 → 多路分叉 | 阶梯卡片、痛点红条、底部倾斜便签 |
| `spacetime` | 节点/服务时序交互、分区墙、GC/慢盘停顿与反例 | 泳道、失联闪电墙、对话气泡、`Zzz`/宕机图标 |
| `log_tape` | 多帧展示复制日志、队列槽位、冲突截断与提交推移 | 多帧纸带、状态色块、垂直提交虚线 |
| `quorum_ring` | 法定人数交集、一致性哈希环、集群/Gossip 拓扑 | 环形或散点节点、有机凸包/2 点胶囊圈选、曲线箭头 |
| `matrix_diff` | 3–8 套系统/方案的多维横向对照 | 手账表格、行标签、单元格角标高亮 |
| `decision_tree` | 按关键约束逐层判断并落到推荐路线 | 菱形判断节点、绿/蓝结论卡、底部反模式红框 |
| `state_machine` | 协议/对象状态转换、自环与触发条件 | 网格状态圆角框、带胶囊标签曲线、底部约束盒 |

## 2. 标准工作流

```bash
# 1) 拿一个完整、可通过的样例或字段说明当起点
python3 $S/sketch.py example evolution_chain > fig.json
python3 $S/sketch.py example evolution_chain --fields

# 2) 构建单张图并导出 2x PNG 预览（构建自动运行几何 linter + SVG 安全校验）
python3 $S/sketch.py build fig.json -o out/fig.svg --preview

# 3) 用 Read 打开 out/fig.png 目视复核（文字无遮挡、判断句一眼可读、留白协调）

# 4) 批量构建或 CI 校验整本书/整个项目
python3 $S/sketch.py batch --figures figures/ --out book/assets/
python3 $S/sketch.py batch --figures figures/ --out book/assets/ --check
```

生成的产物为标准纯 SVG（无 `<foreignObject>` / `<script>`），可直接嵌入 Markdown、MkDocs、静态站点，或导入任意支持 SVG 的在线画板。

## 3. 硬规矩

1. **主标题写判断句**：用荧光笔高亮的一句结论（建议 ≤ 26 汉字），不写「XX 架构图 / 概览」。
2. **只改 spec，不手改生成的 SVG**：引擎按 `(seed_key, element_id)` 的 SHA-256 生成确定性抖动，手改 SVG 会在下次 `batch --check` 或重建时丢失。
3. **必过几何与重叠检查**：`build` / `batch` / `lint` 会同时解析最终 SVG 全部 `<text>` 包围盒并检查安全属性；返回非 0（`E-CLIP` / `E-OVERLAP` / `E-CANVAS` / `E-UNSAFE` / `E-XML`）时即改 spec 文案长度、曲率 `curve`、画布 `width` / `body_height` 或拆分内容，绝不带错交付。
4. **关键图必看 2x PNG**：跑 `--preview` 并用 `Read` 目视检查，尤其对节点密集的 `quorum_ring`、`spacetime` 与 `state_machine`。
5. **保持深浅色双通**：始终保留暖白点阵纸底 `#FCFBF7` 与显式 `viewBox`，严禁塞入 `<foreignObject>`、`<script>` 或外部字体外链。

## 4. 代码与参考

- `scripts/sketch.py`：面向单图、批量与 CI 的统一 CLI（`types` / `example` / `build` / `batch` / `lint`）。
- `scripts/sketch_svg.py`：纯标准库手绘 SVG 核心引擎（原语、CJK 避头点折行、7 种布局器、顶层胶囊防撞避障、XML `<text>` 重叠校验与 Chrome 2x PNG 预览）。
- [references/spec.md](references/spec.md)：7 种图型的完整字段说明、8 种语义色 `tone`、6 种手绘迷你图标 `icon` 与防重叠调参手册。
- `examples/*.json`：7 种图型各一份可直接构建的完整样例。
