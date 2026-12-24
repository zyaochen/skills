#!/usr/bin/env python3
"""Delivery gate for a doc draft: check_draft.py (+skim, +figures, +baseline), ai_tone.py and sources.py.

Every Feishu doc the draft links or cites must be approved in ref/SOURCES.json (see sources.py);
unregistered or unapproved ones are MED, revoked ones (here or in an upstream task) are HIGH.

Waivers live in <task_dir>/.docgate_waivers, one per line: `<regex> | <reason>`. A waived
finding is still printed as WAIVED with its reason so the delivery report can quote it.
Exit 0 only when no unwaived MED (or worse) remains.

    python3 doc_gate.py <task_dir> <draft> --genre share [--audience partner] [--figures fig/] [--baseline snap/x.xml]
"""

import argparse
import html
import os
import re
import subprocess
import sys
from pathlib import Path

import ai_tone
import lark
import sources

def _resolve_check_draft():
    env = os.environ.get("CHECK_DRAFT")
    if env:
        return Path(env)
    sibling = Path(__file__).resolve().parents[2] / "writing-style-optimizer/scripts/check_draft.py"
    if sibling.is_file():
        return sibling
    return Path.home() / ".claude/skills/writing-style-optimizer/scripts/check_draft.py"


CHECK_DRAFT = _resolve_check_draft()
FINDING = re.compile(r"^\[(HIGH|MED|LOW)\] (.*)$")
# A <pre> without <code> is stored with literal &lt;br/&gt; and renders as one line.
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
COL_WIDTH = re.compile(r"\bwidth=\"(\d+(?:\.\d+)?)\"", re.I)
SKIP_MENTION_BLOCKS = re.compile(
    r"<(pre|code|a|cite|task)\b[^>]*?(?:/>|>.*?</\1>)", re.S | re.I
)
PLAIN_AT_USER = re.compile(r"(?<![A-Za-z0-9._%+-])@[一-鿿]{2,4}")
PLAIN_TASK_ID = re.compile(r"(?<![A-Za-z0-9_/-])\bt\d{4,8}\b")


def _strip_tags(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def structure_findings(draft_xml):
    out = []
    # Hard structural / rendering defects (HIGH / MED).
    n = len(PRE_WITHOUT_CODE.findall(draft_xml))
    if n:
        out.append(("HIGH", f'xml: {n} <pre> block(s) without <code>; write <pre lang=".."><code>a<br/>b</code></pre>'))
    if "&lt;br/&gt;" in draft_xml:
        out.append(("HIGH", "xml: literal &lt;br/&gt; in the draft; a code block lost its <code> wrapper"))
    no_pre = PRE_BLOCK.sub("", draft_xml)
    double_num, li_in_h = [], 0
    for m in HEADING_BLOCK.finditer(no_pre):
        lvl, attrs, inner = int(m.group(1)), m.group(2), m.group(3)
        if LI_TAG.search(inner):
            li_in_h += 1
        if lvl >= 2 and 'seq="auto"' in attrs.lower():
            plain_h = _strip_tags(inner)
            if MANUAL_NUM_PREFIX.match(plain_h):
                double_num.append(plain_h[:24])
    if double_num:
        out.append((
            "MED",
            f'xml: {len(double_num)} heading(s) combine seq="auto" with manual numbering '
            f"({', '.join(double_num[:4])}); drop manual leading numbers",
        ))
    if li_in_h:
        out.append(("MED", f"xml: {li_in_h} heading(s) contain nested <li>; never put <li> inside headings"))

    # Soft Feishu formatting advisories (LOW).
    h1_n = len(H1_TAG.findall(no_pre))
    if h1_n:
        out.append((
            "LOW",
            f'xml: {h1_n} body <h1> heading(s) — Feishu body headings should start at <h2 seq="auto">',
        ))
    h2_attrs = H2_TAG.findall(no_pre)
    if len(h2_attrs) >= 2:
        missing_seq = sum(1 for a in h2_attrs if 'seq="auto"' not in a.lower())
        if missing_seq:
            out.append((
                "LOW",
                f'xml: {missing_seq}/{len(h2_attrs)} <h2> heading(s) omit seq="auto" — '
                f'prefer Feishu native auto-numbering (<h2 seq="auto">) without manual numbers',
            ))
    bad_code = [
        _strip_tags(m.group(1))
        for m in INLINE_CODE.finditer(no_pre)
        if NON_CODE_SPAN.match(_strip_tags(m.group(1)))
    ]
    if bad_code:
        out.append((
            "LOW",
            f"xml: inline <code> wraps {len(bad_code)} non-code value(s) "
            f"({', '.join(sorted(set(bad_code))[:8])}) — reserve <code> for fields, paths, "
            f"identifiers, and CLI commands/flags; write amounts, tokens, models/tools, and status plainly",
        ))
    unweighted, off_width = 0, []
    for tbl in TABLE_BLOCK.findall(no_pre):
        cols = COL_TAG.findall(tbl)
        if not cols:
            unweighted += 1
            continue
        widths = [COL_WIDTH.search(c) for c in cols]
        if any(w is None for w in widths):
            unweighted += 1
            continue
        total = int(round(sum(float(w.group(1)) for w in widths)))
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
        for line in p.read_text().splitlines():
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
    ap.add_argument("--baseline", help="pre-edit snapshot XML for link/figure loss checks")
    ap.add_argument("--quiet-low", action="store_true", help="summarize LOW advisories as a count line instead of printing each")
    a = ap.parse_args(argv)
    if a.figures and not (Path(a.task_dir) / a.figures).is_dir():
        # A wrong path used to print an empty skim and still say PASS.
        sys.exit(f"--figures {a.figures!r} is not a directory under {a.task_dir}; pass it relative to the task dir")
    if not CHECK_DRAFT.is_file():
        sys.exit(f"check_draft.py not found at {CHECK_DRAFT}; install writing-style-optimizer or set CHECK_DRAFT")

    audience = a.audience or lark.load_state(a.task_dir).get("audience")
    draft_xml = Path(a.draft).read_text()
    findings, skim = run_check_draft(a.draft, a.genre, a.figures, a.baseline, a.task_dir, audience=audience)
    struct = structure_findings(draft_xml)
    if any("xml: inline <code> wraps" in m for _, m in struct):
        findings = [f for f in findings if not f[1].startswith("check_draft: Inline code wrapping non-code")]
    findings += [(s, "ai_tone: " + m) for s, m in ai_tone.check(draft_xml)]
    findings += struct
    findings += sources.findings(a.task_dir, draft_xml)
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
