"""在 fetch 下来的 XML 里按文字锚点找块，生成 push.sh 用的片段。供改总览、论文清单（registry roles）和宿主文档时 import。

    import sys; sys.path.insert(0, '<skill>/scripts'); from blocks import Doc
    d = Doc('w00')                                   # 读 work/fa/w00.xml，键 = 账号前缀 + 篇号
    b = d.block_with('一句话进展')                     # 含该文字的最内层块（p/li/h*/td 等）
    d.replace(b, d.rep(d.xml_of(b), '共 N 篇', '共 N+1 篇'))   # 同一块的多处修改先合并，再 replace 一次
    d.insert_after(d.block_with('当前最后一节的最后一段'), '<p>…</p>')
    d.write('editsNN_w00')                            # 写到 work/editsNN_w00/，然后 bash push.sh <token> <目录>

规则：同一块只 replace 一次；同一块后插入多段会合并成一个 s 文件；每批上限 config limits.batch_ops，超了 write() 会报错。
cite、whiteboard 的 token 和属性原样保留：xml_of() 只去掉 id 属性。
"""
import os, re
from _common import FA, WORK, LIMITS, style_hits

INNER = ('p', 'li', 'h1', 'h2', 'h3', 'h4', 'td', 'th', 'callout', 'table', 'grid', 'ul', 'ol', 'tr', 'column')


class Doc:
    def __init__(self, key):
        self.key = key
        self.c = open(f'{FA}/{key}.xml').read()
        self.ops = {}     # bid -> (kind, xml)

    def _span(self, bid):
        s = self.c.find(f'id="{bid}"')
        assert s > 0, bid
        s = self.c.rfind('<', 0, s)
        tag = re.match(r'<(\w+)', self.c[s:]).group(1)
        depth = 0
        for m in re.finditer(r'<(/?)' + tag + r'\b[^>]*?(/?)>', self.c[s:]):
            if m.group(2):
                continue
            depth += -1 if m.group(1) else 1
            if depth == 0:
                return s, s + m.end(), tag

    def raw(self, bid):
        a, b, _ = self._span(bid)
        return self.c[a:b]

    def xml_of(self, bid):
        return re.sub(r' id="\w+"', '', self.raw(bid))

    def block_with(self, text, tags=('p', 'li', 'h1', 'h2', 'h3', 'td', 'th'), nth=0):
        """返回包含 text 的最内层块 id。text 按去标签后的纯文本匹配。"""
        hits = []
        for m in re.finditer(r'<(' + '|'.join(tags) + r')\b[^>]*\bid="(\w+)"', self.c):
            a, b, _ = self._span(m.group(2))
            if text in re.sub(r'<[^>]+>', '', self.c[a:b]):
                hits.append((b - a, m.group(2)))
        assert hits, f'找不到锚点：{text}'
        hits.sort()
        return hits[min(nth, len(hits) - 1)][1]

    def last_block_before(self, text):
        """text 所在 h1/h2 小节之后、下一个同级标题之前的最后一个顶层块，用于在一节末尾插延伸阅读。"""
        h = self.block_with(text, tags=('h1', 'h2', 'h3'))
        a, b, tag = self._span(h)
        nxt = re.search(r'<h[1-' + tag[1] + r']\b', self.c[b:])
        end = b + nxt.start() if nxt else len(self.c)
        ids = [m.group(1) for m in re.finditer(r'<\w+\b[^>]*\bid="(\w+)"', self.c[b:end])]
        top = [i for i in ids if not any(self._span(j)[0] < self._span(i)[0] < self._span(j)[1] for j in ids if j != i)]
        return top[-1] if top else h

    @staticmethod
    def rep(x, a, b):
        assert x.count(a) == 1, (a[:60], x.count(a))
        return x.replace(a, b)

    def replace(self, bid, xml):
        assert bid not in self.ops or self.ops[bid][0] != 'r', f'{bid} 已经 replace 过，把改动合并到一次里'
        self.ops[bid] = ('r', xml)

    def insert_after(self, bid, xml):
        k = 's:' + bid
        self.ops[k] = ('s', self.ops.get(k, ('s', ''))[1] + xml)

    def delete(self, bid):
        self.ops['d:' + bid] = ('d', '')

    def write(self, name, limit=LIMITS['batch_ops']):
        assert len(self.ops) <= limit, f'{len(self.ops)} 处改动，超过每批 {limit} 个，拆成多批'
        out = os.path.join(WORK, name)
        os.makedirs(out, exist_ok=True)
        for k, (kind, xml) in self.ops.items():
            bid = k.split(':')[-1]
            open(os.path.join(out, f'{kind}_{bid}.xml'), 'w').write(xml)
            for h in style_hits(xml):
                print('  STYLE', kind, bid, h)
        print('wrote', len(self.ops), 'files to', out)
        return out
