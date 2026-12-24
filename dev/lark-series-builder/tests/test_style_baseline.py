"""Offline tests for skills/lark-series-builder/scripts/style_baseline.py and its lint_doc hook. Stdlib only.

    python3 -m unittest discover -s dev/lark-series-builder/tests -v
"""
import copy
import importlib
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPTS = os.path.join(ROOT, 'skills', 'lark-series-builder', 'scripts')
sys.path.insert(0, SCRIPTS)

_series = importlib.import_module('_series')
style_baseline = importlib.import_module('style_baseline')
lint = importlib.import_module('lint_doc').lint

SENTENCES = [
    '拷贝和计算如果串行执行，GPU 会在每一步开头空等主机把数据送过来',
    '锁页内存让驱动可以直接发起 DMA，省掉一次中转缓冲的复制',
    '这一章先用一个最小例子量出等待时间，再看它在整步里占多大比例',
    '测量时要固定批大小和输入形状，否则两次结果之间没有可比性',
    '如果等待占比低于百分之五，继续优化拷贝带来的收益就很有限',
    '真正的瓶颈常常藏在数据加载线程里，而线程数又受限于主机核数',
    '把拷贝放进独立的流之后，下一批数据可以在当前批计算时提前到达',
    '复测时同样记录每一步的耗时分布，只看平均值会掩盖长尾',
]
FRAGMENTS = ['锁页内存', '异步拷贝', '多流并行', '预取', '批大小固定', '看长尾', '线程数', '复测']


def prose_doc(title, shift=0, chapters=4):
    out = [f'<title>{title}</title>', '<h1>导读 · 先给结论</h1><ul><li><b>先量等待再优化拷贝。</b></li></ul>']
    for c in range(1, chapters + 1):
        out.append(f'<h1>第 {c} 章 · 拷贝等待的来源与测量</h1>')
        for h in range(2):
            out.append(f'<h2>测量方法与读数 {h + 1}</h2>')
            for p in range(3):
                k = shift + c * 3 + h * 2 + p
                sents = [SENTENCES[(k + i) % len(SENTENCES)] for i in range(3)]
                out.append('<p>' + '。'.join(sents) + '。</p>')
        out.append('<whiteboard type="svg"><svg/></whiteboard>')
    out.append('<h1>参考文献</h1><p>[1] ref</p>')
    return ''.join(out)


def bullet_doc(title, chapters=4):
    out = [f'<title>{title}</title>', '<h1>导读 · 先给结论</h1><ul><li><b>先量等待再优化拷贝。</b></li></ul>']
    for c in range(1, chapters + 1):
        out.append(f'<h1>第 {c} 章 · 要点</h1><h2>清单</h2><ul>')
        for i in range(24):
            out.append(f'<li>{FRAGMENTS[(c + i) % len(FRAGMENTS)]}：要做</li>')
        out.append('</ul>')
    out.append('<h1>参考文献</h1><p>[1] ref</p>')
    return ''.join(out)


def put(path, text):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


SPEC = {
    'name': '测试系列',
    'hub': {'num': '00', 'token': 'HUB', 'title': 'T-00', 'focus': 'x', 'scope': 'x'},
    'docs': [{'num': n, 'token': f'TOK{n}', 'title': f'T-{n}', 'focus': 'x', 'scope': 'x'}
             for n in ('01', '02', '03', '04', '05')],
}


