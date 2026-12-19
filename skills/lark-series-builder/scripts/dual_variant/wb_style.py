"""画板风格检查和归一。对照 references/chart_brief.md 的统一视觉规范。

  python3 wb_style.py check w62 p62 ...        # 拉每张画板的 raw 节点，逐张报问题
  python3 wb_style.py fix w55 p55 ... [--dry]  # 原地归一：配色收进色板、主标题字号拉到 config board.title.size；先备份 raw
  python3 wb_style.py preview w55 [N]          # 导出第 N 张（从 1 数，默认全部）的预览图到 work/wb/prev/
  python3 wb_style.py put TOKEN k1.svg [--dry] # 用 SVG 原位覆盖一张画板（重画 MERMAID/SIZE 用）；先 render lint、备份 raw、dry-run
  python3 wb_style.py lint k1.svg k2.svg ...   # 发布前查 SVG：lark-figure 的 render lint（线穿字、压字、出框、出画布）

读 work/fa/KEY.xml 里的 <whiteboard token>，raw 缓存在 work/wb/raw/<token>.json，备份在 work/wb/bak/。
阈值和色板都在 config board（尺寸范围、标题字号范围、色系、中性灰、禁用 SVG 元素、来源前缀），重试次数在 limits.wb_retries。
check 报的项：
  MERMAID   默认 mermaid 渲染（黑边框、无主标题、尺寸随内容），要按 chart_brief 第 2 节重画成 SVG
  TITLE     主标题字号不在 board.title.min–max，或找不到主标题
  PALETTE   有色板外的颜色（列出前几个）；fix 能自动收
  NOSRC     底部没有 board.source.prefix 开头的小字
  SIZE      宽高不在 board.size_range（取自文风基线那段文档的实际范围）
  ~ 开头的是提示，不计入 issues：数据密集的宽表、长榜单可以超尺寸，预览确认不溢出即可。
no_edit 和 pointer_only 里的文档只查不改。fix 只做颜色和标题字号这类无损改动；构图问题（MERMAID、SIZE）要重画。
lint 和 put 借用 lark-figure 的 `figure.py lint --profile render` 规则，只查画板上会坏的问题，不查 lark-figure 自己的版式。
lark-figure 的 scripts 目录取 config paths.lark_figure_scripts（环境变量 LARK_FIGURE_SCRIPTS 优先），留空时找本 skill 旁边的
lark-figure；找不到时 lint 退出码 2，put 打印提示后继续。lint 报 E 时 put 拒绝写入，确认是误报才加 --force。
"""
import colorsys, json, os, re, shutil, subprocess, sys, time
from _common import FA, WORK, LARK_DOC, LARK_WB_CLI, CFG, LIMITS, registry, key_of

WB = os.path.join(WORK, 'wb')
RAW = os.path.join(WB, 'raw'); BAK = os.path.join(WB, 'bak'); PREV = os.path.join(WB, 'prev')

BOARD = CFG['board']
TMIN, TMAX, TSIZE = BOARD['title']['min'], BOARD['title']['max'], BOARD['title']['size']
(WMIN, WMAX), (HMIN, HMAX) = BOARD['size_range']['width'], BOARD['size_range']['height']
SRC_PREFIX = BOARD['source']['prefix'].rstrip('：:')
FORBIDDEN = re.compile(r'<(' + '|'.join(map(re.escape, BOARD['forbidden_svg'])) + r')\b')
TRIES = LIMITS['wb_retries']
# 色板：每个色系按 深字色（只给文字和细线）、主色、边框、浅底 排；中性色只用 board.neutral 这一组灰
FAMILY = {f: list(dict.fromkeys(c[k] for k in ('ink', 'main', 'line', 'bg', 'bg2'))) for f, c in BOARD['families'].items()}
NEUTRAL = BOARD['neutral']
PALETTE = {c.lower() for v in FAMILY.values() for c in v} | {c.lower() for c in NEUTRAL}
API_BLACK = '#000000'   # hardcode-ok: 画板 API 的默认黑（未设色），不是样式取值
HEX = re.compile(r'#[0-9a-fA-F]{6}\b')


