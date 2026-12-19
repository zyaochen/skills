"""新建文档后登记到 registry.json。
用法：python3 register.py NUM --w W_TOKEN [--p P_TOKEN] --layer 层级
标题取自 work/meta_NUM.json（doclib / build_draft 生成），篇号加进 layers 对应层，next_number 加 1。
--w、--p 分别是工作版、公开版（config series.variants）。
并入不占编号，不用跑这个；宿主改了标题时用 --retitle：
      python3 register.py NUM --retitle '<完整新标题>'
登记时已建 w、p 后补：
      python3 register.py NUM --merge-w W_TOKEN | --merge-p P_TOKEN
"""
import argparse, json, os, sys
from _common import WORK, W, P, registry, save_registry, title_re

ap = argparse.ArgumentParser()
ap.add_argument('num')
ap.add_argument('--w'); ap.add_argument('--p'); ap.add_argument('--layer')
ap.add_argument('--retitle')
ap.add_argument('--merge-w')
ap.add_argument('--merge-p')
a = ap.parse_args()
R = registry()
n = str(int(a.num))
if a.retitle:
    if not title_re(R).match(a.retitle):
        print('WARN 标题格式不符：', a.retitle)
    if n not in R['titles']:
        sys.exit(f'{n} 不在登记表里')
    R['titles'][n] = a.retitle
    save_registry(R)
    print('改标题', n, a.retitle, '。接着 python3 fetch.py --all && python3 check.py 找出 STALE 引用逐个改')
    sys.exit()
if a.merge_w or a.merge_p:
    if a.merge_w and a.merge_p:
        sys.exit('--merge-w 与 --merge-p 不能同时用')
    if n not in R['current'][W] and n not in R['current'][P]:
        sys.exit(f'{n} 未登记，不能 merge')
    if a.merge_w:
        if n in R['current'][W] and R['current'][W][n]:
            sys.exit(f'{n} 已登记 w 版 {R["current"][W][n]}，如需覆盖请先手工编辑 registry.json')
        R['current'][W][n] = a.merge_w
        if n in R.get('w_only', []):
            R['w_only'].remove(n)
        save_registry(R)
        print('补登记', n, 'w', a.merge_w, '，w_only', R['w_only'])
    if a.merge_p:
        if n in R['current'][P] and R['current'][P][n]:
            sys.exit(f'{n} 已登记 p 版 {R["current"][P][n]}，如需覆盖请先手工编辑 registry.json')
        R['current'][P][n] = a.merge_p
        if n in R.get('w_only', []):
            R['w_only'].remove(n)
        save_registry(R)
        print('补登记', n, 'p', a.merge_p, '，w_only', R['w_only'])
    sys.exit()
if n in R['current'][W]:
    sys.exit(f'{n} 已登记')
if int(n) != R['next_number']:
    sys.exit(f'新编号应为 next_number={R["next_number"]}')
if a.layer not in R['layers']:
    sys.exit(f'--layer 取 {list(R["layers"])}')
meta = json.load(open(os.path.join(WORK, f'meta_{n}.json')))
if not title_re(R).match(meta['title']):
    print('WARN 标题格式不符：', meta['title'])
R['current'][W][n] = a.w
if a.p:
    R['current'][P][n] = a.p
elif n not in R['w_only']:
    R['w_only'].append(n)
R['titles'][n] = meta['title']
R['layers'][a.layer].append(n)
R['next_number'] = int(n) + 1
save_registry(R)
print('登记', n, meta['title'], W, a.w, P, a.p or f'（只有 {W} 版）', 'next_number', R['next_number'])