class SeriesCase(unittest.TestCase):
    exemplars = ('01', '02')

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        spec = copy.deepcopy(SPEC)
        if self.exemplars is not None:
            spec['style'] = {'exemplars': list(self.exemplars)}
        os.makedirs(os.path.join(self.root, 'spec'))
        put(os.path.join(self.root, 'spec', 'series.json'), json.dumps(spec, ensure_ascii=False))
        docs = {'01': prose_doc('T-01', 0), '02': prose_doc('T-02', 3), '03': prose_doc('T-03', 5),
                '04': bullet_doc('T-04'), '00': bullet_doc('T-00')}
        for n, xml in docs.items():
            d = os.path.join(self.root, 'drafts', n)
            os.makedirs(d)
            put(os.path.join(d, 'doc.xml'), xml)
        self.env = {**os.environ, 'SERIES_ROOT': self.root}
        os.environ['SERIES_ROOT'] = self.root
        self.cfg = _series.load()

    def tearDown(self):
        os.environ.pop('SERIES_ROOT', None)
        self.tmp.cleanup()

    def cli(self, *args):
        return subprocess.run([sys.executable, os.path.join(SCRIPTS, 'style_baseline.py'), *args],
                              env=self.env, capture_output=True, text=True, check=False)

    def doc(self, n):
        with open(os.path.join(self.root, 'drafts', n, 'doc.xml'), encoding='utf-8') as f:
            return f.read()


class WithExemplars(SeriesCase):
    def test_same_style_passes(self):
        r = self.cli('03')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('STYLE-BASELINE 03: OK', r.stdout)

    def test_bullet_dump_is_red(self):
        r = self.cli('04')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('STYLE-BASELINE 04: RED', r.stdout)
        self.assertRegex(r.stdout, r'RED +list_share=')

    def test_path_argument_with_num(self):
        p = os.path.join(self.root, 'drafts', '04', 'doc.xml')
        r = self.cli(p, '--num', '04')
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_target_is_not_its_own_baseline(self):
        status, red, drift, _ = style_baseline.check(self.cfg, '01', self.doc('01'))
        self.assertEqual(style_baseline.exemplar_nums(self.cfg, '01'), ['02'])
        self.assertEqual(status, 'ok', (red, drift))

    def test_hub_is_skipped(self):
        status, red, _, _ = style_baseline.check(self.cfg, '00', self.doc('00'))
        self.assertEqual((status, red), ('skip', []))

    def test_missing_exemplar_source_is_noted(self):
        status, _, _, notes = style_baseline.check(self.cfg, '03', self.doc('03'), override=['05'])
        self.assertEqual(status, 'skip')
        self.assertTrue(any('exemplar 05' in s for s in notes), notes)

    def test_lint_reports_red_as_warn_by_default(self):
        E, W, _ = lint(self.cfg, '04', self.doc('04'))
        self.assertFalse([e for e in E if 'style baseline' in e], E)
        self.assertTrue(any(w.startswith('style baseline RED') for w in W), W)
        E, W, _ = lint(self.cfg, '03', self.doc('03'))
        self.assertFalse([x for x in E + W if 'style baseline' in x], E + W)

    def test_lint_reports_red_as_error_when_strict_style(self):
        strict_cfg = copy.deepcopy(self.cfg)
        strict_cfg['style']['strict_style'] = True
        E, _, _ = lint(strict_cfg, '04', self.doc('04'))
        self.assertTrue(any(e.startswith('style baseline RED') for e in E), E)

    def test_profile_reads_voice(self):
        p = style_baseline.profile(self.cfg, self.doc('01'))
        b = style_baseline.profile(self.cfg, self.doc('04'))
        self.assertLess(p['list_share'], 0.1)
        self.assertGreater(b['list_share'], 0.8)
        self.assertGreater(p['sent_mean'], 2 * b['sent_mean'])
        self.assertEqual(p['chapters'], 4)


class WithoutExemplars(SeriesCase):
    exemplars = None

    def test_cli_skips(self):
        r = self.cli('04')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('STYLE-BASELINE 04: SKIP', r.stdout)

    def test_lint_unchanged(self):
        E, W, _ = lint(self.cfg, '04', self.doc('04'))
        self.assertFalse([x for x in E + W if 'style baseline' in x], E + W)

    def test_cli_override_still_works(self):
        r = self.cli('04', '--exemplars', '01,02')
        self.assertEqual(r.returncode, 1, r.stdout)


if __name__ == '__main__':
    unittest.main()
