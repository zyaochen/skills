---
name: writing-style-optimizer
description: >-
  Write, critique, or rewrite technical writing — essays, proposals (方案/规划),
  postmortems (事故/容灾/孤岛演练复盘), status syncs (周报/汇报), share-outs
  (分享稿), oral briefings, SOPs, READMEs, long-form docs, and Feishu docs in
  place — routing by genre and audience so prose is evidence-first and honest.
  Use when asked to write/polish/优化 a draft, turn incident/drill notes into a
  postmortem, or fix "信息罗列 / 没主线 / 像 AI 写 / 不够有说服力". Do NOT use for
  fiction, marketing, legal text, pure translation/grammar fixes, data queries,
  or standalone charts; never invent facts, numbers, Owners, DDLs, or thesis.
allowed-tools: Read, Write, Edit, Bash, Grep, Glob
metadata:
  version: "1.10.0"
  requires_bins: "python3"
---

# Writing Style Optimizer

Flat technical writing is a **structure** problem, not a vocabulary problem. Fix the thinking's shape first and the wording last.

## Step 0 — Route by genre & audience

Pick the spine from what the reader must do after reading (details & genre tests in `references/genres.md`):

| Genre | `--genre` | Spine summary | Playbook |
|---|---|---|---|
| Essay / blog / opinion | `auto` | Six beats: contrast anchor → first principles → verdict → instance → self-defense → reframe | `references/six-beats.md` |
| Decision doc / 方案 / 规划 | `proposal` | Problem → scope & priority → observability prereqs → executable action table (owner/P0/acceptance) → tracking | `references/genres.md` |
| Postmortem / 事故·演练复盘 | `postmortem` | TL;DR verdict/scope → timeline & impact → P0/P1/P2 root cause (9 fields) → Owner/DDL/verification → admission gate (DR/island-drill 9-ch variant) | `references/postmortem.md` |
| Status sync / 周报 / 汇报 | `auto` | 3–5 conclusions with calibers, decided/undecided, action entry | `references/genres.md` |
| Long-form research (≥5 ch) | `long-form` | Thesis → reading map → closing prose judgement per chapter → honest list | `references/long-form-docs.md` |
| Share-out / 分享稿 | `share` | Hook → outsider context → situation/decision/rejected option/result → reusable takeaways → honest list | `references/genres.md` + `references/long-form-docs.md` |
| Oral briefing / SOP / README | `briefing` / `sop` / `readme` | Respectively: claim→≤3 numbered points→ask→Q&A / scope→roles→loop→exceptions→acceptance / what→quickstart→limits | `references/genres.md` |

Draft the routed spine as an outline before filling prose.

**Audience disclosure (`--audience`)** — map stated reader automatically without re-asking (if omitted, infer from genre and state assumption in one line):
- **`exec`** (management / 拍板): goal, 1–2 headline numbers, trade-offs, ask; translate internal components into business/cost impact; sink mechanism & cases to appendix/links.
- **`partner`** (default, cross-team / 评审): plain-prose mechanism + compact case tables; expand insider codes/acronyms; foreground scope, owners, P0s, acceptance.
- **`expert`** (domain peers / 深度复盘): skip primers; expose full causal chains, counter-examples, calibers, and failure boundaries.
- **Mixed**: layer (`partner`), don't average — opening/chapter leads serve execs, tables serve partners, raw evidence sinks to appendix.

Apply four rules whenever an audience is set: (1) calibrate shared context & jargon; (2) write a 3–5 item **Cut List** before drafting (what stays out of prose → cut/table/appendix/link); (3) pass `--audience` to `scripts/check_draft.py`; (4) run the **Reader Cut Test** (`references/de-ai-tone.md` §6) before delivery.

## Modes & Workflow

