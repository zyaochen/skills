"""文风画像：把一篇文档量成一组数，和系列基线对照，看新稿有没有跑偏。

  python3 style_profile.py FILE ...                 # 对照 references/style_baseline.json 打印偏差（新稿用 work/w_NN.xml）
  python3 style_profile.py --fa w37 w62 ...         # 直接量 work/fa 里已发布的文档
  python3 style_profile.py --build-baseline        # 用 registry style.baseline_range 那段工作版重算基线（只存统计量，不存正文）
  python3 style_profile.py --build-baseline A-B    # 临时指定区间

基线区间、文风豁免都在 registry style 下（baseline_range、exceptions），模板文案和配色在 config template / palette。
豁免没写进 registry 时回落到 references/style_exceptions.json。
输出分三类：
  DRIFT   超出基线最小到最大值，或结构项缺失（开篇 callout、导读、参考文献）
  WARN    在基线范围内，但落在 p10–p90 之外
  RED     洗练提示命中（_common.RED：破折号、不是X而是Y 等），作人工复核参考；基线文档里也有，单独计数
新稿的硬交付条件为结构类 DRIFT 0、PUNCT 0、QUOTE 0（以及 LEAK / CROSS / DEAD 0）；RED 与体量/密度类 DRIFT、WARN 均为参考提示，说得出理由、读起来自然流畅即可保留，不强迫为凑指标改拗口。密度项（/万字）只在超过上限时算 DRIFT，低于下限记 WARN。
"""
import json, os, re, statistics as st, sys
from _common import SKILL, W, PREFIX, TPL, CALLOUT, CHAPTER_RE, RED, SOFT, PUNCT, STRAIGHT_QUOTE, fa_path, registry

BASE = os.path.join(SKILL, 'references', 'dual-variant', 'style_baseline.json')
EXC = os.path.join(SKILL, 'references', 'dual-variant', 'style_exceptions.json')


def _style_cfg():
    try:
        return registry().get('style') or {}
    except SystemExit:
        return {}


def load_exceptions():
    """{文档key: [豁免项]}；豁免项可以是指标名（cjk 等）或 'structure'（整组结构项）。
    只给早期长文和图例文档用，新稿不许加。优先 registry style.exceptions，没有再读 references/style_exceptions.json。"""
    ex = _style_cfg().get('exceptions')
    if ex:
        return ex
    if os.path.exists(EXC):
        return json.load(open(EXC))
    return {}


ORANGE = CALLOUT
E = TPL['emoji']
H_REFS = f"<h1>{TPL['refs_h1']}</h1>"
H_CH = '<h1>' + CHAPTER_RE
H_CH1 = '<h1>' + TPL['chapter_h1'].format(n=1).rstrip(' ·')
H_GUIDE = '<h1>' + TPL['guide_prefix']
SPLIT = re.escape(TPL['split_pointer']).replace(r'\ ', ' ?', 1)
# 篇幅类指标：样例和短稿必然偏离，DRIFT 行前标 [篇幅]，和结构问题分开看
SIZE = {'cjk', 'chapters', 'h2_per_ch', 'wb', 'refs', 'pointers', 'daodu_items', 'callouts', 'pitfalls'}
NUM = ['cjk', 'chapters', 'h2_per_ch', 'wb', 'refs', 'pointers', 'daodu_items', 'callout_paras',
       'callouts', 'pitfalls', 'sent_mean', 'sent_p90'] + [f'{k}/万字' for k in SOFT]


def _plain(x):
    x = re.sub(r'<pre.*?</pre>|<whiteboard.*?(?:</whiteboard>|/>)', '', x, flags=re.S)
    x = re.sub(r'<table.*?</table>|<latex[^>]*>.*?</latex>|<cite [^>]*>.*?</cite>|<checkbox[^>]*>.*?</checkbox>', '', x, flags=re.S)
    x = re.sub(r'<code[^>]*>.*?</code>', '', x, flags=re.S)
    x = re.sub(r'</(?:p|li|h\d|td|th|title)>', '\n', x)
    return re.sub(r'<[^>]+>|@@/?W@@|@@C\d+@@|\{\{/?\w+\}\}', '', x)


