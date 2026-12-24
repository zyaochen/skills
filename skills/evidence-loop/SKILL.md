---
name: evidence-loop
description: 带机械裁判的自主工程循环：在明确边界内自主迭代并由脚本校验约定，经人批准后合入。覆盖修 bug 回归保护（bugfix）、按蓝图实现（development）、指标优化（optimization）、带出处调研（research）、可验收文档（document）与跨会话计划（plan），可叠加 TLA+/TLC 形式化验证。用于“自主推进并保证不弄坏别的 / 压到目标线 / 调研给出处 / 拆跨会话计划”等长程任务。不用于小改动、标准不清或需改测试/基准本身的任务。
license: Apache-2.0
compatibility: 需要 git 2.20+ 与 Python 3.8+（仅标准库）；叠加形式化验证时另需 Java 11+（没有可用 evloop_tlc.py fetch --jre 自动下载）。可在任何能执行 shell 命令的智能体中使用。
metadata:
  version: "1.6.3"
  language: zh-CN
---

# evidence-loop：澄清 → 循环 → 交付

用「裁判按约定判定做完」取代「模型自称做完」：你负责读代码、定契约与设计尝试；`scripts/evloop.py` 机械检查越界、冻结路径、命令退出码、分数与预算，结果落盘可复查。

## 0. 选场景（不用于一次性小改动、标准不清或需改测试本身；多目标拆多任务）

| 目标 | 场景 | 完成定义 | 澄清细则（按需读） |
|---|---|---|---|
| 修错且保回归 | `bugfix` | 复现测试转绿且 `verify` 证实基线源码上仍失败 | [references/clarify-bugfix.md](references/clarify-bugfix.md) |
| 按蓝图新增/重构 | `development` | 蓝图元素全认领、回归绿、竣工图一致 | [references/clarify-development.md](references/clarify-development.md) |
| 压指标到目标线 | `optimization` | 越过目标线（未设线则看预算）；耗尽如实交付 | [references/clarify-optimization.md](references/clarify-optimization.md) |
| 调研 / 文档 | `research` / `document` | 硬检查通过、论断逐字对上快照 / 章节与 doctest 全过 | [references/clarify-research.md](references/clarify-research.md) |
| 跨会话大需求 | `plan` | 多步排期与会话协议 | [references/plan.md](references/plan.md) |

涉及共享状态、重试/超时、崩溃恢复或租约时，可在前三个场景叠加形式化设计验证：[references/clarify-formal.md](references/clarify-formal.md)。

## 1. 标准流程

默认带 `--brief` 单行 JSON 输出以省 token：`J="python3 <skill>/scripts/evloop.py --brief --home $PWD/.evloop/runs/<task>"`（`$PWD` 为工作克隆根目录）。

**澄清**（先读 [references/clarify.md](references/clarify.md) + 对应场景细则）：读代码并跑基线命令 → 一次性呈交完整契约草案（场景、可编辑/冻结路径、命令原文、基线、目标预算、风险）→ 等人批准后才 `init` 与 `doctor`：

```bash
$J init --scenario bugfix --editable src/billing --frozen tests/billing --test-cmd "python3 -m pytest -q tests/billing"
$J doctor
```

**循环**（先读 [references/loop.md](references/loop.md)）：建独立 worktree → `start` 自检 → worktree 内探索调试、提交单 commit → `attempt` 裁决，重复直到 `$J status` 的 `decision` 变为 `handoff`（优化达标后是否再用余量试新 `--route` 按收益自定；无需每轮固定话术汇报）：

```bash
git worktree add -b evloop/<task> ../<repo>-evloop-<task> HEAD
$J start --worktree ../<repo>-evloop-<task>
git -C ../<repo>-evloop-<task> commit -am "一句话说明"
$J attempt --note "改了什么、为什么"     # 优化加 --route <标签>；开发加 --elements <元素>
```

**交付**（先读 [references/handoff.md](references/handoff.md) 与 [references/visualization.md](references/visualization.md)）：跑 `$J verify` → 写 `review.md` → 跑 `$J report` → 呈交 `handoff.html` 并**停下等人批准** → 批准后 `$J approve --note "<原话>"`、普通合并回 `branch_from` 并清 worktree 与分支。

**会话中断 / 压缩续跑**：先跑 `$J resume` 按 `next` 继续，不凭记忆。

## 2. 退出码与裁决

- `0` 接受/通过（成新最优）｜`1` `failing`/`checkpoint`（保留继续改）或 `rejected`（已回滚，换思路）｜`2` `invalid`（已回滚，按 stderr 修越界/冻结/预检错）｜`3` `precondition`（未改动，按 stderr 修状态重跑）。
- 只看退出码与 JSON（`status` 为 `handoff` 才交付）；错误 stderr 前缀 `evloop: <precondition|invalid|rejected>:`；`attempt --tail N` 控制日志尾行数。

## 3. 红线

1. **不改判定依据**：绝不手改冻结路径、`contract.json`、`attempts.jsonl`；改契约须重澄清获批后 `init --renew`。
2. **不绕过裁判**：候选改动必须经 `attempt` + `verify` 裁决；不在未裁决时合并或宣称完成。
3. **不替人批准**：仅在人明确批准后跑 `approve --note "<原话>"`，批准前不合并、不删 worktree。
4. **不为做完放宽约定**：卡住或预算耗尽如实交付，未验证写进未验证，未达标写「未达成」。
5. **不在循环 worktree 下写 `.evloop/`**：运行目录放在工作克隆根目录。

## 4. 命令与参考索引（按需读取）

核心命令：`init`、`start`、`smoke`、`attempt`、`status`、`resume`、`verify`、`report`、`approve`、`source`、`relocate`、`doctor`、`plan`（全局 `--brief`、`--home`、`--version`）。参数与报错对照见 [references/cli.md](references/cli.md)。

- 澄清与循环：[references/clarify.md](references/clarify.md) · [references/clarify-bugfix.md](references/clarify-bugfix.md) · [references/clarify-development.md](references/clarify-development.md) · [references/clarify-optimization.md](references/clarify-optimization.md) · [references/clarify-research.md](references/clarify-research.md) · [references/clarify-formal.md](references/clarify-formal.md) · [references/plan.md](references/plan.md) · [references/loop.md](references/loop.md)
- 交付与治理：[references/verification.md](references/verification.md) · [references/visualization.md](references/visualization.md) · [references/handoff.md](references/handoff.md) · [references/constitution.md](references/constitution.md)
- 跨端与维护者：[references/portability.md](references/portability.md) · [references/evals.md](references/evals.md) · [references/internals.md](references/internals.md)
- 资产与预览：[assets/blueprint.json](assets/blueprint.json)、[assets/constitution.json](assets/constitution.json)、[assets/AGENTS.md](assets/AGENTS.md)、[assets/openai.yaml](assets/openai.yaml)；单独渲染：`python3 <skill>/scripts/evloop_render.py FILE.json`。
