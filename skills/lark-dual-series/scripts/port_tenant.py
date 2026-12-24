"""把一篇文档复制到另一个租户或账号，画板以 SVG 内联方式带过去。

场景：源文档在 A 账号，要在 B 账号建一份内容相同的副本（例如个人租户和工作租户各存一份）。
lark-doc wrapper 绑定当前登录账号，跨账号时直接调 lark-cli 的 --profile。

用法：
  python3 port_tenant.py SRC_TOKEN --src-profile A [--dst-profile B] [--out DIR]
  --src-profile / --dst-profile 是 lark-cli 里配置好的 profile 名；省略表示默认 profile
流程：fetch 源文档 → 逐个画板导出 SVG（缓存在 DIR/wb/）→ 换成 <whiteboard type="svg"> → 按 h1 切块，
     每块不超过 config limits.port_chunk_bytes → 目标账号 create 首块、append 其余 → 打印新 token，写 DIR/port.json
源文档里还有〔图位〕占位时拒绝搬运。搬完用 verify_port.py 对比两份。
只用用户身份（--as user），禁止 --as bot。
"""
import argparse, html, json, os, re, subprocess, sys
from _common import LARK_CLI, LIMITS, assert_profile

ap = argparse.ArgumentParser()
ap.add_argument('src')
ap.add_argument('--src-profile')
ap.add_argument('--dst-profile')
ap.add_argument('--out', default='port_work')
a = ap.parse_args()
assert_profile(a.src_profile); assert_profile(a.dst_profile)
os.makedirs(os.path.join(a.out, 'wb'), exist_ok=True)
os.chdir(a.out)
ENV = dict(os.environ, LARKSUITE_CLI_NO_UPDATE_NOTIFIER='1', LARKSUITE_CLI_NO_SKILLS_NOTIFIER='1')


def cli(args, profile=None):
    cmd = [LARK_CLI] + (['--profile', profile] if profile else []) + args
    r = subprocess.run(cmd, capture_output=True, text=True, env=ENV)
    try:
        return json.loads(r.stdout)
    except Exception:
        return {'ok': False, 'raw': r.stdout[-800:] + r.stderr[-800:]}


def svg_of(tok):
    p = f'wb/{tok}.svg'
    if not os.path.exists(p):
        d = cli(['whiteboard', '+query', '--as', 'user', '--whiteboard-token', tok,
                 '--output_as', 'svg', '--output', './' + p, '--overwrite'], a.src_profile)
        if not d.get('ok', True) or not os.path.exists(p):
            sys.exit(f'导出 SVG 失败 {tok}: {d}')
    s = re.sub(r'<\?xml[^>]*\?>', '', open(p).read()).strip()
    if len(s) < LIMITS['port_min_svg_bytes']:
        sys.exit(f'SVG 太小，可能导出不完整 {tok}: {len(s)} 字节')
    return s


d = cli(['docs', '+fetch', '--as', 'user', '--doc', a.src], a.src_profile)
try:
    c = d['data']['document']['content']
except Exception:
    sys.exit('fetch 失败 ' + json.dumps(d, ensure_ascii=False)[:600])
if '〔图位' in c:
    sys.exit('源文档还有〔图位〕占位，先补图再搬')
n = len(re.findall(r'<whiteboard token=', c))
c = re.sub(r'<whiteboard token="([^"]+)"[^>]*>(?:</whiteboard>)?',
           lambda m: '<whiteboard type="svg">' + svg_of(m.group(1)) + '</whiteboard>', c)
m = re.match(r'<title>(.*?)</title>', c, re.S)
title, body = m.group(1), c[m.end():]
chunks, buf = [], ''
for p in re.split(r'(?=<h1[ >])', body):
    if buf and len(buf) + len(p) > LIMITS['port_chunk_bytes']:
        chunks.append(buf); buf = ''
    buf += p
chunks.append(buf)
print('whiteboards', n, 'chunks', len(chunks), flush=True)
doc = None
for i, s in enumerate(chunks):
    fn = f'chunk_{i}.xml'
    if doc is None:
        open(fn, 'w').write(f'<title>{html.escape(html.unescape(title), quote=False)}</title>' + s)
        d = cli(['docs', '+create', '--as', 'user', '--content', '@' + fn], a.dst_profile)
        if not d.get('ok', True) or 'data' not in d:
            sys.exit('create 失败 ' + json.dumps(d, ensure_ascii=False)[:800])
        doc = d['data']['document']['document_id']
        print('created', doc, d['data']['document'].get('url'), flush=True)
    else:
        open(fn, 'w').write(s)
        d = cli(['docs', '+update', '--as', 'user', '--doc', doc, '--command', 'append', '--content', '@' + fn], a.dst_profile)
        if not d.get('ok', True):
            sys.exit(f'append {i} 失败，新文档 {doc} 不完整，删掉重来 ' + json.dumps(d, ensure_ascii=False)[:800])
        print('appended', i, flush=True)
json.dump({'src': a.src, 'dst': doc, 'whiteboards': n}, open('port.json', 'w'))
