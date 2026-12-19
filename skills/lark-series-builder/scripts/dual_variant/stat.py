"""统计 work/fa 下文档的章数、图数、字数，以及总览篇（registry roles.hub）的计数是否自洽。
用法：python3 stat.py wNN pNN        # 给总览表格和卡片用的数字
      python3 stat.py --hub          # 核对总览两版：顶部篇数 = 清单表格行数 = 各层“（N 篇）”之和 = 卡片数
总览里的锚点文字（“共 N 篇”、各节标题）在 registry hub_anchors，不写在代码里。
"""
import re, sys
from _common import VARIANTS, TPL, registry, role, fa_path, fa_key, CHAPTER_RE


def load(k):
    return open(fa_path(k)).read()


if sys.argv[1:] == ['--hub']:
    R = registry(); A = R.get('hub_anchors') or {}
    need = ['count', 'list_after', 'cards_from', 'cards_to', 'layer_count']
    if any(k not in A for k in need):
        sys.exit(f'registry.json 缺 hub_anchors 的 {[k for k in need if k not in A]}，见 references/dual-variant/registry.md')
    hub = role(R, 'hub')
    for v in VARIANTS:
        c = load(fa_key(v, hub))
        head = int(re.search(A['count'], re.sub(r'<[^>]+>', '', c)).group(1))
        i = c.find(A['list_after']); j = c.rfind('<table', 0, i); tb = c[j:c.find('</table>', j)]
        rows = len(re.findall(r'<tr\b', tb)) - 1
        i4 = c.find(A['cards_from']); seg = c[i4:c.find(A['cards_to'])]
        h2 = sum(int(x) for x in re.findall(A['layer_count'], ''.join(re.findall(r'<h2[^>]*>.*?</h2>', seg))))
        cards = len(re.findall(r'<b>\d+\.</b>', seg))
        print(v, '顶部篇数', head, '表格行', rows, '层计数和', h2, '卡片', cards,
              'OK' if head == rows == h2 == cards else '不一致，逐项查')
    sys.exit()

for k in sys.argv[1:]:
    c = load(k)
    h1 = [re.sub(r'<[^>]+>', '', x) for x in re.findall(r'<h1[^>]*>(.*?)</h1>', c)]
    chs = [x for x in h1 if re.match(CHAPTER_RE, x)]
    wb = c.count('<whiteboard')
    body = re.sub(r'<pre.*?</pre>|<whiteboard.*?</whiteboard>|<[^>]+>', '', c, flags=re.S)
    cjk = len(re.findall(r'[一-鿿]', body))
    has_guide = any(x.startswith(TPL['guide_prefix']) for x in h1)
    print(k, f'{TPL["guide_prefix"] + " + " if has_guide else ""}{len(chs)} 章', f'{wb} 张图', f'约 {cjk / 10000:.1f} 万字')
