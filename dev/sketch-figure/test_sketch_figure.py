"""Unit and contract tests for skills/sketch-figure."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO_ROOT / "skills" / "sketch-figure"
SCRIPTS_DIR = SKILL_DIR / "scripts"
EXAMPLES_DIR = SKILL_DIR / "examples"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import sketch
import sketch_svg as eng


class TestSketchFigureEngine(unittest.TestCase):
    def test_all_seven_examples_render_clean_and_deterministic(self):
        self.assertEqual(len(eng.RENDERERS), 7)
        for kind in sorted(eng.RENDERERS):
            ex_path = EXAMPLES_DIR / f"{kind}.json"
            self.assertTrue(ex_path.is_file(), f"missing example for {kind}")
            spec = json.loads(ex_path.read_text(encoding="utf-8"))
            self.assertEqual(spec["type"], kind)
            svg1, errs1 = eng.render_spec(spec, f"examples/{kind}.json")
            svg2, errs2 = eng.render_spec(spec, f"examples/{kind}.json")
            self.assertEqual(errs1, [], f"{kind} lint errors: {errs1}")
            self.assertEqual(errs2, [])
            self.assertEqual(svg1, svg2, f"{kind} is not byte-deterministic")
            self.assertIn("viewBox=", svg1)
            self.assertIn('fill="#FCFBF7"', svg1)
            self.assertNotIn("<foreignObject", svg1)
            self.assertNotIn("<script", svg1)

    def test_custom_badge_and_guards_title(self):
        spec = json.loads((EXAMPLES_DIR / "state_machine.json").read_text(encoding="utf-8"))
        spec["badge"] = "自定义角标"
        spec["guards_title"] = "业务硬边界"
        svg, errs = eng.render_spec(spec, "custom/sm.json")
        self.assertEqual(errs, [])
        self.assertIn("自定义角标", svg)
        self.assertIn("业务硬边界", svg)

        # Empty badge hides the pill cleanly
        spec["badge"] = ""
        svg_no_badge, errs2 = eng.render_spec(spec, "custom/sm2.json")
        self.assertEqual(errs2, [])
        self.assertNotIn("状态机涂鸦", svg_no_badge)

    def test_cjk_wrap_avoids_leading_punctuation(self):
        lines = eng.wrap_text("分布式系统在网络分区下，必须做出明确取舍。", 150, 14)
        for ln in lines[1:]:
            self.assertNotIn(ln[0], eng.NO_LINE_START)

    def test_svg_safety_gate_rejects_unsafe_svg(self):
        errs = eng.check_svg_safety("<svg><foreignObject/><script/></svg>")
        self.assertTrue(any("E-VIEWBOX" in e for e in errs))
        self.assertTrue(any("E-BG" in e for e in errs))
        self.assertTrue(any("E-UNSAFE" in e for e in errs))


class TestSketchFigureCLI(unittest.TestCase):
    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "sketch.py"), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_types_and_example_commands(self):
        r = self._run("types")
        self.assertEqual(r.returncode, 0, r.stderr)
        for kind in eng.RENDERERS:
            self.assertIn(kind, r.stdout)

        r_json = self._run("example", "quorum_ring")
        self.assertEqual(r_json.returncode, 0, r_json.stderr)
        parsed = json.loads(r_json.stdout)
        self.assertEqual(parsed["type"], "quorum_ring")

        r_fields = self._run("example", "quorum_ring", "--fields")
        self.assertEqual(r_fields.returncode, 0, r_fields.stderr)
        self.assertIn("groups[]", r_fields.stdout)

    def test_build_and_lint_single_file(self):
        with tempfile.TemporaryDirectory() as td:
            out_svg = Path(td) / "demo.svg"
            r = self._run("build", str(EXAMPLES_DIR / "evolution_chain.json"), "-o", str(out_svg))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(out_svg.is_file())

            r_lint = self._run("lint", str(out_svg))
            self.assertEqual(r_lint.returncode, 0, r_lint.stderr)

    def test_batch_nested_and_check_detects_drift(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fig_dir = root / "figures" / "01-demo"
            out_dir = root / "assets"
            fig_dir.mkdir(parents=True)
            (fig_dir / "01.json").write_text(
                (EXAMPLES_DIR / "log_tape.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            r1 = self._run("batch", "--figures", str(root / "figures"), "--out", str(out_dir))
            self.assertEqual(r1.returncode, 0, r1.stderr)
            built_svg = out_dir / "01-demo" / "fig-01.svg"
            self.assertTrue(built_svg.is_file())

            r2 = self._run(
                "batch", "--figures", str(root / "figures"), "--out", str(out_dir), "--check"
            )
            self.assertEqual(r2.returncode, 0, r2.stderr)

            # Mutate SVG and verify --check catches drift
            built_svg.write_text(built_svg.read_text(encoding="utf-8") + "<!-- drift -->", encoding="utf-8")
            r3 = self._run(
                "batch", "--figures", str(root / "figures"), "--out", str(out_dir), "--check"
            )
            self.assertNotEqual(r3.returncode, 0)
            self.assertIn("STALE", r3.stderr)


class TestSkillContract(unittest.TestCase):
    def test_skill_md_frontmatter_size_and_script_references(self):
        md = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        lines = md.splitlines()
        self.assertLessEqual(len(lines), 100, "SKILL.md should stay concise (<= 100 lines)")
        # Frontmatter must not have top-level version (agentbuddy platform lint)
        fm = re.search(r"^---\n(.*?)\n---", md, flags=re.DOTALL)
        self.assertIsNotNone(fm)
        fm_text = fm.group(1)
        self.assertIsNone(re.search(r"^version:", fm_text, flags=re.MULTILINE))
        self.assertIn('version: "0.1.0"', fm_text)
        # Every script in scripts/ must be referenced in SKILL.md
        for py in sorted(SCRIPTS_DIR.glob("*.py")):
            self.assertIn(f"scripts/{py.name}", md, f"{py.name} not referenced in SKILL.md")

    def test_long_references_have_toc(self):
        for ref in sorted((SKILL_DIR / "references").glob("*.md")):
            txt = ref.read_text(encoding="utf-8")
            if len(txt.splitlines()) > 100:
                self.assertIn("## 目录", txt, f"{ref.name} (>100 lines) missing TOC")
                self.assertIn("](#", txt, f"{ref.name} missing anchor links in TOC")

    def test_type_info_matches_renderers(self):
        self.assertEqual(set(sketch.TYPE_INFO.keys()), set(eng.RENDERERS.keys()))


if __name__ == "__main__":
    unittest.main()
