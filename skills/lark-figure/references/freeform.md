# 手写 SVG 通道（标准图型覆盖不到或需要专属视觉隐喻时）

先判断场景：
- **常规工程图 / 批量系列配图**：优先用 14 种标准图型或 `stack`，自动排版更稳、全系列风格一致。
- **专属视觉隐喻 / 门面主线图**（如天平、漏斗、解剖切面、按流量缩放线宽的切流图、同心圆、气泡时间线）：直接走本手写通道，把构图与视觉隐喻交给模型，只用 `--profile render` 守住飞书画板的物理安全网。

## 两档门禁

| 档位 | 命令 | 校验范围 | 什么时候用 |
|---|---|---|---|
| **自由创作档（默认推荐）** | `figure.py lint my.svg --profile render --render`<br>`figure.py put TOKEN my.svg --profile render --yes` | 只查飞书物理/可读性红线（`RENDER_CODES`：合法 XML + viewBox、禁不支持标签、禁 skew/matrix、禁 `&lt;`、浅底深字、字号 ≥ 12、不出画布、不压字、不出框、线不穿字）+ `whiteboard-cli --check` + PNG 预览 | 门面图、概念隐喻图、自定义色板/构图的单张精品图 |
| **系列对齐档（可选）** | `figure.py lint my.svg --render`<br>`figure.py put TOKEN my.svg --yes` | 全量 house-style lint（加查 `theme.json` 色板、1000/1200/1300 宽、顶部 24–30px 粗体标题、底部 `来源：`、颜色预算） | 这张手写图要混排进一套 `lark-figure` 系列文档里，需要长得像同一套模板 |

## 物理硬规则（两档都必须遵守）

1. 根元素 `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 W H" width="W" height="H">`（有明确 `viewBox`；飞书默认正文宽约 820px，单图建议宽 1000–1300、高不超过 1100，避免缩放后字太小；矩阵/对比列数过多时主动行列转置）。
2. 只用 `rect` / `circle` / `ellipse` / `line` / `polyline` / `polygon` / `path` / `text` / `g`。禁用 `filter`、`linearGradient`、`radialGradient`、`pattern`、`clipPath`、`mask`、`marker`、`image`、`style`、`foreignObject`，不用 `skew` / `matrix` 变换（箭头手画 `<polygon>`）。
3. **浅底深字、版式清爽**：不用白色或极浅文字，也不在深色块上放字（飞书画板导出可能把浅色字染黑）；不加多余嵌套外框、装饰性竖线和杂乱引导线，仅对重点项加粗，背景项用常规字重。
4. 文字一律 `<text>`（不写 `&lt;`，用 `＜` 或「小于」），字号 ≥ 12px；中文宽度按 `taste.md` 第 4 节留余量（常规 1.06em、粗体 1.2em）；图表标签不用黑话和自造压缩缩写，写平实全称。
5. 不压字、不出框、不出画布、连线不穿字。

## 系列对齐档附加要求（仅跑 `--profile full` 时）

- 第一块画布框：`<rect x="0" y="0" width="1200" height="H" rx="16" fill="#FAFBFD" stroke="#DEE0E3"/>`（或对应 `--theme` 的底色与边框）。
- 顶部主标题（y=58，24–30px 粗体）、底部来源（`y=H-24`，12px，以「来源：」开头）；若配合外部图注省略图内标题和来源，可在 `<svg>` 加 `data-chrome="minimal"`。
- 颜色只取当前 theme 的 `families` 和 `neutral`，内容离画布边至少 40px。

## 流程

```bash
# 自由创作档（推荐）
python3 $S/figure.py lint my.svg --profile render --render
# 看生成的 my.png，修到 ok: true 后写入飞书：
python3 $S/figure.py wrap my.svg                         # 新建/插入画板
python3 $S/figure.py put TOKEN my.svg --profile render   # 覆盖已有画板（先 dry-run，再 --yes）
```

## 想让引擎直接支持？

同一类图手写了两次以上，就该在 `scripts/lfig/charts/` 加一个图型：一个模块提供 `DOC`（含完整 example）、`validate(spec)`、`draw(cv, spec, x, y, w)`，在 `charts/__init__.py` 注册，再在 `dev/lark-figure/` 补测试。颜色、字号一律从 `T` 取。
