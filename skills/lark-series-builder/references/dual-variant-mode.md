# 双版本 / 增量同步维护模式（Dual-Variant Mode）

当一套飞书系列文档需要**长期增量演进**，或从同一份源稿产出**双版本**（工作内网版 `w` 与公开对外版 `p`）并同步维护多个索引角色文档（总览 `hub`、参考清单 `papers`、专题全景 `efficiency` 等）时，启用本模式。脚本集中在 `scripts/dual_variant/`，默认配置在 `assets/profiles/dual-variant/`，详细细则与检查表在 `references/dual-variant/`。

## 目录

- [1. 何时选双版本模式](#1-何时选双版本模式)
- [2. 两层数据与环境准备](#2-两层数据与环境准备)
- [3. 新建还是并入宿主](#3-新建还是并入宿主)
- [4. 源稿产出与泄露/引用防线](#4-源稿产出与泄露引用防线)
- [5. 发布、多角色索引同步与安全推送](#5-发布多角色索引同步与安全推送)
- [6. 跨账号搬运与存量画板归一](#6-跨账号搬运与存量画板归一)
- [7. 脚本与参考文件速查](#7-脚本与参考文件速查)
- [8. 给接手 Agent 的提示词](#8-给接手-agent-的提示词)

## 1. 何时选双版本模式

| 需求特征 | 选标准单版本模式（`scripts/*.py`） | 选双版本 / 增量模式（`scripts/dual_variant/`） |
|---|---|---|
| 系列形态 | 从零起稿、整套重写或批量提质 | 长期运营的存量系列，按专题增补或并入 |
| 版本数 | 单版发布 | 同源双版（`w` 工作版 + `p` 公开版，含泄露隔离） |
| 索引角色 | 仅总览 `00` | 多角色索引（`hub` / `papers` / `efficiency`）+ 延伸阅读反链 |
| 写入方式 | 单篇装配后整篇发布（含线上漂移拦截） | 按文字锚点块级增删改（`blocks.py` + `push.sh`） |
| 跨账号 / 画板 | 单账号发布，新图优先 `lark-figure` | 支持 `--profile` 多账号建档、`port_tenant.py` 跨租户搬运、`wb_style.py` 存量画板归一 |

## 2. 两层数据与环境准备

数据与脚本完全分离，代码里不写死前缀、篇号、token 或配色（改完脚本必须跑 `lint_hardcode.py`，输出 `hardcode 0`）：

- **config 层**（与篇号无关）：默认值在 `assets/profiles/dual-variant/config.default.json`；在 `$SERIES_HOME/config.json` 只写需要覆盖的键（按深合并）。换系列时只改 config 与 registry，不改脚本。
- **registry 层**（与篇号有关，**不进代码仓库**）：放在 `$SERIES_HOME/registry.json`，存 `current` / `archived` token、`titles`、`layers`、`next_number`、`roles`（`hub` / `papers` / `efficiency`）、`hub_anchors`、`style`（`baseline_range`、`exemplars`、`exceptions`）、`w_folder`、`no_edit`、`pointer_only`、`leak_patterns`。

```bash
export SERIES_HOME=<series-home-dir>             # 数据目录（环境变量，脚本亦兼容历史环境变量名）
D=~/.claude/skills/lark-series-builder/scripts/dual_variant
python3 $D/init_home.py                          # 初始化 work/fa，校验 registry.json 字段
```

外部工具路径可用环境变量 `LARK_WB_CLI`、`LARK_CLI_BIN`、`LARK_FIGURE_SCRIPTS` 覆盖。最小可运行样例在 `assets/profiles/dual-variant/examples/`（`gen_example.py` 与 `draft_example/`）。

## 3. 新建还是并入宿主

动笔前先收集主题、资料链接、目标读者、是否含内部内容及发起人倾向，按以下规则判断并**等用户确认后再写**：

- 落在已有某篇范围里、预计不足约 0.8 万字或参考文献不足 10 条 → **并入宿主**新开章/节。
- 回答独立读者问题、有独立文献集且塞入旧篇会打乱宿主结构 → **新建**（取 `next_number`）。
- 只有几篇新资料撑不起一章 → 进 `roles.papers`（参考清单文档）新开小节。
- 整篇为内部系统/数据 → 只出 `w` 版，标题末尾加 `internal_case_marker`（默认「内部案例」）；公开主题夹内部段落 → 标 `w_only`，编译时自动从 `p` 版剔除。

完整判断表、淘汰与顺移改号步骤见 `references/dual-variant/workflow.md` 和 `references/dual-variant/registry.md`。

## 4. 源稿产出与泄露/引用防线

两条源稿通道产出相同的 `work/<W>_NN.xml`、`work/<P>_NN.xml` 和 `work/meta_NN.json`：

- **单 Agent 贯通直写（推荐）**：写 `work/genNN.py` 调用 `doclib.py`（`Doc`、`C(num)`、`repo_ref()`、`w_only=True`）。
- **分段并行草稿**：`new_draft.py NUM '主题：副标题' --layer 层级` 起 `facts.md` / `refs.py` / `s00..sNN.xml` / `charts.md`，完成后用 `build_draft.py DIR NUM` 编译；重排图位用 `renum_slots.py DIR K`。

交付前门禁：
1. **链接核验**：`python3 $D/linkcheck.py work/drafts/NN`（检查外链可达并核对 arXiv 标题）。
2. **泄露与引用检查**：`python3 $D/check.py` 必须 `LEAK=0`、`CROSS=0`、`DEAD=0`、`STALE=0`、`UNKNOWN=0`、`REPO=0`（`w` 只引 `w`，`p` 只引 `p`，`p` 版严禁命中 `BASE_LEAK` 或 `registry.leak_patterns`）。
3. **文风与结构**：`check.py --style` 与 `style_profile.py` 剥离代码/表格/公式/画板/cite 后仅扫散文；半角标点（`PUNCT`）、半角直引号（`QUOTE`）与硬结构须清零，词频与统计区间作参照提示，不强迫把通顺中文改拗口。

## 5. 发布、多角色索引同步与安全推送

1. **建档与登记**：
   - `bash $D/create.sh work/w_NN.xml [--profile P] [--folder T]`（`w_*.xml` 默认落 `w_folder`，支持 `--profile` 隔离多账号，禁止 `--as bot`）。
   - `python3 $D/register.py NN --w W_TOKEN --p P_TOKEN --layer 层级` 写入 `registry.json`；`folder_check.py [--fix]` 确认工作版均在 `w_folder`；`docids_check.py` 用于核对旧流水线 `docids.json`。
   - `fetch.py wNN pNN` + `stat.py wNN pNN` 拿到章数/图数/字数，用于更新总览。
2. **多角色索引与旧文档同步**（`w`、`p` 两边各改一遍，细节见 `references/dual-variant/hub_snippets.md`）：
   - `roles.hub`（总览）全部计数与清单/卡片位置、`roles.papers`（论文清单）、相关时的 `roles.efficiency`（全景图）、以及 2–6 篇旧文档的延伸阅读。
   - 严守 `no_edit`（只引不改）与 `pointer_only`（只加延伸阅读指针）保护名单。
   - 完成后跑 `python3 $D/stat.py --hub`（顶部篇数 = 表格行 = 层计数和 = 卡片数，两版均 OK）。
3. **增量块级安全推送**：
   - 先 `fetch.py` 拉最新带 id XML，再用 `blocks.py` 按唯一文字锚点生成片段目录（`d_` 删、`r_` 换、`s_` 插、`a_end` 追加），替换含 `cite`/`whiteboard` 的块时原样保留 token 与属性。
   - `bash $D/push.sh TOKEN DIR` 严格按 `d_ → r_ → s_` 推送，单批不超过 `limits.batch_ops`（默认 8），自动重试并记录 `$SERIES_HOME/work/.push_done/` 支持断点续跑；重试仍失败会在目录旁写 **`.STOP`** 中止整批——看到 `.STOP` 立刻停下排查并重新 `fetch.py`，禁止手工硬推。

## 6. 跨账号搬运与存量画板归一

- **跨账号搬运**：`port_tenant.py` 从源 profile 拉文档，把画板转为 SVG 内联后分块（`limits.port_chunk_bytes`）写入目标 profile；搬完跑 `verify_port.py` 核对正文、画板数与标签分布。
- **存量画板归一**：新图优先用 `lark-figure`；检查存量画板用 `wb_style.py check`（`MERMAID` / `TITLE` / `PALETTE` / `NOSRC` / `SIZE`），批量收色和标题用 `wb_style.py fix`，用 SVG 原位重画用 `wb_style.py put`（自动备份至 `work/wb/bak/` 且先过 `lark-figure` render lint，token 不变），`wb_style.py preview` 导出飞书真实渲染复核。老图轻量生成兼容 `svg_kit.py`。

## 7. 脚本与参考文件速查

| 脚本（`scripts/dual_variant/`） | 用途 |
|---|---|
| `_common.py` | 配置深合并、registry 读写、正则、lark-cli 封装与 shell `get` 接口 |
| `init_home.py` | 初始化 `$SERIES_HOME`，缺省复制模板并校验字段 |
| `new_draft.py` / `build_draft.py` / `renum_slots.py` | 分段草稿起骨架、双版编译、图位重排 |
| `doclib.py` | Python 单源双版构建器（`Doc`、`C()`、`repo_ref()`、`w_only`） |
| `linkcheck.py` | 外链可达性与 arXiv 标题核对 |
| `check.py` / `style_profile.py` | `DEAD`/`STALE`/`UNKNOWN`/`CROSS`/`LEAK`/`REPO` 与基线文风画像 |
| `create.sh` / `register.py` / `folder_check.py` / `docids_check.py` | 建档、登记、文件夹归位与旧表核对 |
| `fetch.py` / `blocks.py` / `push.sh` / `stat.py` | 拉取带 id XML、锚点切块、断点安全推送、总览自洽校验 |
| `port_tenant.py` / `verify_port.py` | 跨租户文档搬运与搬运一致性校验 |
| `wb_style.py` / `svg_kit.py` | 存量画板检查/修复/原位重画/预览与 SVG 构件 |
| `lint_hardcode.py` | 硬编码字面量检查（改动脚本后必须 `hardcode 0`） |

配套细则全部位于 `references/dual-variant/`：`workflow.md`、`registry.md`、`write_brief.md`、`research_brief.md`、`chart_brief.md`、`hub_snippets.md`、`task_template.md`、`style_baseline.json`、`style_exceptions.json`。

## 8. 给接手 Agent 的提示词

```text
使用 lark-series-builder（双版本 / 增量维护模式）。先读 SKILL.md、references/dual-variant-mode.md、references/dual-variant/workflow.md，再读 $SERIES_HOME/registry.json。
本次新增 / 维护内容：
- 主题：[一句话写清这篇要回答读者的什么问题]
- 资料：[论文、博客、报告链接，每条一行]
- 目标读者：[算法 / 推理 / 应用开发 / 平台 / 管理者]
- 是否含内部内容：[否 / 是，具体段落或材料]
- 倾向：[新建 / 并入已有篇 / 交给你判断]
先给我新建或并入的结论和理由，等我确认再写；完成后按 workflow.md 第 7 节跑完检查再回报链接、改动清单与遗留问题。
```