def _hls(c):
    r, g, b = (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return colorsys.rgb_to_hls(r, g, b)


def family_of(c):
    h, l, s = _hls(c)
    rgb = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    chroma = max(rgb) - min(rgb)
    # 偏冷的石板灰（#475569、#1e293b、#e2e8f0 这类）按中性灰处理，不归到蓝
    if s < 0.18 or l < 0.12 or l > 0.97 or (l > 0.8 and s < 0.4) or (l <= 0.8 and chroma < 0.2):
        return None
    d = h * 360
    if d < 15 or d >= 330: return 'red'
    if d < 52: return 'orange'
    if d < 75: return 'orange'          # 黄色并入橙
    if d < 175: return 'green'
    if d < 255: return 'blue'
    return 'purple'


def nearest(c, text=False):
    """把任意颜色映射到色板里同色系、亮度最近的一档。文字色不落到浅底档。"""
    c = c.lower()
    if c in PALETTE:
        return c
    fam = family_of(c)
    pool = FAMILY[fam] if fam else NEUTRAL
    if text:
        pool = [p for p in pool if _hls(p)[1] < 0.8] or pool
    l = _hls(c)[1]
    return min(pool, key=lambda p: abs(_hls(p)[1] - l)).lower()


def boards(key):
    x = open(f'{FA}/{key}.xml').read()
    return [dict(bid=m.group(1), tok=m.group(2), mermaid='mermaid' in m.group(3))
            for m in re.finditer(r'<whiteboard id="([^"]+)" token="([^"]+)"([^>]*)>', x)]


WB_CLI = LARK_WB_CLI


def cli(*args):
    # 画板命令走 lark-whiteboard 的 lark-cli（图片导出只有它的鉴权稳定），输出路径只能落 cwd 或 /tmp
    return subprocess.run([WB_CLI, *args], cwd='/tmp', capture_output=True, text=True)


def pull(tok, force=False):
    os.makedirs(RAW, exist_ok=True)
    p = f'{RAW}/{tok}.json'
    if force or not (os.path.exists(p) and os.path.getsize(p) > 20):
        tmp = f'/tmp/wbq_{tok}.json'      # lark-cli 只允许写 cwd、/tmp，先落 /tmp 再搬
        for _ in range(TRIES):
            cli('whiteboard', '+query', '--whiteboard-token', tok, '--output_as', 'raw',
                '--output', tmp, '--overwrite', '--as', 'user')
            if os.path.exists(tmp) and os.path.getsize(tmp) > 20:
                shutil.move(tmp, p); break
    return json.load(open(p))['nodes']


def title_node(n):
    ys = [x['y'] for x in n if 'y' in x]
    if not ys:
        return None
    y0 = min(ys)
    top = [x for x in n if (x.get('text') or {}).get('text') and x['y'] - y0 < 110
           and (x['text'].get('font_size') or 0) >= 18]
    return max(top, key=lambda x: x['text']['font_size']) if top else None


def colors(n):
    out = []
    for x in n:
        st, tx = x.get('style') or {}, x.get('text') or {}
        for k in ('fill_color', 'border_color'):
            if st.get(k) and not (k == 'border_color' and st.get('border_style') == 'none'):
                out.append(st[k].lower())
        if tx.get('text') and tx.get('text_color'):
            out.append(tx['text_color'].lower())
        for blob in ((x.get('svg') or {}).get('svg_code', ''), (x.get('image') or {}).get('token', '')):
            out += [h.lower() for h in HEX.findall(blob or '')]
    return out


def audit(n, mermaid):
    iss = []
    xs = [x['x'] for x in n if 'x' in x] + [x['x'] + x.get('width', 0) for x in n if 'x' in x]
    ys = [x['y'] for x in n if 'y' in x] + [x['y'] + x.get('height', 0) for x in n if 'y' in x]
    W, H = (max(xs) - min(xs), max(ys) - min(ys)) if xs else (0, 0)
    t = title_node(n)
    f = t['text']['font_size'] if t else 0
    # 文档 XML 的 type="mermaid" 在 put 重画后不会变；画板里已有统一主标题就视为已重画
    if mermaid and not TMIN <= f <= TMAX:
        iss.append('MERMAID')
    if not TMIN <= f <= TMAX:
        iss.append(f'TITLE f{f}')
    off = sorted({c for c in colors(n) if c not in PALETTE and c != API_BLACK})
    if off:
        iss.append(f'PALETTE {len(off)}:' + ','.join(off[:4]))
    if not any(((x.get('text') or {}).get('text') or '').startswith(SRC_PREFIX) for x in n):
        iss.append('NOSRC')
    if not (WMIN <= W <= WMAX and HMIN <= H <= HMAX):
        iss.append(f'~SIZE {round(W)}x{round(H)}')
    return iss, (t['text']['text'][:24].replace('\n', ' ') if t else '')


def normalize(n):
    ch = 0
    for x in n:
        st, tx = x.get('style') or {}, x.get('text') or {}
        for k in ('fill_color', 'border_color'):
            if st.get(k):
                v = st[k].lower()
                if v == API_BLACK and st.get('border_style') == 'none':
                    continue
                y = nearest(v)
                if y != v:
                    st[k] = y; ch += 1
        if tx.get('text_color'):
            v = tx['text_color'].lower(); y = nearest(v, text=True)
            if y != v:
                tx['text_color'] = y; ch += 1
        cap = ((x.get('connector') or {}).get('captions') or {}).get('data') or []
        for c in cap:
            if c.get('text_color'):
                y = nearest(c['text_color'], text=True)
                if y != c['text_color'].lower():
                    c['text_color'] = y; ch += 1
        for holder, k in ((x.get('svg'), 'svg_code'), (x.get('image'), 'token')):
            if holder and holder.get(k) and '<svg' in holder[k]:
                s = holder[k]
                s2 = HEX.sub(lambda m: nearest(m.group(0)).upper(), s)
                if s2 != s:
                    holder[k] = s2; ch += 1
    # 回写后文本框会被量得略窄，单行字尾被截（FlashAttentio）；按估宽放宽，已够宽的不动
    for x in n:
        tx = x.get('text') or {}
        s, fs = tx.get('text') or '', tx.get('font_size') or 14
        if x.get('type') != 'text_shape' or not s or '\n' in s or x.get('height', 0) > fs * 1.9:
            continue
        est = sum(1.0 if ord(c) > 0x2e80 else 0.6 for c in s) * fs + 4
        if est > x.get('width', 0) + 0.5:
            d = est - x['width']
            al = tx.get('horizontal_align', 'left')
            x['x'] -= d / 2 if al == 'center' else (d if al == 'right' else 0)
            x['width'] = est; ch += 1
    t = title_node(n)
    if t and 18 <= t['text']['font_size'] < TMIN:
        txt = t['text']['text'].split('\n')[0]
        est = sum(1.0 if ord(c) > 0x2e80 else 0.58 for c in txt)   # 按字号的倍数估宽
        room = BOARD['width'] - BOARD['title']['x'] - t['x']   # 右边距与左边距相同
        size = TSIZE if est * TSIZE <= room else (TMIN if est * TMIN <= room else 0)
        if not size:
            return ch
        r = size / t['text']['font_size']
        cy = t['y'] + t['height'] / 2
        t['text']['font_size'] = size; t['text']['font_weight'] = 'bold'
        t['height'] = t['height'] * r; t['y'] = cy - t['height'] / 2
        t['width'] = min(max(t['width'] * r, est * size) + 8, room)
        ch += 1
    return ch


def writable(n):
    """raw 导出里 image 节点内联 SVG 的写法回写会报 field validation failed，改成等价的 svg 节点。"""
    out = []
    for x in n:
        tk = (x.get('image') or {}).get('token', '')
        if x.get('type') == 'image' and '<svg' in tk:
            x = {k: v for k, v in x.items() if k != 'image'}
            x['type'] = 'svg'; x['svg'] = {'svg_code': tk}
        # raw 导出可能带 -270 这类越界角度，回写报 field validation failed；收到 (-180, 180]
        for holder in (x, x.get('text') or {}):
            a = holder.get('angle')
            if isinstance(a, (int, float)) and not -180 < a <= 180:
                holder['angle'] = (a + 180) % 360 - 180 or 0
                if holder['angle'] == -180:
                    holder['angle'] = 180
        # 个别块导出成 fill_opacity=10000，线上按不透明渲染，回写会报校验失败；收到 100，外观不变
        st = x.get('style') or {}
        for k in ('fill_opacity', 'border_opacity'):
            v = st.get(k)
            if isinstance(v, (int, float)) and v > 100:
                st[k] = 100
        out.append(x)
    # 回写时服务端按数组顺序叠放，raw 导出的顺序是乱的；按 z_index 排好，组内子节点紧跟所属组
    kids = {}
    for x in out:
        if x.get('parent_id'):
            kids.setdefault(x['parent_id'], []).append(x)
    def emit(nodes, acc):
        for x in sorted(nodes, key=lambda x: x.get('z_index', 0)):
            acc.append(x)
            if x['id'] in kids:
                emit(kids[x['id']], acc)
        return acc
    ids = {x['id'] for x in out}
    ordered = emit([x for x in out if not x.get('parent_id') or x['parent_id'] not in ids], [])
    return ordered if len(ordered) == len(out) else out


def push(tok, n, dry=False):
    p = f'/tmp/wbfix_{tok}.json'
    json.dump({'nodes': writable(n)}, open(p, 'w'), ensure_ascii=False)
    if dry:
        return True, 'dry'
    for t in range(TRIES):
        r = cli('whiteboard', '+update', '--whiteboard-token', tok, '--source', '@' + p,
                '--input_format', 'raw', '--overwrite', '--as', 'user')
        if '"ok": true' in r.stdout:
            return True, ''
        time.sleep(5 * (t + 1))
    return False, (r.stdout + r.stderr)[-300:]


def render_lint(svg_text):
    """lark-figure 的 render lint，返回 [(级别, 码, 说明)]；找不到 lark-figure 时返回 None。"""
    d = CFG['paths'].get('lark_figure_scripts') or os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))),
        'lark-figure', 'scripts')
    if not os.path.isdir(os.path.join(d, 'lfig')):
        return None
    if d not in sys.path:
        sys.path.insert(0, d)
    from lfig.lint import lint
    return lint(svg_text, profile='render')


