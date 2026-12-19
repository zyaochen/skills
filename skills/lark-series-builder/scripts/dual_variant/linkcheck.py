"""检查参考文献链接是否可达，arXiv 条目再核对标题是否对得上。

用法：
  python3 linkcheck.py DIR                 # 草稿目录，读 DIR/refs.py（dict 或 list 都行）
  python3 linkcheck.py work/genNN.py       # doclib 源稿，读其中的 REFS 列表（只解析赋值，不执行整个文件）
  python3 linkcheck.py work/fa/wNN.xml     # 已发布文档，取参考文献章（config template.refs_h1）里的链接
输出：
  LINK <状态> <url>        非 200 的链接（403、429 多半是站点拦爬虫，人工点开确认）
  AX <id> | 官方标题 | 我们写的   arXiv 标题相似度低于 config limits.arxiv_title_ratio，常见原因是编号写错
只读外网，不改任何文件。
"""
import ast, concurrent.futures as cf, difflib, os, re, ssl, sys, urllib.request
from _common import LIMITS, TPL

UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36',
      'Accept': 'text/html,*/*'}
ctx = ssl.create_default_context()


def load_refs(p):
    """返回 [(label, url)]"""
    if os.path.isdir(p):
        p = os.path.join(p, 'refs.py')
    src = open(p, encoding='utf-8').read()
    if p.endswith('.xml'):
        seg = src.split(TPL['refs_h1'], 1)[-1]
        return [(re.sub(r'<[^>]+>', '', lab).strip(), u)
                for lab, u in re.findall(r'<p[^>]*>\[\d+\]\s*(.*?)<a href="([^"]+)"', seg)]
    tree = ast.parse(src)
    env = {}
    for node in tree.body:   # 只求值常量赋值：AX = 'https://arxiv.org/abs/'、REFS = ...
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                env[node.targets[0].id] = eval(compile(ast.Expression(node.value), p, 'eval'), {'__builtins__': {}}, dict(env))
            except Exception:
                pass
    R = env.get('REFS')
    if R is None:
        sys.exit('没找到 REFS')
    return list(R.values()) if isinstance(R, dict) else list(R)


def chk(u):
    for m in ('HEAD', 'GET'):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=UA, method=m), timeout=LIMITS['linkcheck_timeout_s'], context=ctx)
            return u, r.status
        except urllib.error.HTTPError as e:
            if m == 'HEAD' and e.code in (400, 403, 404, 405, 429, 501):
                continue
            return u, e.code
        except Exception as e:
            if m == 'HEAD':
                continue
            return u, 'ERR ' + type(e).__name__


refs = load_refs(sys.argv[1])
urls = sorted({u for _, u in refs})
bad = 0
with cf.ThreadPoolExecutor(LIMITS['linkcheck_threads']) as ex:
    for u, s in ex.map(chk, urls):
        if str(s) != '200':
            print('LINK', s, u); bad += 1
ax = {}
for lab, u in refs:
    m = re.search(r'arxiv\.org/(?:abs|pdf|html)/(\d{4}\.\d{4,5})', u)
    if m:
        ax[m.group(1)] = lab
if ax:
    q = 'https://export.arxiv.org/api/query?max_results=300&id_list=' + ','.join(ax)
    x = urllib.request.urlopen(q, timeout=60).read().decode()
    T = {}
    for e in re.findall(r'<entry>(.*?)</entry>', x, re.S):
        i = re.search(r'<id>https?://arxiv.org/abs/(\d{4}\.\d{4,5})', e)
        if i:
            T[i.group(1)] = re.sub(r'\s+', ' ', re.search(r'<title>(.*?)</title>', e, re.S).group(1))
    for i, lab in ax.items():
        t = T.get(i, '?')
        r = difflib.SequenceMatcher(None, t.lower(), lab.lower()).find_longest_match(0, len(t), 0, len(lab)).size / max(1, len(t))
        if r < LIMITS['arxiv_title_ratio']:
            print('AX', i, '|', t, '|', lab); bad += 1
print('refs', len(refs), 'urls', len(urls), 'arxiv', len(ax), 'problems', bad)
