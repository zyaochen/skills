---
name: evidence-loop
description: 带机械裁判的自主工程循环。当用户要求在明确边界内长时间自主推进、并且结果必须可验证、可复跑、经人批准时使用：修 bug 且不许弄坏别的（bugfix）、按蓝图或架构图实现功能（development）、把某个基准指标压到目标线（optimization）、写带出处的调研（research）或可验收的文档（document）、把大需求拆成跨会话计划（plan）；涉及并发、重试、崩溃恢复、租约的设计可叠加 TLA+/TLC 形式化验证。典型说法："修这个 bug 别弄坏别的"、"按这张架构图实现"、"把 p99 压到 80ms 以内，给你两小时"、"自主跑一晚上"、"调研并给出处"、"写一份使用说明"、"拆成计划每天推进"、"给这个设计做形式化验证"。不要用于：改错别字或一行配置这类小改动、说不清完成标准的任务、需要修改测试或基准本身的任务。Use for long-running, judge-verified, human-approved changes; skip for trivial edits.
license: Apache-2.0
compatibility: 需要 git 2.20+ 与 Python 3.8+（仅标准库）；叠加形式化验证时另需 Java 11+（没有可用 evloop_tlc.py fetch --jre 自动下载）。可在任何能执行 shell 命令的智能体中使用。
metadata:
  version: "1.6.3"
  language: zh-CN
---

# evidence-loop：澄清 → 循环 → 交付

这套流程用"裁判按约定判定做完了"取代"智能体自己说做完了"。

- **你（智能体）负责理解**：读代码，起草约定，设计每一次尝试，解释结果，写评审说明。
- **裁判 `scripts/evloop.py` 负责机械检查**：改动有没有越界，冻结文件有没有被动过，约定命令的退出码与分数，预算是否耗尽，交付包与验证结果是否一致。它不评价代码好坏，判断全部落盘，可以复查。

## 0. 先判断要不要用

| 情况 | 做法 |
|---|---|
| 改错别字、改一行配置、一次性小改动 | **不要用**，直接改 |
| 完成标准说不清，没法写成一条命令 | 先和人把标准谈清楚，谈不清就不要用 |
| 需要改测试、基准或判定脚本本身 | 先单独谈判定依据，不要放进循环里改 |
| 一个请求里有多种目标（例如先修 bug 再提速） | 拆成多个任务，每个一份契约、一个运行目录 |
| 几步、几天、几十个会话的大需求 | 用 `plan`，见 [references/plan.md](references/plan.md) |
| 其余能用命令判定完成的任务 | 用本技能，按下表选场景 |

| 用户的目标 | 场景 | 完成的定义 | 澄清细则 |
|---|---|---|---|
| 某个行为错了，要改对 | `bugfix` | 修复前失败的复现测试现在通过，`verify` 复查它在基线源码上仍然失败 | [references/clarify-bugfix.md](references/clarify-bugfix.md) |
| 新增或重构出一个结构 | `development` | 蓝图每个元素都被认领，回归检查为绿，竣工图与蓝图一致 | [references/clarify-development.md](references/clarify-development.md) |
| 某个指标要变好 | `optimization` | 分数越过目标线（人不设线时只看预算）；预算耗尽也照常如实交付 | [references/clarify-optimization.md](references/clarify-optimization.md) |
| 调研并给出处 | `research` | 硬检查通过，每条论断逐字对得上来源快照，细则评审（如有）达到通过线 | [references/clarify-research.md](references/clarify-research.md) |
| 写使用说明、设计文档 | `document` | 必需章节、篇幅、逐问题验收命令与 doctest 全部通过 | [references/clarify-research.md](references/clarify-research.md) |

改动触及共享状态、重试 / 超时、崩溃恢复或所有权（租约、授权）时，可以在前三个场景上**叠加形式化设计验证**，见 [references/clarify-formal.md](references/clarify-formal.md)。

## 1. 标准流程（照着做）

