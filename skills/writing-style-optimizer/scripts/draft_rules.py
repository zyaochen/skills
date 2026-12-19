"""Lexicons, thresholds and genre rule tables for check_draft.py.

Data only: tune the linter here, keep the logic in check_draft.py. Every list
entry is a regex fragment matched case-insensitively against the draft.
"""
import re

INTENSIFIERS = [
    r"\bvery\b", r"\ba lot\b", r"\bsignificantly\b", r"\bhugely\b",
    r"\bdramatically\b", r"\bextremely\b", r"\bquite\b", r"\breally\b",
    "非常", "很多", "极大", "巨大", "显著地", "大幅", "效果明显", "进展顺利",
    "显著提升", "明显改善",
]
THROAT_CLEARING = [
    r"in today'?s", r"in this (post|article|blog)", r"with the rapid",
    r"as we all know", r"在当今", r"随着.*的发展", r"众所周知", r"本文将",
]
FIGURE = re.compile(r"\d+\s?(%|x|×|ms|s\b|k\b|万|倍|行|个|tokens?)", re.I)
FIRST_PERSON = re.compile(r"(^|[\s。.,，])(I |我)", re.M)
BOUNDARY = re.compile(
    r"(of course|to be honest|that said|however|当然|诚实|不过|话说回来|边界|反例|局限|非目标|非范围)",
    re.I,
)
# Lived-instance signal: a real scar needs concreteness, not just the word "I".
LIVED_CUE = re.compile(
    r"(\b(19|20)\d{2}\b|burned|broke|failed|crashed|lost|debugged|rebuilt|"
    r"踩坑|翻车|折腾|花了.*天|查了|崩了|挂了)", re.I
)
ABSOLUTES = [
    r"\balways\b", r"\bnever\b", r"\bnobody\b", r"\beveryone\b", r"\ball\b",
    r"\bevery\b", r"\bany(one|body)\b", r"almost always", r"without exception",
    "一定", "必然", "所有人", "任何人", "从不", "绝不", "永远",
]
PLACEHOLDER = re.compile(r"(\[need a real figure here\]|\bTODO\b|\bTBD\b|待补充|待补)", re.I)

# Register signals.
AI_STOCK = [
    "综上所述", "总而言之", "总的来说", "值得注意的是", "值得一提的是", "不难发现",
    "不难看出", "毋庸置疑", "不可否认", "至关重要", "赋能",
    r"it'?s worth noting", r"\bmoreover\b", r"\bfurthermore\b", r"\bdelve\b",
    r"\bin conclusion\b", r"\bseamless(ly)?\b", r"\btapestry\b",
]
AI_STOCK_MIN_HITS = 3
# "最强" is left out on purpose: "最强模型" usually names a model tier, not a claim.
HYPE = [
    "业界领先", "行业领先", "遥遥领先", "全球领先", "最先进", "颠覆", "革命性",
    "史无前例", "前所未有", "完美解决", "超越", "碾压", "吊打",
    r"world[- ]class", r"\brevolutionary\b", r"best[- ]in[- ]class",
    r"state[- ]of[- ]the[- ]art", r"cutting[- ]edge", r"game[- ]chang\w*",
    r"\bunparalleled\b",
]
# Cross-team boundaries written as blame. "推给" is left out: "把请求推给下游" is plain.
BLAME = [
    "背锅", "甩锅", "扯皮", "推诿", "踢皮球", "内伤", r"不替.{0,6}(?:兜底|背)",
    r"\bblame game\b", r"\bpass(?:ing)? the buck\b",
]
# Another writer's idea quoted in their voice instead of restated in this doc's terms.
BORROWED_VOICE = [
    r"正如.{1,16}?(?:所说|所言|指出|提到|写道)", r"借用.{1,16}?的(?:说法|话|比喻)",
    r"(?:那篇|某篇|原)文(?:章)?(?:中|里)(?:提到|指出|说)",
    r"\bas .{1,30}? (?:puts|put|says|said) it\b", r"\bto borrow .{1,30}?'s (?:phrase|words)\b",
]
COLLOQUIAL = (r"(说白了|咱们|然后呢|搞定|搞一下|其实吧|对吧|就是说|简单粗暴|贼快|"
              r"啥的|[吧嘛呗哈啦][。！!]|\bgonna\b|\bkinda\b|\bstuff\b|\byou know\b)")
