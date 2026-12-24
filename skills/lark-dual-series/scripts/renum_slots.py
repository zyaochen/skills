"""草稿里图位增删、挪位置之后，按正文阅读顺序重排图位编号，charts.md 同步改号并按新顺序排列。
用法：python3 renum_slots.py DIR K       # K 是图位前缀，例如〔图位 K1〕
编号已经连续时什么都不做。
"""
import glob, os, re, sys

d, px = sys.argv[1], sys.argv[2]
files = sorted(glob.glob(os.path.join(d, 's[0-9][0-9].xml')))
order = []
for f in files:
    order += re.findall(rf'〔图位 ({px}\d+)〕', open(f, encoding='utf-8').read())
mp = {o: f'{px}{i + 1}' for i, o in enumerate(order)}
print(mp)
if all(k == v for k, v in mp.items()):
    sys.exit()
for f in files:
    t = open(f, encoding='utf-8').read()
    t = re.sub(rf'〔图位 ({px}\d+)〕', lambda m: '〔图位 @' + mp[m.group(1)] + '〕', t).replace('〔图位 @', '〔图位 ')
    open(f, 'w', encoding='utf-8').write(t)
cp = os.path.join(d, 'charts.md')
if os.path.exists(cp):
    md = open(cp, encoding='utf-8').read()
    secs = re.split(r'\n(?=## 〔?图位 )', md)
    head, secs = secs[0], secs[1:]
    new = {}
    for s in secs:
        k = re.match(rf'## 〔?图位 ({px}\d+)', s).group(1)
        if k not in mp:
            print('charts.md 里多出的图位，正文没有：', k); continue
        new[mp[k]] = re.sub(rf'图位 ({px}\d+)', lambda m: '图位 @' + mp.get(m.group(1), m.group(1)), s).replace('图位 @', '图位 ').rstrip()
    open(cp, 'w', encoding='utf-8').write(head.rstrip() + '\n\n' +
                                           '\n\n'.join(new[f'{px}{i}'] for i in range(1, len(new) + 1)) + '\n')
