"""拉取文档当前 XML（带 block id）到 $LLM_SERIES_HOME/work/fa/<key>.xml。
用法：python3 fetch.py w00 p00 w12              # key = 账号前缀（config series.variants）+ 编号，0 号写成 00
      python3 fetch.py --roles                   # 拉 registry roles 里的索引篇（总览、论文清单、效率全景图）的两版
      python3 fetch.py --all                     # 拉全部现行文档，较慢
"""
import os, sys
from _common import FA, VARIANTS, registry, fetch_xml, key_of, fa_key

R = registry()
os.makedirs(FA, exist_ok=True)
keys = sys.argv[1:]
if keys == ['--all']:
    keys = [fa_key(v, n) for v in VARIANTS for n in R['current'][v]]
elif keys == ['--roles']:
    keys = [fa_key(v, n) for v in VARIANTS for n in map(str, (R.get('roles') or {}).values()) if n in R['current'][v]]
for k in keys:
    v, n = key_of(k)
    tok = R['current'][v].get(n)
    if not tok:
        print(k, '登记表里没有，跳过'); continue
    c = fetch_xml(tok)
    open(f'{FA}/{fa_key(v, n)}.xml', 'w').write(c)
    print(k, tok, len(c))
