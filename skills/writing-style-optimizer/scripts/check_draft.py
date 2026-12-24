#!/usr/bin/env python3
"""Lightweight structural linter for a draft, against the writing-style-optimizer
framework. It does NOT judge meaning — it flags surface signals that usually
correlate with the framework's beats/anti-patterns, so the model can focus its
critique. Treat output as hints, not verdicts.

Accepts Markdown / plain text, or Feishu DocxXML (the output of
`lark-cli docs +fetch`); the format is auto-detected.

Checks (all drafts):
  - Opening line: does it lead with a number/take, or with throat-clearing?
  - Undefended intensifiers / caliber-less outcome adjectives.
  - Presence of any concrete figure (data-first) and data-dump.
  - First-person lived instance and pseudo-instance.
  - Boundary-marking and over-claim.
  - Paragraph-length evenness, stock AI connectives, hype / superiority claims.
  - Leftover placeholders ([need a real figure here], TODO, TBD).
  - Numbers drawn in figures (inline SVG, mermaid, captions, --figures files)
    that never appear in the body.

Extra checks for long-form docs (>= 5 top-level sections, or --genre long-form/share):
  - Thesis / reading map near the top.
  - Orphan sections: chapters that do not end with a prose judgement (the line
    after a 回到主线/小结 label if there is one, else the first sentence of the
    last paragraph when that paragraph is prose), and chapters that all return
    with the same boilerplate sentence.
  - Honest list (unverified claims) and revision log.
  - Lists hiding tables; no figures at all; major chapters without a figure.
  - Thin chapters (far shorter than the median chapter).
  - Spelling variants of one term, percentages quoted at two precisions, and
    non-canonical spellings from a --terms glossary.

Genre checks (--genre proposal|postmortem|share|briefing|sop|readme): the spine each genre needs,
see references/genres.md (and references/postmortem.md). sop / readme / briefing / proposal / postmortem skip the long-form spine.

Skim test (--skim): prints the thesis and each chapter's back-to-thesis line.
Read only those lines; if they do not read as a short version of the doc, the
main thread is a keyword decoration, not a causal chain.

Baseline mode (--baseline ORIG): diffs link sets and structure counts
(headings, tables, whiteboards, images) between the original and the rewrite,
so dropped citations and figures are caught before publishing.

Usage:
    python3 check_draft.py draft.md
    python3 check_draft.py draft.md --genre share --skim --fail-on med
    python3 check_draft.py draft.md --figures fig/ --terms glossary.txt
    python3 check_draft.py new.xml --baseline orig.xml [--strict]
    cat draft.md | python3 check_draft.py -
"""
import argparse
import html
import json
import os
import re
import sys
from collections import Counter
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

# The skill directory is published as-is; keep __pycache__ out of it.
sys.dont_write_bytecode = True

from density_checks import density_findings  # noqa: E402
from draft_rules import (  # noqa: E402
    ABSOLUTES, AI_STOCK, AI_STOCK_MIN_HITS, AUDIENCES, BACKUP, BACK_MATTER, BACK_TO_THESIS, BLAME, BLOCK_MARKS,
    BLOCK_TAGS, BORROWED_VOICE, BOUNDARY, BRIEFING_DEFAULT_MINUTES, BRIEFING_MAX_SECTIONS, CAPTION, DATE,
    DEFENSIVE, DEFENSIVE_MIN_HITS, FIGURE, FIG_BLOCK, FIG_MARK, FIRST_PERSON, GENRES, GENRE_BANS, GENRE_RULES,
    HONEST_LIST, HYPE, INTENSIFIERS, JARGON, LIVED_CUE, LONG_FORM_MIN_SECTIONS, MAJOR_CHAPTER_CHARS, MD_IMAGE,
    MERMAID, NON_CODE_SPAN, NON_PROSE_LINE, NUMBER, PERCENT, PLACEHOLDER, PROCESS_NARRATION, RANK, READING_MAP,
    REFERENCE_GENRES, REVISION_LOG, RULE_LINE, SENTENCE, SKIM_MIN_CHARS, SPEC_LAYOUT_KEYS, SPINE_GENRES,
    SPOKEN_UNITS_PER_MIN, TABLE_BLOCK, THESIS, THIN_CHAPTER_RATIO, THROAT_CLEARING, TOKEN, TOKEN_WAN,
    WHITEBOARD, XML_HINT,
)


def read(path):
    if path == "-":
        return sys.stdin.read()
    with open(path, encoding="utf-8") as f:
        return f.read()


def is_xml(raw):
    return len(XML_HINT.findall(raw)) >= 3


