"""Offline tests for the online-edit guard in skills/lark-series-builder/scripts/publish.py. Stdlib only.

    python3 -m unittest discover -s dev/lark-series-builder/tests -v
"""
import importlib
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, 'skills', 'lark-series-builder', 'scripts'))

publish = importlib.import_module('publish')

LIVE = '<title>示例</title>\n<h1>第 1 章 · 拷贝等待</h1>\n<p>先量等待再优化拷贝。</p>'


class OnlineEditGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def synced(self, xml):
        with open(os.path.join(self.d, 'live_synced.xml'), 'w', encoding='utf-8') as f:
            f.write(xml)

    def guard(self, cur, *argv):
        with mock.patch.object(sys, 'argv', ['publish.py', '01', *argv]):
            publish.guard_online_edits(cur, self.d, '01')

    def test_without_a_baseline_it_notes_and_continues(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.guard(LIVE)
        self.assertIn('NOTE no', out.getvalue())

    def test_unchanged_live_doc_passes_even_if_whitespace_differs(self):
        self.synced(LIVE)
        self.guard(LIVE.replace('\n', '\n  '))

    def test_online_edit_is_refused(self):
        self.synced(LIVE)
        with self.assertRaises(SystemExit) as cm:
            self.guard(LIVE.replace('先量等待', '作者在线改过：先量等待'))
        self.assertIn('edited online', str(cm.exception))

    def test_force_overwrites_online_edits(self):
        self.synced(LIVE)
        self.guard(LIVE + '<p>线上新增段落</p>', '--force')


if __name__ == '__main__':
    unittest.main()
