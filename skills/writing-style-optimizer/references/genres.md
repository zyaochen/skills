# Genre Routing — pick the skeleton before polishing

The six beats are the right spine for an **argumentative piece**. They are the
wrong spine for a decision doc, a status sync, or a 20-section handbook. Forcing
them onto every genre is itself an anti-pattern: 「骨架服务于问题，不能反过来让问题迁就模板。」

Decide the genre from **what the reader must do after reading**, not from the length.

| Genre | Reader's job | Spine | What "first-person instance" becomes |
|---|---|---|---|
| Argumentative essay / blog | Change a belief | Six beats (`six-beats.md`) | A dated, specific scar |
| Decision doc / 方案 / 规划 | Approve, choose, or reject | Conclusion-first (below) | The real case or pilot data that justifies the pick |
| Postmortem / 事故复盘 / 演练复盘 | Verify root causes, claim P0/P1 fixes, gate next readiness | Evidence & accountability (`postmortem.md`) | Observed timestamps, mechanism root cause, and detection gap |
| Status sync / 周报 / 汇报 | Decide or act on the news | Reader-decision (below) | The one incident or metric that changed the plan |
| Long-form research / handbook / 调研 | Build a mental model, then act | Main-thread (`long-form-docs.md`) | A worked example with real numbers |
| Share-out / 分享稿 | Retell the story, then copy one move | Acts in time order (below), on top of the main-thread devices | The decision you took, the alternative you turned down, and what happened |
| Oral briefing / 口头汇报稿 | Decide or grant the ask before the slot ends | One claim → ≤3 points → ask (below) | One number and one example per point |
| SOP / 操作规程 | Execute a step correctly, and know when to stop and escalate | Goals → roles → main loop → exceptions → acceptance (below) | A worked run of the loop with real thresholds |
| README | Decide whether to use it, then run it | What it does → quickstart → capabilities → limits (below) | A copy-paste command with its real output |

Mixed documents are common. Route by the top-level job, then apply the other spines
section by section. For example, a research doc often ends in a decision section.

The six genre spines below are also machine-checked: pass
`check_draft.py --genre proposal|postmortem|share|briefing|sop|readme`. The linter only sees keywords;
each section's **test** is the part you run by hand.

## Table of Contents

