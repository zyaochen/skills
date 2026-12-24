"""用 Python 写一篇新文档的源稿，一份源稿同时产出工作版和公开版（config series.variants）。

用法（源稿放在 $LLM_SERIES_HOME/work/genNN.py，NN 是 registry next_number）：
    import sys; sys.path.insert(0, '<skill>/scripts'); from doclib import Doc, C, TPL, title_of
    REFS = [('作者. 标题. 出处 (年份)', 'https://...'), ...]
    d = Doc(NN, title_of(NN, '<层级>', '主题：副标题'), REFS); r = d.r
    d.opening(['…背景和问题', '使用方式：…。文中版本、价格和基准分数核对于 YYYY 年 MM 月 DD 日。'])
    d.guide(); d.UL(['<b>结论</b>。依据' + r(1), ...]); d.WB(...); d.P(TPL['split_pointer'] + '：…')
    d.chapter(1, '判断句'); d.P('本章论点'); d.P(TPL['read_more'] + C(MM) + ' 第 3 章（看什么）。')
    d.P('结论' + r(1, 2) + '。')                  # 文内引用 [1][2]
    d.SVG(open('k1.svg').read())                    # 定稿画板：svg_kit 出图，样式见 references/chart_brief.md
    d.WB('flowchart LR\\n  A["..."] --> B["..."]')    # 草图用 mermaid，发布后要用 wb_style.py put 重画
    d.pitfall('…'); d.summary('…'); d.checklist(None, [...])   # 三种章内 callout，配色和标签取 config
    d.P('只给内部读者的一段', w_only=True)          # 只进工作版
    d.finish()   # 写出 work/<W>_NN.xml、work/<P>_NN.xml、work/meta_NN.json，打印字数、图数、未引用文献、文风和泄露告警

整篇内部案例：Doc(..., w_only_doc=True)，只出工作版，标题要带 config series.internal_case_marker。
分段 XML 草稿（多个写作 Agent 并行）走 build_draft.py，两条路产出的文件格式一样。
"""
import datetime, json, os, re
from _common import (WORK, W, P, INTERNAL, PREFIX, TPL, CALLOUT, CHAPTER_RE, TITLE_FORBIDDEN, registry, cite as _cite,
                     leak_re, BAD, title_re, title_of, strip_noise, plain, PUNCT, STRAIGHT_QUOTE)

ORANGE = CALLOUT
E, LB = TPL['emoji'], TPL['labels']
H_REFS = f"<h1>{TPL['refs_h1']}</h1>"
from _common import CFG
TH_BG = CFG['palette']['table_header']
_t = datetime.date.today()
REFLIST_NOTE = f'按正文首次引用顺序编号，资料截至 {_t.year} 年 {_t.month} 月{"初" if _t.day <= 10 else ("中" if _t.day <= 20 else "底")}。'

R = registry()


def C(n):
    return '@@C%02d@@' % int(n)


def cite(n, v):
    return _cite(R, n, v)


class Doc:
    def __init__(self, num, title, refs, w_only_doc=False):
        self.num, self.title, self.refs, self.w_only_doc = str(num), title, refs, w_only_doc
        self.o = [f'<title>{title}</title>']

    def r(self, *ns):
        return ''.join(f'<a href="{self.refs[n - 1][1]}">[{n}]</a>' for n in ns)

    def _add(self, x, w_only):
        self.o.append(f'@@W@@{x}@@/W@@' if w_only else x)

    def P(self, s, w_only=False): self._add(f'<p>{s}</p>', w_only)
    def H1(self, s): self.o.append(f'<h1>{s}</h1>')
    def H2(self, s): self.o.append(f'<h2>{s}</h2>')
    def H3(self, s): self.o.append(f'<h3>{s}</h3>')
    def UL(self, items, w_only=False): self._add('<ul>' + ''.join(f'<li>{i}</li>' for i in items) + '</ul>', w_only)
    def OL(self, items, w_only=False): self._add('<ol>' + ''.join(f'<li>{i}</li>' for i in items) + '</ol>', w_only)
    def WB(self, src): self.o.append(f'<whiteboard type="mermaid">{src}</whiteboard>')
    def SVG(self, svg): self.o.append(f'<whiteboard type="svg">{svg.strip()}</whiteboard>')
    def RAW(self, xml, w_only=False): self._add(xml, w_only)

    def CODE(self, lang, s):
        s = s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('\n', '<br/>')
        self.o.append(f'<pre lang="{lang}"><code>{s}</code></pre>')

    def callout(self, ps, emoji=E['open'], bg=ORANGE[0], bd=ORANGE[1], w_only=False, ul=None):
        inner = ''.join(f'<p>{p}</p>' for p in ps) + ('<ul>' + ''.join(f'<li>{i}</li>' for i in ul) + '</ul>' if ul else '')
        self._add(f'<callout background-color="{bg}" border-color="{bd}" emoji="{emoji}">{inner}</callout>', w_only)

    # 模板化的标题和开篇，文案取 config template
    def opening(self, ps, w_only=False):
        self.callout([f"<b>{TPL['open_head']}</b>：{ps[0]}"] + list(ps[1:]), w_only=w_only)
    def guide(self): self.H1(TPL['guide_title'])
    def chapter(self, i, s): self.H1(TPL['chapter_h1'].format(n=i) + s)

    # 章内 callout 的三种固定写法：配色同开篇 callout（config palette.callout），粗体标签开头
    def pitfall(self, s, w_only=False): self.callout([f"<b>{LB['pitfall']}</b>：{s}"], E['pitfall'], w_only=w_only)
    def summary(self, s, head=None, w_only=False): self.callout([f"<b>{head or LB['summary']}</b>：{s}"], E['summary'], w_only=w_only)
    def checklist(self, head, items, w_only=False): self.callout([f"<b>{head or LB['checklist']}</b>"], E['checklist'], w_only=w_only, ul=items)

    def table(self, head, rows, widths, w_only=False):
        cols = ''.join(f'<col width="{w}"/>' for w in widths)
        th = ''.join(f'<th background-color="{TH_BG}" vertical-align="top"><p>{h}</p></th>' for h in head)
        body = ''.join('<tr>' + ''.join(f'<td vertical-align="top"><p>{x}</p></td>' for x in r) + '</tr>' for r in rows)
        self._add(f'<table><colgroup>{cols}</colgroup><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>', w_only)

    def chapters(self, rows):
        """导读里的章节表。系列现行基线已不用，style_profile 会报 WARN，只在章节很多、读者分流明显时用。"""
        self.table(TPL['chapter_table_head'], rows, TPL['chapter_table_widths'])

    def finish(self, note=None):
        self.H1(TPL['refs_h1'])
        self.P(note or REFLIST_NOTE)
        for i, (t, u) in enumerate(self.refs, 1):
            self.P(f'[{i}] {t} <a href="{u}">{u}</a>')
        emit(self.num, self.title, ''.join(self.o), len(self.refs), self.w_only_doc)


