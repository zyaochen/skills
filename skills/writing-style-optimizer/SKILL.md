---
name: writing-style-optimizer
description: >-
  Write, critique, or rewrite technical writing — blog posts, decision docs
  (方案/规划), postmortems (事故复盘 / 容灾演练复盘 / 孤岛演练复盘 / DR drill),
  status syncs (周报/汇报), share-outs (分享稿), oral briefings (口头汇报稿),
  SOPs, READMEs, long-form research docs, and Feishu docs edited in place — so
  it is evidence-first, clearly structured, and honest about its limits; routes
  by genre before critiquing or rewriting. Use when the user wants to write /
  improve / polish / 优化 a draft, turn raw incident or drill notes/logs/group
  messages into a structured postmortem (整理成复盘 / 切流复盘 / 故障注入复盘),
  make a doc "more convincing / less fluffy / 更有说服力 / 不那么啰嗦 / 不像 AI
  写的", or says a doc is "信息罗列 / 没有主线 / 不像分享稿" or should be
  "主线明确、内容扎实、图文并茂". Do NOT use for fiction, marketing copy,
  legal/formal documents, pure translation, grammar-only proofreading, pure data
  queries, or standalone chart drawing; never to invent facts, data, Owners,
  DDLs, or a thesis the author doesn't hold.
allowed-tools: Read, Write, Edit, Bash, Grep, Glob
metadata:
  version: "1.10.0"
  requires_bins: "python3"
---

# Writing Style Optimizer

Flat technical writing is a **structure** problem, not a vocabulary problem. It
opens with context, asserts without evidence, hedges into mush, and never says
what the reader should do next. Work on the thinking's shape first and the
wording last.

## Step 0 — Route by genre

Pick the spine from what the reader must do after reading, not from length (see
`references/genres.md` for details and genre tests).

| Genre | Spine | Playbook |
|---|---|---|
| Essay / blog / opinion | Six beats (contrast anchor → first principles → verdict → instance → self-defense → reframe) | `references/six-beats.md` |
| Decision doc / 方案 / 规划 | Conclusion-first (`--genre proposal`): problem → scope & priority → observability prerequisites → executable action table (owner/P0/acceptance) → alignment & tracking | `references/genres.md` |
| Postmortem / 事故复盘 / 容灾演练复盘 | Evidence & accountability (`--genre postmortem`): TL;DR verdict & scope → timeline & impact → P0/P1/P2 root cause & why-not-caught-earlier (9 fields) → Owner/DDL/verification action table → next-time admission gate (plus DR/island-drill 9-chapter variant) | `references/postmortem.md` |
| Status sync / 周报 / 汇报 | Reader-decision: 3–5 conclusions with calibers, decided / undecided, action entry | `references/genres.md` |
| Long-form research / handbook (≥5 sections) | Main thread: thesis → reading map → closing prose judgement per chapter → honest list | `references/long-form-docs.md` |
| Share-out / 分享稿 | Time-ordered narrative: hook → outsider context → situation / decision / rejected option / result → reusable takeaways → honest list | `references/genres.md` + `references/long-form-docs.md` |
| Oral briefing / 口头汇报稿 | One claim → ≤3 points (one number + one example each) → explicit ask → backup Q&A | `references/genres.md` |
| SOP / 操作规程 | Problem, scope, quantified goals → roles → main loop → exceptions & escalation → acceptance → change log | `references/genres.md` |
| README | What & for whom → copy-paste quickstart → capabilities → configuration → limitations → troubleshooting | `references/genres.md` |

For new docs, draft the routed spine as an outline before filling prose.

### Audience & disclosure (automatic once stated)

Genre sets the **shape**; audience sets the **disclosure depth**. When the user
names the reader (e.g. "给老板看" / "跨团队评审" / "给一线架构师" / "外部分享"),
map it directly to the disclosure tier below without re-asking — when omitted,
infer from the genre/context and state the assumption in one line (ask at most
once if genuinely ambiguous):

| Audience signal | `--audience` | Disclosure & terminology rule |
|---|---|---|
| Exec / management / 资源拍板 / 汇报 | `exec` | Focus on goal, 1–2 headline numbers, trade-offs, and the ask; translate internal component names into business/cost impact; move mechanism details & case lists to appendix/links. |
| Cross-team partners / 排期对齐 / 评审方案 | `partner` (default) | Explain mechanism in plain prose and put cases in compact tables; never drop unexplained insider codes (e.g. raw `0314`, internal project acronyms); foreground scope, owners, P0s, and acceptance criteria. |
| Domain peers / 专家评审 / 深度复盘 | `expert` | Skip basic primers; expose full causal chains, counter-examples, calibers, and failure boundaries while still keeping bullets short and tables structured. |
| Mixed audience (exec + engineering) | `partner` (layered) | Layer instead of averaging: opening & chapter lead sentences serve execs, middle tables/subsections serve partners, raw evidence sinks to appendix/links. |

