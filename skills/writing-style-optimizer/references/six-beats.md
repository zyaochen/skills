# The Six-Beat Skeleton — Full Playbook

A disciplined technical writer's persuasiveness comes not from novel claims but
from a **reproducible reasoning cadence**. Readers trust the *path*, not the
conclusion. This file gives each beat, why it works, the failure mode it fixes,
and a before/after.

## Table of Contents

- [Beat 1 · Contrast anchor](#beat-1--contrast-anchor)
- [Beat 2 · Retreat to first principles](#beat-2--retreat-to-first-principles)
- [Beat 3 · Throw the verdict](#beat-3--throw-the-verdict)
- [Beat 4 · First-person instance](#beat-4--first-person-instance)
- [Beat 5 · Self-defense](#beat-5--self-defense)
- [Beat 6 · Elevating reframe](#beat-6--elevating-reframe)
- [Diagnosing a draft against the beats](#diagnosing-a-draft-against-the-beats)

## Beat 1 · Contrast anchor

**Move:** Open with a striking number, a measured fact, or a deliberate hot take
— never with context-setting.

**Why:** The first sentence either creates a curiosity gap or wastes the reader's
attention. A surprising figure forces the question "wait, why?" and pulls them in.

**Fixes:** Throat-clearing intros ("In today's rapidly evolving landscape…").

**Example**
Before: *"Tool usage in agents is an interesting and important topic worth discussing."*
After: *"I logged every tool call my agent made for a week. Bash was 78%. MCP was 12%. That ratio changed how I build agents."*

## Beat 2 · Retreat to first principles

**Move:** Right after the hook, strip the topic to its simplest kernel — one
sentence that names what the thing *actually is* underneath the jargon.

**Why:** It earns trust (you understand the bone, not just the buzzwords) and
gives the reader a stable mental anchor before the complexity arrives.

**Fixes:** Detail dumps that bury the thesis.

**Example**
Before: three paragraphs on the ReAct loop, RAG pipelines, and orchestration.
After: *"Strip the magic away and an agent is a loop: call model, run tool, feed result back. The core is under 100 lines. Everything else is context."*

## Beat 3 · Throw the verdict

**Move:** State one quotable, falsifiable judgment. The line a reader would
screenshot and share.

**Why:** A piece without a memorable verdict has nothing to grab onto. Falsifiable
matters — "AI is changing things" is unquotable; "Most self-built ReAct frameworks
are no longer worth building" is a claim someone can argue with, which is why it
spreads.

**Fixes:** Mushy, unmemorable middles.

**Test:** If you can't say the thesis in one sentence someone could disagree with,
you don't have a verdict yet.

## Beat 4 · First-person instance

**Move:** Drop into a specific, lived "here's where *I* hit this." Dated, concrete,
with the actual artifact or failure named.

**Why:** Abstractions are cheap; scars are credibility. A real instance proves you
ran the experiment, not just had the opinion.

**Fixes:** Floating claims with no proof; the passive "one might observe".

**Example**
Before: *"This approach can lead to better results."*
After: *"I rebuilt the same task two ways. The custom framework lost to just feeding the docs to a general agent. That's when I stopped writing scaffolding."*

## Beat 5 · Self-defense

**Move:** Immediately after the verdict, pre-empt the strongest objection: "of
course, in special cases X still holds."

**Why:** Bold-but-bounded reads as *thought-through*; bold-but-unbounded reads as
*reckless*. Naming the exception shows you've already argued with yourself and
won — which makes the core claim stronger, not weaker.

**Fixes:** Overclaiming that invites easy rebuttal.

**Caution:** This is a boundary, not a retreat. One sharp exception, not five hedges
that dissolve the take.

## Beat 6 · Elevating reframe

**Move:** Close by zooming out to a larger lens — compounding, leverage, the long
game, what this means in a year.

**Why:** A conclusion that restates the body adds nothing. A reframe gives the
reader altitude and a reason to remember the piece tomorrow.

**Fixes:** Endings that just summarize.

**Example**
Before: *"In conclusion, agents are useful and you should try them."*
After: *"Treat your agent like a position you keep adding to. The compounding isn't in any single session — it's in the context you've spent a year teaching it that nobody can copy."*

## Diagnosing a draft against the beats

Walk the draft top to bottom and tag each beat as **present / weak / missing**.
The three that, when missing, most reliably make a piece fall flat:
- **No anchor** → reader never gets pulled in.
- **No verdict** → nothing to remember or share.
- **No lived instance** → claims float, credibility thin.

Prioritize fixing those three before polishing the rest.
