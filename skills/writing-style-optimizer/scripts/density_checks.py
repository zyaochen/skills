"""Information-density checks for check_draft.py (anti-bombardment rules).

Flags surface patterns that turn a normal-length doc into a wall of dense prose,
calibrated by target audience (`exec` | `partner` | `expert`):
  1. Overloaded bullet items (one bullet packing multiple mechanisms/cases).
  2. Multiple dated incident/drill cases stacked in narrative prose instead of tables.
  3. Long headings or sparse heading anchors in long docs.
  4. Heavy parenthetical aside clutter (nested/long bracketed supplements).
  5. Slash/dunhao ('、'/'/') noun-chain bombardment inside prose sentences.
  6. Multi-layer opening summaries (long upfront summary block + overview table).
  7. (exec only) Heavy prose chapters that should move detail into an appendix/table.
"""
import html
import re

from draft_rules import AUDIENCE_PROFILES, BACK_MATTER, BLOCK_MARKS, XML_HINT

_TABLE_XML = re.compile(r"<table\b[^>]*>.*?</table>", re.S | re.I)
_PRE_XML = re.compile(r"<pre\b[^>]*>.*?</pre>", re.S | re.I)
_LI_XML = re.compile(r"<li\b[^>]*>(.*?)</li>", re.S | re.I)
_CALLOUT_XML = re.compile(r"<callout\b[^>]*>(.*?)</callout>", re.S | re.I)
_MD_TABLE = re.compile(r"(?:^\|.*\|\s*(?:\n|$))+", re.M)
_MD_FENCE = re.compile(r"```.*?```", re.S)
_MD_BULLET = re.compile(r"^\s*(?:[-*+•]|\d+[.)])\s+(.+)$", re.M)
_URL = re.compile(r"https?://\S+")
_PAREN = re.compile(r"[（(]([^（）()\n]{1,160})[）)]")
# Dated case shorthand: 0314 / 0918 / 250314 / 2025-09-18 (excludes plain years 19xx/20xx).
_CASE_CODE = re.compile(
    r"(?<![A-Za-z0-9_./-])"
    r"(?:(?:20\d{2}[-/.])(?:0[1-9]|1[0-2])[-/.](?:0[1-9]|[12]\d|3[01])"
    r"|(?:2[0-9])(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])"
    r"|(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01]))"
    r"(?![A-Za-z0-9_./-])"
)
_OVERVIEW_TABLE_CUE = re.compile(r"(章节|核心问题|导读|阅读地图|目录|overview|reading map)", re.I)


def _is_xml(raw):
    return len(XML_HINT.findall(raw)) >= 3