def profile(xml):
    x = re.sub(r' id="[^"]+"', '', xml)
    body = x.split('</title>', 1)[-1].lstrip()
    main, _, refsec = body.partition(H_REFS)
    t = _plain(main)
    cjk = len(re.findall(r'[一-鿿]', t))
    w = max(cjk / 1e4, 0.1)
    chs = re.split(H_CH, main)[1:]
    h2 = [len(re.findall(r'<h2', c.split('<h1>')[0])) for c in chs]
    i, j = main.find(H_GUIDE), main.find(H_CH1)
    if j < 0 and i >= 0:  # 早期长文不分「第 N 章」，导读结尾以正文第一个 h1 为准
        o = i + len(H_GUIDE) + 4
        m2 = re.search(r'<h1[^>]*>', main[o:])
        j = o + m2.start() if m2 else len(main)
    dao = main[i:j] if i >= 0 else ''
    ul = re.search(r'<ul>(.*?)</ul>', dao, re.S)
    co = re.match(r'<callout[^>]*?background-color="([^"]+)"[^>]*?border-color="([^"]+)"[^>]*?emoji="([^"]+)"[^>]*>(.*?)</callout>', body, re.S)
    allco = re.findall(r'<callout[^>]*?background-color="([^"]+)"[^>]*?border-color="([^"]+)"[^>]*?emoji="([^"]+)"', body)
    sl = [len(re.findall(r'[一-鿿]', s)) for s in re.split(r'[。！？\n]', t) if re.search(r'[一-鿿]', s)]
    p = {
        'cjk': cjk, 'chapters': len(chs), 'h2_per_ch': round(st.mean(h2), 1) if h2 else 0,
        'wb': body.count('<whiteboard') + len(re.findall(r'〔图位 \w+〕', body)),
        'refs': len(re.findall(r'<p>\[\d+\]', refsec)) or len(set(re.findall(r'\{\{(\w+)\}\}', main)) - {'W', 'REFLIST'}),
        'pointers': t.count(TPL['pointer']),
        'daodu_items': len(re.findall(r'<li>', ul.group(1))) if ul else 0,
        'callout_paras': len(re.findall(r'<p>', co.group(4))) if co else 0,
        'callouts': max(len(allco) - 1, 0),
        'pitfalls': sum(1 for c in allco if c[2] == E['pitfall']),
        'sent_mean': round(st.mean(sl), 1) if sl else 0,
        'sent_p90': sorted(sl)[int(len(sl) * .9)] if sl else 0,
    }
    for k, r in SOFT.items():
        p[f'{k}/万字'] = round(len(re.findall(r, t)) / w, 1)
    p['_open_ok'] = bool(co and co.group(3) == E['open'] and (co.group(1), co.group(2)) == ORANGE)
    p['_open_heads'] = [re.split(r'[：:]', re.sub(r'<[^>]+>', '', q))[0][:12] for q in re.findall(r'<p>(.*?)</p>', co.group(4))] if co else []
    p['_daodu'] = re.sub(r'<[^>]+>', '', re.search(rf"<h1>({re.escape(TPL['guide_prefix'])}[^<]*)</h1>", main).group(1)) if i >= 0 else ''
    p['_daodu_bold'] = len(re.findall(r'<li><b>', dao))
    p['_split_ptr'] = bool(re.search(SPLIT, dao))
    p['_chapter_table'] = '<table' in dao
    p['_myview'] = TPL['my_view'] in (co.group(4) if co else '')
    p['_off_palette'] = sum(1 for c in allco if (c[0], c[1]) != ORANGE)
    p['_reflist'] = bool(refsec) or '{{REFLIST}}' in body
    p['_last'] = (re.findall(H_CH + r'([^<]*)</h1>', main) or [''])[-1]
    p['_red'] = {k: len(re.findall(r, t)) for k, r in RED.items() if re.search(r, t)}
    p['_punct'] = sorted({m.group(0) for m in PUNCT.finditer(t)})
    p['_quote'] = len(STRAIGHT_QUOTE.findall(t))
    return p


