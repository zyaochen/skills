---
name: lark-dual-series
description: "飞书双版本系列文档（w 工作内网版 / p 公开对外版）长期增量维护：新建或并入宿主、单源产双版与 LEAK/CROSS 泄露防线、多角色索引（hub/papers/efficiency）同步、块级断点安全推送（.STOP）、跨账号搬运与存量画板归一。USE WHEN: 维护 w/p 双版本系列文档、新增/并入篇目、更新总览与多角色索引、p 版泄露检查、跨账号搬运或批量统一系列画板。DO NOT USE WHEN: 标准单版本整套起稿/重写（改用 lark-series-builder）、单篇独立改写（改用 feishu-doc-rewrite）或仅单独画图。"
metadata:
  version: "1.0.0"
  requires_bins: "python3"
  requires_skills: "editorial-figure"
---

# 飞书双版本系列增量维护（lark-dual-series）

面向长期演进的飞书系列文档：从同一源稿产出 `w`（工作）与 `p`（公开）两版并守住零泄露防线，同步多角色索引并支持块级断点推送与跨租户搬运。标准单版本整套生产请使用 `lark-series-builder`。

## 按阶段懒加载参考

先读 `references/workflow.md`（完整脚本清单与样例索引见 `references/overview.md`）；写稿/调研/画板/总览按需分别读 `references/` 下的 `registry.md`、`research_brief.md`、`write_brief.md`、`chart_brief.md`、`hub_snippets.md`、`task_template.md`。

配置分层：`assets/config.default.json` 为默认值，`$SERIES_HOME/config.json` 深合并覆盖；篇号/token/`roles`/`no_edit`/`pointer_only`/`leak_patterns` 全在 `$SERIES_HOME/registry.json`（不进代码仓）。

```bash
export SERIES_HOME=<series-home-dir>
D=~/.claude/skills/lark-dual-series/scripts
python3 $D/init_home.py
```

## 流程

1. 判断新建 / 并入宿主 / 进论文清单 / 仅出 `w` 案例，**等确认再写**。
2. 写 `facts.md`（`UNVERIFIED` 不进正文），用 `doclib.py`（推荐）或 `new_draft.py` + `build_draft.py` 产 `w_NN.xml` / `p_NN.xml`（内部标 `w_only`），过 `linkcheck.py`、`check.py`（`LEAK/CROSS/DEAD/STALE/UNKNOWN/REPO` 全 0）与 `style_profile.py`。
3. `create.sh` 建档（跨账号 `--profile`）→ `register.py` → `folder_check.py` → `fetch.py` + `stat.py`，同步 `hub`/`papers`/`efficiency` 及 2–6 篇旧文延伸阅读（`blocks.py` + `push.sh`，按 `d_→r_→s_` 推送，见 `.STOP` 即停）。
4. 终检 `check.py`、`stat.py --hub`、`wb_style.py check`；跨账号搬运用 `port_tenant.py` + `verify_port.py`。

## 硬约束

- **身份与漂移**：`lark-cli` 一律 `--as user` 禁 `--as bot`；写前获授权；先 `fetch.py`，见 `.STOP` 即停。
- **隔离与保护**：`p` 版零内部泄露；`w` 引 `w`、`p` 引 `p`；守 `no_edit`/`pointer_only`；替换含 `cite`/`whiteboard` 块保留原 token 与属性。
- **改脚本自测**：跑 `python3 $D/lint_hardcode.py`（期望输出 `hardcode 0`）。