def _strip_xml_tags(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def _strip_back_matter(text):
    """Drop trailing reference/appendix sections so citation lists do not trigger prose checks."""
    pat = re.compile(r"^#{1,3}\s+(.+)$", re.M)
    for m in pat.finditer(text):
        if BACK_MATTER.search(m.group(1)):
            return text[: m.start()]
    return text


def _non_table_prose(raw, text):
    """Prose outside tables, code blocks, URLs, and trailing reference lists."""
    if _is_xml(raw):
        cleaned = _PRE_XML.sub("\n\n", _TABLE_XML.sub("\n\n", raw))
        cleaned = re.sub(r"<title[^>]*>.*?</title>", "\n\n", cleaned, flags=re.S | re.I)
        cleaned = re.sub(
            r"<h([1-6])[^>]*>(.*?)</h\1>",
            lambda m: "\n\n" + "#" * int(m.group(1)) + " " + _strip_xml_tags(m.group(2)) + "\n\n",
            cleaned, flags=re.S | re.I,
        )
        cleaned = re.sub(r"<li\b[^>]*>", "\n- ", cleaned, flags=re.I)
        cleaned = re.sub(r"</?(p|div|li|ul|ol|callout|blockquote|br)\b[^>]*>", "\n", cleaned, flags=re.I)
        body = _strip_xml_tags(cleaned)
    else:
        body = _MD_TABLE.sub("\n\n", _MD_FENCE.sub("\n\n", text))
    body = _strip_back_matter(body)
    body = _URL.sub(" ", body)
    body = re.sub(r"`[^`\n]*`", " ", body)
    for mark in BLOCK_MARKS:
        body = body.replace(mark, " ")
    return body


def _extract_bullets(raw, body):
    """Top-level prose bullet items (excluding table cells and reference lists)."""
    if _is_xml(raw):
        cleaned = _PRE_XML.sub("", _TABLE_XML.sub("", raw))
        for m in re.finditer(r"<h[1-3][^>]*>(.*?)</h[1-3]>", cleaned, re.S | re.I):
            if BACK_MATTER.search(_strip_xml_tags(m.group(1))):
                cleaned = cleaned[: m.start()]
                break
        return [
            re.sub(r"\s+", " ", _URL.sub(" ", _strip_xml_tags(m.group(1)))).strip()
            for m in _LI_XML.finditer(cleaned)
            if _strip_xml_tags(m.group(1))
        ]
    return [m.group(1).strip() for m in _MD_BULLET.finditer(body)]


def _bullet_findings(bullets, prof):
    soft, hard_lim, med_n = prof["bullet_soft"], prof["bullet_hard"], prof["bullet_med_count"]
    over = [len(b) for b in bullets if len(b) >= soft]
    if not over:
        return []
    hard = [n for n in over if n >= hard_lim]
    sev = "MED" if (len(over) >= med_n or hard) else "LOW"
    return [(
        sev,
        f"Overloaded bullets ({len(over)} items >= {soft} chars, max {max(over)}) — "
        f"keep one point per bullet (target <= 50 chars); split multi-cause or multi-case bullets "
        f"into subheadings or a compact table. [de-ai-tone.md §6]",
    )]


def _prose_case_findings(body, prof):
    min_codes, med_blocks = prof["prose_case_min"], prof["prose_case_med_blocks"]
    blocks = [
        line.strip()
        for line in body.splitlines()
        if line.strip() and not re.match(r"^#{1,6}\s", line.strip())
    ]
    dense = []
    for blk in blocks:
        codes = set(_CASE_CODE.findall(blk))
        if len(codes) >= min_codes:
            dense.append((len(codes), sorted(codes)[:4]))
    if not dense:
        return []
    sev = "MED" if len(dense) >= med_blocks else "LOW"
    sample = ", ".join("/".join(c) for _, c in dense[:3])
    return [(
        sev,
        f"Cases stacked in prose ({len(dense)} paragraph(s)/bullet(s) pack >= {min_codes} "
        f"dated cases, e.g. {sample}) — explain the mechanism in 2–3 plain sentences and move "
        f"historical case records into a table. [de-ai-tone.md §6]",
    )]


def _heading_findings(headings, total_chars, prof):
    out = []
    long_lim, hard_lim = prof["heading_long"], prof["heading_hard"]
    top_h = [t.strip() for hashes, t in headings if len(hashes) <= 2]
    long_h = [t for t in top_h if len(t) > long_lim]
    if long_h and (len(long_h) >= 2 or any(len(t) > hard_lim for t in long_h)):
        shown = "; ".join(f"{t[:24]}…({len(t)})" for t in long_h[:3])
        out.append((
            "LOW",
            f"Long top-level headings ({len(long_h)} > {long_lim} chars: {shown}) — "
            f"keep headings short (~15–20 chars) so the outline works as a scannable map. "
            f"[de-ai-tone.md §6]",
        ))
    if total_chars >= prof["sparse_min_chars"] and headings:
        avg = total_chars / len(headings)
        if avg > prof["sparse_max_per_h"]:
            out.append((
                "LOW",
                f"Sparse heading anchors ({total_chars} chars / {len(headings)} headings ≈ "
                f"{int(avg)} chars per heading) — add H2/H3/H4 anchors roughly every 150–300 chars "
                f"to break up walls of text. [de-ai-tone.md §6]",
            ))
    return out


def _paren_findings(body, prof):
    clean = re.sub(r"^#{1,6}\s.*$", " ", body, flags=re.M)
    parens = [m.group(1).strip() for m in _PAREN.finditer(clean)]
    long_lim = prof["paren_long"]
    long_p = [
        p for p in parens
        if len(p) >= long_lim and not re.fullmatch(r"[A-Za-z0-9\s._/-]+", p)
    ]
    chars = max(1, len(re.sub(r"\s+", "", clean)))
    per_k = len(parens) * 1000.0 / chars
    if len(long_p) >= prof["paren_long_med"]:
        sev = "MED"
    elif len(long_p) >= prof["paren_long_low"] or (
        len(parens) >= prof["paren_min_total"] and per_k >= prof["paren_per_k"]
    ):
        sev = "LOW"
    else:
        return []
    return [(
        sev,
        f"Parenthetical clutter ({len(parens)} parens, {len(long_p)} long >= {long_lim} chars) — "
        f"cut side notes, promote them to a sentence, or move them into table columns. "
        f"[de-ai-tone.md §6]",
    )]


def _chain_findings(body, prof):
    clean = re.sub(r"^#{1,6}\s.*$", " ", body, flags=re.M)
    sents = [s.strip() for s in re.split(r"[。！？!?\n]+", clean) if len(s.strip()) >= 15]
    seps_lim = prof["chain_seps"]
    heavy = [s for s in sents if len(re.findall(r"[、/]", s)) >= seps_lim]
    if len(heavy) < prof["chain_low"]:
        return []
    sev = "MED" if len(heavy) >= prof["chain_med"] else "LOW"
    return [(
        sev,
        f"Slash/list-chain overload ({len(heavy)} sentences pack >= {seps_lim} "
        f"'、'/'/' separators) — break long noun chains into distinct bullets or a table. "
        f"[de-ai-tone.md §6]",
    )]


def _opening_layer_findings(raw, text, prof):
    """Flag long upfront summary block + overview table before the first real heading."""
    max_open = prof["opening_max"]
    if _is_xml(raw):
        first_h = re.search(r"<h[1-6]\b", raw, re.I)
        lead_raw = raw[: first_h.start()] if first_h else raw[:1800]
        lead_raw = re.sub(r"<title[^>]*>.*?</title>", "", lead_raw, flags=re.S | re.I)
        callouts = _CALLOUT_XML.findall(lead_raw)
        tables = _TABLE_XML.findall(lead_raw)
        if callouts and tables:
            summary_len = sum(len(_strip_xml_tags(c)) for c in callouts)
            if summary_len >= max_open and any(
                _OVERVIEW_TABLE_CUE.search(_strip_xml_tags(t)) for t in tables
            ):
                return [(
                    "LOW",
                    f"Multi-layer opening summary ({summary_len}-char callout + overview table "
                    f"before the first heading) — use one clean funnel (background → goal → "
                    f"framing) instead of repeating conclusions multiple times up front. "
                    f"[de-ai-tone.md §6]",
                )]
        return []
    m_all = list(re.finditer(r"^#{1,2}\s+", text, re.M))
    if not m_all:
        return []
    end = m_all[1].start() if (m_all[0].start() == 0 and len(m_all) > 1) else m_all[0].start()
    lead = text[m_all[0].end():end] if m_all[0].start() == 0 else text[:end]
    has_table = bool(_MD_TABLE.search(lead)) and bool(_OVERVIEW_TABLE_CUE.search(lead))
    non_tbl = _MD_TABLE.sub("", lead).strip()
    if has_table and len(non_tbl) >= max_open:
        return [(
            "LOW",
            f"Multi-layer opening summary ({len(non_tbl)}-char lead + overview table before "
            f"section 1) — use one clean funnel (background → goal → framing) instead of "
            f"repeating conclusions multiple times up front. [de-ai-tone.md §6]",
        )]
    return []


def _exec_section_findings(body, prof):
    """For exec audience, flag prose-heavy sections whose details belong in an appendix."""
    cap = prof.get("max_section_prose", 0)
    if not cap:
        return []
    marks = list(re.finditer(r"^#{1,2}\s+(.+)$", body, re.M))
    heavy = []
    for i, m in enumerate(marks):
        title = m.group(1).strip()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(body)
        chunk = re.sub(r"\s+", "", body[m.end():end])
        if len(chunk) > cap:
            heavy.append(f"{title[:20]}({len(chunk)})")
    if not heavy:
        return []
    return [(
        "LOW",
        f"Heavy sections for exec audience ({len(heavy)} > {cap} prose chars: "
        f"{', '.join(heavy[:4])}) — keep only 1–2 headline numbers and the decision ask "
        f"in the body; move supporting detail to an appendix/table. [de-ai-tone.md §6]",
    )]


def _symbol_chain_findings(raw, body):
    """Flag telegraphic symbol chaining in prose and stacked-pipe titles."""
    out = []
    clean = re.sub(r"^#{1,6}\s.*$", " ", body, flags=re.M)
    sents = [s.strip() for s in re.split(r"[。！？!?\n]+", clean) if len(s.strip()) >= 12]
    chained = [s for s in sents if len(re.findall(r"(?:->|[→｜|·])", s)) >= 3]
    if chained:
        out.append((
            "LOW",
            f"Telegraphic symbol chaining ({len(chained)} sentence(s) pack >= 3 "
            f"'→'/'｜'/'·' connectors) — write complete sentences with '和/与/逗号/括号' "
            f"instead of chaining fragments. [de-ai-tone.md §4]",
        ))
    title = ""
    if _is_xml(raw):
        m = re.search(r"<title[^>]*>(.*?)</title>", raw, re.S | re.I)
        if m:
            title = _strip_xml_tags(m.group(1))
    else:
        m = re.search(r"^#\s+(.+)$", raw, re.M)
        if m:
            title = m.group(1).strip()
    if title and len(re.findall(r"[｜|]", title)) >= 2:
        out.append((
            "LOW",
            f"Stacked-pipe title ({title[:40]}) — keep the document title concise without "
            f"concatenating multiple subtitles via '｜'. [de-ai-tone.md §4]",
        ))
    return out


def density_findings(raw, st, audience="partner"):
    """Run all anti-density-bombardment checks tuned for the chosen audience."""
    prof = AUDIENCE_PROFILES.get(audience, AUDIENCE_PROFILES["partner"])
    body = _non_table_prose(raw, st["text"])
    bullets = _extract_bullets(raw, body)
    total_chars = len(re.sub(r"\s+", "", st["text"]))
    out = []
    out += _bullet_findings(bullets, prof)
    out += _prose_case_findings(body, prof)
    out += _heading_findings(st["headings"], total_chars, prof)
    out += _paren_findings(body, prof)
    out += _chain_findings(body, prof)
    out += _symbol_chain_findings(raw, body)
    out += _opening_layer_findings(raw, st["text"], prof)
    out += _exec_section_findings(body, prof)
    return out