# Insider jargon and coined slang that force readers to guess the concrete mechanism.
JARGON = [
    "契约", "夹具", "兜底", "护栏", "门禁", "体感", "证据窗",
    "又慢又肿", "短地图", "水测试", "三件套", "开刀",
]
# Defensive / overly-contrasted phrasing; disjoint from BOUNDARY (R4 explicit limits).
DEFENSIVE = [
    "不能证明", "不足以说明", "并非", "不代表",
    r"不是[^。；！？\n]{1,30}而是", "不一定", "不排除",
]
DEFENSIVE_MIN_HITS = 3
# Token counts prefer 'k' (e.g. 200k, 38.3k) rather than Chinese '万'.
TOKEN_WAN = re.compile(
    r"\d+(?:\.\d+)?\s*万\s*(?:个\s*)?(?<![A-Za-z])tokens?(?![A-Za-z])"
    r"|(?<![A-Za-z])tokens?(?![A-Za-z])\s*(?:数|量|上限|窗口|消耗)?\s*"
    r"(?:约|为|达|超过|超|约有)?\s*\d+(?:\.\d+)?\s*万",
    re.I,
)
# Process / debug / revision-story narration that belongs in chat, not the doc body.
PROCESS_NARRATION = [
    r"(?:之前|前面|上一?轮|刚才|起初)(?:我|我们)?(?:误判|搞错|写错|算错|漏看|走偏|改过)",
    r"(?:排查|调研|核对)过程(?:如下|中发现|里)",
    r"(?:本文|这版|本次)(?:之所以|为什么)(?:这样写|这样排|改写|调整结构)",
    r"(?:经过|历经)(?:多轮|几轮|反复)(?:讨论|拉扯|修改|迭代)后",
]
# Inline code restraint: values that should stay plain text or bold, not <code> / backticks.
# Case-sensitive on product/model/tool names so lowercase CLI binaries & identifiers stay clean.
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

# Long-form signals.
THESIS = re.compile(
    r"(一句话|核心结论|核心观点|结论先行|结论[：:]|TL;?DR|摘要|主线|thesis|bottom line|in one sentence)",
    re.I,
)
READING_MAP = re.compile(r"(阅读地图|阅读指南|导读|怎么读|reading map|how to read)", re.I)
BACK_TO_THESIS = re.compile(
    r"(回到主线|本章小结|小结|本节要点|takeaway|so what|key point)", re.I
)
HONEST_LIST = re.compile(
    r"(诚实清单|未验证|待核实|待验证|已知局限|局限性|unverified|limitations|"
    r"open questions|未决问题)", re.I
)
REVISION_LOG = re.compile(r"(修订记录|变更记录|版本记录|changelog|revision log)", re.I)
BACK_MATTER = re.compile(r"(附录|参考|appendix|references)", re.I)
BACKUP = re.compile(r"(备查|备用|附录|Q\s?&\s?A|问答|backup|appendix)", re.I)

# Without a BACK_TO_THESIS label, a chapter's back line is the first sentence of its
# last paragraph, and only when that paragraph is prose. These lines make a
# paragraph not prose: list items, table rows, headings, code fences, figure and
# table marks. A caption ("图 3：…", "Table 2.") belongs to its figure, so a chapter
# that ends on one is an orphan. Horizontal rules are dropped before the last
# paragraph is taken.
NON_PROSE_LINE = re.compile(r"^(?:[-*+•]\s|\d+(?:[.)]\s|、)|\||#{1,6}\s|```)")
CAPTION = re.compile(r"^(?:图|表|Figure|Fig\.?|Table)\s*\d*(?:[.-]\d+)*\s*[:：.]", re.I)
RULE_LINE = re.compile(r"^(?:[-*_]\s*){3,}$")
SENTENCE = re.compile(r".+?(?:[。！？!?]|\.(?=\s|$))", re.S)

LONG_FORM_MIN_SECTIONS = 5
MAJOR_CHAPTER_CHARS = 400
THIN_CHAPTER_RATIO = 0.35
SKIM_MIN_CHARS = 8
# Read-aloud pace used for the briefing budget: a rule of thumb, not a measurement.
SPOKEN_UNITS_PER_MIN = 250
BRIEFING_DEFAULT_MINUTES = 10
BRIEFING_MAX_SECTIONS = 5

