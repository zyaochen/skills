"""Style baseline: measure one doc against the series' own exemplar docs, so a new doc reads like the earlier ones.

    python3 style_baseline.py 07                       # drafts/07 vs style.exemplars in spec/series.json
    python3 style_baseline.py path/doc.xml --num 07
    python3 style_baseline.py 07 --exemplars 03,05     # ad-hoc exemplars, overrides config
    python3 style_baseline.py --profile 03             # raw numbers of one doc (to pick exemplars)

Config (spec/series.json): style.exemplars = 1-3 doc nums whose voice is the target; style.baseline_slack =
{metric: [relative, absolute]}. No exemplars -> prints SKIP and exits 0, so series without exemplars are unaffected.
Doc source, first that exists: drafts/NN/doc.xml (build), drafts/NN/live.xml (pull/publish), seg/*.xml joined.
The target is never its own baseline; the hub is skipped.

Metrics are ported from dual_variant/style_profile.py (cjk, chapters, h2 per chapter, figures, refs,
pitfalls, sentence mean/p90, style.soft densities), plus voice metrics for how the prose reads: paragraph length,
share of prose inside lists, first person and question marks per 10k CJK, heading length.
Band per metric = [exemplar min - slack, exemplar max + slack], slack = max(relative * exemplar median, absolute).
  DRIFT  outside the band. Size and structure metrics only ever DRIFT (tagged [篇幅]); soft densities only when high.
  RED    a voice metric more than 2 x slack outside the exemplar range: reads like a different series.
Exit 1 when any RED. lint_doc.py runs the same check (RED -> ERROR, DRIFT -> WARN) when exemplars are configured.
"""
import os
import re
import statistics
import sys

from _series import chapter_re, cjk, ddir, is_hub, load, segs, sentence_lengths, strip_prose  # script dir on sys.path

VOICE = ['sent_mean', 'sent_p90', 'para_mean', 'list_share', 'first_person/10k', 'question/10k', 'head_len']
SIZE = ['cjk', 'chapters', 'h2_per_ch', 'figs_per_ch', 'tables_per_ch', 'refs', 'pitfalls']
FIRST_PERSON = re.compile(r'我们?')
QUESTION = re.compile(r'？|(?<=[一-鿿])\?')


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def source(cfg, num):
    """XML of doc NUM from the first existing source, or None."""
    d = ddir(cfg, num)
    for name in ('doc.xml', 'live.xml'):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return read(p)
    files = segs(cfg, num)
    return ''.join(read(p) for p in files) if files else None


def _cut(xml):
    """Drop figures, tables, code so paragraph and list metrics see prose only (same set as strip_prose)."""
    return re.sub(r'<whiteboard[^>]*>.*?</whiteboard>|<table.*?</table>|<pre.*?</pre>|\{\{[^}]*\}\}', ' ', xml, flags=re.DOTALL)


def profile(cfg, xml):
    t = cfg['template']
    xml = re.sub(r' id="[^"]+"', '', xml)
    xml = re.sub(r'^\s*<title>.*?</title>', '', xml, flags=re.DOTALL)
    body, _, refsec = xml.partition(f'<h1>{t["refs_h1"]}</h1>')
    prose = strip_prose(body)
    n = cjk(prose)
    per10k = max(n, 1) / 1e4
    chs = max(len(chapter_re(cfg).findall(body)), 1)
    cut = _cut(body)
    paras = [c for c in (cjk(strip_prose(p)) for p in re.findall(r'<p>(.*?)</p>', cut, flags=re.DOTALL)) if c >= 4]
    in_list = sum(cjk(strip_prose(li)) for li in re.findall(r'<li>(.*?)</li>', cut, flags=re.DOTALL))
    fixed = {t['guide_h1'], t['refs_h1']}
    heads = [re.sub(r'<[^>]+>|\s', '', h) for h in re.findall(r'<h[12]>(.*?)</h[12]>', body, flags=re.DOTALL)]
    chap = re.compile(re.escape(t['chapter_h1'].replace(' ', '')).replace(re.escape('{n}'), r'\d+'))
    heads = [chap.sub('', h, count=1) for h in heads if h and h not in {re.sub(r'\s', '', f) for f in fixed}]
    sl = sorted(sentence_lengths(prose))  # same splitter as lint_doc, so sent_mean matches its SUMMARY
    figs = xml.count('<whiteboard') + len(re.findall(r'\{\{F:', xml))
    refs = len(re.findall(r'<p>\[\d+\]', refsec)) or len({k.strip() for g in re.findall(r'\{\{r:([^}]+)\}\}', body)
                                                          for k in g.split(',')})
    p = {
        'cjk': n,
        'chapters': len(chapter_re(cfg).findall(body)),
        'h2_per_ch': round(len(re.findall(r'<h2>', body)) / chs, 2),
        'figs_per_ch': round(figs / chs, 2),
        'tables_per_ch': round(len(re.findall(r'<table', body)) / chs, 2),
        'refs': refs,
        'pitfalls': len(re.findall(r'<b>常见误区', body)),
        'sent_mean': round(statistics.mean(sl), 1) if sl else 0,
        'sent_p90': sl[int(len(sl) * .9)] if sl else 0,
        'para_mean': round(statistics.mean(paras), 1) if paras else 0,
        'list_share': round(in_list / max(n, 1), 3),
        'first_person/10k': round(len(FIRST_PERSON.findall(prose)) / per10k, 1),
        'question/10k': round(len(QUESTION.findall(prose)) / per10k, 1),
        'head_len': round(statistics.mean(len(h) for h in heads), 1) if heads else 0,
    }
    for k, rx in cfg['style'].get('soft', {}).items():
        p[f'{k}/10k'] = round(len(re.findall(rx, prose)) / per10k, 1)
    return p


