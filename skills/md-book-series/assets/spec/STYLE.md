# editorial-figure 配图速查卡（子 Agent 写 figures/NN-slug/KK.json 必读）

运行命令检查和生成配图：
```bash
cd <REPO>
python3 ~/.claude/skills/editorial-figure/scripts/figure.py types
python3 ~/.claude/skills/editorial-figure/scripts/figure.py example <type> --fields
python3 tools/build_figures.py <NN-slug>
```

## 黄金法则

1. **先跑 `example <type> --fields` 看准确字段名**，严格照样例字段写，不要猜字段名（`build_figures.py` 会把 `ignored` 字段和 `E` 级 lint 当作失败拦截）。
2. **`title` 必须是 ≤24 字左右的判断句**（例如 `"重试 3 次让下游负载最多放大到 4 倍"`），不写 `"弃载架构图"` 这种名词标题。
3. **正文引用 `![title](assets/NN-slug/fig-KK.svg)` 的 `alt` 必须与 JSON 里的 `"title"` 完全一致**。
4. **色彩节制与防溢出（SPILL）**：
   - `tone` 只取 `"base"`（默认灰）、`"main"`（蓝，主角/推荐）、`"contrast"`（橙，对照/过渡）、`"good"`（绿，达标/正常）、`"risk"`（红，故障、失稳、越限）、`"extra"`（紫）。
   - 同类并列多卡（`compare`）统一用 `tone: "base"`（最多 1 张推荐卡加 `primary: true, "tone": "main"`），用 `"id": "①"`、`"icon": "✓"/"✗"`、`"verdict"` 区分，避免触发 `TONE-AS-CLASSIFIER` 或 `COLOR-OVERUSE`。
   - 连线（`edges` / `messages`）不要写 `tone` 或 `color`。
   - 节点标题简短（≤8 字），层名 `layers[].name` 简短（≤6–7 字），详细说明放 `sub` / `lines`，避免 `SPILL` 报错。
   - `callout` 和 `footline` 最多二选一。
   - `source` 必填（如 `"来源：Kubernetes Documentation 与本文算例"`）。
5. **数字对账**：图上写的任何数字必须在正文里原样出现。
6. **每篇的图数见 WRITER_BRIEF 第 1 节，图型要丰富**：
   - 分层架构与控制回路分层 → `layers` 或 `table`
   - 控制动作时序、切换与推送过程 → `sequence` 或 `timeline` 或 `milestones`
   - 信号与动作的数据路径 → `graph` 或 `flow`
   - 响应曲线、振荡与时间常数 → `line` 或 `bars`
   - 方案对比 → `compare`（每篇最多 2 张）或 `table`（带 `highlight_row`）
   - 排障分流与状态闭环 → `tree` 或 `matrix` 或 `cycle`
