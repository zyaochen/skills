"""双版本 / 增量维护模式共用的路径、配置、登记表、正则和 lark-cli 调用。

两层数据，都不写进代码：
  config   和篇号无关的规则、配色、模板文案、阈值、外部工具路径。默认值在
           assets/profiles/dual-variant/config.default.json，
           $SERIES_HOME/config.json（兼容 $LLM_SERIES_HOME）里写的键按深合并覆盖默认值
  registry 篇号相关的一切（token、标题、层级、总览篇号、样板、基线区间、文风豁免），
           只在 $SERIES_HOME/registry.json
环境变量优先于 config：
  SERIES_HOME       数据目录（优先；未设时回落到 LLM_SERIES_HOME，再回落到 config paths.home）
  LLM_SERIES_HOME   SERIES_HOME 的向后兼容别名
  LARK_DOC_SKILL    lark-doc skill 目录，默认 config paths.lark_doc_skill
  LARK_WB_CLI       画板命令用的 lark-cli wrapper，默认 config paths.lark_wb_cli
  LARK_CLI_BIN      跨租户搬运时直接调用的 lark-cli，默认 config paths.lark_cli
  LARK_FIGURE_SCRIPTS  lark-figure 的 scripts 目录（wb_style.py 借它的 render lint），默认 config paths.lark_figure_scripts，
                    留空时找本 skill 旁边的 lark-figure
命令行：python3 _common.py get paths.lark_doc_skill [limits.batch_ops ...]   # 给 shell 脚本读配置，一行一个值
"""
import json, os, re, subprocess, sys
from pathlib import Path

SKILL = str(Path(__file__).resolve().parents[2])
_DEFAULT = os.path.join(SKILL, 'assets', 'profiles', 'dual-variant', 'config.default.json')


def _merge(a, b):
    out = dict(a)
    for k, v in b.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def _load_config():
    with open(_DEFAULT, encoding='utf-8') as f:
        c = json.load(f)
    home_raw = os.environ.get('SERIES_HOME') or os.environ.get('LLM_SERIES_HOME') or c['paths']['home']
    home = os.path.expanduser(home_raw)
    user = os.path.join(home, 'config.json')
    if os.path.exists(user):
        with open(user, encoding='utf-8') as f:
            c = _merge(c, json.load(f))
    c['paths']['home'] = home
    for env, k in (('LARK_DOC_SKILL', 'lark_doc_skill'), ('LARK_WB_CLI', 'lark_wb_cli'), ('LARK_CLI_BIN', 'lark_cli'),
                   ('LARK_FIGURE_SCRIPTS', 'lark_figure_scripts')):
        if os.environ.get(env):
            c['paths'][k] = os.environ[env]
    return c


CFG = _load_config()
HOME = CFG['paths']['home']
WORK = os.path.join(HOME, 'work')
FA = os.path.join(WORK, 'fa')
LARK_DOC = CFG['paths']['lark_doc_skill']
LARK_CLI = CFG['paths']['lark_cli']
LARK_WB_CLI = CFG['paths']['lark_wb_cli']

SERIES = CFG['series']
PREFIX = SERIES['prefix']
W, P = SERIES['variants']['work'], SERIES['variants']['public']
VARIANTS = (W, P)
INTERNAL = SERIES['internal_case_marker']
TPL = CFG['template']
CALLOUT = (CFG['palette']['callout']['bg'], CFG['palette']['callout']['border'])
LIMITS = CFG['limits']
# 配套练习代码仓库：w 版带链接，p 版只写仓库名和目录
CODE_REPO = CFG['code_repo']