下面的命令都以 `J="python3 <skill>/scripts/evloop.py --home $PWD/.evloop/runs/<task>"` 开头。`<skill>` 是本技能目录的绝对路径，`$PWD` 是**工作克隆的根目录**，`<task>` 是一个短任务名。

**澄清**（读 [references/clarify.md](references/clarify.md) 和对应场景的细则）

1. 读代码，跑一遍约定命令看基线结果。
2. 把约定草案**一次性**完整呈交给人，包括：场景，可编辑路径，冻结路径，命令原文，基线结果，目标与预算，你看到的风险。
3. 等人"批准"或"修改"。人修改了，就更新草案再呈交；人批准之后才运行 `init`：

```bash
$J init --scenario bugfix --editable src/billing --frozen tests/billing \
  --test-cmd "python3 -m pytest -q tests/billing"
$J doctor                       # 全部通过再继续
```

**循环**（读 [references/loop.md](references/loop.md)）

4. 创建独立的 worktree，然后运行 `start`（它会自检裁判能否识别违规）：

```bash
git worktree add -b evloop/<task> ../<repo>-evloop-<task> HEAD
$J start --worktree ../<repo>-evloop-<task>
```

5. 在 worktree 里完成一轮探索与本地调试后，把候选改动提交为一个 commit，再交给 `attempt` 裁决：

```bash
git -C ../<repo>-evloop-<task> commit -am "一句话说明"
$J attempt --note "改了什么、为什么"      # 优化场景加 --route <思路标签>；开发场景加 --elements <元素>
```

6. 重复第 5 步，直到 `$J status` 的 `decision` 变成 `handoff`（优化场景达标后是否再用剩余预算试另一条 `--route`，由模型根据收益与成本自行判断；不必在每轮 attempt 后强行输出固定话术汇报）。

**交付**（读 [references/handoff.md](references/handoff.md)）

8. 运行 `$J verify`，在保留的最优提交上重跑约定命令。
9. 在运行目录里写 `review.md`（写法见 [references/visualization.md](references/visualization.md)），然后运行 `$J report`。
10. 把 `handoff.html` 呈交给人（能内嵌预览就预览，否则给绝对路径和 `report` 输出里的 `open` 命令），然后**停下来等**。
11. 人明确批准后，运行 `$J approve --note "<评审人的原话>"`，再用普通合并把 `evloop/<task>` 合回 `branch_from`，最后移除 worktree 和循环分支。

**会话中断或上下文被压缩时**：先运行 `$J resume`，按输出里的 `next` 继续，不要凭记忆。

## 2. 读懂裁决

| 退出码 | 含义 | 工作区 | 你接下来做什么 |
|---|---|---|---|
| `0` | 接受 / 通过（`accepted`、`green`） | 成为新的最优 | 汇报，继续下一步，或看 `status` 是否已经 `handoff` |
| `1` | 未完成（`failing`、`checkpoint`） | **保留**为新的最优 | 读 `failure` 与 `tail`，在它之上继续改 |
| `1` | 拒绝（`rejected`） | 已回滚到最优 | 这条思路在当前最优之上已证伪，换一条 |
| `2` | 无效（`invalid`） | 已回滚到最优 | 越界、动了冻结文件、预检失败、编造引用等；看 stderr 的原因，改正后重试 |
| `3` | 前置条件不满足（`precondition`） | **什么都没改** | 按 stderr 的提示修正状态，然后原样重跑 |

- 只看退出码和 JSON 字段，不要凭感觉宣布完成。"测试通过了"不等于完成，`status` 给出 `decision: handoff` 才进入交付。
- 错误打印在 stderr，前缀是 `evloop: <precondition|invalid|rejected>:`。
- 所有命令的输出都是 JSON；加 `--brief` 变成单行（`--brief`、`--home` 写在子命令前后都可以）。失败的尝试带 `failure`（关键行摘要），`attempt --tail N` 控制附带的日志尾部行数。

## 3. 红线（任何情况下都不做）