Whenever an audience is set, apply four constraints automatically:
1. **Calibrate shared context & jargon** to what that reader actually knows.
2. **Write a short Cut List before drafting**: list 3–5 pieces of source material
   intentionally excluded from prose and where each goes (cut / table / appendix /
   link only).
3. **Pass `--audience <exec|partner|expert>`** to `scripts/check_draft.py` so
   density thresholds match the reader (`exec` strictest, `expert` widest).
4. **Run the Reader Cut Test before delivery**: for each section, ask "which
   decision/action breaks for this reader if this paragraph is removed?" — move
   anything that fails out of prose (see `references/de-ai-tone.md` §6).

## Modes & fast vs full paths

- **Critique** (default when intent is unclear): point out structural/evidence
  gaps against the chosen spine and suggest concrete fixes.
- **Light polish / short rewrite**: directly fix structure, evidence density,
  and AI-sounding labels/slogans (`references/de-ai-tone.md`) without forcing a
  heavy 10-step ceremony.
- **Full overhaul** (long-form / proposal / Feishu doc in place):
  1. **Ingest & diagnose**: read the full draft (for Feishu, fetch via
     `lark-cli docs +fetch` and keep the raw XML snapshot). If there is no clear
     thesis, ask or offer 2–3 candidates — never invent the author's stance silently.
  2. **Structure & evidence pass**: align to the genre spine; recompute derived
     numbers, fix inconsistencies, attach calibers (口径), add counter-evidence
     and boundaries, keep every citation, and mark missing data as `[need a real
     figure here]` rather than fabricating numbers.
  3. **De-AI-tone & de-densify pass**: strip template labels (`小结：`, `回到主线`),
     meta-narration, process/debug logs (present final result only; keep mistakes
     in chat), metaphor headings, insider jargon / coined slang / invented
     shorthand (in prose, tables, and chart labels), defensive hedging, and hype;
     write complete sentences (minimal `/`, `→`, `·`, `｜` chaining), use `k` for
     token counts, restrain inline `<code>` to real code/paths/CLI tokens, add
     scripts/prompts only on demand, and apply the six anti-bombardment rules
     (short bullets, prose for mechanism / tables for cases, short frequent
     headings, no parenthetical or slash-chain clutter, single opening funnel;
     see `references/de-ai-tone.md` §6) while preserving all numbers, code spans,
     and links.
  4. **Verify & safe-write**:
     - Run `scripts/check_draft.py <final> --genre <genre> [--audience <exec|partner|expert>]`
       as a **structural, density, and regression check** — its highest-value
       checks are `--baseline orig.xml --strict` (no dropped links/figures/sections),
       `--figures <dir>` (figure numbers match body), `--audience` density bounds,
       and `--skim` (read the thesis + chapter closing lines yourself to confirm
       they form a coherent chain). Also run the Reader Cut Test against the
       target audience. Treat keyword/rhetoric counts as hints rather than rigid
       verdicts; do not contort clear prose to appease a regex.
     - For Feishu writes, follow `references/feishu-rendering.md`: use `lark-cli`
       strictly as low-level transport (empty-doc create, verbatim XML import, or
       block-level update) without letting generic formatting templates rewrite
       the genre spine. Always absorb online edits before patching and never use
       `overwrite`.

## Non-negotiable norms (R1–R7)

- **R1 Author owns the judgment**: lend structure, never fabricate thesis or
  facts; ask in chat before writing decisions that change conclusions, and the
  author should be able to restate each section's point in their own words.
- **R2 Plan vs actual**: flag planned work written as already shipped; state
  current stage (`已确认 / 已合并 / 已部署 / 已验收`) and distinguish saved
  config (`已保存配置`) from live-verified behavior (`已在线上验证`).
- **R3 Comparison anchor**: anchor core claims to a named baseline or trade-off.
- **R4 Honest boundaries**: keep fact, inference, and wish separate; carry the
  boundary beside the strongest claim and collect unverified points honestly.
