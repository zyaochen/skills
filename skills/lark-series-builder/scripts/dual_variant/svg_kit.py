"""统一风格的 SVG 画板小工具，配色和尺寸对齐 references/chart_brief.md。

    from svg_kit import Board
    b = Board('主标题：一句判断', '副标题一句话', h=620, src='来源：论文名 表 2')
    b.panel(40, 130, 340, 200, 'blue', '标题', ['第一行', '第二行'])
    b.arrow([(380, 230), (440, 230)])
    b.bar(...)                      # 横向条形：label、值、最大值、色系
    open('k1.svg', 'w').write(b.svg())

配色、圆角、标题/副标题/来源的位置和字号都取 config board（assets/config.default.json，可在 $LLM_SERIES_HOME/config.json 覆盖）。
画好后：python3 wb_style.py put TOKEN k1.svg 覆盖已有画板，或嵌进 charts.md 的 ```svg 代码块由 build_draft.py 编译。
"""
from html import escape
from _common import CFG

B = CFG['board']
# 色系：主色、边框、浅底、深字（wb_style 用同一份 config board.families）
C = {**B['families'], 'gray': B['gray']}
INK, SUB, LINE, BG = B['ink'], B['sub'], B['line'], B['bg']
ARROW, TRACK, CARD = B['arrow'], B['track'], B['card']
T, ST, SRC = B['title'], B['subtitle'], B['source']


def width_of(s, size):
    """估算文字宽度：中文 1em，其余 0.58em。"""
    return sum(1.0 if ord(c) > 0x2e80 else 0.58 for c in s) * size


def _t(s):
    # 文档层会把 &lt; 还原成 < 截断 SVG，小于号一律写全角
    return escape(s.replace('<', '＜').replace('>', '＞'), quote=False)


class Board:
    def __init__(self, title, sub='', h=600, src='', w=None):
        w = w or B['width']
        self.w, self.h, self.o = w, h, []
        self.o.append(f'<rect x="0" y="0" width="{w}" height="{h}" rx="{B["radius"]}" fill="{BG}" stroke="{LINE}"/>')
        self.text(T['x'], T['y'], title, T['size'], INK, bold=True)
        if sub:
            self.text(T['x'], ST['y'], sub, ST['size'], SUB)
        if src:
            pre = SRC['prefix']
            self.text(T['x'], h - SRC['bottom'], src if src.startswith(pre.rstrip('：:')) else pre + src, SRC['size'], SUB)

    def text(self, x, y, s, size=14, color=INK, bold=False, anchor='start'):
        b = ' font-weight="bold"' if bold else ''
        a = f' text-anchor="{anchor}"' if anchor != 'start' else ''
        self.o.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}"{b}{a}>{_t(s)}</text>')

    def rect(self, x, y, w, h, fill=CARD, stroke=LINE, rx=12, sw=1):
        self.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def panel(self, x, y, w, h, fam='blue', head='', lines=(), size=14, center=False, white=False):
        """面板：浅底 + 边框，可带加粗小标题和若干行正文。white=True 用白底、色边。"""
        c = C[fam]
        self.rect(x, y, w, h, CARD if white else c['bg'], c['line'])
        cx = x + w / 2
        ty = y + 30
        if head:
            self.text(cx if center else x + 16, ty, head, 18 if size >= 14 else 16, INK, True, 'middle' if center else 'start')
            ty += 28
        for ln in lines:
            self.text(cx if center else x + 16, ty, ln, size, SUB if head else INK, False, 'middle' if center else 'start')
            ty += size + 9
        return self

    def tag(self, x, y, s, fam='blue', size=13):
        c = C[fam]
        w = width_of(s, size) + 20
        self.rect(x, y, w, size + 12, c['bg'], c['line'], rx=(size + 12) / 2)
        self.text(x + w / 2, y + size + 3, s, size, c['ink'], False, 'middle')
        return w

    def arrow(self, pts, color=ARROW, sw=2, label='', head=True):
        """正交折线 + 手画三角箭头，pts 至少两点，最后一段决定箭头方向。"""
        self.o.append('<polyline points="' + ' '.join(f'{x},{y}' for x, y in pts) +
                      f'" fill="none" stroke="{color}" stroke-width="{sw}"/>')
        (x1, y1), (x2, y2) = pts[-2], pts[-1]
        if head:
            if x2 > x1:   tri = [(x2 - 10, y2 - 6), (x2, y2), (x2 - 10, y2 + 6)]
            elif x2 < x1: tri = [(x2 + 10, y2 - 6), (x2, y2), (x2 + 10, y2 + 6)]
            elif y2 > y1: tri = [(x2 - 6, y2 - 10), (x2, y2), (x2 + 6, y2 - 10)]
            else:         tri = [(x2 - 6, y2 + 10), (x2, y2), (x2 + 6, y2 + 10)]
            self.o.append('<polygon points="' + ' '.join(f'{a},{b}' for a, b in tri) + f'" fill="{color}"/>')
        if label:
            mx, my = (pts[0][0] + pts[-1][0]) / 2, (pts[0][1] + pts[-1][1]) / 2
            self.text(mx, my - 8, label, 12, SUB, anchor='middle')

    def line(self, x1, y1, x2, y2, color=LINE, sw=1, dash=False):
        d = ' stroke-dasharray="6 4"' if dash else ''
        self.o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{sw}"{d}/>')

    def bars(self, x, y, rows, w=700, bh=26, gap=16, label_w=220, unit=''):
        """横向条形图。rows = [(label, value, fam), ...]，按最大值归一。"""
        mx = max(v for _, v, _ in rows) or 1
        for i, (lab, v, fam) in enumerate(rows):
            yy = y + i * (bh + gap)
            self.text(x + label_w - 12, yy + bh * 0.7, lab, 14, INK, anchor='end')
            self.rect(x + label_w, yy, w, bh, TRACK, TRACK, rx=4)
            self.rect(x + label_w, yy, max(4, w * v / mx), bh, C[fam]['main'], C[fam]['main'], rx=4)
            self.text(x + label_w + w * v / mx + 8, yy + bh * 0.7, f'{v:g}{unit}', 13, SUB)

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
                f'width="{self.w}" height="{self.h}">\n' + '\n'.join(self.o) + '\n</svg>\n')