1. **不改判定依据**：冻结路径（测试、基准、蓝图、文档规格、检查清单）、`contract.json`、`attempts.jsonl` 都不手改。约定确实需要变，就回到澄清，人批准后 `init --renew`。
2. **不绕过裁判**：允许在 worktree 内自由做本地只读探索与临时调试，但任何要保留进入结果的候选改动都必须提交后经 `attempt` + `verify` 裁决；不在未裁决状态直接合并或宣布完成。
3. **不替人批准**：只有人明确说批准之后才运行 `approve`，`--note` 必须记录评审人的原话。批准之前不合并、不删 worktree。
4. **不为"做完"放宽约定**：卡住时如实报告，不缩小范围，不删性质，不降目标。预算耗尽没达标也照常交付，结论写"未达成"。
5. **不在工作区的 `.evloop/` 下写东西**：运行目录在工作克隆里，不在循环工作区里。

## 4. 宣布完成之前自查

- [ ] `status` 的 `decision` 是 `handoff`（不是我自己判断的）。
- [ ] 最近一次 `verify` 通过，并且之后没有新的尝试。
- [ ] `review.md` 写清了做了什么、证据、未验证的部分、风险。
- [ ] `report` 在最近一次 `verify` 之后运行，`handoff.html` 已呈交给人。
- [ ] 结论没有超出证据：没测到的行为写在"未验证"里；未达标就写"未达成"。
- [ ] 还没有人批准时，我停下来等，没有 `approve`、没有合并。

## 5. 命令索引与参考文件（按需读取）

核心命令：`init`、`start`、`smoke`、`attempt`、`status`、`resume`、`verify`、`report`、`approve`、`source`、`relocate`、`doctor`、`plan`（全局支持 `--brief`、`--home`、`--version`）。常见报错对照表与各场景 `init` 参数详见 [references/cli.md](references/cli.md)。

| 什么时候读 | 文件 |
|---|---|
| 命令完整参数与报错排查 | [references/cli.md](references/cli.md) |
| 开始任何任务前的澄清通则 | [references/clarify.md](references/clarify.md) |
| 修复场景：复现测试、影响面 | [references/clarify-bugfix.md](references/clarify-bugfix.md) |
| 开发场景：现状图、蓝图格式、范围 | [references/clarify-development.md](references/clarify-development.md) |
| 优化场景：基准、噪声、δ、预算 | [references/clarify-optimization.md](references/clarify-optimization.md) |
| 研究 / 文档场景：文档规格、论断与来源、细则评审、防注入 | [references/clarify-research.md](references/clarify-research.md) |
| 形式化设计验证：筛选、检查清单、反例分类、证据边界 | [references/clarify-formal.md](references/clarify-formal.md) |
| 跨会话计划：任务清单、会话协议、排期、停止条件 | [references/plan.md](references/plan.md) |
| 进入循环、接手进行中的循环、预算、并行候选 | [references/loop.md](references/loop.md) |
| 判断"证据够不够" | [references/verification.md](references/verification.md) |
| 进度快照与 `review.md` 怎么写 | [references/visualization.md](references/visualization.md) |
| 交付、批准、合并 | [references/handoff.md](references/handoff.md) |
| 项目宪法（跨任务的长期规则） | [references/constitution.md](references/constitution.md) |
| 换智能体 / 换模型使用、无头运行、英文速览 | [references/portability.md](references/portability.md) |
| 评测这套技能本身 | [references/evals.md](references/evals.md) |
| 代码结构与工程加固（维护者用） | [references/internals.md](references/internals.md) |

示例蓝图与宪法见 [assets/blueprint.json](assets/blueprint.json)、[assets/constitution.json](assets/constitution.json)。给只读 `AGENTS.md` 的智能体用的速读规则见 [assets/AGENTS.md](assets/AGENTS.md)，显示名称与默认提示词见 [assets/openai.yaml](assets/openai.yaml)。蓝图、现状图、竣工图可以单独预览：`python3 <skill>/scripts/evloop_render.py FILE.json`。
