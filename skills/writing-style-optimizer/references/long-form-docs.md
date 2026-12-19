# Long-form Docs — main thread, solid content, figures that argue

Use for research write-ups, handbooks, 调研, and anything with roughly 5+ top-level
sections. The usual request is "主线明确、内容扎实、图文并茂、审美提升" (a clear
main thread, solid content, text and figures together, better looks). That breaks
into four jobs, done **in this order**: aesthetics comes last, because polishing
sections that will be cut or merged is wasted work.

## Table of Contents

- [1 · Main thread (structure)](#1--main-thread-structure)
- [2 · Solid content (evidence pass)](#2--solid-content-evidence-pass)
- [3 · Figures that argue (图文并茂)](#3--figures-that-argue-图文并茂)
- [4 · Aesthetics (last)](#4--aesthetics-last)
- [5 · Thickness calibration (a check, not a fifth pass)](#5--thickness-calibration-a-check-not-a-fifth-pass)
- [Closing blocks (always)](#closing-blocks-always)

## 1 · Main thread (structure)

A long doc loses readers when the sections are individually fine but don't add up
to one argument. Install these, top to bottom:

| Device | Where | What it contains |
|---|---|---|
| **Thesis callout** | Very top | The whole doc's claim in one sentence, plus its boundary |
| **Reading map** | Right after the thesis | A table of parts → the question each answers → a jump link. Add "if you only have 5 minutes, read X" |
| **Main-thread figure** | Top or end of the intro | One diagram showing how the parts connect (e.g. the three segments of the argument) |
| **Back line** | Last prose paragraph of every chapter | 1–2 sentences, a judgement that hands over to the next chapter: what this chapter proved, and how it moves the thesis forward. A "🔁 回到主线" label or callout is optional |
| **Per-role advice** | Near the end | "If you are an X, do Y". Turns the model into action |

The thread is a **causal chain, not a keyword**. Each back line hands over one
distinct premise: what this chapter established, and why the next chapter is now
the question to ask. A doc can carry the phrase 回到主线 in every chapter and
still be an inventory. The label is optional, and the de-AI-tone pass removes it:
without it, the linter reads the first sentence of the chapter's last prose
paragraph (`de-ai-tone.md` §8). Labelled lines are still accepted.

**Skim test (required before delivery).** Run `check_draft.py <draft> --skim` and
read only what it prints: the thesis line, then each chapter's back line
(labelled or not), in order. Deliver only if all three hold:

1. the lines read as a complete, shorter version of the doc;
2. each line follows from the one before it (try "so" or "but" between them);
3. no line could be moved to another chapter unchanged.

If a chapter's line can't say how it serves the thesis, the chapter is an
**orphan**: cut it, merge it, or move it to an appendix. The linter flags missing
lines and identical lines; whether the lines form a chain is your call, and the
skim output goes into the delivery report so the author can check it too.

| Counter-example | What the skim shows | Fix |
|---|---|---|
| Every chapter ends "回到主线：本章介绍了 X 能力" | A table of contents, not an argument | Rewrite each line as "X holds, therefore the next question is Y" |
| The same closing sentence in every chapter | One keyword repeated N times | One distinct premise per chapter |
| Thesis says A; the lines argue B | The doc changed its mind halfway | Rewrite the thesis to the claim the chapters support, or cut the chapters |
| Chapters can be reordered with no edit to the lines | Parallel sections with no dependency | Find the order in which each depends on the last; for a share-out, that is time order (`genres.md`) |

Where this device is the wrong tool: reference material that readers look up
rather than read through (an SOP, a README, an API list). Forcing a back line
onto each entry adds noise. Use the genre spine in `genres.md` instead.

Other structural moves that paid off:

- **Lists → comparison tables.** When a bullet list compares ≥3 items on the same
  implicit dimensions, make the dimensions explicit columns. Tables expose missing
  cells, which are usually missing thinking.
- **Separate mechanism from case lists (anti-bombardment).** Explain the mechanism
  in 2–3 short prose sentences (or a small diagram) and move historical case records
  into compact tables; keep bullets ≤ 50 chars and break walls of text with short
  H2/H3/H4 anchors (`de-ai-tone.md` §6).
- **Resolve naming and caliber drift.** When the same concept appears under two
  names, or the same metric under two definitions, pick one. Add a small "三种口径"
  table if the ambiguity is essential to the topic.
- **Renumber after inserting sections**, and grep for stale cross-references
  ("见 11.4").

## 2 · Solid content (evidence pass)

"扎实" means every load-bearing claim survives a skeptical reader. Run a pass
dedicated to evidence, separate from the prose pass:

1. **Recompute every derived number** (ratios, totals, "≈140B"). Fix any internal
   inconsistency where two sections quote different values.
2. **Add counter-evidence** to the strongest claim. Example: a post-training section
   claimed RL "adds capability"; the rewrite added the pass@k result showing RLVR
   mostly narrows sampling (arXiv 2504.13837), which bounded the claim honestly.
3. **Replace hand-waving with a worked example**: a real config, real cluster size,
   or real code block, instead of "systems typically…".
4. **Keep every citation.** Collect the link set before and after. Every original
   link must survive unless you removed it on purpose and said so
   (`check_draft.py --baseline` does the diff).
5. **Flag what you couldn't verify.** Third-party specs, fast-moving model numbers,
   and figures remembered from papers go into the honest list, not into confident
   prose.
6. **Consistency pass over the whole doc**, after the last content edit:
   - *Terms*: one concept, one name, one spelling. The linter catches case and
     hyphen variants (`Redis` / `redis`) on its own. Synonyms (多活率 / 多活部署率)
     need a glossary: `--terms glossary.txt`, one concept per line, canonical name
     first (`多活率 = 多活部署率, 多活比例`).
   - *Numbers*: the same quantity is quoted with the same value and the same
     precision everywhere (91.45% in one chapter and 91% in another reads as two
     measurements). Two different quantities that look alike get their calibers
     named side by side.
   - *Calibers*: when two definitions of one metric both appear (service-level vs
     cluster-level), say so once in a small table and never mix them in a sentence.
   - *Roles*: in a RACI table the same party does not hold A and R for one phase.

   The linter's automatic term and precision hints are LOW on purpose: they
   false-positive on legitimate cases (a code identifier next to its prose name, a
   threshold next to a measurement). Fix each one or say in the delivery report
   why it stands. Glossary hits are MED, because there you declared the canonical
   name yourself.

## 3 · Figures that argue (图文并茂)

A figure earns its place when it makes **one claim** faster than prose can.

- **Audit existing figures first.** For each one, what claim does it make? If you
  can't say, redraw or drop it. Common failures: decorative architecture boxes,
  unreadable screenshots, charts whose takeaway isn't in the caption.
- **The caption states the takeaway**, not the topic. "Idle fraction ≈ 1 − 1/f:
  one slow expert stalls the whole step" beats "EP straggler diagram".
- **Pick the chart for the claim**: curves for trends, log-log for scaling laws,
  dumbbell for total vs active, before/after panels for mechanisms, a ladder for
  staged processes.
- **Label illustrative data 示意.** A schematic curve that looks like measured data
  is a quiet fabrication.
- **About one figure per major chapter**: an overview figure up top, then one or
  two in the chapters that carry the argument. More than two per chapter usually
  means some are decorative. The linter counts figures per chapter of 400+
  characters and flags the doc when more than a third of those chapters have
  none (MED above half). A doc with one figure at the top and ten bare chapters
  is not 图文并茂.
- **Every number in a figure also appears in the body**, with the same value. A
  figure that introduces a number the text never mentions has either a typo or an
  unsourced claim. The linter reconciles inline SVG, mermaid, and image captions
  on its own; for Feishu whiteboards pass the sources, because a fetched
  `<whiteboard>` block is empty: `--figures fig/` (chart spec `.json` or
  `.svg`). Without `--figures`, whiteboard numbers are **not** checked. Check
  them by eye against the server-rendered PNG.

## 4 · Aesthetics (last)

- Callouts with a consistent colour meaning (for example, blue for the thesis, green
  for back lines if you put them in callouts, orange for caveats). Don't use more than 3–4 semantic colours.
- Tables with a `colgroup` and a tinted header row. For the 820px content-weighted
  column convention, see `feishu-rendering.md`.
- Use code blocks with captions for configs and commands, not inline prose.
- Keep the visual rhythm varied (text, then a figure, then a table), so the doc
  doesn't show AI-flavored evenness at the section level.

## 5 · Thickness calibration (a check, not a fifth pass)

"扎实" is relative to what the author already accepts. Before writing, ask for or
find a **reference doc** in the same series or genre that the author considers
good, and match its weight. Do this again before delivery.

| Dimension | How to compare |
|---|---|
| Length per chapter | Characters per chapter against the reference's median |
| Worked examples | The reference has a computed example per mechanism: do you? Cover more than one representative case, not the one that happens to fit |
| Figures and tables | Count per chapter against the reference |
| Narrative | Does the reference tell an evolution (why each step was forced)? An inventory of the same facts is thinner, at any length |

Inside one doc, a chapter under about a third of the median chapter length is
either unfinished or not a chapter. The linter flags these (LOW). Thicken it with
a worked example, a counter-example, or the alternative that was turned down, or
merge it into a neighbour.

Thickness is evidence density, not length. Padding a thin chapter with
restatement makes the doc worse: if there is nothing more to say, merge it.
With no reference doc available, say so in the report instead of guessing a
target.

## Closing blocks (always)

- **Honest list (诚实清单)**: numbered claims that are unverified, estimated, or
  time-sensitive, each with what would verify it. 「标出未知比急着填满更重要。」
  When rewriting an existing doc with `--baseline`, if the author already deleted
  this section online, do not restore it (R5) — `check_draft.py` automatically
  downgrades the missing-honest-list check to `LOW` when absent in the baseline.
- **Revision log (修订记录)**: version, date, what changed structurally, and what
  was verified. It lets the author and reviewers audit the rewrite instead of
  having to trust it (likewise, do not restore if the author intentionally removed it).
