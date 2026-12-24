#!/usr/bin/env python3
"""Platform-agnostic delivery gate for Markdown and DocxXML drafts.

Combines writing-style-optimizer's check_draft.py (+skim, +figures, +baseline), ai_tone.py,
sources.py (ref/SOURCES.json isolation), optional XML structure checks (auto-enabled for .xml),
and .docgate_waivers. Exit 0 only when no unwaived HIGH/MED finding remains.

    python3 doc_gate.py <task_dir> <draft> --genre share [--audience partner] [--figures fig/] [--baseline snap/x]
"""

import argparse
import html
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_tone
import sources

STATE_FILE = ".docstate.json"


def _resolve_check_draft():
    env = os.environ.get("CHECK_DRAFT")
    if env:
        return Path(env)
    sibling = Path(__file__).resolve().parents[2] / "writing-style-optimizer/scripts/check_draft.py"
    if sibling.is_file():
        return sibling
    return Path.home() / ".claude/skills/writing-style-optimizer/scripts/check_draft.py"


def _load_state(task_dir):
    p = Path(task_dir) / STATE_FILE
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


CHECK_DRAFT = _resolve_check_draft()
FINDING = re.compile(r"^\[(HIGH|MED|LOW)\] (.*)$")
PRE_WITHOUT_CODE = re.compile(r"<pre\b[^>]*>(?!\s*<code\b)")
PRE_BLOCK = re.compile(r"<pre\b[^>]*>.*?</pre>", re.S | re.I)
HEADING_BLOCK = re.compile(r"<h([1-6])\b([^>]*)>(.*?)</h\1>", re.S | re.I)
LI_TAG = re.compile(r"<li\b", re.I)
MANUAL_NUM_PREFIX = re.compile(
    r"^\s*(?:\d+(?:\.\d+)*\s*[.、)\s]|第[一二三四五六七八九十\d]+[章节步条]|"
    r"[一二三四五六七八九十]+、|[（(][一二三四五六七八九十\d]+[）)])"
)
H1_TAG = re.compile(r"<h1\b[^>]*>", re.I)
H2_TAG = re.compile(r"<h2\b([^>]*)>", re.I)
INLINE_CODE = re.compile(r"<code\b[^>]*>(.*?)</code>", re.S | re.I)
NON_CODE_SPAN = re.compile(
    r"^(?:"
    r"[¥$€£]\s*\d[\d,.]*(?:\s*[kKmMbB万亿])?"
    r"|[+-]?\d[\d,.]*\s*(?:%|pp|x|×|k|M|G|T|ms/token|tokens?/s|tok/s|tokens?|req/s|"
    r"ms|s|min|h|d|bps|Kbps|Mbps|Gbps|Tbps|RPS|QPS|TPS|IOPS|KB|KiB|MB|MiB|GB|GiB|"
    r"TB|TiB|PB|W|kW|MW|℃|°C|Hz|MHz|GHz|μs|us|ns|"
    r"倍|次|跳|个|台|人|层|组|轮|步|天|小时|分钟|秒|年|月|周|元|美元|万|亿)"
    r"|\d{1,3}(?:,\d{3})+"
    r"|Claude(?:\s+(?:Opus|Sonnet|Haiku)(?:\s+\d+(?:\.\d+)*)?)?"
    r"|GPT-\d[\w.-]*"
    r"|Gemini(?:\s+\d[\w.\s-]*)?"
    r"|DeepSeek(?:-[\w.-]+)?"
    r"|Qwen(?:\s*\d[\w.-]*)?"
    r"|Cursor|Feishu|Lark|GitHub|Kubernetes|Docker|Redis|MySQL|PostgreSQL|"
    r"Kafka|Flink|Spark|ClickHouse|Prometheus|Grafana"
    r"|已确认|已合并|已部署|已验收|已上线|已完成|已关闭|进行中|待确认|待验证|未开始|"
    r"阻塞|达标|未达标|有条件达标|通过|失败|高优|中优|低优|"
    r"PASS|FAIL|WIP|DONE|BLOCKED|PENDING|APPROVED|REJECTED"
    r")$"
)
TABLE_BLOCK = re.compile(r"<table\b[^>]*>.*?</table>", re.S | re.I)
COL_TAG = re.compile(r"<col\b([^>]*)/?>", re.I)
COL_WIDTH = re.compile(r'\bwidth="(\d+(?:\.\d+)?)"', re.I)
SKIP_MENTION_BLOCKS = re.compile(
    r"<(pre|code|a|cite|task)\b[^>]*?(?:/>|>.*?</\1>)", re.S | re.I
)
PLAIN_AT_USER = re.compile(r"(?<![A-Za-z0-9._%+-])@[一-鿿]{2,4}")
PLAIN_TASK_ID = re.compile(r"(?<![A-Za-z0-9_/-])\bt\d{4,8}\b")
DOCX_XML_HINT = re.compile(r"<(?:p|h[1-6]|table|callout|whiteboard|pre)\b", re.I)


