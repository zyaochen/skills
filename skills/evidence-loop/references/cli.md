# 命令速查与常见报错处理

日常循环请看 `SKILL.md`，需要查完整参数或排障时查阅本文件。

## 常见报错与处理

| 报错（stderr 关键词） | 原因 | 处理 |
|---|---|---|
| `--home 必须是 <repo>/.evloop/runs/ 下的一个运行目录` | 运行目录用了相对路径或放错了位置 | 用绝对路径 `$PWD/.evloop/runs/<task>`，`$PWD` 是工作克隆根目录 |
| `请在工作克隆里运行 init，而不是在链接工作区里` | 在 `git worktree add` 出来的目录里运行了 `init` | 回到主克隆运行 `init`；worktree 等 `start` 时再绑定 |
| `契约已存在；重新澄清后使用 --renew` | 同名任务已经初始化过 | 想接着做就 `resume`；约定变了，经人批准后 `init --renew` |
| `需要 --frozen` | 修复 / 优化场景没有冻结判定依据 | 把测试或基准目录加入 `--frozen` |
| `约定的测试在未改动的源码上已经通过` | 复现测试没有复现缺陷 | 先写一条在当前代码上失败的测试，经人确认后再 `init` |
| `未改动的对照重跑让分数移动了…没有低于 δ` | 基准噪声比门槛大 | 稳定基准（多次取中位数、固定种子），或和人商量调大 `--delta` / `--delta-pct` |
| `--worktree 就是工作克隆本身` / `契约目录必须在循环工作区之外` | 工作区没有独立出来 | 用 `git worktree add` 在仓库旁边建独立 worktree |
| `循环尚未开始；先运行 start` | 没有运行过 `start` | 运行 `start --worktree ...` |
| `HEAD 已经是最优提交；先把这次尝试提交成 commit` | 改了没提交 | 先在 worktree 里 `git commit`，再 `attempt` |
| `HEAD 不是基于当前最优…的提交` | 在旧的基础上提交了 | `git -C <worktree> reset --hard <best>`，在最优之上重做 |
| `工作区不干净` / `HEAD 不是保留的最优提交` | 有未提交或未裁决的改动 | 提交后 `attempt`，或丢弃；拿不准时先跑 `status` 看 `next` |
| `优化场景需要 --route` | 优化尝试没有命名思路 | 加 `--route <短标签>` |
| `路线…已在当前最优之上被证伪` | 重复了被拒绝的思路 | 换一条路线，或用 `--differs "这次的不同之处"` 说明 |
| `依赖尚未实现` | 认领的元素依赖还没实现的元素 | 先实现依赖，或在本次一并认领 |
| `budget exhausted` / `reserve window reached` | 预算用完了 | 不再尝试：`verify` → `report` → 如实交付 |
| `批准之前…需要一次成功的 verify` / `在最近一次 verify 之后运行 report` | 交付链不完整 | 依次运行 `verify`、`report`，呈交后再等批准 |

其余情况先运行 `doctor`，它一次性报告环境、封存、排除规则、工作区与预算的所有问题，且不修改任何状态。

## 命令速查

| 命令 | 作用 |
|---|---|
| `init` | 记录约定，计算冻结哈希，跑基线（优化场景另跑一次对照），封存契约 |
| `start --worktree PATH` | 绑定循环工作区，开始计时，运行裁判自检 |
| `smoke` | 重新自检：改冻结文件、提交越界文件都必须被拒绝，回滚必须干净 |
| `attempt --note ...` | 裁决当前 HEAD；被拒或无效时回滚。可加 `--route R`、`--elements E...`、`--differs`、`--commit REV`（裁决旁路候选）、`--tokens K`、`--tail N` |
| `status` | 完整状态；`decision` 为 `continue` 或 `handoff`，`stop_reason` 说明原因，`next` 给出下一步 |
| `resume [--last N]` | 接手或上下文压缩后的单行简报 |
| `verify` | 在最优提交上重跑约定命令 |
| `report [--progress] [--open]` | 生成交付包，或生成不影响审批的进度快照 |
| `approve --note ...` | 记录人工批准，绑定最优提交、验证编号和交付包哈希 |
| `source add --url U` / `source list` | 研究 / 文档场景：按内容哈希快照来源，论断只能引用快照 |
| `relocate --repo PATH` | 运行目录随仓库迁移后重新指向新克隆 |
| `doctor` | 只读体检（`--home` 指向计划目录时检查计划） |
| `plan init/add/approve/next/done/fail/assume/prompt/status/report …` | 跨会话计划，见 [plan.md](plan.md) |

全局参数：`--brief`（单行 JSON），`--version`；`--brief` 与 `--home` 写在子命令之前或之后都生效。

## 各场景 `init` 参数

| 场景 | 必填 | 常用可选 |
|---|---|---|
| `bugfix` | `--editable` `--frozen` `--test-cmd` | `--generated` `--fast-cmd` `--max-attempts` |
| `development` | `--editable` `--blueprint` `--asis` `--asbuilt` | `--check-cmd` `--frozen` |
| `optimization` | `--editable` `--frozen` `--test-cmd` `--score-regex` `--direction` `--unit` `--delta`（或 `--delta-pct`）`--budget-minutes`；`--target` 应当给，人明确不设线时可省 | `--reserve-minutes` `--secondary-regex` `--secondary-direction` `--prefer-simpler` |
| `research` / `document` | `--editable` `--draft` `--doc-spec` | `--judge-cmd` `--rubric` `--golden-good` `--golden-bad` `--rubric-threshold` `--rubric-samples` `--allow-local-sources` |
| 叠加形式化验证 | `--formal-spec` `--model-cmd` `--checker-path` `--checker-sha256` | 后三个不要手写：先运行 `python3 <skill>/scripts/evloop_tlc.py fetch --dir <仓库外目录>`（没有 Java 11+ 时加 `--jre`），自检通过后粘贴其输出参数 |

任何场景都可以加成本上限 `--max-attempts` / `--token-budget`（之后每次 `attempt --tokens K` 如实上报用量）。完整测试较慢时，加一个几秒内能跑完的 `--fast-cmd`。
