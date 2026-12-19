"""Offline tests for skills/lark-series-builder/scripts/dual_variant. Stdlib only.

    python3 -m unittest discover -s dev/lark-series-builder/tests -v
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SKILL = ROOT / 'skills' / 'lark-series-builder'
DUAL_SCRIPTS = SKILL / 'scripts' / 'dual_variant'
EXAMPLES = SKILL / 'assets' / 'profiles' / 'dual-variant' / 'examples'


def _clean_env(**overrides):
    env = {k: v for k, v in os.environ.items() if k not in ('SERIES_HOME', 'LLM_SERIES_HOME')}
    env.update(overrides)
    return env


class DualVariantPathsAndEnv(unittest.TestCase):
    def test_default_config_and_reference_paths_resolve(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = _clean_env(SERIES_HOME=tmp)
            code = (
                f"import json, os, sys; sys.path.insert(0, {str(DUAL_SCRIPTS)!r}); "
                "import _common, style_profile; "
                "print(json.dumps({"
                "'skill': _common.SKILL, "
                "'default': _common._DEFAULT, "
                "'default_exists': os.path.isfile(_common._DEFAULT), "
                "'base': style_profile.BASE, "
                "'base_exists': os.path.isfile(style_profile.BASE), "
                "'exc': style_profile.EXC, "
                "'exc_exists': os.path.isfile(style_profile.EXC), "
                "'home': _common.HOME"
                "}))"
            )
            r = subprocess.run([sys.executable, '-c', code], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            data = json.loads(r.stdout)
            self.assertEqual(Path(data['skill']).resolve(), SKILL.resolve())
            self.assertTrue(data['default'].endswith(os.path.join('assets', 'profiles', 'dual-variant', 'config.default.json')))
            self.assertTrue(data['default_exists'])
            self.assertTrue(data['base'].endswith(os.path.join('references', 'dual-variant', 'style_baseline.json')))
            self.assertTrue(data['base_exists'])
            self.assertTrue(data['exc'].endswith(os.path.join('references', 'dual-variant', 'style_exceptions.json')))
            self.assertTrue(data['exc_exists'])
            self.assertEqual(Path(data['home']).resolve(), Path(tmp).resolve())

    def test_series_home_and_llm_series_home_env_vars(self):
        with tempfile.TemporaryDirectory() as d_series, tempfile.TemporaryDirectory() as d_legacy:
            # SERIES_HOME works alone
            r1 = subprocess.run(
                [sys.executable, str(DUAL_SCRIPTS / '_common.py'), 'get', 'paths.home'],
                env=_clean_env(SERIES_HOME=d_series),
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(r1.returncode, 0, r1.stderr)
            self.assertEqual(Path(r1.stdout.strip()).resolve(), Path(d_series).resolve())

            # LLM_SERIES_HOME works as backward-compatible fallback
            r2 = subprocess.run(
                [sys.executable, str(DUAL_SCRIPTS / '_common.py'), 'get', 'paths.home'],
                env=_clean_env(LLM_SERIES_HOME=d_legacy),
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertEqual(Path(r2.stdout.strip()).resolve(), Path(d_legacy).resolve())

            # SERIES_HOME takes precedence when both are set
            r3 = subprocess.run(
                [sys.executable, str(DUAL_SCRIPTS / '_common.py'), 'get', 'paths.home'],
                env=_clean_env(SERIES_HOME=d_series, LLM_SERIES_HOME=d_legacy),
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(r3.returncode, 0, r3.stderr)
            self.assertEqual(Path(r3.stdout.strip()).resolve(), Path(d_series).resolve())

    def test_init_home_and_dual_variant_example_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = _clean_env(SERIES_HOME=tmp)
            r_init = subprocess.run(
                [sys.executable, str(DUAL_SCRIPTS / 'init_home.py')],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(r_init.returncode, 0, r_init.stdout + r_init.stderr)
            self.assertTrue((Path(tmp) / 'registry.json').is_file())

            r_gen = subprocess.run(
                [sys.executable, str(EXAMPLES / 'gen_example.py')],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(r_gen.returncode, 0, r_gen.stdout + r_gen.stderr)
            w_xml = (Path(tmp) / 'work' / 'w_69.xml').read_text(encoding='utf-8')
            p_xml = (Path(tmp) / 'work' / 'p_69.xml').read_text(encoding='utf-8')
            self.assertIn('只给内部读者看', w_xml)
            self.assertNotIn('只给内部读者看', p_xml)

    def test_wb_style_finds_sibling_lark_figure(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = _clean_env(SERIES_HOME=tmp)
            svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 600"><text x="40" y="60" font-size="24" fill="#1F2329">ok</text></svg>'
            code = (
                f"import sys; sys.path.insert(0, {str(DUAL_SCRIPTS)!r}); "
                f"import wb_style; res = wb_style.render_lint({svg!r}); "
                "assert res is not None, 'sibling lark-figure not found'; print(len(res))"
            )
            r = subprocess.run([sys.executable, '-c', code], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_lint_hardcode_passes(self):
        r = subprocess.run(
            [sys.executable, str(DUAL_SCRIPTS / 'lint_hardcode.py')],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('hardcode 0', r.stdout)


if __name__ == '__main__':
    unittest.main()