GENRES = ("auto", "short", "long-form", "proposal", "postmortem", "share", "briefing", "sop", "readme")
SPINE_GENRES = ("long-form", "share")
REFERENCE_GENRES = ("sop", "readme")
RANK = {"HIGH": 0, "MED": 1, "LOW": 2}

# genre -> [(severity, pattern, minimum hits, scope, message)]; scope is one of
# all (normalised text), head (opening fifth), raw (source incl. markup).
GENRE_RULES = {
    "proposal": [
        ("MED",
         r"(目标|解决|范围|覆盖|优先|非目标|\bgoals?\b|\bobjectives?\b|\bscope\b|non-goals?)",
         1, "head",
         "Proposal does not state its goal and coverage scope near the top — name what "
         "it covers first and what it excludes. [genres.md conclusion-first]"),
        ("MED",
         r"(负责团队|负责人|责任人|负责方|分工|\bowner\b|RACI|团队)",
         1, "all",
         "Proposal names no owners or responsible teams — an action table without "
         "owners reads as a diagnosis, not an executable plan. [genres.md conclusion-first]"),
        ("MED",
         r"(\bP[0-2]\b|高优|优先级|重保|优先覆盖|\bpriority\b)",
         1, "all",
         "Proposal sets no priorities (P0/P1/高优) — rank what ships first so teams "
         "can trade scope against schedule. [genres.md conclusion-first]"),
        ("MED",
         r"(验收|达标|指标|阈值|看板|查询|OpenAPI|监控|巡检|演练|为\s*0|N/\d|"
         r"acceptance|SLO|metrics?|verif\w*)",
         1, "all",
         "Proposal has no falsifiable acceptance criteria or measurable target — "
         "replace slogans ('提升高可用') with a checkable state. [genres.md conclusion-first]"),
        ("MED",
         r"(排期|对齐|双周|周会|里程碑|阶段|后续\s*Action|推进|跟踪|\btrack\b|"
         r"roadmap|timeline|milestone)",
         1, "all",
         "Proposal has no alignment / schedule / tracking mechanism — state how "
         "open items become committed dates. [genres.md conclusion-first]"),
        ("LOW",
         r"(非目标|不做|不覆盖|放弃|淘汰|取舍|冲突|边界|成本|non-goals?|trade-?off|rejected)",
         1, "all",
         "Proposal names no non-goals, rejected options, or cost/capacity trade-offs. "
         "[genres.md conclusion-first]"),
        ("LOW",
         r"(观测|监控|看板|指标|查询能力|查询接口|巡检|打点|observability|dashboard)",
         1, "all",
         "Cross-team proposal lists no observability / query prerequisites — exposing "
         "metrics and query APIs first turns vague architecture asks into checkable P0s. "
         "[genres.md conclusion-first]"),
    ],
    "postmortem": [
        ("MED",
         r"(结论|达标|未达标|有条件达标|证据不足|定级|范围|影响面|TL;?DR|摘要|"
         r"\bsummary\b|\bscope\b|\bverdict\b|\bseverity\b)",
         1, "head",
         "Postmortem does not state incident/drill scope and conclusion near the top — "
         "lead with the verdict, scope/non-scope, and P0/open count. [postmortem.md]"),
        ("MED",
         r"(时间线|时刻|\b\d{1,2}:\d{2}\b|影响|故障定级|持续\s*\d+|耗时|回切|SLI|"
         r"\btimeline\b|\bimpact\b|\bduration\b)",
         1, "all",
         "Postmortem has no timeline or impact record — document key timestamps and "
         "observed impact with sources. [postmortem.md]"),
        ("MED",
         r"(根因|根本原因|直接原因|触发原因|root cause)",
         1, "all",
         "Postmortem has no root-cause analysis — dig to the mechanism layer rather "
         "than stopping at symptoms. [postmortem.md]"),
        ("MED",
         r"(为何.{0,6}(?:未|没)发现|为什么.{0,6}(?:未|没)发现|发现缺口|盲区|未提前发现|"
         r"漏报|漏检|why not caught|detection gap|missed earlier)",
         1, "all",
         "Postmortem omits why the issue was not caught earlier — record the monitoring, "
         "alerting, or process blind spot. [postmortem.md]"),
        ("MED",
         r"(负责团队|负责人|责任人|\bowner\b|@[\w一-鿿-]+)",
         1, "all",
         "Postmortem names no owners — every P0/P1 action item needs an explicit owner "
         "(or TBD to be claimed in review). [postmortem.md]"),
        ("MED",
         r"(\bDDL\b|截止|排期|完成时间|预计完成|\bT\+\d+\b|due date|target date|\bETA\b)",
         1, "all",
         "Postmortem sets no DDL / target date for action items — record a concrete "
         "date or TBD to be claimed in review. [postmortem.md]"),
        ("MED",
         r"(验证标准|验收标准|验收|准入|可证伪|为\s*0|≥\s*\d+|verification|acceptance|"
         r"exit criteria|admission)",
         1, "all",
         "Postmortem has no falsifiable verification criteria — specify the checkable "
         "state that closes each fix, not a slogan. [postmortem.md]"),
        ("LOW",
         r"(\bP[0-2]\b|优先级|分级|\bpriority\b)",
         1, "all",
         "Postmortem sets no problem priority (P0/P1/P2) — separate blocking fixes "
         "from routine improvements. [postmortem.md]"),
    ],
    "share": [
        ("MED",
         r"(20\d{2}\s*年|\d{1,2}\s*月|\bQ[1-4]\b|第[一二三四五六七八九十\d]+(?:阶段|幕|步|轮|版)|"
         r"最初|起初|一开始|后来|随后|接着|之后|最后|现在|下一步|"
         r"\bfirst\b|\bthen\b|\blater\b|\bnext\b|\bfinally\b)",
         3, "all",
         "Share-out has fewer than 3 time anchors — tell it as acts in time order "
         "(what we had, what broke, what we did next), not as a capability inventory. "
         "[genres.md share-out]"),
        ("MED",
         r"(决策|决定|拍板|取舍|权衡|选择了|没有选|为什么不|为什么没|放弃了|弃用|"
         r"trade-?off|\bdecided\b|\bchose\b|instead of|\brejected\b)",
         2, "all",
         "Share-out names fewer than 2 explicit decisions — each act needs the "
         "decision taken and the alternative turned down. [genres.md share-out]"),
        ("MED",
         r"(可复用|可以带走|带走|照着做|怎么复用|复用到|推广到|你可以|你们可以|"
         r"\breusable\b|\byou can\b|take away)",
         1, "all",
         "No reusable takeaway for the audience — say what a listener can copy "
         "on Monday. [genres.md share-out]"),
        ("LOW",
         r"(背景|是什么|指的是|也就是|简单说|名词|术语|\bbackground\b|\bi\.e\.|what is)",
         1, "head",
         "Opening gives outsiders no background or definitions — a listener from "
         "another team cannot follow insider shorthand. [genres.md share-out]"),
    ],
    "briefing": [
        ("MED",
         r"(需要.{0,12}(?:决策|拍板|支持|确认|审批|资源)|请.{0,8}(?:决策|拍板|确认|批准|支持)|"
         r"求助|诉求|请示|希望.{0,10}(?:支持|决策)|the ask|\bwe need\b|decision needed)",
         1, "all",
         "No explicit ask — a briefing ends with the decision or support you need "
         "from the listener. [genres.md oral briefing]"),
    ],
    "sop": [
        ("MED", r"(目标|解决的问题|要解决|\bgoals?\b|\bobjectives?\b)", 1, "head",
         "SOP does not open with the problem it solves and its goals. [genres.md SOP]"),
        ("MED", r"\d+\s?(?:%|x|×|ms|s\b|k\b|万|倍|行|个|天|小时|分钟|min\b|h\b)", 1, "head",
         "SOP goals are not quantified near the top — state the target numbers, "
         "not just the diagram. [genres.md SOP]"),
        ("MED", r"(范围|适用|覆盖|不适用|不覆盖|\bscope\b|applies to|out of scope)", 1, "head",
         "SOP states no scope (what it covers and what it does not). [genres.md SOP]"),
        ("MED", r"(RACI|负责人|责任人|\bowner\b|角色|执行方|审批方|responsible|accountable)",
         1, "all",
         "SOP names no roles / owners — every step needs who does it and who signs. "
         "[genres.md SOP]"),
        ("MED", r"(升级|上升|例外|异常|回滚|兜底|escalat\w*|\bexceptions?\b|rollback|fallback)",
         1, "all",
         "SOP has no exception / escalation path — say who decides when the main "
         "loop does not fit. [genres.md SOP]"),
        ("MED", r"(验收|完成标准|达标|判定标准|检查项|acceptance|done when|exit criteria)",
         1, "all",
         "SOP has no acceptance criteria — the operator cannot tell when a step is "
         "done. [genres.md SOP]"),
        ("LOW", r"(<whiteboard\b|<img\b|```mermaid|!\[)", 1, "raw",
         "SOP has no figure of the main loop. [genres.md SOP]"),
        ("LOW", REVISION_LOG.pattern, 1, "all",
         "SOP has no change log. [genres.md SOP]"),
    ],
    "readme": [
        ("MED",
         r"(是什么|用来|能做什么|做什么|解决|用于|用途|简介|概述|what it does|\bis an?\b|"
         r"lets you|helps you)",
         1, "head",
         "README does not open with what the thing does and for whom. [genres.md README]"),
        ("MED",
         r"(安装|快速开始|快速上手|用法|使用方法|怎么用|示例|\binstall\w*|quick ?start|"
         r"\busage\b|getting started|\bexamples?\b)",
         1, "all",
         "README has no install / quick-start / usage section. [genres.md README]"),
        ("MED", r"(```|<pre\b|<code\b)", 1, "raw",
         "README has no copy-paste command or code block. [genres.md README]"),
        ("MED",
         r"(限制|局限|不支持|已知问题|不适用|注意事项|limitations?|known issues|"
         r"not supported|caveats)",
         1, "all",
         "README states no limitations — a manual says what the tool cannot do. "
         "[genres.md README]"),
        ("LOW", r"(排障|常见问题|FAQ|troubleshoot\w*|报错)", 1, "all",
         "README has no troubleshooting / FAQ section. [genres.md README]"),
    ],
}
# genre -> [(severity, pattern, message with {n} and {hits})]
GENRE_BANS = {
    "proposal": [("LOW", COLLOQUIAL, "Colloquial fillers ({n}): {hits}. [genres.md conclusion-first]")],
    "postmortem": [("LOW", COLLOQUIAL, "Colloquial fillers ({n}): {hits}. [postmortem.md]")],
    "briefing": [("MED", COLLOQUIAL,
                  "Colloquial fillers ({n}): {hits} — a briefing is read aloud but "
                  "written in a register a director can forward. [genres.md oral briefing]")],
    "sop": [("LOW", COLLOQUIAL, "Colloquial fillers ({n}): {hits}. [genres.md SOP]")],
    "readme": [("LOW", COLLOQUIAL, "Colloquial fillers ({n}): {hits}. [genres.md README]")],
}

