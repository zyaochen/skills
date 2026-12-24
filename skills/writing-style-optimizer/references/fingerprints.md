# Style Fingerprints & Anti-Patterns

The six beats are the *structure*; these are the *texture*. Each fingerprint is a
recurring habit of a strong engineer-writer, paired with the thinking trait it
externalizes — because applying the habit is really about making the thinking
visible. After each, the anti-pattern it replaces.

## Table of Contents

- [Fingerprints to apply](#fingerprints-to-apply)
  - [1 · Data-first](#1--data-first)
  - [2 · First-principles collapse](#2--first-principles-collapse)
  - [3 · Bold-but-bounded](#3--bold-but-bounded)
  - [4 · Earned analogy](#4--earned-analogy)
  - [5 · First-person war stories](#5--first-person-war-stories)
  - [6 · Honest boundary-marking](#6--honest-boundary-marking)
  - [7 · Fact / inference / wish, kept apart](#7--fact--inference--wish-kept-apart)
  - [8 · Every number carries its caliber](#8--every-number-carries-its-caliber)
- [Anti-patterns to strip on sight](#anti-patterns-to-strip-on-sight)
- [The inverse failures (over-applying a fingerprint)](#the-inverse-failures-over-applying-a-fingerprint)
- [The meta-check](#the-meta-check)

## Fingerprints to apply

### 1 · Data-first
Lead with a concrete number, count, or measurement; let the figure do the
persuading before the prose does. *Trait: empiricism — claims earn their place
with evidence.*
- Kill: "very", "a lot", "significantly", "dramatically". Replace each with the
  actual figure, or cut it.
- Before: *"Performance improved a lot."* → After: *"P99 dropped from 1200ms to 340ms."*

### 2 · First-principles collapse
When detail accumulates, insert a one-sentence "what is this, really?" *Trait:
reductionism — comfort with stripping to the kernel.*
- Signal phrases that work: "Strip the magic away and…", "At bottom this is just…",
  "The core is N lines; the rest is context."

### 3 · Bold-but-bounded
Every strong claim is immediately followed by its honest boundary. The rhythm is
**take → boundary**, in adjacent sentences. *Trait: the discipline to assert and
to self-limit at once.*
- Before (reckless): *"Nobody should build their own framework anymore."*
- After (bounded): *"Most teams shouldn't build their own framework anymore — though if you have genuinely unusual orchestration needs, rolling your own still earns its keep."*

### 4 · Earned analogy
One precise metaphor that carries real explanatory weight, usually borrowed from
an adjacent domain (investing, systems, biology). *Trait: cross-domain synthesis.*
- Use at most one or two per piece. A single sharp analogy ("treat your agent like
  a position you keep adding to") beats a paragraph of fuzzy ones.

### 5 · First-person war stories
Convert detached observation into lived experience: dated, specific, with the real
artifact named. *Trait: learning by doing; credibility through scars.*
- Before: *"One might encounter timeout issues."*
- After: *"I burned two days on a silent RPC timeout in 2020 before realizing the deadline was being reset on retry."*

### 6 · Honest boundary-marking
Keep one explicit admission of what you haven't figured out. *Trait: intellectual
honesty — and it builds more trust than false completeness.*
- Signal: "To be honest, I haven't fully worked out X." One per piece is plenty;
  it makes everything else more believable.

### 7 · Fact / inference / wish, kept apart
Measured facts, reasoned inferences, and hopes live in separate sentences, or in
separate columns of a table. *Trait: epistemic hygiene.* 「愿望可以决定自己想去哪里，
不能当成市场会照着发展的证据。」
- Before: *"The new cache cut latency 40% and will scale to all regions."*
- After: *"In the SG pilot, P99 fell 40% (measured, 7 days). We expect similar
  gains elsewhere, but that is untested: US traffic has a different key skew."*

### 8 · Every number carries its caliber
A figure without scope, time window, and definition can't be re-checked, and two
unlabelled figures invite a fight over which one is right. *Trait: treating
metrics as a collaboration interface.* 「若没有共同的定义，讨论越精确，误解反而越深。」
- Before: *"Availability is 99.9%."* → After: *"Request-level availability, core
  APIs, last 30 days: 99.9%."*
- Data-first without caliber is a half-applied fingerprint 1.

## Anti-patterns to strip on sight

| Anti-pattern | Why it kills the piece | Fix |
|---|---|---|
| Throat-clearing intro | Wastes the highest-attention sentence on context | Replace with a contrast anchor (Beat 1) |
| Undefended superlative | "best/huge/revolutionary" with no number | Attach a figure or delete |
| Symmetric hedging | "It could be A, but also B" — cancels itself | Pick a side, then bound it (fingerprint 3) |
| Listicle with no spine | Bullets that don't build toward a thesis | Add a through-line; make the order argue something |
| Restating conclusion | Ending repeats the body, adds no altitude | Replace with an elevating reframe (Beat 6) |
| Passive voice for ownership | "mistakes were made" hides the lived instance | First person, name the scar (fingerprint 5) |
| AI-flavored evenness | Every paragraph same length, same hedge, no spikes | Vary rhythm; let the verdict be a short, sharp line |
| Adjective without caliber | "进展顺利 / 效果明显" with no number or scope | State the metric and its caliber (fingerprint 8) |
| Background before the ask | A decision doc buries the recommendation on page 3 | Conclusion-first (`genres.md`) |
| Orphan section (long-form) | A chapter that can't say how it serves the thesis | End it on a back line that states the judgement and hands over (no label needed), or cut, merge, or move it to an appendix (`long-form-docs.md`) |
| List hiding a table | Bullets that compare ≥3 items on the same unstated dimensions | Make the dimensions columns |
| Decorative figure | A figure whose caption names a topic, not a takeaway | Caption the claim, or redraw or drop the figure |
| Schematic passed off as data | An illustrative curve with no 示意 label | Label it 示意, or use real data |
| Stock connectives | "综上所述 / 值得注意的是 / 不难发现 / moreover": the sentence still stands with them deleted, so they carry nothing, and three in one doc read as machine-written | Delete the connective and state the claim; if the sentence then says nothing, delete the sentence |
| Hype and superiority claims | "业界领先 / 遥遥领先 / 颠覆 / 超越 / state-of-the-art": an unmeasured ranking that any reader who knows the field can dispute | Report the measured result against a named baseline with its caliber, or cut. The linter does not match "最强", because "最强模型" usually names a model tier; when it ranks the author's own work, it is the same anti-pattern and you catch it by hand |
| Wrong register for the genre | Chat fillers (说白了 / 咱们 / 搞定) in a briefing, SOP, or README; or stiff written prose in a share-out meant to be told | Match the reader: a briefing is read aloud but forwardable; an SOP and a README are manuals (`genres.md`) |
| Main thread as a keyword | Every chapter says 回到主线, and the lines do not follow from each other | Run the skim test (`long-form-docs.md` §1) |
| Figure and text disagree | A number in a figure that the body never states, or states differently | Reconcile them; one source per number (`long-form-docs.md` §3) |
| One concept, several names | "多活率 / 多活部署率", "Skill / skill": the reader has to guess whether they are the same thing | Pick one and hold it (`long-form-docs.md` §2) |

## The inverse failures (over-applying a fingerprint)

Each high-leverage fingerprint has a failure mode reached by *over-doing* it. These
are subtler than the anti-patterns above — the draft looks like it followed the
framework, but the move is hollow. `scripts/check_draft.py` flags the first
three; the fourth is what the skim test is for.

| Inverse failure | What it looks like | Why it's worse than absence | Fix |
|---|---|---|---|
| **Data-dump** (over-applies fingerprint 1) | Many figures crammed across every sentence, no narrative through-line | Numbers stop persuading once they bury the argument — the reader can't tell which one matters | Lead with the ONE figure that carries the thesis; narrate the rest, don't list them |
| **Pseudo-instance** (over-applies fingerprint 5) | First person everywhere — "I did X, I built Y" — but no date, no named artifact, no failure | "I" without a scar reads as a résumé checklist, not lived credibility | Anchor to what actually broke and *when* — a year, a real artifact, a failure verb |
| **Over-claim** (over-applies the "take" half of fingerprint 3) | Stacked absolutes — "always / never / everyone / 一定 / 永远" — with zero boundary | A verdict this absolute reads reckless, not bold; the missing caveat makes it untrustworthy | Keep the take, add one honest exception (restore the take → boundary rhythm) |
| **Lint-passing shell** (over-applies the main-thread devices) | Thesis callout, reading map, a back line per chapter, honest list: all present, and the chapters are still a parallel inventory | The devices signal a chain that is not there, so the reader trusts the structure and gets lost in it | Zero red flags is a floor. Run the skim test and judge the chain yourself |

The pattern: a fingerprint applied *without its discipline* becomes its own
anti-pattern. Data needs a through-line, first person needs a scar, a take needs a
boundary. The linter catches the surface signal; you judge whether the move is
genuine or hollow.

## The meta-check

After rewriting, read only the **first sentence of each paragraph** in sequence.
They should form a coherent spine that already argues the thesis. If that skim
reads like filler, the structure — not the wording — is the problem. Fix the
spine first, polish second.

For long-form docs, the same check runs one level up. Read the thesis callout and
every chapter's back line in order; together they should form a complete short version
of the doc. `check_draft.py --skim` prints exactly those lines. This read is a
required step before delivery, not an optional polish (`long-form-docs.md` §1).