# 文风红线（洗练规范的机械部分）：新稿必须清零。SOFT 只看密度、不要求清零（每万字），超出基线范围再改。
# 具体条目在 config style.red / style.soft，名字给 style_profile.py 分项计数用。
RED = CFG['style']['red']
SOFT = CFG['style']['soft']
BAD = re.compile('|'.join(list(RED.values())))
# 中文后接半角标点，或半角标点后接中文
PUNCT = re.compile(CFG['style']['punct'])
# 半角直引号在中文正文里（属性值里的双引号已随标签整体剥掉，不会误伤）
STRAIGHT_QUOTE = re.compile(CFG['style']['straight_quote'])
TITLE_FORBIDDEN = re.compile(CFG['style']['title_forbidden'])
# p 版泄露的通用模式；具体的内部系统名写在 registry.json 的 leak_patterns 里，不进代码仓库
BASE_LEAK = CFG['leak']['base'] + [re.escape(INTERNAL)]
CHAPTER_RE = re.escape(TPL['chapter_h1']).replace(re.escape('{n}'), r'\d+')

# 不参与文风统计/红线扫描的区域：代码、公式、画板、表格、cite 标题。
# 表格单元格里的“不是调度问题”、公式里的半角逗号、流程图里的箭头都不是散文，不能计数。
_NOISE = [r'<pre.*?</pre>', r'<code[^>]*>.*?</code>', r'<latex[^>]*>.*?</latex>',
          r'<whiteboard.*?(?:</whiteboard>|/>)', r'<table.*?</table>',
          r'<cite [^>]*title="[^"]*"[^>]*>.*?</cite>', r'<checkbox[^>]*>.*?</checkbox>']


def strip_noise(xml):
    """剥掉不参与文风检查的区域（表格/代码/公式/画板/cite/checkbox）。"""
    x = xml
    for pat in _NOISE:
        x = re.sub(pat, ' ', x, flags=re.S)
    return x


def registry():
    p = os.path.join(HOME, 'registry.json')
    if not os.path.exists(p):
        sys.exit(f'找不到 {p}。先运行 python3 {SKILL}/scripts/dual_variant/init_home.py，或设置 SERIES_HOME（兼容 LLM_SERIES_HOME）。')
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def role(R, name):
    """registry roles 里的篇号：hub（总览）、papers（论文清单）、efficiency（效率全景图）。没配就退出，不猜。"""
    n = (R.get('roles') or {}).get(name)
    if n is None:
        sys.exit(f'registry.json 缺 roles.{name}，见 references/dual-variant/registry.md')
    return str(n)


def title_re(R=None):
    """标题格式：<前缀>-编号｜层级｜主题：副标题。层级取 registry layers 加 config extra_title_layers。"""
    layers = list((R or {}).get('layers', {})) + SERIES['extra_title_layers']
    alt = '|'.join(re.escape(x) for x in layers) or r'[^｜]+'
    return re.compile(rf'^{re.escape(PREFIX)}-\d{{2}}｜(?:{alt})｜[^｜]+：[^｜]+$')


def title_of(num, layer, topic):
    return f'{PREFIX}-{int(num):02d}｜{layer}｜{topic}'


def fa_key(v, n):
    """work/fa 下的文件名：篇号 0 写成 00，其余不补零（w00、w15、p7）。"""
    n = str(int(n))
    return f'{v}{"00" if n == "0" else n}'


def fa_path(k):
    v, n = key_of(k)
    for name in (fa_key(v, n), f'{v}{int(n):02d}', f'{v}{n}'):
        f = os.path.join(FA, name + '.xml')
        if os.path.exists(f):
            return f
    sys.exit(f'work/fa 里没有 {k}，先 fetch.py {k}')


def save_registry(R):
    json.dump(R, open(os.path.join(HOME, 'registry.json'), 'w'), ensure_ascii=False, indent=1)


def leak_re(R):
    return re.compile('|'.join(BASE_LEAK + R.get('leak_patterns', [])))


def cite(R, n, v):
    n = str(int(n))
    return f'<cite doc-id="{R["current"][v][n]}" file-type="docx" title="{R["titles"][n]}" type="doc"></cite>'


def repo_ref(v, slug):
    """配套代码的引用写法。w 版：仓库链接 + 目录链接；p 版：仓库名 + 目录，不带地址。
    例：f'<p><b>代码</b>：配套练习在 {repo_ref(v, "69-prompt-opt")}，3 个练习对应第 2、4、6 章。</p>'"""
    name, url = CODE_REPO['name'], CODE_REPO['url'].rstrip('/')
    if v == W:
        return f'<a href="{url}">{name}</a> 的 <a href="{url}/tree/main/{slug}"><code>{slug}/</code></a>'
    return f'{name} 仓库的 <code>{slug}/</code>'