XML_HINT = re.compile(r"<(h[1-6]|p|callout|whiteboard|table|title)\b", re.I)
BLOCK_TAGS = re.compile(
    r"</?(p|div|li|ul|ol|tr|table|callout|pre|blockquote|grid|column|br)\b[^>]*>", re.I
)
FIG_MARK = "⟦figure⟧"
FIG_BLOCK = "\n\n" + FIG_MARK + "\n\n"
# DocxXML table cells flatten to plain paragraphs; this mark records where a table ended.
TABLE_MARK = "⟦table⟧"
TABLE_BLOCK = "\n\n" + TABLE_MARK + "\n\n"
BLOCK_MARKS = (FIG_MARK, TABLE_MARK)
WHITEBOARD = re.compile(r"<whiteboard\b[^>]*?(?:/>|>(.*?)</whiteboard>)", re.S | re.I)
MERMAID = re.compile(r"```mermaid\n(.*?)```", re.S)
MD_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
# lark-figure spec keys that hold layout, not content.
SPEC_LAYOUT_KEYS = ("ticks", "min", "max", "index", "highlight_col", "per_row")
DATE = re.compile(
    r"(?:19|20)\d{2}\s*[-/.年]\s*\d{1,2}(?:\s*[-/.月]\s*\d{1,2}\s*日?)?|\d{1,2}\s*月\s*\d{1,2}\s*日"
)
NUMBER = re.compile(r"(?<![A-Za-z\d.])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")
TOKEN = re.compile(
    r"(?<![A-Za-z0-9_-])[A-Za-z][A-Za-z0-9]*(?:[-_][A-Za-z0-9]+)*(?![A-Za-z0-9_-])"
)
# Density-control thresholds (anti-bombardment rules, see de-ai-tone.md §6).
AUDIENCES = ("exec", "partner", "expert")
BULLET_SOFT_CHARS = 90
BULLET_HARD_CHARS = 160
BULLET_MED_COUNT = 3
PROSE_CASE_MIN_CODES = 3
PROSE_CASE_MED_BLOCKS = 2
HEADING_LONG_CHARS = 28
HEADING_HARD_CHARS = 38
SPARSE_HEADING_MIN_DOC_CHARS = 2500
SPARSE_HEADING_MAX_CHARS_PER_H = 450
PAREN_LONG_CHARS = 18
PAREN_LONG_LOW_COUNT = 4
PAREN_LONG_MED_COUNT = 8
PAREN_PER_K_LOW = 6.0
PAREN_MIN_TOTAL = 10
CHAIN_SEPS_PER_SENTENCE = 5
CHAIN_LOW_SENTENCES = 3
CHAIN_MED_SENTENCES = 6
OPENING_SUMMARY_MAX_CHARS = 220

