"""起一篇分段草稿的骨架：python3 new_draft.py NUM '主题：副标题' --layer 层级 [--chapters N]
章数默认 config template.default_chapters，骨架文案、callout 配色和 emoji 取 config template / palette。
在 $LLM_SERIES_HOME/work/drafts/NUM/ 下生成 facts.md、refs.py、s00.xml、s01..sNN.xml、charts.md。
目录已存在时退出，不覆盖。编号必须等于 registry.json 的 next_number（并入不占编号，不用这个脚本）。
骨架里的 TODO 全部替换掉之后再跑 build_draft.py。旧流水线的 mk_one.py 对应这一步。
"""
import argparse, os, sys
from _common import WORK, PREFIX, TPL, registry, role, title_re, title_of, callout_attrs

ap = argparse.ArgumentParser()
ap.add_argument('num')
ap.add_argument('topic', help='主题：副标题')
ap.add_argument('--layer', required=True)
ap.add_argument('--chapters', type=int, default=TPL['default_chapters'], help='默认取 config template.default_chapters')
a = ap.parse_args()
R = registry()
n = int(a.num)
if n != R['next_number']:
    sys.exit(f'新编号应为 next_number={R["next_number"]}')
if a.layer not in R['layers']:
    sys.exit(f'--layer 取 {list(R["layers"])}')
title = title_of(n, a.layer, a.topic)
if not title_re(R).match(title):
    sys.exit(f'标题格式应为 {PREFIX}-编号｜层级｜主题：副标题，现在是 {title}')
HUB = int(role(R, 'hub'))
CO = callout_attrs()
E, LB = TPL['emoji'], TPL['labels']
d = os.path.join(WORK, 'drafts', f'{n:02d}')
if os.path.exists(d):
    sys.exit(f'{d} 已存在，不覆盖')
os.makedirs(d)

files = {
    'facts.md': f'''# {a.topic} — facts.md

调研日期：TODO。状态：VERIFIED 读过一手来源；PARTIAL 只读到摘要或二手转述；UNVERIFIED 不进正文。
格式见 references/dual-variant/research_brief.md。

## 0. 系列已有覆盖（不要重复）
- TODO：在 work/fa 里按关键词查，写清篇号和章节号

## 1. TODO
### 1.1 TODO
- 机构 / 作者：
- 日期：
- URL：
- 要点：
- 状态：

## 9. 建议大纲

## 10. 图表建议

## UNVERIFIED 清单
''',
    'refs.py': '''# REFS = {key: (label, url)}；label 写成“作者. 标题. 出处 (年份)”。只收 facts.md 里核实过的来源。
REFS = {
}
''',
    's00.xml': f'''<title>{title}</title>
<callout {CO} emoji="{E['open']}"><p><b>{TPL['open_head']}</b>：TODO 背景和读者会遇到的一串问题</p><p>使用方式：TODO 哪类读者先读哪几章。文中版本、价格和基准分数核对于 TODO 年 TODO 月 TODO 日。</p></callout>
<h1>{TPL['guide_title']}</h1>
<ul><li><b>TODO 结论一</b>。TODO 依据{{{{key}}}}</li><li><b>TODO 结论二</b>。TODO 依据</li><li><b>TODO 结论三</b>。TODO 依据</li><li><b>TODO 结论四</b>。TODO 依据</li><li><b>TODO 结论五</b>。TODO 依据</li></ul>
<p>〔图位 K1〕</p>
<p>{TPL['split_pointer']}：TODO 先在总览里找相邻篇目（{{{{C{HUB:02d}}}}} 只是占位，换成实际篇号），写成“TODO 见 {{{{C+篇号}}}} 第 X 章”。</p>
''',
    'charts.md': f'# 图表说明（{title}）\n\n每个图位一节，标题写成“## 〔图位 K1〕标题”，带 ```mermaid 代码块的编译时直接换成画板。规范见 references/dual-variant/chart_brief.md。\n',
}
for i in range(1, a.chapters + 1):
    last = i == a.chapters
    files[f's{i:02d}.xml'] = (
        f'<h1>{TPL["chapter_h1"].format(n=i)}{TPL["last_chapter_title"] if last else "TODO 判断句"}</h1>\n'
        '<p>TODO 本章论点，一两句。</p>\n'
        f'<p>{TPL["read_more"]}{{{{C{HUB:02d}}}}} 第 X 章（TODO 换成实际篇号，写看什么）。</p>\n'
        f'<h2>{i}.1 TODO</h2>\n<p>TODO</p>\n<h2>{i}.2 TODO</h2>\n<p>TODO</p>\n<h2>{i}.3 TODO</h2>\n<p>TODO</p>\n' +
        (f'<callout {CO} emoji="{E["checklist"]}"><p><b>{LB["checklist"]}</b></p>'
         '<ul><li>TODO</li></ul></callout>\n{{REFLIST}}\n' if last else
         f'<callout {CO} emoji="{E["pitfall"]}"><p><b>{LB["pitfall"]}</b>：TODO</p></callout>\n'))
for k, v in files.items():
    open(os.path.join(d, k), 'w', encoding='utf-8').write(v)
print('骨架已建', d, sorted(files))
print('下一步：写 facts.md，再写 refs.py 和 s*.xml，然后 python3 build_draft.py', d, n)
