"""把分段 XML 草稿编译成 w、p 两版。适合多个写作 Agent 并行起草、主编统稿的流程。

草稿目录 DIR 里放：
  refs.py     REFS = {key: (label, url)}；label 写成“作者. 标题. 出处 (年份)”
  s00.xml …   分段正文。s00 以 <title><前缀>-NN｜层级｜主题：副标题</title> 开头（new_draft.py 会写好）；最后一个文件末尾单独一行 {{REFLIST}}
  charts.md   每个图位一节，标题写成“## 〔图位 K1〕标题”。节里带 ```svg（定稿）或 ```mermaid（草图）代码块的，编译时直接换成画板；
              mermaid 草图发布后要按 references/chart_brief.md 用 wb_style.py put 重画
草稿里的标记：
  {{key}}           文内引用，按首次出现编号，生成 <a href=url>[n]</a>
  {{CNN}}           系列内链接，NN 是篇号，按账号换成工作版或公开版的那篇
  {{W}}…{{/W}}      只进工作版的内容（可跨多个块）
  <p>〔图位 K1〕</p>  图位；charts.md 里没有代码块的图位原样保留，发布后按 references/chart_brief.md 换成 SVG 画板

用法：python3 build_draft.py DIR NUM [--w-only-doc]
产出 $LLM_SERIES_HOME/work/<W>_NUM.xml、<P>_NUM.xml、meta_NUM.json，和 doclib.Doc.finish() 一样。
零报错才算过：XML 解析失败、缺 key 直接退出；PUNCT、STYLE、LEAK、unused 逐条改掉，末尾 style_profile 的 DRIFT、RED 清零。
章内 callout 的 emoji 和标签见 config template.emoji / labels；颜色写 light-xxx/xxx 命名色也行，编译时统一成 config palette.callout。
"""
import html, glob, importlib.util, os, re, sys, xml.etree.ElementTree as ET
from _common import CFG, PUNCT, STRAIGHT_QUOTE, SOFT, TPL, strip_noise, plain, callout_attrs
from doclib import emit, REFLIST_NOTE

W_ONLY_DOMAINS = tuple(CFG.get('leak', {}).get('w_only_domains', []))

d, num = sys.argv[1], sys.argv[2]
w_only_doc = '--w-only-doc' in sys.argv
sp = importlib.util.spec_from_file_location('refs', os.path.join(d, 'refs.py'))
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
REFS = m.REFS
files = sorted(glob.glob(os.path.join(d, 's[0-9][0-9].xml')))
parts = [open(f, encoding='utf-8').read() for f in files]
src = ''.join(parts)

# callout 一律用系列现行配色（config palette.callout）；草稿里写的命名色在这里统一换掉
src = re.sub(r'background-color="light-\w+" border-color="\w+"', callout_attrs(), src)

order = []
for k in re.findall(r'\{\{(\w+)\}\}', src):
    if k not in ('REFLIST', 'W') and not re.fullmatch(r'C\d+', k) and k not in order:
        order.append(k)
miss = [k for k in order if k not in REFS]
if miss:
    sys.exit(f'refs.py 里缺这些 key：{miss}')
unused = [k for k in REFS if k not in order]
num_of = {k: i + 1 for i, k in enumerate(order)}

# 图位：charts.md 里带 svg 或 mermaid 的直接换成画板，svg 优先
mer, svgs = {}, {}
cp = os.path.join(d, 'charts.md')
if os.path.exists(cp):
    for sec in re.split(r'\n(?=## 〔图位 )', open(cp, encoding='utf-8').read()):
        mm = re.match(r'## 〔图位 (\w+)〕', sec)
        code = re.search(r'```mermaid\n(.*?)```', sec, re.S)
        sv = re.search(r'```svg\n(.*?)```', sec, re.S)
        if mm and sv:
            svgs[mm.group(1)] = sv.group(1).strip()
        elif mm and code:
            mer[mm.group(1)] = code.group(1).strip()

# 先做结构检查（mermaid 里有 -->，所以放在换画板之前）
for f, p in zip(files, parts):
    try:
        ET.fromstring('<root>' + re.sub(r'\{\{/?\w+\}\}', '', p).replace('<title>', '<t>').replace('</title>', '</t>') + '</root>')
    except ET.ParseError as e:
        sys.exit(f'XML 解析失败 {os.path.basename(f)}：{e}')
    # 只扫散文：剥掉表格、代码、公式、画板、cite、checkbox，避免误报
    t = plain(strip_noise(p))
    for x in PUNCT.finditer(t):
        print('PUNCT', os.path.basename(f), t[max(0, x.start() - 12):x.end() + 12])
    for x in STRAIGHT_QUOTE.finditer(t):
        print('QUOTE', os.path.basename(f), t[max(0, x.start() - 12):x.end() + 12])
    for x in re.finditer(SOFT['箭头链'], t):
        print('ARROW', os.path.basename(f), t[max(0, x.start() - 12):x.end() + 12])

def _ref_p(k):
    body = (f'<p>[{num_of[k]}] {html.escape(REFS[k][0], quote=False)} '
            f'<a href="{html.escape(REFS[k][1])}">{html.escape(REFS[k][1], quote=False)}</a></p>')
    url = REFS[k][1]
    # 属于 config leak.w_only_domains 的内部域名仅进工作版（w 版）：包进 @@W@@…@@/W@@，emit 时 p 版会剥离
    if any(dom in url for dom in W_ONLY_DOMAINS):
        return '@@W@@' + body + '@@/W@@'
    return body


reflist = (f"<h1>{TPL['refs_h1']}</h1><p>{REFLIST_NOTE}</p>" +
           ''.join(_ref_p(k) for k in order))


def sub(mt):
    k = mt.group(1)
    if k == 'REFLIST':
        return reflist
    if k == 'W':
        return '@@W@@'
    if re.fullmatch(r'C\d+', k):
        return '@@C%02d@@' % int(k[1:])
    link = f'<a href="{html.escape(REFS[k][1])}">[{num_of[k]}]</a>'
    if any(dom in REFS[k][1] for dom in W_ONLY_DOMAINS):
        # 内部域名链接：包进 {{W}}…{{/W}}，p 版剥离
        return '@@W@@' + link + '@@/W@@'
    return link


x = re.sub(r'\{\{(\w+)\}\}', sub, src).replace('{{/W}}', '@@/W@@')
def slot(mt):
    k = mt.group(1)
    if k in svgs:
        return f'<whiteboard type="svg">{svgs[k]}</whiteboard>'
    if k in mer:
        return f'<whiteboard type="mermaid">{mer[k]}</whiteboard>'
    return mt.group(0)


x = re.sub(r'<p>〔图位 (\w+)〕</p>', slot, x)
tm = re.match(r'\s*<title>(.*?)</title>', x)
if not tm:
    sys.exit('s00.xml 必须以 <title> 开头')
print('refs', len(order), 'unused', unused, 'svg', len(svgs), 'mermaid', len(mer))
if mer:
    print(f'MERMAID {sorted(mer)}：草图样式不合规范，发布后用 wb_style.py put 重画成 SVG')
emit(num, tm.group(1), x.strip(), len(order), w_only_doc)