def emit(num, title, xml, n_refs, w_only_doc=False):
    """把带 @@C..@@ 和 @@W@@ 标记的整篇 XML 拆成 w、p 两版写盘，并打印检查结果。build_draft.py 也调用它。"""
    if not title_re(R).match(title):
        print(f'  TITLE 格式应为 {PREFIX}-编号｜层级｜主题：副标题，层级取 registry layers', title)
    if TITLE_FORBIDDEN.search(title):
        print('  TITLE 命中 config style.title_forbidden（年份版本号、破折号等）', title)
    if w_only_doc and INTERNAL not in title:
        print(f'  TITLE 整篇{INTERNAL}的标题末尾要带“（{INTERNAL}）”')
    body = xml.split('</title>', 1)[1]
    text = re.sub(r'<[^>]+>|@@/?W@@', '', body)
    used = {int(x) for x in re.findall(r'>\[(\d+)\]</a>', xml.split(H_REFS)[0])}
    miss = [i for i in range(1, n_refs + 1) if i not in used]
    cjk = len(re.findall(r'[一-鿿]', text))
    wb = xml.count('<whiteboard')
    print(num, 'cjk', cjk, '约 %.1f 万字' % (cjk / 1e4), 'wb', wb,
          'chapters', len(re.findall('<h1>' + CHAPTER_RE, xml)), 'unused refs', miss)
    prose = plain(strip_noise(re.sub(r'@@/?W@@', '', body)))
    for m in BAD.finditer(prose):
        print('  STYLE', prose[max(0, m.start() - 20):m.end() + 20].replace('\n', ' '))
    for m in PUNCT.finditer(prose):
        print('  PUNCT', prose[max(0, m.start() - 12):m.end() + 12].replace('\n', ' '))
    for m in STRAIGHT_QUOTE.finditer(prose):
        print('  QUOTE', prose[max(0, m.start() - 12):m.end() + 12].replace('\n', ' '))
    slots = re.findall(r'〔图位 \w+〕', xml)
    if slots:
        print('  SLOT 还有没换成画板的图位', slots)
    os.makedirs(WORK, exist_ok=True)
    LEAK = leak_re(R)
    for v in (W,) if w_only_doc else (W, P):
        x = re.sub(r'@@W@@(.*?)@@/W@@', (r'\1' if v == W else ''), xml, flags=re.S)
        x = re.sub(r'@@C(\d+)@@', lambda m: cite(m.group(1), v), x)
        if v == P:
            for m in LEAK.finditer(re.sub(r'<title>.*?</title>', '', x) + ' ' + title):
                print(f'  LEAK in {P}', m.group(0))
        open(f'{WORK}/{v}_{num}.xml', 'w').write(x)
        print('  wrote', f'{WORK}/{v}_{num}.xml')
    json.dump({'title': title, 'cjk': cjk, 'wb': wb, 'w_only_doc': w_only_doc},
              open(f'{WORK}/meta_{num}.json', 'w'), ensure_ascii=False)
    # 和 registry style.baseline_range 那段的文风基线对照，DRIFT 和 RED 都要清零
    import style_profile
    if os.path.exists(style_profile.BASE):
        style_profile.report(f'{W}_{num}', style_profile.profile(open(f'{WORK}/{W}_{num}.xml').read()),
                             json.load(open(style_profile.BASE)))