def lint_files(paths):
    """逐个 SVG 跑 render lint，打印结果，返回 E 的总数；找不到 lark-figure 时返回 None。"""
    errs = 0
    for p in paths:
        with open(p, encoding='utf-8') as f:
            found = render_lint(f.read())
        if found is None:
            return None
        errs += sum(1 for f in found if f[0] == 'E')
        print(p, ' | '.join(f'{lv} {code}: {msg}' for lv, code, msg in found) or 'OK')
    return errs


def main():
    a = sys.argv[1:]
    if not a or a[0] not in ('check', 'fix', 'preview', 'put', 'lint'):
        sys.exit(__doc__)
    if a[0] == 'lint':
        errs = lint_files([p for p in a[1:] if not p.startswith('--')])
        if errs is None:
            print('没找到 lark-figure（config paths.lark_figure_scripts / LARK_FIGURE_SCRIPTS），没有检查')
            sys.exit(2)
        sys.exit(1 if errs else 0)
    if a[0] == 'put':
        tok, svg = a[1], f'/tmp/wbput_{a[1]}.svg'
        shutil.copy(os.path.abspath(a[2]), svg)          # lark-cli 只读 cwd、/tmp 下的文件
        bad = FORBIDDEN.findall(open(svg).read())
        if bad:
            sys.exit(f'SVG 里有禁用元素 {set(bad)}，见 chart_brief.md')
        errs = lint_files([svg])
        if errs is None:
            print('~ 没找到 lark-figure，跳过 render lint；put 后务必导出预览看线穿字、压字')
        elif errs and '--force' not in a:
            sys.exit(f'render lint 有 {errs} 个 E，改 SVG 再 put；确认是误报才加 --force')
        os.makedirs(BAK, exist_ok=True)
        bak = f'{BAK}/{tok}.json'
        if not os.path.exists(bak):
            json.dump({'nodes': pull(tok, force=True)}, open(bak, 'w'), ensure_ascii=False)
        base = ['whiteboard', '+update', '--whiteboard-token', tok, '--source', '@' + svg,
                '--input_format', 'svg', '--overwrite', '--as', 'user']
        r = cli(*base, '--dry-run')
        if '--dry' in a or r.returncode:
            print(r.stdout[-600:], r.stderr[-300:]); return
        for t in range(TRIES):
            r = cli(*base)
            if '"ok": true' in r.stdout:
                pull(tok, force=True); print(tok, 'OK'); return
            time.sleep(5 * (t + 1))
        open(os.path.join(WB, '.STOP'), 'w').write(f'put {tok} ' + (r.stdout + r.stderr)[-300:])
        sys.exit('put 失败，已写 .STOP')
    cmd, keys = a[0], [k for k in a[1:] if not k.startswith('--')]
    R = registry(); no_edit = set(R.get('no_edit', [])) | set(R.get('pointer_only', []))
    if cmd == 'preview':
        os.makedirs(PREV, exist_ok=True)
        key, only = keys[0], (int(keys[1]) if len(keys) > 1 else None)
        for i, b in enumerate(boards(key), 1):
            if only and i != only:
                continue
            name = f'{key}_{i}_{int(time.time())}'
            cli('whiteboard', '+query', '--whiteboard-token', b['tok'], '--output_as', 'image',
                '--output', f'/tmp/{name}', '--overwrite', '--as', 'user')
            if os.path.exists(f'/tmp/{name}.jpg'):
                shutil.move(f'/tmp/{name}.jpg', f'{PREV}/{name}.jpg')
            print(f'{PREV}/{name}.jpg')
        return
    total = 0
    for key in keys:
        v, num = key_of(key)
        bs = boards(key)
        for i, b in enumerate(bs, 1):
            n = pull(b['tok'], force=(cmd == 'fix'))
            if cmd == 'check':
                iss, tt = audit(n, b['mermaid'])
                total += len([x for x in iss if not x.startswith('~')])
                print(f'{key}#{i} {b["tok"]} {tt!r:28} ' + (' | '.join(iss) or 'OK'))
                continue
            if num in no_edit:
                print(f'{key}#{i} no_edit，跳过'); continue
            if 'MERMAID' in audit(n, b['mermaid'])[0]:
                print(f'{key}#{i} MERMAID，要重画，fix 不动'); continue
            os.makedirs(BAK, exist_ok=True)
            bak = f'{BAK}/{b["tok"]}.json'
            if not os.path.exists(bak):
                json.dump({'nodes': n}, open(bak, 'w'), ensure_ascii=False)
            ch = normalize(n)
            if not ch:
                print(f'{key}#{i} 无需改'); continue
            ok, err = push(b['tok'], n, dry='--dry' in a)
            print(f'{key}#{i} {b["tok"]} 改 {ch} 处 ' + ('OK' if ok else 'FAIL ' + err))
            if ok and '--dry' not in a:
                json.dump({'nodes': n}, open(f'{RAW}/{b["tok"]}.json', 'w'), ensure_ascii=False)
            if not ok:
                open(os.path.join(WB, '.STOP'), 'w').write(f'{key}#{i} {err}')
                sys.exit('push 失败，已写 .STOP，停下排查')
    if cmd == 'check':
        print('issues', total)


if __name__ == '__main__':
    main()
