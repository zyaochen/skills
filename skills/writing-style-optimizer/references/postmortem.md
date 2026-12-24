# Postmortem Playbook (`--genre postmortem`)

Use this playbook for both **general incident postmortems** (事故复盘) and **DR / island-drill postmortems** (容灾演练复盘 / 孤岛演练 / 断网切流复盘). The reader's job is to verify what happened, agree on mechanism-level root causes and detection gaps, claim P0/P1 action items with falsifiable verification criteria, and gate future readiness.

Run `scripts/check_draft.py <draft> --genre postmortem` to verify structural blocks.

## Table of Contents

- [General Postmortem Spine](#general-postmortem-spine)
- [Problem Classification and Required Fields](#problem-classification-and-required-fields)
- [DR and Island-Drill Variant](#dr-and-island-drill-variant)
- [Chart Playbook and Island Data Contract](#chart-playbook-and-island-data-contract)
- [Group-Message Intake and Honesty Guardrails](#group-message-intake-and-honesty-guardrails)
- [Delivery Report Checklist](#delivery-report-checklist)

## General Postmortem Spine

Scale the skeleton to incident severity or drill size — merge empty sections and omit empty specialized subsections rather than padding pages with `TBD`.

1. **TL;DR (Conclusion & Scope)**: one-line verdict, acceptance/severity grade, explicit scope and non-scope (非范围), P0 count and IDs (`R1`, `R2`…), and count of open `TBD` items awaiting review sign-off.
2. **Timeline & Impact**: key timestamps (with timezone), actions taken, observed business/SLI impact, recovery/failback duration, and business-confirmed incident severity (e.g. `P4` / `未达 P4`).
3. **Problem & Root-Cause Analysis**: numbered `R1`, `R2`… grouped by `P0 / P1 / P2`. Start directly with problems — cut meta-intro boilerplate ("本节按优先级列出问题…").
4. **Action Items & Owners**: one table referencing problems by `R<n>` (`问题编号 / 改进项 / Owner / DDL / 验证标准 / 状态`); never copy symptoms or root causes from §3/§5.
5. **Next-Time Gate & Appendix**: falsifiable admission/readiness checks derived from every P0, direct links to raw sources (`[标题](url)`), and a concise glossary for domain terms introduced in the body.

**Postmortem test:** bring the problem list and action table to the review meeting. Every P0/P1 item should let a partner team verify in three minutes: the mechanism-level root cause, why it was not caught earlier, who owns the fix, by when (or explicit `TBD` surfaced in TL;DR), and the checkable state that closes it.

### Analysis and root-cause evidence standards (分析与复盘写法)

- **Phenomenon to mechanism**: open with the concrete problem the user observed, then walk strictly in order — phenomenon → deciding request or code path → user consequence → targeted change. Name the topic, symptom, or verified cause directly in headings.
- **Ground metrics in module and caliber**: for performance, capacity, or count analysis, tie numbers to the concrete module and its load/reuse/eviction behavior, and state denominator, sampling scope, and caliber beside the number.
- **Minimal deciding code evidence**: investigate thoroughly, but put only the few deciding pieces of evidence in the body — cite repo, file path, and the key lines rather than pasting whole implementations, long scripts, or raw error dumps.
- **Measures target verified defects**: align every fix to a verified cause with explicit target object and completion criteria. Separate **application code**, **test tooling**, and **release platform** fixes — never push a defect onto humans with "加强测试".

## Problem Classification and Required Fields

### Numbering and two-scale separation

- Assign problem IDs (`R1`, `R2`…) in discovery order and reuse them unchanged across problem analysis, action table, admission gates, and chart titles. Re-prioritizing moves an item between subsections without renumbering.
- **Never conflate the two grading scales**:
  - **Problem / fix priority (`P0 / P1 / P2`)**: urgency of postmortem remediation.
  - **Business incident severity (`P4 / 未达 P4`, etc.)**: business impact confirmed by the business owner.
  - When both appear in the same document, explain both in one line each in the glossary.

### Default P0 / P1 / P2 criteria

Use the team's existing grading policy if one exists (cite its source in one line at the top of the section); otherwise apply:

- **P0**: under a real failure, causes core unavailability, data loss, inability to roll back, red-line breach, or leaves the drill's core goal unverifiable. Highlight P0 entries with a red callout (`🔴`).
- **P1**: noticeable degradation mitigated by manual intervention, or temporary workaround exists without a long-term fix.
- **P2**: observability, process, or efficiency improvements. Mark `暂定` whenever evidence is incomplete.

### Nine fixed fields for every P0 / P1 problem

Every P0 and P1 item must fill all nine fields (missing items use `TBD（待<角色>确认）`, never fabricated):

| Field | Requirement |
|---|---|
| **现象** | Concrete observation with numbers (e.g. `微服务整体切出 60%，残余 35% 集中在本机房`). |
| **影响** | Quantified or scoped consequence (e.g. `与接入层 92% 形成断层；MQ 几乎 100% 未切空`). |
| **根因** | Mechanism-level cause, not a restatement of symptoms. |
| **为何未提前发现 / 为何演练前没发现** | The monitoring, alerting, or process blind spot (see reverse-check list below). Write `TBD（待 Owner 确认）` if evidence is missing — do not pad with generic "监控不全". |
| **临时处理** | Emergency mitigation executed. Write `无` only when sources explicitly confirm none occurred; unrecorded ≠ none → `TBD（待 Owner 确认）`. |
| **长期修复** | Concrete staged actions (e.g. `T+7 / T+30`). For cross-team infra fixes, split into two stages: **(1) 观测/巡检前置（短期 P0）** + **(2) 机制改造（长期）**. Tag domain-independent issues as `共性能力` so cross-drill reviews do not drop them. |
| **Owner** | `@姓名` or team name; missing → `TBD（待 Owner 确认）`. |
| **DDL** | Concrete date or `T+N`; missing → `TBD（待 Owner 确认）`. |
| **验证标准** | Falsifiable metric or interface state (e.g. `切主后旧主写入成功数为 0`, `微服务切出率 ≥ 90%`, `限流 OpenAPI 上线并在演练触发告警`). Ban slogans (`提升高可用`). |

**P2 simplified fields:** lightweight P2 items may use the compact 3-field form `现象 + 改法 + Owner/DDL` to avoid bloat.

### Reverse-check list for "Why not caught earlier"

Ask each question against the evidence (multiple or zero may apply; do not force-fit):

1. **没监控**: metric was never collected.
2. **监控了没告警**: metric existed without threshold or alert rule.
3. **告警了没人看 / 没定级**: alert drowned in noise or omitted from the drill/on-call view.
4. **两套系统不联动**: layer A shifted or changed state while layer B was never reconciled.
5. **预案有盲区**: domain, service, or dependency was absent from the runbook/inventory.
6. **缺演练前 diff 检查**: no pre-drill comparison gate against the previous run.
7. **数据当天没收齐**: telemetry existed but was not aggregated during the event window.

## DR and Island-Drill Variant

For full DR / network-isolation / failover drills (容灾演练 / 孤岛演练 / 断网切流演练), use the scalable 9-chapter skeleton below. Default title: `<演练名称> 容灾演练复盘（<日期>）`. Lightweight or scoped drills may merge empty chapters and drop empty §6 subsections.

| Chapter | Required content & rules |
|---|---|
| **0. TL;DR** | One-line conclusion, overall verdict, P0 count & IDs (`P0 2 项：R1、R2`), count of open `TBD` items to claim in review. |
| **1. 演练背景与目标** | 1.1 背景、1.2 演练信息（时间/机房/参与方/指挥）、1.3 目标、1.4 **验证范围与明确非范围**（排除项不越界分析）、1.5 量化成功标准（取自演练方案或容灾标准并标出处，禁抄参考示例数字）、1.6 停止/回滚红线。 |
| **2. 演练设计** | 2.1 故障假设、2.2 切流策略（DNS/CDN/LB）、2.3 故障注入策略、2.4 容量准备、2.5 监控与告警、2.6 回滚方案、2.7 风险豁免项（理由 + 后续 DDL）。 |
| **3. 执行时间线** | 时刻 / 动作 / 切出比例 / 观测表 + 切流曲线 `line` 图（仅实际观测；配置比例另图并标注）。 |
| **4. 结果验收** | 逐项给 **目标 / 实际 / 判定 / 来源** 四列（4.1 总体、4.2 切流 `grouped`、4.3 故障注入 `hbar`、4.4 业务影响与故障定级 `P4`、4.5 容量、4.6 恢复/回切）。判定仅限四值：`达标` / `有条件达标（写明条件及证据）` / `未达标` / `证据不足，无法判定`。缺目标值或证据不足时严禁判「有条件达标」。 |
| **5. 问题与根因分析** | `R1`、`R2`… 按 P0/P1/P2 分组；P0/P1 写全 9 字段（P0 用红 callout），P2 可精简。 |
| **6. 专项分析** | 6.1 接入层切流（LB/CDN/端外）、6.2 微服务/异步/MQ 残余与断网孤岛 `stacked` 图、6.3 故障注入有效性、6.4 容量与扩容、6.5 隔离性、6.6 单点与未覆盖风险。 |
| **7. 改进待办与负责人** | 按 P0/P1/P2 列出 `问题编号 / 改进项 / Owner / DDL / 验证标准 / 状态`，与 §5 严格一致且不重抄现象根因。 |
| **8. 下次演练准入标准** | **P0↔§8 强制对账**：§5 中每一个 P0 问题在 §8 至少对应一条可证伪准入条件，格式 `R<n> 关闭：<可证伪条件>`；按需补流程准入（阈值须有出处，否则 `TBD`）。交付前自检 100% P0 覆盖。 |
| **9. 附录** | 9.1 原始数据与文档直链 `[标题](url)`、9.2 业务影响/故障注入清单、9.3 注入集群分布、9.4 **名词速查表**（仅收正文用到的词：LB、DNS、切出率、孤岛、流量暴露量、故障定级 P4 vs 问题优先级 P0–P2）。 |

## Chart Playbook and Island Data Contract

Use charts when data is complete and reveals a gap; place each chart immediately beside its source table. Deduplicate by `(subject + metric + time window + grouping dimension + caliber)` — keep one authoritative chart per analytical angle and reference it from other sections.

| Analytical purpose | Chart type | Data contract & rules |
|---|---|---|
| Traffic-shift rhythm (切流曲线) | `line` | Equal-length timestamps & series; missing points use `null` (never `0`). Plot actual observations only; chart config percentages separately and label `配置比例`. |
| Layered shift rate + target (分层切出率) | `grouped` | Constant target array matching `categories` length, sourced from §1.5; omit target line if §1.5 has no target. |
| **Network-isolation island flow (断网孤岛状态)** | `stacked` | **Strict contract (red line):** same business scope, same time window, same denominator; segments (`已切走到备机房 / 滞留本机房孤岛 / 其他机房残余`) must be mutually exclusive and collectively exhaustive within declared rounding tolerance (e.g. ±1pt). State explicitly that `滞留本机房` = **traffic exposure under the failure hypothesis, NOT actual failure rate** (actual impact depends on retries, fallbacks, and business SLI). If any segment is missing or calibers conflict, **do not infer to force 100%** — omit the chart, keep the table, and record the gap. |
| Unshifted ratio by call type (未切空构成) | `hbar` | Consistent unit (`%` vs count) declared in title/subtitle. |
| Injection counts / composition / coverage | `hbar` | Chart `覆盖率` only when an authoritative same-scope total denominator exists; otherwise chart injection counts or composition share only. |

**Chart tooling & degradation:** when generating native Feishu charts and inserting them into a doc (`lark-cli docs +update --command block_move_after`), verify script availability and write permission first. Never silently fall back to ad-hoc matplotlib or skip without notice — if unavailable or data fails the contract, write `图待生成：<图类型>，数据见上表` below the table and report it in delivery.

## Group-Message Intake and Honesty Guardrails

### Command-group and review-minutes intake

Key timestamps, business P4 confirmations, and emergency mitigations often appear first in drill command chats or review minutes (read via authorized IM / meeting CLI queries).

1. **Verify chat identity** by searching chat name before reading; bound queries by explicit time window and keywords (`切空 / 注入 / 回切 / P4 / 补切 / 回滚`).
2. **Tag every extracted event** with timestamp + timezone, sender (`@姓名`), message link, and event type — strictly separate `计划 / 配置变化 / 实际观测 / 事后更正` (`准备切空`, `已调配置`, and `实际切空` are three distinct events; planned shift % is never actual traffic %).
3. **Map to sections**: shift announcements → §3; injection start/end → §4.3; business owner impact replies → §4.4 (quote original message/timestamp; never declare P4 on a business owner's behalf); ad-hoc fixes → §5 `临时处理`; stop/rollback directives → §1.6.

### Non-negotiable honesty and source guardrails

1. **Read-only on raw sources**: never modify original drill notes or raw documents. Always create a new postmortem document and link back in Appendix. If target folder/wiki or write permission is missing, stop and ask rather than writing elsewhere.
2. **Zero fabrication**: never invent numbers, thresholds, Owners, or DDLs. Mark missing items `TBD（待<角色>确认）` and roll up counts by role in TL;DR and delivery report. Never copy example numbers from references into §4 or §8.
3. **Fact vs inference vs TBD**: attach sources to facts, state basis and uncertainty for inferences, and never equate "unrecorded" with "did not happen". When group broadcasts conflict with logs or sheets, verify time window, caliber, and later corrections first — do not assign a fixed source priority; keep unresolved conflicts side-by-side with `TBD（待演练负责人确认）` and surface them in the delivery report.
4. **Respect access boundaries**: read only authorized chats/meetings; never bypass missing permissions — mark affected fields `TBD` and report exactly which chat/window could not be read. Group messages are internal evidence only and never leave internal docs.
5. **Scope & Feishu boundaries**: keep data fetching, standard lookup, and postmortem synthesis cleanly separated (the postmortem author reconciles calibers before merging). Format owners as `@姓名`, strip jargon (`台帐/抓手/对齐颗粒度`), and follow `references/feishu-rendering.md` when creating Feishu docs (empty-doc create or verbatim XML import via `lark-cli`).

## Delivery Report Checklist

Include these six items when handing off a completed postmortem:

1. **Document link & location** (confirming raw sources were untouched).
2. **Overall verdict** and one-line rationale.
3. **P0 / P1 / P2 counts** and explicit P0 list (`R<n>` + §8 admission coverage status).
4. **`TBD` summary by role** (e.g. Owner N items, Business owner N items) ready for review-meeting claiming.
5. **Charts generated vs omitted** (with data-contract or tooling reason for any omission).
6. **Unresolved data conflicts or missing-permission sources** needing follow-up.