def to_text(raw):
    """Normalise to Markdown-ish text; every figure becomes one FIG_MARK line."""
    if not is_xml(raw):
        return MD_IMAGE.sub(FIG_BLOCK, MERMAID.sub(FIG_BLOCK, raw))
    s = re.sub(r"<title[^>]*>.*?</title>", "\n\n", raw, flags=re.S | re.I)
    s = WHITEBOARD.sub(FIG_BLOCK, s)
    s = re.sub(r"<(img|image)\b[^>]*>", FIG_BLOCK, s, flags=re.I)
    s = re.sub(
        r"<h([1-6])[^>]*>(.*?)</h\1>",
        lambda m: "\n\n" + "#" * int(m.group(1)) + " " + m.group(2) + "\n\n",
        s, flags=re.S | re.I,
    )
    s = re.sub(r"<pre\b[^>]*>(.*?)</pre>", r"\n\n```\n\1\n```\n\n", s, flags=re.S | re.I)
    s = re.sub(r"</?code\b[^>]*>", "`", s, flags=re.I)
    s = re.sub(r"</table\s*>", TABLE_BLOCK, s, flags=re.I)
    s = re.sub(r"<li\b[^>]*>", "\n- ", s, flags=re.I)
    s = BLOCK_TAGS.sub("\n\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    return html.unescape(s)


def svg_text(markup):
    """Visible labels of an inline figure (SVG <text>, or tag-stripped source)."""
    labels = re.findall(r"<text\b[^>]*>(.*?)</text>", markup, re.S | re.I)
    return re.sub(r"<[^>]+>", " ", " ".join(labels) if labels else markup)


def figure_texts(raw):
    """Text that lives inside figures: inline SVG labels, mermaid, captions."""
    if is_xml(raw):
        out = [svg_text(m.group(1) or "") for m in WHITEBOARD.finditer(raw)]
        out += re.findall(r"<img\b[^>]*?\bcaption=\"([^\"]*)\"", raw, re.I)
    else:
        out = MERMAID.findall(raw) + MD_IMAGE.findall(raw)
    return [html.unescape(t) for t in out if t.strip()]


def stats(raw):
    text = to_text(raw)
    xml = is_xml(raw)
    headings = re.findall(r"^(#{1,6})\s+(.+)$", text, re.M)
    links = set()
    for u in re.findall(r"https?://[^\s\"'<>)\]]+", html.unescape(raw)):
        links.add(u.rstrip(".,;:，。"))
    if xml:
        tables = len(re.findall(r"<table\b", raw, re.I))
        whiteboards = len(re.findall(r"<whiteboard\b", raw, re.I))
        images = len(re.findall(r"<(img|image)\b", WHITEBOARD.sub("", raw), re.I))
        bullets = len(re.findall(r"<li\b", raw, re.I))
    else:
        tables = len(re.findall(r"(?:^\|.*\|\s*\n)+", raw, re.M))
        whiteboards = len(re.findall(r"```mermaid", raw))
        images = len(re.findall(r"!\[[^\]]*\]\(", raw))
        bullets = len(re.findall(r"^\s*(?:[-*+]|\d+\.)\s+", raw, re.M))
    return {
        "text": text, "headings": headings, "links": links, "tables": tables,
        "whiteboards": whiteboards, "images": images, "bullets": bullets,
        "figure_texts": figure_texts(raw),
    }


def top_sections(text, headings):
    """Split into sections at the top structural level (skipping a lone title)."""
    if not headings:
        return []
    levels = sorted({len(h[0]) for h in headings})
    level = levels[0]
    if sum(1 for h in headings if len(h[0]) == level) == 1 and len(levels) > 1:
        level = levels[1]
    pat = re.compile(r"^#{%d}\s+(.+)$" % level, re.M)
    marks = list(pat.finditer(text))
    out = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out.append((m.group(1).strip(), text[m.end():end]))
    return out


def body_sections(sections):
    """Chapters that carry the argument (no reading guide, closing blocks, back matter)."""
    skip = (READING_MAP, HONEST_LIST, REVISION_LOG, BACK_MATTER)
    return [(t, b) for t, b in sections if not any(p.search(t) for p in skip)]


def paragraphs(text):
    return [p.strip() for p in re.split(r"\n\s*\n", text)
            if p.strip() and p.strip() not in BLOCK_MARKS
            and not re.match(r"^#{1,6}\s", p.strip())]


def prose(text):
    """Text without code, URLs and block marks — what term checks should read."""
    s = re.sub(r"```.*?```", " ", text, flags=re.S)
    s = re.sub(r"`[^`\n]*`", " ", s)
    s = re.sub(r"https?://\S+", " ", s)
    for mark in BLOCK_MARKS:
        s = s.replace(mark, " ")
    return s


def has_mark(line):
    return any(mark in line for mark in BLOCK_MARKS)


def line_after(body, pos):
    """First substantial line at or after pos ('' if nothing follows)."""
    fallback = ""
    for line in body[pos:].splitlines():
        line = line.strip().lstrip("：:，,—-】]）)*# ").strip()
        if not line or has_mark(line):
            continue
        if len(line) >= SKIM_MIN_CHARS:
            return line
        fallback = fallback or line
    return fallback


def closing_line(body):
    """First sentence of the chapter's last paragraph, or '' when that paragraph is
    not prose (a list, table, code, heading, figure, caption, or a short line)."""
    body = re.sub(r"```.*?```", "\n\n```\n\n", body, flags=re.S)
    blocks = [b.strip() for b in re.split(r"\n\s*\n", body)
              if b.strip() and not RULE_LINE.match(b.strip())]
    if not blocks:
        return ""
    lines = [l.strip().lstrip(">").strip() for l in blocks[-1].splitlines()]
    para = " ".join(l for l in lines if l)
    if (any(NON_PROSE_LINE.match(l) or has_mark(l) for l in lines)
            or CAPTION.match(para) or len(para) < SKIM_MIN_CHARS):
        return ""
    para = re.sub(r"^\*\*([^*\n]+)\*\*", r"\1", para).lstrip("*").strip()
    m = SENTENCE.match(para)
    return m.group(0).strip() if m else para


def back_line(body):
    """The sentence a chapter hands back to the thesis ('' if none): the line after
    the last back-to-thesis label, or else the chapter's closing prose sentence."""
    marks = list(BACK_TO_THESIS.finditer(body))
    return line_after(body, marks[-1].end()) if marks else closing_line(body)


def skim(text, sections):
    """Thesis plus each chapter's back-to-thesis line, for the manual skim test."""
    head = text[: max(800, len(text) // 8)]
    m = THESIS.search(head)
    thesis = line_after(head, head.rfind("\n", 0, m.start()) + 1) if m else ""
    return thesis, [(t, back_line(b)) for t, b in body_sections(sections)]


def analyze(raw, genre="auto", figures=(), terms=(), minutes=None, audience="partner"):
    st = stats(raw)
    text = st["text"]
    sections = top_sections(text, st["headings"])
    spine = genre in SPINE_GENRES or (
        genre == "auto" and len(sections) >= LONG_FORM_MIN_SECTIONS)
    reference = genre in REFERENCE_GENRES
    findings = opening_findings(text, anchor=not reference)
    if not reference:
        findings += evidence_findings(text, spine or genre in ("briefing", "proposal", "postmortem"),
                                      lived=genre not in ("briefing", "proposal", "postmortem"))
    ext_fig_texts = [t for _, t in figures]
    findings += (
        hygiene_findings(text)
        + register_findings(text, figure_texts=list(st["figure_texts"]) + ext_fig_texts)
        + inline_code_findings(raw)
        + density_findings(raw, st, audience=audience)
    )
    if spine:
        findings += long_form_findings(st, sections) + chapter_findings(st, sections)
    if terms or spine or genre not in ("auto", "short"):
        findings += consistency_findings(text, terms)
    findings += figure_number_findings(st, figures)
    findings += genre_findings(raw, text, sections, genre, minutes)
    return st, sections, spine, findings


def opening_findings(text, anchor=True):
    findings = []
    body_lines = [l for l in text.splitlines()
                  if l.strip() and not has_mark(l) and not re.match(r"^\s*#{1,6}\s", l)]
    opener = body_lines[0] if body_lines else ""
    if any(re.search(p, opener, re.I) for p in THROAT_CLEARING):
        findings.append(("HIGH", "Opening line is throat-clearing — replace with a "
                                 "contrast anchor (a number or a take). [Beat 1]"))
    elif anchor and not FIGURE.search(opener) and not THESIS.search(opener) and not re.search(
        r"(没必要|必须|根本|其实|the truth is|most|no longer)", opener, re.I
    ):
        findings.append(("MED", "Opening doesn't lead with a figure, verdict, or "
                                "thesis — consider a sharper anchor. [Beat 1]"))

    hits = []
    for pat in INTENSIFIERS:
        hits += [m.group(0) for m in re.finditer(pat, text, re.I)]
    if hits:
        findings.append(("MED", f"Undefended intensifiers / caliber-less adjectives "
                                f"({len(hits)}): {', '.join(sorted(set(hits))[:8])} — "
                                f"attach a figure with its caliber, or cut. "
                                f"[fingerprints 1, 8]"))
    return findings


def lived_findings(text, long_form):
    if not FIRST_PERSON.search(text):
        if long_form:
            return [("LOW", "No first-person instance — fine for a reference "
                            "doc, but make sure at least one worked example "
                            "with real numbers anchors the thesis. [genres.md]")]
        return [("HIGH", "No first-person lived instance — claims may float. "
                         "Anchor one to a real, dated experience. [Beat 4]")]
    if not LIVED_CUE.search(text) and not long_form:
        return [("MED", "First person present but no concrete scar (no date, "
                        "named artifact, or failure). Add what actually broke "
                        "and when. [Beat 4]")]
    return []


def evidence_findings(text, long_form, lived=True):
    findings = []
    if not FIGURE.search(text):
        findings.append(("HIGH", "No concrete figure anywhere — the piece isn't "
                                 "data-first. Add at least one real number. [fingerprint 1]"))
    elif not long_form:
        figs = len(FIGURE.findall(text))
        sentences = max(1, len(re.findall(r"[.。!?！？]", text)))
        ratio = figs / sentences
        if (figs >= 4 and ratio >= 0.8) or (figs >= 6 and ratio >= 0.5):
            findings.append(("MED", f"Data-dump: {figs} figures across ~{sentences} "
                                    f"sentences (ratio {ratio:.2f}) — lead with the ONE "
                                    f"figure that matters, narrate the rest. [fingerprint 1]"))

    if lived:
        findings += lived_findings(text, long_form)

    if not BOUNDARY.search(text):
        findings.append(("MED", "No boundary-marking ('of course…', '当然…', 反例) "
                                "— bold claims read unbounded. [Beat 5 / fingerprint 3]"))
        abs_hits = []
        for pat in ABSOLUTES:
            abs_hits += re.findall(pat, text, re.I)
        if len(abs_hits) >= 3:
            findings.append(("MED", f"Over-claim: {len(abs_hits)} absolutes "
                                    f"({', '.join(sorted(set(x.lower() for x in abs_hits))[:6])}) "
                                    f"with zero boundary. Keep the take, add one honest "
                                    f"exception. [Beat 5]"))
    return findings


def hygiene_findings(text):
    findings = []
    paras = paragraphs(text)
    ph = sorted(set(m.group(0) for m in PLACEHOLDER.finditer(text)))
    if ph:
        findings.append(("HIGH", f"Leftover placeholders: {', '.join(ph)} — resolve "
                                 f"with the author before publishing."))

    if len(paras) >= 4:
        lens = [len(p) for p in paras]
        mean = sum(lens) / len(lens)
        cv = (sum((l - mean) ** 2 for l in lens) / len(lens)) ** 0.5 / mean if mean else 0
        if cv < 0.25:
            findings.append(("LOW", f"Paragraphs are unusually even (CV={cv:.2f}) — "
                                    f"AI-flavored monotony. Let the verdict be a short, "
                                    f"sharp line. [anti-pattern]"))
    return findings


def pattern_hits(patterns, text):
    return [m.group(0) for pat in patterns for m in re.finditer(pat, text, re.I)]


def strip_revision_and_back_matter(text):
    """Drop revision log and trailing back-matter sections before prose-only checks."""
    out, skipping = [], False
    for line in text.splitlines():
        m = re.match(r"^(#{1,3})\s+(.+)$", line)
        if m:
            skipping = bool(REVISION_LOG.search(m.group(2)) or BACK_MATTER.search(m.group(2)))
        if not skipping:
            out.append(line)
    return "\n".join(out)


def register_findings(text, figure_texts=()):
    out = []
    body = prose(text)
    stock = pattern_hits(AI_STOCK, body)
    if len(stock) >= AI_STOCK_MIN_HITS:
        out.append(("LOW", f"Stock connectives ({len(stock)}): "
                           f"{', '.join(sorted(set(stock))[:8])} — AI-flavored filler; "
                           f"state the claim directly. [fingerprints anti-patterns]"))
    hype = pattern_hits(HYPE, body)
    if hype:
        out.append(("MED", f"Hype / superiority claims ({len(hype)}): "
                           f"{', '.join(sorted(set(hype))[:8])} — report the measured "
                           f"result with its caliber, or cut. [fingerprints anti-patterns]"))
    blame = pattern_hits(BLAME, body)
    if blame:
        out.append(("LOW", f"Blame wording ({len(blame)}): "
                           f"{', '.join(sorted(set(blame))[:8])} — write a cross-team boundary "
                           f"as who owns what and who hands what to whom. [de-ai-tone §4]"))
    borrowed = pattern_hits(BORROWED_VOICE, body)
    if borrowed:
        out.append(("LOW", f"Borrowed voice ({len(borrowed)}): "
                           f"{', '.join(sorted(set(borrowed))[:4])} — restate the idea in this "
                           f"doc's own terms and examples. [de-ai-tone §4]"))
    jargon_scope = body + ("\n" + "\n".join(figure_texts) if figure_texts else "")
    jargon = pattern_hits(JARGON, jargon_scope)
    if jargon:
        out.append(("LOW", f"Insider jargon / coined slang ({len(jargon)}): "
                           f"{', '.join(sorted(set(jargon))[:8])} — replace with plain full "
                           f"names of the concrete mechanism in prose, tables, and chart labels. "
                           f"[de-ai-tone §3]"))
    defensive = pattern_hits(DEFENSIVE, body)
    if len(defensive) >= DEFENSIVE_MIN_HITS:
        out.append(("LOW", f"Defensive phrasing ({len(defensive)}): "
                           f"{', '.join(sorted(set(defensive))[:6])} — state directly what was "
                           f"observed, what broke, and who acts next. [de-ai-tone §4]"))
    tok_wan = [m.group(0) for m in TOKEN_WAN.finditer(jargon_scope)]
    if tok_wan:
        out.append(("LOW", f"Token counts written with '万' ({len(tok_wan)}): "
                           f"{', '.join(sorted(set(tok_wan))[:4])} — use 'k' notation "
                           f"(e.g. 200k, 38.3k) for token units. [de-ai-tone §4]"))
    proc_body = prose(strip_revision_and_back_matter(text))
    proc_hits = pattern_hits(PROCESS_NARRATION, proc_body)
    if proc_hits:
        out.append(("LOW", f"Process / revision narration in body ({len(proc_hits)}): "
                           f"{', '.join(sorted(set(proc_hits))[:4])} — present only the final "
                           f"result, current status, and next steps; keep debug logs and "
                           f"mistake notes in chat. [de-ai-tone §2]"))
    return out


def inline_code_findings(raw):
    """Flag inline <code> / backticks wrapping plain numbers, amounts, models, tools, or status."""
    if is_xml(raw):
        cleaned = re.sub(r"<pre\b[^>]*>.*?</pre>", " ", raw, flags=re.S | re.I)
        spans = [
            html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
            for m in re.finditer(r"<code\b[^>]*>(.*?)</code>", cleaned, re.S | re.I)
        ]
    else:
        cleaned = re.sub(r"```.*?```", " ", raw, flags=re.S)
        spans = [m.group(1).strip() for m in re.finditer(r"(?<!`)`([^`\n]+)`(?!`)", cleaned)]
    bad = [s for s in spans if s and NON_CODE_SPAN.match(s)]
    if not bad:
        return []
    return [("LOW", f"Inline code wrapping non-code values ({len(bad)}): "
                    f"{', '.join(sorted(set(bad))[:8])} — reserve inline code for real field "
                    f"names, API/file paths, identifiers, and CLI commands/flags; write amounts, "
                    f"tokens, model/product names, and status labels as plain text or bold. "
                    f"[de-ai-tone §4]")]


def long_form_findings(st, sections):
    text = st["text"]
    out = []
    head = text[: max(800, len(text) // 8)]
    if not THESIS.search(head):
        out.append(("MED", "No thesis signal near the top — add a one-sentence thesis "
                           "callout before chapter 1. [long-form-docs.md §1]"))
    if not READING_MAP.search(head):
        out.append(("LOW", "No reading map near the top — add a table of parts → "
                           "question answered → link. [long-form-docs.md §1]"))
    out += thread_findings(sections)
    if not HONEST_LIST.search(text):
        out.append(("MED", "No honest list of unverified / time-sensitive claims. "
                           "[long-form-docs.md closing blocks]"))
    if not REVISION_LOG.search(text):
        out.append(("LOW", "No revision log. [long-form-docs.md closing blocks]"))
    if st["bullets"] >= 15 and st["tables"] == 0:
        out.append(("LOW", f"{st['bullets']} list items and no tables — some lists are "
                           f"probably comparisons hiding a table. [fingerprints anti-patterns]"))
    if st["whiteboards"] + st["images"] == 0:
        out.append(("LOW", "No figures at all in a long-form doc — add one per major "
                           "chapter where a figure makes a claim faster than prose. "
                           "[long-form-docs.md §3]"))
    return out


def thread_findings(sections):
    """Orphan chapters, and chapters that return to the thesis with boilerplate."""
    out = []
    backs = [(t, back_line(b)) for t, b in body_sections(sections)]
    orphans = [t for t, line in backs if not line]
    if backs and len(orphans) / len(backs) > 0.5:
        shown = "; ".join(orphans[:5]) + (" …" if len(orphans) > 5 else "")
        out.append(("MED", f"{len(orphans)}/{len(backs)} chapters do not end with a prose "
                           f"judgement — possible orphans: {shown}. Close each chapter "
                           f"with a paragraph whose first sentence says what it "
                           f"established and which premise it hands on. "
                           f"[long-form-docs.md §1, de-ai-tone.md]"))
    seen = Counter(re.sub(r"\W+", "", line) for _, line in backs if line)
    repeated = sum(n for n in seen.values() if n >= 2)
    if repeated:
        out.append(("MED", f"{repeated} chapters return to the thesis with the same "
                           f"sentence — a keyword, not a link in the chain. Each chapter "
                           f"hands over one distinct premise; run --skim and read the "
                           f"lines in order. [long-form-docs.md §1]"))
    return out


def chapter_findings(st, sections):
    """Figure density per major chapter, and chapters far thinner than the rest."""
    out = []
    sized = [(t, len(b.replace(FIG_MARK, "").strip()), b.count(FIG_MARK))
             for t, b in body_sections(sections)]
    major = [(t, figs) for t, size, figs in sized if size >= MAJOR_CHAPTER_CHARS]
    bare = [t for t, figs in major if figs == 0]
    drawn = st["whiteboards"] + st["images"]
    if drawn and len(major) >= 3 and len(bare) * 3 > len(major):
        sev = "MED" if len(bare) * 2 > len(major) else "LOW"
        shown = "; ".join(bare[:5]) + (" …" if len(bare) > 5 else "")
        out.append((sev, f"{len(bare)}/{len(major)} major chapters have no figure: "
                         f"{shown} — aim for about one figure per chapter, each making "
                         f"one claim. [long-form-docs.md §3]"))
    sizes = sorted(size for _, size, _ in sized)
    median = sizes[len(sizes) // 2] if sizes else 0
    thin = [t for t, size, _ in sized if size < median * THIN_CHAPTER_RATIO]
    if len(sizes) >= 4 and median >= MAJOR_CHAPTER_CHARS and thin:
        out.append(("LOW", f"Thin chapters (under {int(THIN_CHAPTER_RATIO * 100)}% of the "
                           f"median {median} chars): {'; '.join(thin[:5])} — thicken with "
                           f"a worked example, or merge into a neighbour. "
                           f"[long-form-docs.md §5]"))
    return out


def spelling_variants(body):
    """Latin terms written more than one way (case / hyphen / underscore)."""
    body = re.sub(r"^#{1,6}\s.*$", " ", body, flags=re.M)  # headings may title-case
    cjk = len(re.findall(r"[一-鿿]", body))
    latin = len(re.findall(r"[A-Za-z]", body))
    cjk_doc = cjk * 4 >= latin
    groups = {}
    for tok in TOKEN.findall(body):
        if len(tok) < 3:
            continue
        # In English prose a capitalised common word is not a variant of itself.
        form = tok if cjk_doc or not tok[1:].islower() else tok.lower()
        groups.setdefault(re.sub(r"[-_]", "", tok.lower()), Counter())[form] += 1
    return [c for c in groups.values() if len(c) >= 2]


def precision_drift(body):
    """Percentages quoted at two precisions where one rounds to the other."""
    plain, bounds = set(), set()
    for m in PERCENT.finditer(body):
        (bounds if m.group("bound") else plain).add(m.group("val"))
    pairs = []
    for coarse in sorted(plain - bounds):
        digits = len(coarse.partition(".")[2])
        unit = Decimal(1).scaleb(-digits)
        for fine in sorted(plain):
            if len(fine.partition(".")[2]) <= digits:
                continue
            rounded = {Decimal(fine).quantize(unit, rounding=r)
                       for r in (ROUND_HALF_UP, ROUND_DOWN)}
            if Decimal(coarse) in rounded:
                pairs.append(f"{coarse}% vs {fine}%")
    return pairs


def glossary_drift(body, terms):
    """Non-canonical spellings in use, per glossary group (first name is canonical)."""
    out = []
    for names in terms:
        rest, used = body, []
        for name in sorted(names, key=len, reverse=True):
            count = rest.count(name)
            rest = rest.replace(name, " ")
            if count and name != names[0]:
                used.append(f"{name}×{count}")
        if used:
            out.append(f"{names[0]} ← {', '.join(sorted(used))}")
    return out


def consistency_findings(text, terms=()):
    out = []
    body = prose(text)
    drift = glossary_drift(body, terms)
    if drift:
        out.append(("MED", f"Glossary terms written in non-canonical form: "
                           f"{'; '.join(drift[:6])} — one concept, one spelling. "
                           f"[long-form-docs.md §2]"))
    variants = spelling_variants(body)
    if variants:
        shown = "; ".join(" / ".join(f"{k}×{n}" for k, n in c.most_common())
                          for c in variants[:6])
        out.append(("LOW", f"{len(variants)} term(s) spelled more than one way: {shown} "
                           f"— pick one spelling per term. [long-form-docs.md §2]"))
    pairs = precision_drift(body)
    if pairs:
        out.append(("LOW", f"Percentages quoted at two precisions: {'; '.join(pairs[:5])} "
                           f"— same quantity gets one precision; different quantities "
                           f"get their calibers named. [long-form-docs.md §2]"))
    return out


def numbers(text):
    """Normalised numeric tokens worth reconciling (no dates, years, ordinals < 10)."""
    out = set()
    for tok in NUMBER.findall(DATE.sub(" ", text)):
        tok = tok.replace(",", "")
        if "." in tok:
            tok = tok.rstrip("0").rstrip(".")
        whole = "." not in tok
        if whole and (float(tok) < 10 or 1900 <= float(tok) <= 2100):
            continue
        out.add(tok)
    return out


def spec_strings(node):
    """Human-visible strings and numbers of a lark-figure spec."""
    if isinstance(node, bool) or node is None:
        return []
    if isinstance(node, (int, float, str)):
        return [str(node)]
    if isinstance(node, dict):
        return [s for k, v in node.items() if k not in SPEC_LAYOUT_KEYS
                for s in spec_strings(v)]
    return [s for v in node for s in spec_strings(v)]


def load_figures(paths):
    """Read figure sources (lark-figure spec .json, .svg) into (name, text) pairs."""
    files = []
    for path in paths:
        if os.path.isdir(path):
            files += sorted(os.path.join(path, n) for n in os.listdir(path)
                            if n.endswith((".json", ".svg")) and not n.endswith(".report.json"))
        else:
            files.append(path)
    out = []
    for path in files:
        source = read(path)
        if path.endswith(".json"):
            try:
                source = " ".join(spec_strings(json.loads(source)))
            except json.JSONDecodeError as e:
                raise SystemExit(f"{path}: not valid JSON ({e})")
        else:
            source = svg_text(source)
        out.append((os.path.basename(path), html.unescape(source)))
    return out


def load_terms(path):
    """Glossary file: one concept per line, canonical name first (a = b, c)."""
    groups = []
    for line in read(path).splitlines():
        names = [n.strip() for n in re.split(r"[=,，、|]", line.split("#", 1)[0]) if n.strip()]
        if len(names) >= 2:
            groups.append(names)
    return groups


def figure_number_findings(st, figures=()):
    known = numbers(st["text"])
    sources = [(f"figure #{i}", t) for i, t in enumerate(st["figure_texts"], 1)]
    stray = []
    for name, text in sources + list(figures):
        missing = sorted(numbers(text) - known, key=float)
        if missing:
            stray.append(f"{name}: {', '.join(missing[:6])}")
    if not stray:
        return []
    return [("MED", f"Numbers drawn in {len(stray)} figure(s) never appear in the body — "
                    f"reconcile figure and text, or name the source in prose: "
                    f"{'; '.join(stray[:6])}. [long-form-docs.md §3]")]


def spoken_units(text):
    return len(re.findall(r"[一-鿿]", text)) + len(re.findall(r"[A-Za-z0-9]+", text))


def briefing_budget(text, sections, minutes=None):
    out = []
    spoken = text
    for title, body in sections:
        if BACKUP.search(title):
            spoken = spoken.replace(body, "")
    units = spoken_units(prose(spoken))
    limit = (minutes or BRIEFING_DEFAULT_MINUTES) * SPOKEN_UNITS_PER_MIN
    if units > limit:
        budget = f"{minutes}-minute slot" if minutes else "10-minute ceiling (pass --minutes)"
        out.append(("MED" if minutes else "LOW",
                    f"Briefing runs ~{units} spoken units against ~{limit} for a {budget} "
                    f"(rule of thumb {SPOKEN_UNITS_PER_MIN}/min) — cut, or move detail to "
                    f"backup Q&A. [genres.md oral briefing]"))
    main = [t for t, _ in sections if not BACKUP.search(t)]
    if len(main) > BRIEFING_MAX_SECTIONS:
        out.append(("MED", f"{len(main)} top-level sections — a spoken briefing carries "
                           f"one claim, at most 3 points and one ask; merge or move the "
                           f"rest to backup Q&A. [genres.md oral briefing]"))
    return out


def genre_findings(raw, text, sections, genre, minutes=None):
    out = []
    scopes = {"all": text, "head": text[: max(1200, len(text) // 5)], "raw": raw}
    for sev, pat, need, scope, msg in GENRE_RULES.get(genre, []):
        if sum(1 for _ in re.finditer(pat, scopes[scope], re.I | re.M)) < need:
            out.append((sev, msg))
    for sev, pat, msg in GENRE_BANS.get(genre, []):
        hits = [m.group(0) for m in re.finditer(pat, prose(text), re.I)]
        if hits:
            out.append((sev, msg.format(n=len(hits), hits=", ".join(sorted(set(hits))[:8]))))
    if genre == "briefing":
        out += briefing_budget(text, sections, minutes)
    return out


def baseline_findings(old, new):
    out = []
    missing = sorted(old["links"] - new["links"])
    if missing:
        shown = "\n    ".join(missing[:15]) + ("\n    …" if len(missing) > 15 else "")
        out.append(("HIGH", f"{len(missing)} link(s) from the original are gone — "
                            f"restore or justify:\n    {shown}"))
    for key in ("whiteboards", "images", "tables"):
        if new[key] < old[key]:
            out.append(("MED", f"{key} dropped {old[key]} → {new[key]} — confirm each "
                               f"removal was an intentional redraw or cut."))
    if len(new["headings"]) < len(old["headings"]) * 0.7:
        out.append(("MED", f"Headings dropped {len(old['headings'])} → "
                           f"{len(new['headings'])} — check that no section was lost."))
    return out


def print_baseline(path, old, new):
    print(f"Baseline: {path}")
    for key in ("headings", "links", "tables", "whiteboards", "images"):
        o, n = old[key], new[key]
        o, n = (len(o), len(n)) if isinstance(o, (list, set)) else (o, n)
        print(f"  {key:<12} {o:>4} → {n:<4}")


def print_skim(text, sections):
    thesis, backs = skim(text, sections)
    print("Skim test — read ONLY these lines, in order. If they do not read as a short "
          "version of the doc, the main thread is not there yet:")
    print(f"  thesis: {thesis or '(none found)'}")
    for i, (title, line) in enumerate(backs, 1):
        print(f"  [{i}] {title} → {line or '(does not end with a prose judgement)'}")
    print()


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("draft", help="Markdown / text / DocxXML file, or - for stdin")
    ap.add_argument("--genre", choices=GENRES, default="auto",
                    help="genre spine to check (auto: long-form when >= 5 sections)")
    ap.add_argument("--audience", choices=AUDIENCES, default="partner",
                    help="target audience calibrating density thresholds "
                         "(exec: goal/decision-focused, partner: default cross-team, "
                         "expert: deep technical evidence)")
    ap.add_argument("--baseline", help="original version to diff links/structure against")
    ap.add_argument("--figures", nargs="+", default=[], metavar="PATH",
                    help="lark-figure spec .json / .svg files or dirs whose numbers "
                         "must appear in the body")
    ap.add_argument("--terms", metavar="FILE",
                    help="glossary: one concept per line, canonical name first (a = b, c)")
    ap.add_argument("--minutes", type=int, help="speaking slot for --genre briefing")
    ap.add_argument("--skim", action="store_true",
                    help="print thesis + each chapter's back-to-thesis line")
    ap.add_argument("--fail-on", choices=("high", "med", "low"),
                    help="exit 1 if any finding at or above this severity")
    ap.add_argument("--min-severity", choices=("low", "med", "high"), default="low",
                    help="display only findings at or above this severity (suppressed counts summarized)")
    ap.add_argument("--strict", action="store_true", help="same as --fail-on high")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    raw = read(args.draft)
    st, sections, spine, findings = analyze(
        raw, genre=args.genre, figures=load_figures(args.figures),
        terms=load_terms(args.terms) if args.terms else (), minutes=args.minutes,
        audience=args.audience)
    mode = args.genre if args.genre != "auto" else ("long-form" if spine else "short-form")
    aud = f", audience={args.audience}" if args.audience != "partner" else ""
    print(f"Draft: {args.draft}  |  {mode}{aud}, {len(sections)} sections, "
          f"{len(paragraphs(st['text']))} paragraphs, {len(st['text'])} chars")
    if args.baseline:
        old = stats(read(args.baseline))
        print_baseline(args.baseline, old, st)
        if not HONEST_LIST.search(old["text"]):
            findings = [
                ("LOW", msg + " (absent in baseline — keep deleted if author removed it [R5])")
                if sev == "MED" and msg.startswith("No honest list")
                else (sev, msg)
                for sev, msg in findings
            ]
        findings += baseline_findings(old, st)
    print()
    if args.skim:
        print_skim(st["text"], sections)
    if not findings:
        print("No structural red flags detected. Proceed to qualitative critique.")
        return 0
    min_rank = RANK[args.min_severity.upper()]
    shown = [(sev, msg) for sev, msg in sorted(findings, key=lambda x: RANK[x[0]]) if RANK[sev] <= min_rank]
    hidden = len(findings) - len(shown)
    for sev, msg in shown:
        print(f"[{sev}] {msg}")
    if hidden:
        print(f"(+{hidden} lower-severity findings hidden by --min-severity {args.min_severity})")
    print("\n(Hints only — judge meaning yourself.)")
    fail_on = (args.fail_on or ("high" if args.strict else "")).upper()
    return 1 if fail_on and any(RANK[s] <= RANK[fail_on] for s, _ in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