AUDIENCE_PROFILES = {
    "exec": {
        "bullet_soft": 65,
        "bullet_hard": 120,
        "bullet_med_count": 2,
        "prose_case_min": 2,
        "prose_case_med_blocks": 1,
        "heading_long": 22,
        "heading_hard": 32,
        "sparse_min_chars": 1800,
        "sparse_max_per_h": 350,
        "paren_long": 14,
        "paren_long_low": 2,
        "paren_long_med": 5,
        "paren_per_k": 5.0,
        "paren_min_total": 6,
        "chain_seps": 4,
        "chain_low": 2,
        "chain_med": 4,
        "opening_max": 180,
        "max_section_prose": 900,
    },
    "partner": {
        "bullet_soft": BULLET_SOFT_CHARS,
        "bullet_hard": BULLET_HARD_CHARS,
        "bullet_med_count": BULLET_MED_COUNT,
        "prose_case_min": PROSE_CASE_MIN_CODES,
        "prose_case_med_blocks": PROSE_CASE_MED_BLOCKS,
        "heading_long": HEADING_LONG_CHARS,
        "heading_hard": HEADING_HARD_CHARS,
        "sparse_min_chars": SPARSE_HEADING_MIN_DOC_CHARS,
        "sparse_max_per_h": SPARSE_HEADING_MAX_CHARS_PER_H,
        "paren_long": PAREN_LONG_CHARS,
        "paren_long_low": PAREN_LONG_LOW_COUNT,
        "paren_long_med": PAREN_LONG_MED_COUNT,
        "paren_per_k": PAREN_PER_K_LOW,
        "paren_min_total": PAREN_MIN_TOTAL,
        "chain_seps": CHAIN_SEPS_PER_SENTENCE,
        "chain_low": CHAIN_LOW_SENTENCES,
        "chain_med": CHAIN_MED_SENTENCES,
        "opening_max": OPENING_SUMMARY_MAX_CHARS,
        "max_section_prose": 0,
    },
    "expert": {
        "bullet_soft": 110,
        "bullet_hard": 180,
        "bullet_med_count": 4,
        "prose_case_min": 4,
        "prose_case_med_blocks": 3,
        "heading_long": 32,
        "heading_hard": 44,
        "sparse_min_chars": 3200,
        "sparse_max_per_h": 550,
        "paren_long": 22,
        "paren_long_low": 6,
        "paren_long_med": 10,
        "paren_per_k": 8.0,
        "paren_min_total": 14,
        "chain_seps": 6,
        "chain_low": 4,
        "chain_med": 8,
        "opening_max": 260,
        "max_section_prose": 0,
    },
}

PERCENT = re.compile(
    r"(?P<bound>[≥≤<>＞＜]|不低于|不高于|至少|至多|超过|低于|高于|达到)?\s?"
    r"(?<![\d.])(?P<val>\d+(?:\.\d+)?)\s?%"
)