- [Conclusion-first (decision docs)](#conclusion-first-decision-docs)
- [Postmortem (事故与演练复盘)](#postmortem-事故与演练复盘)
- [Reader-decision (syncs and reports)](#reader-decision-syncs-and-reports)
- [Share-out (分享稿)](#share-out-分享稿)
- [Oral briefing (口头汇报稿)](#oral-briefing-口头汇报稿)
- [SOP (操作规程)](#sop-操作规程)
- [README](#readme)
- [The author owns the judgment](#the-author-owns-the-judgment)

## Conclusion-first (decision docs)

1. **One sentence each, up front:** the problem, the recommendation, and what you
   want the reader to do. 「先写给需要做决定的人看，再写给需要落地的人看。」
2. Then background → goals **and non-goals** → options with trade-offs, including
   *why the rejected options lost* → plan.
3. Keep **facts, inferences, and wishes** in separate sentences or columns. A
   sentence that mixes a measured number with a hope is the single most common
   credibility leak (see R2/R4 in SKILL.md).
4. **Test:** can someone who wasn't involved restate the recommendation after one
   minute of reading? If not, the summary is not doing its job yet.

Anti-patterns: a long background before the ask; a table of options with no pick;
choosing a template before identifying whether the question is a choice, a
diagnosis, or a project push.

### Cross-team governance and technical proposals (`--genre proposal`)

When the doc must move multiple teams from root-cause diagnosis to committed
delivery (专项治理方案 / 跨团队技术方案), conclusion-first alone stops one step
short: readers agree the problem is real, then leave without owning anything.
Extend the spine with four delivery blocks:

1. **Scope and priority anchor**: state who is covered first (e.g. P0 / 重保),
   who is out of scope, and back the ranking with a **problem × component ×
   incident-count summary** plus a minimal mechanism diagram so non-specialist
   decision-makers see why P0 comes first in three minutes.
2. **Observability before architecture**: for cross-team changes, split out
   metrics, anomaly definitions, dashboards, and query APIs as **P0 prerequisites**
   ahead of heavy architecture rewrites. Making risk visible turns negotiation
   into routine inspection.
3. **Executable action table with falsifiable acceptance**: every item names its
   responsible team, priority (`P0`/`P1`), and a **checkable state** (e.g. "old
   primary writes = 0 after failover", "flow-control OpenAPI shipped", "full-peak
   soak test passed") — never a slogan ("提升高可用"). Keep cross-cutting issues
   in their own section so they are not dropped between domain silos.
4. **Alignment and tracking**: state how open items become dates (status check
   against partner teams: done / open / target schedule, plus biweekly tracking
   cadence).

**Proposal test:** bring the action table to a cross-team review. Any partner
team should be able to point, within three minutes, to which rows they own,
which ones are P0, what checkable condition closes each row, and when they owe
a schedule.

| Counter-example | Why it fails | Fix |
|---|---|---|
| Deep root-cause chapters ending with a 5-line bullet wish list | Reads as a diagnosis report; nobody claims a ticket | Close with an action table (scope, owner team, P0/P1, acceptance) and tracking cadence |
| Action rows written as slogans ("加强脑裂治理 / 提升恢复效率") | Unverifiable in review; invites scope creep | Rewrite as a falsifiable check ("切主后旧主写入成功数为 0；断流 N 小时于 N/3 小时内追平") |
| Pushing large infra rewrites without exposing metrics or query APIs first | Long cycle, easy to stall in cross-team debate | Make `【观测】` metrics / topology query APIs the P0 first step, then drive architecture fixes |
| Kernel-level jargon with no frequency table or minimal example | Directors and partner teams cannot judge why an item is P0 | Add one component × issue count table and a minimal concrete mechanism sketch |

### Feature and engineering technical design (技术方案 5 段变体)

For product/feature technical designs (业务研发与前后端功能技术方案, also checked with `--genre proposal`), lead with the platform, page entry, and module, then state what changes and who is affected. Keep a single-module change inside one feature-point table; split into subsections only when multiple modules hold independent responsibilities, and state schedule and release steps once:

1. **项目资料**: open with a 2-column table (`资料 | 链接或状态`) listing at minimum PRD, backend tech design, release/CI ticket, and design mockups (plus requirement ticket, linked tasks, or review verdicts as needed); mark unavailable items `待补` and state why any omitted row does not apply.
2. **范围、分工与排期**: one paragraph naming platform, page entry, user-visible change, and this team's scope; for multi-owner work, list module owners, effort, and dependencies, separating estimates from committed integration / QA dates.
3. **技术详设**: center on a PRD feature-point table with one verifiable behavior per row (place reference screenshots below the feature name in the same cell), plus columns for active conditions, UI behavior, per-end changes, and acceptance criteria; for API changes, name trigger action, handling service, key fields, and permissions.
4. **测试与验收**: write scenario-by-scenario actions and expected outcomes covering affected boundaries (legacy data echo, partial failure, lane isolation, permission changes), naming verified environments and whether test environments can read pending configs.
5. **上线与回滚**: state service / config / frontend release order, rollout conditions, rollback targets on error, and handling for deprecation, backward compatibility, or legacy data.

## Postmortem (事故与演练复盘)

Full playbook, P0/P1/P2 9-field schema, DR/island-drill 9-chapter variant, chart data contracts, and command-group intake rules live in `references/postmortem.md` (`--genre postmortem`).

The reader is an engineering lead, SRE, or partner owner entering a review meeting to verify facts, agree on root causes and detection gaps, claim P0/P1 fixes, and set the admission gate for the next run.

1. **TL;DR & scope**: one-line verdict, overall grade (`达标 / 有条件达标 / 未达标 / 证据不足，无法判定`), explicit scope vs non-scope, P0 list (`R1`, `R2`…), and open `TBD` count.
2. **Timeline & impact**: factual timestamps with timezone, observed SLI/business impact, and business-confirmed incident severity (kept strictly separate from P0–P2 fix priority).
3. **Problem & root-cause analysis**: numbered `R1`, `R2`… grouped by P0/P1/P2; every P0/P1 fills all 9 fields (现象 / 影响 / 根因 / 为何未提前发现 / 临时处理 / 长期修复 / Owner / DDL / 验证标准); lightweight P2 may use `现象 + 改法 + Owner/DDL`.
4. **Action table & next-time gate**: action table references §3/§5 by `R<n>` without repeating symptoms/root causes; every P0 maps to at least one falsifiable admission gate (`R<n> 关闭：<可证伪条件>`).
5. **Honesty & read-only source rule**: never mutate raw source docs; never fabricate metrics, targets, Owners, or DDLs (`TBD（待<角色>确认）`).

**Postmortem test:** in a review meeting, can every partner team spot their `R<n>` items, agree on why each was not caught earlier, and verify what checkable state closes it — without confusing business incident severity (P4) and fix priority (P0–P2)?

| Counter-example | Why it fails | Fix |
|---|---|---|
| Chronological chat dump with no root cause or "why not caught earlier" | Readers relive the fire without closing the monitoring or process blind spot | Extract mechanism-level root cause and detection gap per `R<n>` |
| Conflating business incident severity (`P4`) with fix priority (`P0`) | Stakeholders dispute severity instead of claiming blocking fixes | Keep both scales separate and define both in the glossary |
| Listing P0 issues without matching next-drill admission gates | The same failure repeats in the next drill | Map every P0 in §5 to a falsifiable `R<n> 关闭` gate in §8 |
| Inferring missing residual-traffic segments to force a 100% stacked chart | Hides data gaps behind fabricated precision | Enforce same-scope/same-denominator contract; omit chart and note gap when broken |

## Reader-decision (syncs and reports)

1. Name the reader and the decision they face. Layer the content by that decision.
2. Give 3–5 conclusions. Every number carries its caliber (口径: scope, time window,
   definition) so it can be re-checked.
3. List what is **decided / not decided / when the next update comes**.
   「承认没有答案，比假装有答案更能留住信任。」
4. End with an action entry point: who decides what, and by when.

Anti-patterns: forwarding raw progress notes; adjectives with no caliber
("进展顺利"); ending on "no need to worry"; announcing undecided plans as decided.

## Share-out (分享稿)

Treat this spine as a strong default for engineering share-outs rather than a rigid law.

The audience was not in the project. They leave with a story they can retell and
one move they can copy. A share-out is long-form, so it also carries the
main-thread devices in `long-form-docs.md` (thesis, reading map, a back line
per chapter, honest list). The difference is the order of the chapters: **time,
not taxonomy**.

1. **Hook and thesis** in the first screen: the one number or contrast that makes
   an outsider care, then the claim in one sentence with its boundary.
2. **Background for outsiders**: the three or four terms the room does not share,
   each in one line. Insider shorthand in act one loses the room for good.
3. **Acts in time order**, usually three to five. Each act has the same four
   parts: the situation and what hurt, the decision taken, **the alternative
   turned down and why**, and the measured result. The result of one act is the
   pain that opens the next. That hand-over is the act's back line; it needs no label.
4. **What you can copy**: the steps or checks a listener can reuse next week,
   stated without the project's proper nouns.
5. **Honest list**: what is unverified, what did not work, what depends on our
   setup. Calibers and review caveats live here, not in the acts.

**Test:** read only the act titles. They should read as "we had A, it broke at B,
so we did C, which exposed D". If the titles can be shuffled without loss, the
doc is an inventory.

| Counter-example | Why it fails | Fix |
|---|---|---|
| Chapters named after capabilities ("数据接入 / 洞察 / 治理 / 报告") | A parallel inventory; no act causes the next | Rename each chapter to the problem that forced it, and order by when it happened |
| The author's thesis chain mapped one-to-one onto N parallel chapters | The chain becomes N headings, and the reasoning between the links disappears | Merge into three to five acts; each act ends by handing its result to the next |
| Calibers, audit notes, and 待复核 items in the body | The room hears a review, not a story | Move them to the honest list; keep one caliber per number in the body |
| A dramatic turning point the material does not record | A quiet fabrication, and the first thing a colleague who was there will correct | State what the record shows; put the guess in the honest list as a guess |
| "业界领先 / 遥遥领先" about your own system or tools | An unmeasured ranking in front of people who can check it | Name the measured gap against a named baseline, or cut |

Not this spine when the readers must approve something (use conclusion-first and
put the story in an appendix), or when the work has no decisions yet to narrate
(write a status sync instead).

## Oral briefing (口头汇报稿)

Tightened from the reader-decision spine for a script that is spoken once and
cannot be re-read. The structure and time budget are practical rules of thumb.

The listener is senior, hears it once, and has a fixed slot. They leave having
made the decision or granted the support you asked for.

1. **One sentence of claim**, said first: where things stand and what you need.
2. **At most three points.** Each point carries one number with its caliber and
   one example. A fourth point goes to backup.
3. **The ask**, explicit and last: the decision, the resource, or the
   confirmation you need, from whom, and by when.
4. **Backup Q&A** as a separate section (备查 / 附录): the detail you will only
   say if asked. It does not count against the slot.

Write it in a register that can be read aloud **and** forwarded: full sentences,
no chat fillers (说白了 / 咱们 / 搞定), no table that needs eyes to follow. Budget
roughly 250 Chinese characters per minute; the linter counts with that figure,
and takes the slot from `--minutes`.

**Test:** say the claim and the ask in one breath. Then cut the script to half
the slot and check the claim, the three numbers, and the ask all survive.

| Counter-example | Why it fails | Fix |
|---|---|---|
| The written doc read out section by section | Seven sections do not fit in a slot; the ask lands after time is up | One claim, three points, one ask; everything else to backup |
| Three numbers in one sentence | A listener keeps one number per sentence | One number per point, said with its caliber |
| Ending on "以上是我们的进展" | A report with no ask gets a nod and no decision | End on who decides what by when |
| Spoken-style fillers kept in the script | It cannot be forwarded as the record of the meeting | Written register; let the delivery add the warmth |

Not this spine when the audience will read rather than listen (use the status
sync), or when the slot is a discussion with no decision to take.

## SOP (操作规程)

Every number carries its source, self-set targets are marked 建议, and A and R do
not sit with the same party.

The reader is an operator mid-task, or a reviewer checking whether a step was
done. They look things up; they do not read top to bottom. So an SOP drops the
contrast anchor and the lived instance, and is judged on whether a step can be
executed and checked without asking the author.

1. **Problem, scope, and quantified goals** in the first screen: what this
   solves, what it covers and does not cover, and the target numbers. A loop
   diagram is not a goal.
2. **Roles**: who executes, who approves, who is consulted. In a RACI table the
   same party does not hold A and R for one phase.
3. **Main loop**, one figure plus one table: each step has input, action,
   output, owner, and the threshold that triggers it.
4. **Exceptions and escalation**: what to do when the loop does not fit, who
   decides, and the rollback.
5. **Acceptance**: the check that says a step or the whole run is done.
6. **Change log**.

**Test:** hand step 3 to someone who has never run it. They should be able to
say what to type, what output means success, and whom to call if it does not
appear.

| Counter-example | Why it fails | Fix |
|---|---|---|
| A closed-loop diagram with no target numbers | Nobody can tell whether the loop is working | State the goals as numbers with calibers before the diagram |
| "相关团队负责跟进" | No owner, so no one is late | Name the role per step; one accountable party |
| Only the happy path | The first exception stalls the run, or gets improvised | Add the exception table: trigger, who decides, rollback |
| Steps written as narrative paragraphs | An operator cannot find their place again | Numbered steps or a table; one action per row |
| Thresholds quoted from memory | A wrong threshold is executed faithfully | Cite the standard each threshold comes from, or mark it 建议 |

Not this spine when the process has not been run even once (write it as a
proposal: conclusion-first), or when the reader must be convinced rather than
instructed.

## README

A README is a manual (what it does, how to use it, what its limits are) and
never claims to beat a competitor.

The reader has thirty seconds to decide whether this is for them, then wants to
run it. They copy commands; they skim everything else.

1. **What it does and for whom**, in the first two lines. Then what it does
   **not** do, if the name invites the wrong guess.
2. **Quickstart**: install and one command that works when pasted, with the
   output the reader should expect.
3. **Capabilities**, each with an example invocation, not an adjective.
4. **Configuration**: the options that matter, with defaults.
5. **Limitations and known issues**: inputs it rejects, scale it was not tested
   at, cases where the output is a hint and not a verdict.
6. **Troubleshooting**: the three errors a new user actually hits.

**Test:** on a clean machine, paste the quickstart exactly as written. If it
needs a step that is not on the page, the README is wrong, not the reader.

| Counter-example | Why it fails | Fix |
|---|---|---|
| Opens with the project's history or architecture | The reader still does not know what it does | Lead with the job it does; move design notes to a linked doc |
| "强大 / 智能 / 业界领先" | Adjectives are not capabilities, and a ranking invites a dispute | Show the command and its output |
| Commands with unexplained placeholders | The paste fails on the first try | Use a runnable example; mark what to replace |
| No limitations section | Users find the limits in production | List them; a limit stated up front costs nothing |
| Capabilities described that are planned, not shipped | The manual lies to the person who trusts it most | Document what runs today; put plans in a roadmap section, labelled |

Not this spine when the reader needs to understand why the design is what it is
(write a design doc and link it from the README).

## The author owns the judgment

When rewriting, you can lend structure, but you must not supply the thesis, facts, or
data. 「我可以借用 AI 的结构，但不能把思维也交给它。」 In practice:

- If the draft has no clear thesis, ask for it, or offer 2–3 candidate theses drawn
  from the draft and let the author pick. Don't silently choose one. Similarly, when a
  decision changes the conclusion and needs the author's call, ask in chat first and
  write the agreed decision into the doc.
- Keep **facts, inferences, and open items** separate with explicit stage labels
  (`已确认 / 已合并 / 已部署 / 已验收`) and effective scope — explicitly distinguish
  "saved configuration" (`已保存配置`) from "verified live in production" (`已在线上验证`).
  Verify platform mechanics against live tests or official docs, and preserve exact
  timestamps (to the second when ordering or cutover time matters).
- Respect user edits as latest intent: preserve effective phrasing, existing figures,
  comments, and templates; never re-insert a suggestion the user deleted in different
  words; confirm strikethrough text and unresolved comment threads before promoting
  them into body conclusions.
- Missing evidence becomes `[need a real figure here]`, never a plausible number.
- After a rewrite, suggest the **paraphrase test**: can the author restate each
  section's point without looking at the new text? Points they cannot restate are
  yours, not theirs. Cut them or send them back to the author.
