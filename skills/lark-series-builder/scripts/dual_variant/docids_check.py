"""核对旧流水线的 docids.json 是否都已进 registry.json：python3 docids_check.py PATH/docids.json
docids.json 是扁平的 {topic: token, topic_work: token}，带 _work 后缀的是工作账号版，对应 registry 的工作版（config series.variants.work）。
脚本只读不写：逐个 token 在 current、archived 里查，报出篇号和所在一侧；查不到的列出来，按 register.py 手工登记。
旧键名和工作版、公开版对不上（_work 落在 p，或反过来）时报 SIDE，提示人工确认。
"""
import json, sys
from _common import W, P, VARIANTS, registry

if len(sys.argv) != 2:
    sys.exit(__doc__)
R = registry()
D = json.load(open(sys.argv[1]))
where = {}
for sec in ('current', 'archived'):
    for v in VARIANTS:
        for n, t in R[sec][v].items():
            where[t] = (sec, v, n)
miss, side, ok = [], [], 0
for k, t in sorted(D.items()):
    want = W if k.endswith('_work') else P
    if t not in where:
        miss.append(k)
        continue
    sec, v, n = where[t]
    if v != want:
        side.append(f'{k} 在 {sec}.{v}[{n}]')
    else:
        ok += 1
print('docids', len(D), '已登记', ok, '侧别不符', len(side), '未登记', len(miss))
for s in side:
    print('  SIDE', s)
for k in miss:
    print('  MISS', k, '→ 查到标题后 python3 register.py NN --w ... --p ...，或按 references/dual-variant/registry.md 手工补')
