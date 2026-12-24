#!/usr/bin/env python3
"""Flag AI-sounding prose and cited docs without links in a Markdown or DocxXML draft.

Complements writing-style-optimizer/check_draft.py. Every rule here came from user feedback
("AI 味很重", "引用的文档没有加超链接"). Hints, not verdicts.

    python3 ai_tone.py <draft> [--fail-on med|low]
"""

import argparse
import re
import sys
from pathlib import Path

# (severity, name, regex, min hits before reporting, advice)
RULES = [
    ("LOW", "不是…而是", r"不是[^。；！？\n]{1,30}而是", 2, "直接说是什么；对比用数字或表格"),
    ("MED", "回到主线套话", r"回到主线|所以第.{1,3}(幕|章|节)要回答", 1, "章尾写这一章留下的具体问题"),
    ("MED", "幕/场标签", r"第[一二三四五六七八九十\d]+幕", 1, "按时间或判断句命名章节"),
    (
        "MED",
        "填表式小标签",
        r"(<b>|\*\*)?(局面|决定|没走的路|结果|主张|边界|一句话)(</b>|\*\*)?[：:]",
        3,
        "写成连贯叙述，标签只留一处",
    ),
    ("MED", "元叙述", r"本(章|节|文)(将|会)(介绍|讨论|探讨|阐述)|下面我们(来)?(看|聊)", 2, "删掉，直接给内容"),
    (
        "LOW",
        "空洞连接词",
        r"值得注意的是|需要指出的是|总而言之|综上所述|不难发现|毋庸置疑|显而易见|事实上，",
        2,
        "删掉或换成具体因果",
    ),
    (
        "LOW",
        "黑话",
        r"赋能|抓手|打通|全方位|深度融合|一站式|闭环生态|底层逻辑|颗粒度|对齐颗粒",
        2,
        "换成具体动作和对象",
    ),
    ("LOW", "夸大", r"业界领先|遥遥领先|超越|革命性|颠覆|极致|完美", 1, "给对照基线和实测差距"),
]
CORNER_PER_K = 3.0  # 「」 pairs per 1000 chars
BOLD_PER_PARA = 0.35  # bold spans per paragraph


def strip(xml):
    t = re.sub(r"<pre.*?</pre>|```.*?```", "", xml, flags=re.DOTALL)
    return re.sub(r"<[^>]+>", "", t)


def check(raw):
    body, _refs = split_references(raw)  # style rules skip references and revision logs
    text = strip(body)
    out = []
    for sev, name, pat, min_hits, advice in RULES:
        hits = [m.group(0) for m in re.finditer(pat, body)]
        if len(hits) >= min_hits:
            out.append((sev, f"{name} ×{len(hits)}（例：{'、'.join(sorted(set(hits))[:3])}）→ {advice}"))
    n = max(len(text), 1)
    corners = text.count("「")
    if corners / n * 1000 > CORNER_PER_K:
        out.append(("LOW", f"「」 过密：{corners} 处 / {n} 字 → 只给术语首次定义和原话用"))
    paras = max(len(re.findall(r"<p>|<p |<li|\n\n", body)), 1)
    bolds = len(re.findall(r"<b>|\*\*[^*]+\*\*", body))
    if bolds / paras > BOLD_PER_PARA:
        out.append(("LOW", f"加粗过密：{bolds} 处 / {paras} 段 → 每章最多一两处"))
    out += link_findings(raw)
    return out


def link_findings(raw):
    """Cited docs (《title》) that never appear inside a link."""
    linked = set()
    for m in re.finditer(r"<a [^>]*>(.*?)</a>|\[([^\]]+)\]\([^)]+\)", raw, re.DOTALL):
        linked.update(re.findall(r"《([^》]+)》", m.group(1) or m.group(2) or ""))
    cited = re.findall(r"《([^》]+)》", strip(raw))
    missing = sorted({c for c in cited if c not in linked})
    out = []
    if missing:
        out.append(
            ("MED", f"引用文档没有超链接（{len(missing)} 份）：{'、'.join(missing[:6])} → 首次出现处加 <a href>")
        )
    body, refs = split_references(raw)
    url = r'href="([^"]+)"|\]\(([^)\s]+)\)'
    ref_urls = {a or b for a, b in re.findall(url, refs)}
    body_urls = {a or b for a, b in re.findall(url, body)}
    only_in_refs = ref_urls - body_urls
    if refs and only_in_refs:
        out.append(
            (
                "MED",
                (
                    f"{len(only_in_refs)}/{len(ref_urls)} 份参考文档只在文末列出，正文没有内联链接 → "
                    "在正文首次提到处加 <a href>"
                ),
            )
        )
    return out


BACK_MATTER = re.compile(
    r"<h[1-3][^>]*>\s*(?:第\s*\d+\s*章\s*[·・]\s*)?(?:参考文档|参考资料|参考文献|引用文档|延伸阅读|相关文档|相关阅读|修订记录"
    r"|References|Further reading)\s*</h[1-3]>"
    r"|^#{1,3}\s+(?:参考文档|参考资料|参考文献|引用文档|延伸阅读|相关文档|相关阅读|修订记录|References|Further reading)\s*$",
    re.MULTILINE,
)


def split_references(raw):
    """Split at the first back-matter heading (references, further reading, revision log)."""
    m = BACK_MATTER.search(raw)
    return (raw[: m.start()], raw[m.start() :]) if m else (raw, "")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("draft")
    ap.add_argument("--fail-on", choices=["med", "low", "none"], default="none")
    a = ap.parse_args(argv)
    findings = check(Path(a.draft).read_text())
    for sev, msg in findings:
        print(f"[{sev}] {msg}")
    if not findings:
        print("ai_tone: clean")
    order = {"MED": 2, "LOW": 1}
    bar = {"med": 2, "low": 1, "none": 9}[a.fail_on]
    return 1 if any(order[s] >= bar for s, _ in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