def build(rng=None):
    rng = rng or _style_cfg().get('baseline_range')
    if not rng:
        sys.exit('registry.json 缺 style.baseline_range（如 "17-39"），或在命令行给区间')
    a, b = map(int, rng.split('-'))
    ps = [profile(open(fa_path(f'{W}{n}')).read()) for n in range(a, b + 1)]
    out = {'source': f'{PREFIX}-{a:02d}..{PREFIX}-{b:02d} {W} 版', 'n': len(ps), 'metrics': {}}
    for k in NUM:
        v = sorted(p[k] for p in ps)
        q = lambda f: v[min(len(v) - 1, int(len(v) * f))]
        out['metrics'][k] = {'min': v[0], 'p10': q(.1), 'median': q(.5), 'p90': q(.9), 'max': v[-1]}
    out['share'] = {k: round(sum(1 for p in ps if p[k]) / len(ps), 2)
                    for k in ('_open_ok', '_split_ptr', '_chapter_table', '_myview', '_reflist')}
    json.dump(out, open(BASE, 'w'), ensure_ascii=False, indent=1)
    print('基线已写入', BASE, '样本', len(ps))


def report(name, p, B):
    m = B['metrics']; drift, warn = [], []
    # 早期长文/图例文档的已知结构例外：跳过对应结构项，文风密度项照常比对。
    # 写在 stats 文件里（同目录 style_exceptions.json），不硬编码进逻辑。
    EX = load_exceptions().get(name, [])
    for k in NUM:
        v, r = p[k], m[k]
        if k in EX:
            continue
        soft_low = k.endswith('/万字') and v < r['min']   # 密度项偏低只提醒，不算跑偏
        if (v < r['min'] or v > r['max']) and not soft_low:
            tag = '[篇幅] ' if k in SIZE else ''
            drift.append(f'{tag}{k}={v}（基线 {r["min"]}–{r["max"]}，中位 {r["median"]}）')
        elif soft_low or v < r['p10'] or v > r['p90']:
            warn.append(f'{k}={v}（常见 {r["p10"]}–{r["p90"]}）')
    if 'structure' not in EX:
        if not p['_open_ok']:
            drift.append(f"开篇不是 callout 配色的 {E['open']} callout")
        if not p['_daodu'].startswith(TPL['guide_title']):
            drift.append(f'导读标题是“{p["_daodu"] or "（缺失）"}”，应为“{TPL["guide_title"]}”')
        if p['_daodu_bold'] < p['daodu_items']:
            drift.append('导读里有结论不是加粗开头')
        if not p['_split_ptr']:
            drift.append(f"导读末尾缺“{TPL['split_pointer']}”段")
        if p['_myview']:
            drift.append(f"开篇 callout 里有“{TPL['my_view']}”，基线没有这一段")
        if p['_chapter_table']:
            warn.append('导读里有章节表，基线里已不再用')
        if p['_off_palette']:
            drift.append(f'{p["_off_palette"]} 个 callout 不是 config palette.callout 配色')
        if not p['_reflist']:
            drift.append(f"缺{TPL['refs_h1']}节")
        if not re.search(TPL['last_chapter_ok'], p['_last']):
            warn.append(f'最后一章“{p["_last"]}”不是选型或清单')
    print(f'== {name}  cjk {p["cjk"]} 章 {p["chapters"]} 图 {p["wb"]} 文献 {p["refs"]} {TPL["pointer"]} {p["pointers"]} '
          f'句长 {p["sent_mean"]}/{p["sent_p90"]}  开篇 {p["_open_heads"]}')
    for s in drift: print('  DRIFT', s)
    for s in warn: print('  WARN ', s)
    if p['_red']: print('  RED  ', p['_red'])
    if p['_punct']: print('  PUNCT', ' '.join(p['_punct'][:10]))
    if p['_quote']: print('  QUOTE', f'{p["_quote"]} 处半角直引号夹中文')
    return len(drift), sum(p['_red'].values()) + len(p['_punct']) + p['_quote']


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['--build-baseline']:
        build(a[1] if len(a) > 1 else None); sys.exit()
    if not os.path.exists(BASE):
        sys.exit('没有基线，先 python3 style_profile.py --build-baseline')
    B = json.load(open(BASE))
    files = [(k, fa_path(k)) for k in a[1:]] if a[:1] == ['--fa'] else [(os.path.basename(f), f) for f in a]
    tot = [0, 0]
    for k, f in files:
        d, r = report(k, profile(open(f).read()), B)
        tot[0] += d; tot[1] += r
    print(f'drift {tot[0]}  red {tot[1]}')