- **Critique** (default if unclear): identify structural/evidence gaps against the spine with concrete fixes.
- **Light polish / short rewrite**: fix structure, evidence density, and AI-sounding labels (`references/de-ai-tone.md`) without heavy ceremony.
- **Full overhaul** (long-form / proposal / Feishu in-place):
  1. **Ingest & diagnose**: read full draft (Feishu: `lark-cli docs +fetch`, keep raw XML snapshot). If thesis is missing, offer 2–3 candidates — never invent stance silently.
  2. **Structure & evidence**: align to spine; recompute derived numbers, attach calibers (口径), add counter-evidence/boundaries, preserve citations, mark missing data `[need a real figure here]`.
  3. **De-AI-tone & de-densify**: strip template labels (`小结：`, `回到主线`), meta-narration, debug/process logs, metaphor headings, insider slang, defensive hedging, and hype; write full sentences (avoid `/`, `→`, `·`, `｜` chaining), use `k` for token counts, restrict inline `<code>` to real code/paths/CLI tokens, apply the six anti-bombardment rules (`references/de-ai-tone.md` §6) while keeping all numbers, code spans, and links intact.
  4. **Verify & safe-write**:
     - Run `scripts/check_draft.py <final> --genre <g> --audience <a> [--baseline orig.xml --strict] [--figures <dir>] [--skim] [--min-severity med]` — prioritize regression (`--baseline`), figure reconciliation (`--figures`), audience density bounds, and manual `--skim` chain review (plus Reader Cut Test); treat keyword hits as hints, not regex targets.
     - For Feishu writes (`references/feishu-rendering.md`), use `lark-cli` strictly as low-level transport (empty create / verbatim XML import / block update), absorb online edits first, never `overwrite`.

## Non-negotiable norms (R1–R7)

- **R1 Author owns judgment**: lend structure, never fabricate thesis/facts; confirm decisions that alter conclusions.
- **R2 Plan vs actual**: separate planned vs shipped (`已确认/已合并/已部署/已验收`) and saved config vs live-verified behavior.
- **R3 Comparison anchor**: anchor core claims to a named baseline or trade-off.
- **R4 Honest boundaries**: separate fact, inference, and wish; place boundaries beside the strongest claim.
- **R5 Nothing lost silently**: keep original links; report any removed figure/section; never restore online author deletions; confirm strikethroughs/unresolved comments before promoting.
- **R6 No unmeasured superiority**: no "业界领先 / 遥遥领先 / 超越" for author's own work; state measured gaps.
- **R7 One name, one number**: consistent terms, units, calibers, and precision across prose and figures.

Report structural changes, check/skim results, unverified items, and rollback point (for online edits).

## References (load only the section needed)

- `references/genres.md`: genre spines, proposal/design rules, tests, counter-examples.
- `references/postmortem.md`: incident & DR/island-drill postmortem spine, 9-field root cause, P0-to-admission gate, island-chart contract.
- `references/six-beats.md` & `references/fingerprints.md`: argumentative beats, evidence-first texture, inverse failures.
- `references/long-form-docs.md`: main-thread toolkit, skim test, evidence & figure reconciliation.
- `references/de-ai-tone.md`: post-structure wording cleanup & six anti-bombardment rules (§6).
- `references/feishu-rendering.md`: Feishu safe write & `lark-cli` XML transport boundary.
- `references/changelog.md`: full version history (`v1.5.0–v1.9.0` and earlier).
- `scripts/check_draft.py`, `scripts/draft_rules.py`, `scripts/density_checks.py`: checker (`--genre`, `--audience`, `--skim`, `--figures`, `--terms`, `--minutes`, `--fail-on`, `--min-severity`, `--baseline`, `--strict`).

## Skill Log

- 2026-12-19 (v1.10.0): Folded Feishu writing preferences, jargon/tone/code-span/chaining `LOW` checks, bare `结论：` thesis & bold-lead closing-line fixes, `--baseline` honest-list auto-downgrade, 5-part technical design variant, and Feishu 820px rendering rules. Earlier entries archived in `references/changelog.md`.
