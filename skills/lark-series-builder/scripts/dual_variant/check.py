"""发布前检查。
  python3 check.py                       # 扫 work/fa 下全部：引用 + 泄露
  python3 check.py --style f1.xml ...    # 对待推送的片段或新稿做文风检查
引用检查：
  DEAD     指向已归档的文档
  STALE    引用标题和登记表不一致
  UNKNOWN  出现了登记表里没有的 LLM- 链接
  CROSS    w 引用了 p 的文档，或反过来（known_exceptions 里的历史例外会列出，不计数）
  REPO     出现配套代码仓库的旧地址（config code_repo.stale），两版都查；w 换成 code_repo.url，p 只写仓库名
泄露检查（只看公开版）：内部名词、内部链接、公开版标题带内部案例标记（config series.internal_case_marker）。命中就不能交付。
"""
import glob, os, re, sys
from _common import FA, W, P, VARIANTS, PREFIX, INTERNAL, CODE_REPO, registry, leak_re, style_hits, key_of

if sys.argv[1:2] == ['--style']:
    n = 0
    for f in sys.argv[2:]:
        for h in style_hits(open(f).read()):
            print('STYLE', os.path.basename(f), h); n += 1
    print('style hits', n)
    sys.exit()

R = registry()
LEAK = leak_re(R)
tok = {v: {t: n for n, t in R['current'][v].items()} for v in VARIANTS}
arch = {t for v in VARIANTS for t in R['archived'][v].values()}
known = {t for l in R.get('known_exceptions', {}).values() for t in l}
n_bad = 0
for f in sorted(glob.glob(f'{FA}/*.xml')):
    k = os.path.basename(f)[:-4]; v = key_of(k)[0]; c = open(f).read()
    for t, ti in re.findall(r'<cite doc-id="(\w+)"[^>]*title="([^"]*)"', c):
        o = P if v == W else W
        if t in arch:
            print('DEAD', k, ti); n_bad += 1
        elif t in tok[v]:
            want = R['titles'][tok[v][t]]
            if want != ti:
                print('STALE', k, ti, '=>', want); n_bad += 1
        elif t in known:
            pass
        elif t in tok[o]:
            print('CROSS', k, ti); n_bad += 1
        elif f'{PREFIX}-' in ti:
            print('UNKNOWN', k, t, ti); n_bad += 1
    for old in CODE_REPO.get('stale', []):
        if old in c:
            print('REPO', k, old, c.count(old)); n_bad += 1
    if v == P:
        title = (re.findall(r'<title[^>]*>(.*?)</title>', c) or [''])[0]
        if INTERNAL in title:
            print('LEAK', k, f'{INTERNAL}文档不许有公开版'); n_bad += 1
        body = re.sub(r'<title[^>]*>.*?</title>', '', c)
        txt = re.sub(r'<[^>]+>', ' ', body) + ' ' + ' '.join(re.findall(r'href="([^"]+)"', body))
        for m in LEAK.finditer(txt):
            if m.group(0) != INTERNAL:
                print('LEAK', k, m.group(0)); n_bad += 1
print('problems', n_bad)
