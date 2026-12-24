---
name: sketch-figure
description: "生成 Excalidraw / 手账涂鸦风纯原生 SVG 配图（零依赖标准库、深浅色通吃、自带几何防重叠 linter 与 Chrome 2x PNG 预览），支持演进链、时序、日志纸带、环形拓扑、对照矩阵、决策树与状态机 7 种图型。USE WHEN: 需要手绘风/Excalidraw/涂鸦风技术配图，或为博客、电子书、GitHub README、MkDocs 画纯 SVG 图。DO NOT USE WHEN: 需要规整的飞书官方蓝白编辑部风格图表并直接写入飞书画板。"
license: Apache-2.0
compatibility: "Python 3.10+（仅标准库）。--preview 导出 2x PNG 需要本机已安装 Google Chrome / Chromium。"
allowed-tools: Bash, Read, Write, Edit, Grep, Glob
metadata:
  version: "0.2.0"
  display_name: "手绘风纯 SVG 配图引擎"
  requires_bins: "python3"
---

# sketch-figure：零依赖手绘风纯 SVG 配图引擎

> 面向电子书、博客、GitHub README 与 MkDocs 的 Excalidraw / 手账风配图。模型只写结构化 JSON spec，双笔触抖动、排线阴影、折行与几何校验由确定性标准库引擎完成，产出零 `<foreignObject>` / `<script>` 纯 SVG。`$S` 指本技能 `scripts/` 目录。

## 1. 选图型与工作流

```bash
python3 $S/sketch.py types                                # 查 7 种图型（evolution_chain/spacetime/log_tape/quorum_ring/matrix_diff/decision_tree/state_machine）
python3 $S/sketch.py example evolution_chain > fig.json   # 取可通过样例
python3 $S/sketch.py example evolution_chain --fields     # 查字段说明
python3 $S/sketch.py build fig.json -o out/fig.svg --preview
# 用 Read 打开 out/fig.png 目视复核（无遮挡、判断句一眼可读）
python3 $S/sketch.py batch --figures figures/ --out book/assets/ [--check]
```

## 2. 硬规矩

1. **主标题写判断句**（≤ 26 汉字，荧光笔高亮），不写「XX 架构图 / 概览」。
2. **只改 spec 不手改 SVG**：抖动按 SHA-256 确定性生成，手改 SVG 重建即丢。
3. **必过几何与安全检查**：`build`/`batch`/`lint` 返回非 0（`E-CLIP`/`E-OVERLAP`/`E-CANVAS`/`E-UNSAFE`/`E-XML`）时改 spec 文案、曲率、画布尺寸或拆图，绝不带错交付。
4. **密集图必看 2x PNG**：跑 `--preview` 并 Read 目视复核（尤其 `quorum_ring`/`spacetime`/`state_machine`）。
5. **保持深浅色双通**：保留暖白点阵底 `#FCFBF7` 与 `viewBox`，严禁 `<foreignObject>`、`<script>` 或外链字体。

## 3. 代码与参考

- `scripts/sketch.py`：统一 CLI（`types` / `example` / `build` / `batch` / `lint`）。
- `scripts/sketch_svg.py`：纯标准库手绘 SVG 核心引擎与重叠校验 / Chrome 2x PNG 预览。
- [references/spec.md](references/spec.md)：7 种图型完整字段、8 语义色 `tone`、6 迷你图标与调参手册。
- `examples/*.json`：7 种图型可通过样例。