def plain(xml):
    t = re.sub(r'</(?:p|li|h\d|td|th|title)>', '\n', xml)
    return re.sub(r'<[^>]+>', '', t)


def style_hits(xml):
    """红线扫描：先剥掉表格/代码/公式/画板/cite/checkbox，再扫散文。"""
    x = strip_noise(xml)
    hits = [m.group(0)[:60] for m in BAD.finditer(plain(x))]
    t = plain(x)
    for m in STRAIGHT_QUOTE.finditer(t):
        hits.append('直引号: ' + t[max(0, m.start() - 20):m.end() + 20])
    return hits


def lark_doc(*args):
    """调 lark-cli（默认直接用 paths.lark_cli --as user；若配置了 paths.lark_doc_skill 则走其 wrapper）。返回解析后的 JSON。"""
    if LARK_DOC:
        r = subprocess.run(['scripts/lark-cli.sh', *args], cwd=LARK_DOC, capture_output=True, text=True)
    else:
        cmd = [LARK_CLI, *args]
        if '--as' not in args:
            cmd.extend(['--as', 'user'])
        r = subprocess.run(cmd, capture_output=True, text=True)
    s = r.stdout
    try:
        return json.loads(s[s.index('{'):])
    except Exception:
        return {'ok': False, 'raw': (s + r.stderr)[-800:]}


def fetch_xml(token):
    d = lark_doc('docs', '+fetch', '--api-version', 'v2', '--doc', token,
                 '--doc-format', 'xml', '--detail', 'with-ids')
    try:
        return d['data']['document']['content']
    except Exception:
        sys.exit(f'fetch {token} 失败：{json.dumps(d, ensure_ascii=False)[:600]}')


def key_of(k):
    """<账号><篇号> -> (账号, 不补零篇号)，例如 w00 -> ('w', '0')。账号前缀取 config series.variants。"""
    for v in sorted(VARIANTS, key=len, reverse=True):
        if k.startswith(v) and k[len(v):].isdigit():
            return v, (k[len(v):].lstrip('0') or '0')
    sys.exit(f'文档键 {k!r} 应为 {"/".join(VARIANTS)} 加篇号')


def callout_attrs():
    return f'background-color="{CALLOUT[0]}" border-color="{CALLOUT[1]}"'


def assert_profile(name):
    """lark-cli 遇到不存在的 --profile 会静默回落到默认账号，文档就落错地方。先确认 profile 存在。"""
    if not name:
        return
    r = subprocess.run([LARK_CLI, 'profile', 'list'], capture_output=True, text=True)
    try:
        d = json.loads(r.stdout)
        if isinstance(d, dict):
            d = d.get('profiles') or d.get('data') or d.get('items') or list(d)
            if isinstance(d, dict):
                d = d.get('profiles') or d.get('items') or list(d)
        names = {(p.get('name') or p.get('profile')) if isinstance(p, dict) else p for p in d}
    except Exception:
        sys.exit(f'读不到 lark-cli profile 列表：{(r.stdout + r.stderr)[-300:]}')
    if name not in names:
        sys.exit(f'lark-cli 里没有 profile {name!r}，现有：{sorted(n for n in names if n)}。先 lark-cli profile add')


if __name__ == '__main__':
    # shell 脚本读配置：python3 _common.py get paths.lark_doc_skill
    if sys.argv[1:2] == ['get'] and len(sys.argv) >= 3:
        for path in sys.argv[2:]:
            v = CFG
            for part in path.split('.'):
                v = v[part]
            print(v if not isinstance(v, (dict, list)) else json.dumps(v, ensure_ascii=False))
    else:
        sys.exit('用法：python3 _common.py get <config 路径> ...，例如 paths.lark_doc_skill limits.batch_ops')