def _strip_tags(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def _is_xml_draft(draft_path, text):
    suffix = Path(draft_path).suffix.lower()
    if suffix == ".md":
        return False
    if suffix == ".xml":
        return True
    return bool(DOCX_XML_HINT.search(text))


def structure_findings(draft_xml):
    out = []
    n = len(PRE_WITHOUT_CODE.findall(draft_xml))
    if n:
        out.append(("HIGH", f'xml: {n} <pre> block(s) without <code>; write <pre lang=".."><code>a<br/>b</code></pre>'))
    if "&lt;br/&gt;" in draft_xml:
        out.append(("HIGH", "xml: escaped &lt;br/&gt; in draft (renders literally as <br/>)"))
    no_pre = PRE_BLOCK.sub("", draft_xml)
    li_in_h = [m.group(0)[:60] for m in HEADING_BLOCK.finditer(no_pre) if LI_TAG.search(m.group(3))]
    if li_in_h:
        out.append(("HIGH", f"xml: {len(li_in_h)} heading(s) contain <li> tags (invalid DocxXML): {li_in_h[0]}"))
    h1_count = len(H1_TAG.findall(no_pre))
    if h1_count:
        out.append(("LOW", f'xml: {h1_count} body <h1> heading(s) — Feishu body headings should start at <h2 seq="auto">'))
    h2_attrs = H2_TAG.findall(no_pre)
    h2_without_seq = sum(1 for a in h2_attrs if not re.search(r'\bseq="auto"', a, re.I))
    if len(h2_attrs) >= 2 and h2_without_seq:
        out.append((
            "LOW",
            f'xml: {h2_without_seq}/{len(h2_attrs)} <h2> heading(s) lack seq="auto" — add seq="auto" and omit manual numbers',
        ))
    dup_num = []
    for m in HEADING_BLOCK.finditer(no_pre):
        attrs, inner = m.group(2), _strip_tags(m.group(3))
        if re.search(r'\bseq="auto"', attrs, re.I) and MANUAL_NUM_PREFIX.match(inner):
            dup_num.append(inner[:32])
    if dup_num:
        out.append((
            "MED",
            f'xml: {len(dup_num)} heading(s) combine seq="auto" with a manual number prefix '
            f"(renders double numbers like '1 1.'): {', '.join(dup_num[:3])}",
        ))
    bad_codes = []
    for m in INLINE_CODE.finditer(no_pre):
        val = _strip_tags(m.group(1))
        if val and NON_CODE_SPAN.match(val):
            bad_codes.append(val)
    if len(bad_codes) >= 3:
        sample = ", ".join(dict.fromkeys(bad_codes[:6]))
        out.append((
            "LOW",
            f"xml: inline <code> wraps {len(bad_codes)} non-code value(s) ({sample}) — "
            "reserve <code> for code, commands, paths, and identifiers",
        ))
    unweighted, off_width = 0, []
    for tbl in TABLE_BLOCK.findall(no_pre):
        cols = COL_TAG.findall(tbl)
        widths = [int(float(w.group(1))) for c in cols for w in [COL_WIDTH.search(c)] if w]
        if not cols or len(widths) < len(cols):
            unweighted += 1
            continue
        total = sum(widths)
        if total < 680 or total > 1060:
            off_width.append(f"{total}px")
    if unweighted or off_width:
        parts = []
        if unweighted:
            parts.append(f"{unweighted} table(s) missing <col width>")
        if off_width:
            parts.append(f"total width outside ~820px default/1020px wide ({', '.join(off_width[:4])})")
        out.append((
            "LOW",
            f"xml: table column width — {'; '.join(parts)}; allocate column widths to ~820px by content weight",
        ))
    plain_text = _strip_tags(SKIP_MENTION_BLOCKS.sub(" ", no_pre))
    plain_users = sorted(set(PLAIN_AT_USER.findall(plain_text)))
    if plain_users:
        out.append((
            "LOW",
            f"xml: plain-text @mention(s) ({', '.join(plain_users[:4])}) — "
            f'use <cite type="user" user-id="ou_xxx"/> for collaborators',
        ))
    plain_tasks = sorted(set(PLAIN_TASK_ID.findall(plain_text)))
    if plain_tasks:
        out.append((
            "LOW",
            f"xml: plain-text task id(s) ({', '.join(plain_tasks[:4])}) — "
            f'mount tasks directly with <task task-id="TASK_GUID"/>',
        ))
    return out


def load_waivers(task_dir):
    p = Path(task_dir) / ".docgate_waivers"
    out = []
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#") and "|" in line:
                pat, reason = line.split("|", 1)
                out.append((re.compile(pat.strip()), reason.strip()))
    return out


def run_check_draft(draft, genre, figures, baseline, task_dir, audience=None):
    args = [sys.executable, str(CHECK_DRAFT), draft, "--genre", genre, "--skim"]
    if audience:
        args += ["--audience", audience]
    if figures:
        args += ["--figures", str(Path(task_dir) / figures)]
    if baseline:
        args += ["--baseline", baseline]
    proc = subprocess.run(args, capture_output=True, text=True, check=False)
    findings, other = [], []
    for line in proc.stdout.splitlines():
        m = FINDING.match(line.strip())
        if m:
            findings.append((m.group(1), "check_draft: " + m.group(2)))
        else:
            other.append(line)
    if proc.returncode not in (0, 1):
        findings.append(("HIGH", f"check_draft crashed: {proc.stderr[-400:]}"))
    return findings, other


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("task_dir")
    ap.add_argument("draft")
    ap.add_argument(
        "--genre",
        default="share",
        choices=["short", "long-form", "proposal", "postmortem", "share", "briefing", "sop", "readme", "auto"],
    )
    ap.add_argument(
        "--audience",
        choices=["exec", "partner", "expert"],
        help="target audience for check_draft density thresholds (defaults to .docstate.json audience if set)",
    )
    ap.add_argument("--figures", help="spec/svg dir relative to task_dir, e.g. fig/")
    ap.add_argument("--baseline", help="pre-edit snapshot for link/figure loss checks")
    ap.add_argument("--quiet-low", action="store_true", help="summarize LOW advisories as a count line instead of printing each")
    a = ap.parse_args(argv)
    if a.figures and not (Path(a.task_dir) / a.figures).is_dir():
        sys.exit(f"--figures {a.figures!r} is not a directory under {a.task_dir}; pass it relative to the task dir")
    if not CHECK_DRAFT.is_file():
        sys.exit(f"check_draft.py not found at {CHECK_DRAFT}; install writing-style-optimizer or set CHECK_DRAFT")

    audience = a.audience or _load_state(a.task_dir).get("audience")
    draft_text = Path(a.draft).read_text(encoding="utf-8")
    findings, skim = run_check_draft(a.draft, a.genre, a.figures, a.baseline, a.task_dir, audience=audience)
    if _is_xml_draft(a.draft, draft_text):
        struct = structure_findings(draft_text)
        if any("xml: inline <code> wraps" in m for _, m in struct):
            findings = [f for f in findings if not f[1].startswith("check_draft: Inline code wrapping non-code")]
        findings += struct
    findings += [(s, "ai_tone: " + m) for s, m in ai_tone.check(draft_text)]
    findings += sources.findings(a.task_dir, draft_text)
    waivers = load_waivers(a.task_dir)

    print("\n".join(ln for ln in skim if ln.strip() and not ln.startswith("(Hints")))
    print("-" * 60)
    blocking = 0
    low_skipped = 0
    for sev, msg in findings:
        reason = next((r for pat, r in waivers if pat.search(msg)), None)
        if reason:
            print(f"[WAIVED {sev}] {msg}\n    reason: {reason}")
            continue
        if a.quiet_low and sev == "LOW":
            low_skipped += 1
            continue
        print(f"[{sev}] {msg}")
        blocking += sev in ("HIGH", "MED")
    if low_skipped:
        print(f"[LOW] ({low_skipped} advisory item(s) omitted by --quiet-low; rerun without it before final delivery)")
    verdict = "PASS" if blocking == 0 else f"FAIL ({blocking} blocking)"
    print("-" * 60)
    print(f"gate: {verdict}. Read the skim lines above as a short version of the doc before delivering.")
    return 0 if blocking == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