- **R5 Nothing lost silently**: preserve original links; any removed figure or
  section must be intentional and reported, never restore suggestions/sections
  the author deleted online, and confirm strikethroughs or unresolved comments
  before promoting them into body conclusions.
- **R6 No unmeasured superiority**: no "业界领先 / 遥遥领先 / 超越" about the
  author's own work; state measured gaps against a named baseline.
- **R7 One name, one number**: consistent terms, units, calibers, and precision
  across prose and figures.

A rewrite that merely reshuffles words — or passes regex checks without a real
logical chain — has failed. Report what changed structurally, key check/skim
results, what remains unverified, and the rollback point when editing online.

## References

- `references/genres.md`: genre spines, proposal rules, tests, counter-examples.
- `references/postmortem.md`: incident & DR/island-drill postmortem spine, P0/P1/P2 9-field schema, P0-to-admission reconciliation, island-chart data contract, command-group intake, and read-only/TBD honesty guardrails.
- `references/six-beats.md` & `references/fingerprints.md`: argumentative beats,
  evidence-first texture, and inverse failures.
- `references/long-form-docs.md`: main-thread toolkit, skim test, evidence &
  figure reconciliation.
- `references/de-ai-tone.md`: post-structure wording cleanup and the six
  anti-density-bombardment rules.
- `references/feishu-rendering.md`: Feishu safe write & `lark-cli` XML
  transport boundary.
- `references/changelog.md`: full version history.
- `scripts/check_draft.py`, `scripts/draft_rules.py`, & `scripts/density_checks.py`:
  structural, density, and regression checker (`--genre`, `--audience`, `--skim`,
  `--figures`, `--terms`, `--minutes`, `--fail-on`, `--baseline`, `--strict`).

## Skill Log

- 2026-12-19 (v1.10.0): Folded Feishu writing preferences and recent calibration
  fixes into `SKILL.md`, `references/` (`de-ai-tone.md`, `genres.md`,
  `postmortem.md`, `long-form-docs.md`, `feishu-rendering.md`), and scripts:
  added `LOW` advisory checks for jargon/coined slang (prose + chart labels),
  stacked defensive phrasing, Token `万` vs `k`, process narration in body,
  inline `<code>` restraint, and telegraphic symbol chaining / stacked-pipe
  titles; fixed bare `结论：` thesis matching, bold-lead `closing_line()`
  extraction, and `--baseline` auto-downgrade for author-deleted honest lists;
  added 5-part engineering technical design variant, analysis/postmortem
  evidence rules, and Feishu XML/readback/refresh conventions (820px alignment).
- 2026-12-17 (v1.9.0): Added audience-driven disclosure & constraint rules
  (`exec` / `partner` / `expert` + layered multi-audience mode, shared-context
  terminology calibration, upfront Cut List, and Reader Cut Test) in `SKILL.md`
  and `references/de-ai-tone.md` §6, plus `--audience {exec,partner,expert}`
  density calibration in `scripts/draft_rules.py`, `scripts/density_checks.py`,
  and `scripts/check_draft.py`.
- 2026-12-17 (v1.8.0): Added six anti-density-bombardment checks in
  `scripts/density_checks.py` (overloaded bullets, dated cases stacked in prose,
  long/sparse headings, parenthetical clutter, slash/dunhao chains, and
  multi-layer opening summaries), wired into `scripts/check_draft.py` and
  documented in `references/de-ai-tone.md` §6 and `references/long-form-docs.md`.
- 2026-12-16 (v1.7.0): Added `--genre postmortem` and
  `references/postmortem.md` (general incident spine, P0/P1/P2 & 9-field
  root-cause rules, DR/island-drill 9-chapter variant, island-chart data
  contract, command-group intake, and read-only/TBD honesty guardrails), updated
  `references/genres.md`, and extended `scripts/draft_rules.py` and
  `scripts/check_draft.py`.
- 2026-12-16 (v1.6.0): Slimmed `SKILL.md` by ~45% and removed weak-model
  process friction: separated light polish from full overhaul, repositioned
  `check_draft.py` keyword hits as hints while keeping regression (`--baseline`),
  figure reconciliation (`--figures`), skim chain, R1–R7 honesty rules, and
  Feishu safe-write intact; relaxed fixed `"不是…而是"` counts in
  `references/de-ai-tone.md`; archived older log entries to
  `references/changelog.md`.
- 2026-12-16 (v1.5.0): Added `--genre proposal` for cross-team governance and
  technical proposals.
