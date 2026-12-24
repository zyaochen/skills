#!/usr/bin/env python3
"""editorial-figure CLI: content spec (JSON) -> house-style SVG -> lint gate -> local PNG preview.

Platform-agnostic: produces clean, deterministic pure SVGs for Markdown, GitHub README,
MkDocs, blogs, slides, and (via lark-doc-publish) Feishu whiteboards.

  figure.py types                          # chart types and when to use each
  figure.py example flow > k1.json         # a complete, valid spec to start from
  figure.py build k1.json [-o DIR]         # compile + lint + render; writes DIR/k1.svg, k1.png, k1.report.json
  figure.py lint my.svg [--render]         # gate a hand-written SVG (same rules)
  figure.py lint my.svg --profile render   # rendering-safety rules only, for SVG with its own house style

Exit codes: 0 ok, 1 spec/lint errors (read the messages, fix the spec, rerun), 2 tool/environment failure.
Python 3.8+, stdlib only. Theme: assets/theme.json (override with --theme).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lfig import canvas, render
from lfig.charts import CHARTS
from lfig.compose import SpecError, build
from lfig.lint import PROFILES, lint, summarize


def _print(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=1))


def cmd_types(a):
    for name, m in CHARTS.items():
        print(f'{name:11} {m.DOC["summary"]}')
    print('\nCommon fields (all types): title (one-sentence takeaway; optional when chrome="minimal"), subtitle (how to read it), '
          'source (where facts came from), callout {text, label?, tone?}, legend [{label, tone, style?}], '
          'aspect (narrow|normal|wide), density (compact|normal|airy), chrome (full|minimal), title_align (left|center), frameless')
    print('Tones: ' + ', '.join(f'{k}={v}' for k, v in canvas.T['tones'].items()))
    print('Themes (--theme): ' + ', '.join(canvas.list_themes()))


def cmd_example(a):
    m = CHARTS.get(a.type)
    if not m:
        sys.exit(f'unknown type {a.type!r}; one of {", ".join(CHARTS)}')
    if a.fields:
        _print(m.DOC['fields'])
    else:
        _print(m.DOC['example'])


def _gate(svg_path, do_render, report, profile='full'):
    """Lint, then (optionally) render a local PNG preview. Mutates and returns report."""
    with open(svg_path, encoding='utf-8') as f:
        report['lint'] = summarize(lint(f.read(), profile))
    if do_render:
        try:
            png = svg_path[:-4] + '.png'
            render.render_png(svg_path, png)
            report['png'] = png
        except render.ToolError as e:
            report['tool_error'] = str(e)
    report['ok'] = report['lint']['ok']
    return report


def _finish(report, path):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    _print(report)
    if not report['ok']:
        return 1
    return 2 if report.get('tool_error') else 0


def cmd_build(a):
    with open(a.spec, encoding='utf-8') as f:
        try:
            spec = json.load(f)
        except ValueError as e:
            _print({'ok': False, 'stage': 'json', 'errors': [f'{a.spec} is not valid JSON: {e}']})
            return 1
    stem = os.path.splitext(os.path.basename(a.spec))[0]
    out = a.out or os.path.dirname(os.path.abspath(a.spec))
    os.makedirs(out, exist_ok=True)
    try:
        svg, notes = build(spec)
    except SpecError as e:
        _print({'ok': False, 'stage': 'spec', 'errors': e.errors})
        return 1
    svg_path = os.path.join(out, stem + '.svg')
    with open(svg_path, 'w', encoding='utf-8') as f:
        f.write(svg)
    report = {'svg': svg_path, 'notes': notes}
    return _finish(_gate(svg_path, not a.no_render, report), os.path.join(out, stem + '.report.json'))


def cmd_lint(a):
    report = {'svg': os.path.abspath(a.svg), 'profile': a.profile}
    return _finish(_gate(a.svg, a.render, report, a.profile), os.path.splitext(a.svg)[0] + '.report.json')


def main(argv=None):
    p = argparse.ArgumentParser(prog='figure.py', description=__doc__.splitlines()[0])
    p.add_argument('--theme', default=None,
                   help='theme name from assets/themes/ (default, editorial, ink) or path to a JSON file')
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('types')
    s.set_defaults(fn=cmd_types)
    s = sub.add_parser('example')
    s.add_argument('type')
    s.add_argument('--fields', action='store_true')
    s.set_defaults(fn=cmd_example)
    s = sub.add_parser('build')
    s.add_argument('spec')
    s.add_argument('-o', '--out')
    s.add_argument('--no-render', action='store_true', help='skip PNG preview render')
    s.set_defaults(fn=cmd_build)
    s = sub.add_parser('lint')
    s.add_argument('svg')
    s.add_argument('--render', action='store_true')
    s.add_argument('--profile', choices=PROFILES, default='full',
                   help='full = house style + render safety; render = render safety only (for custom-palette SVG)')
    s.set_defaults(fn=cmd_lint)
    a = p.parse_args(argv)
    if a.theme:
        try:
            canvas.load_theme(a.theme)
        except (FileNotFoundError, ValueError) as e:
            _print({'ok': False, 'stage': 'theme', 'error': str(e)})
            return 1
    try:
        return a.fn(a) or 0
    except render.ToolError as e:
        _print({'ok': False, 'stage': 'tool', 'error': str(e)})
        return 2


if __name__ == '__main__':
    sys.exit(main())