def _slack(cfg, k, median):
    tab = cfg['style'].get('baseline_slack', {})
    rel, ab = tab.get(k) or tab.get('soft', [0.5, 2])
    return max(rel * abs(median), ab)


def compare(cfg, target, bases):
    """target profile vs list of exemplar profiles -> (red, drift) lists of strings."""
    red, drift = [], []
    for k in target:
        vals = sorted(b[k] for b in bases if k in b)
        if not vals:
            continue
        v, lo, hi = target[k], vals[0], vals[-1]
        s = _slack(cfg, k, statistics.median(vals))
        out = lo - v if v < lo else v - hi if v > hi else 0
        if out <= s:
            continue
        soft = k not in VOICE and k not in SIZE
        if soft and v < lo:
            continue
        msg = f'{"[篇幅] " if k in SIZE else ""}{k}={v} (exemplars {lo}-{hi}, slack {s:g})'
        (red if k in VOICE and out > 2 * s else drift).append(msg)
    return red, drift


def exemplar_nums(cfg, num, override=None):
    ex = override if override is not None else cfg['style'].get('exemplars') or []
    return [str(e) for e in ex if str(e) != num]


def check(cfg, num, xml, override=None):
    """-> (status, red, drift, notes). status: 'skip' | 'ok' | 'drift' | 'red'."""
    if is_hub(cfg, num):
        return 'skip', [], [], ['hub doc']
    nums = exemplar_nums(cfg, num, override)
    if not nums:
        return 'skip', [], [], ['no style.exemplars (other than this doc)']
    notes, bases = [], []
    for e in nums:
        x = source(cfg, e)
        if x is None:
            notes.append(f'exemplar {e} has no doc.xml, live.xml or segments')
        else:
            bases.append(profile(cfg, x))
    if not bases:
        return 'skip', [], [], notes
    red, drift = compare(cfg, profile(cfg, xml), bases)
    return ('red' if red else 'drift' if drift else 'ok'), red, drift, notes


def main():
    cfg = load()
    a = sys.argv[1:]
    if a[:1] == ['--profile']:
        for n in a[1:]:
            x = source(cfg, n)
            print(n, profile(cfg, x) if x is not None else 'no source')
        return
    arg = a[0]
    if re.fullmatch(r'\d+', arg):
        num, xml = arg, source(cfg, arg)
        if xml is None:
            sys.exit(f'no doc.xml, live.xml or segments for {arg}')
    else:
        num = a[a.index('--num') + 1] if '--num' in a else os.path.basename(os.path.dirname(os.path.abspath(arg)))
        xml = read(arg)
    override = a[a.index('--exemplars') + 1].split(',') if '--exemplars' in a else None
    status, red, drift, notes = check(cfg, num, xml, override)
    for s in notes:
        print('NOTE ', s)
    if status == 'skip':
        print(f'STYLE-BASELINE {num}: SKIP')
        return
    print(f'== {num} vs exemplars {",".join(exemplar_nums(cfg, num, override))}')
    for s in red:
        print('RED  ', s)
    for s in drift:
        print('DRIFT', s)
    print(f'STYLE-BASELINE {num}: {status.upper()} red={len(red)} drift={len(drift)}')
    sys.exit(1 if red else 0)


if __name__ == '__main__':
    main()
