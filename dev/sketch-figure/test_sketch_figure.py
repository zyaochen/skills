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

    def test_svg_text_overlap_detector_catches_collisions(self):
        bad_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="400" height="200" '
            'viewBox="0 0 400 200">'
            '<rect x="0" y="0" width="400" height="200" fill="#FCFBF7"/>'
            '<text x="100" y="80" font-size="14">Leader-East-1</text>'
            '<text x="115" y="82" font-size="14">Split-Brain-Pill</text>'
            "</svg>"
        )
        errs = eng.check_svg_text_overlaps(bad_svg)
        self.assertTrue(any("E-OVERLAP" in e for e in errs), f"expected E-OVERLAP, got {errs}")

    def test_spacetime_spec_fields_dashed_lost_between_and_top_callout(self):
        spec = {
            "type": "spacetime",
            "title": "验证 dashed/lost/between 与顶部气泡全部生效且无重叠",
            "nodes": [
                {"id": "a", "label": "Node A", "tone": "blue"},
                {"id": "b", "label": "Node B", "tone": "amber"},
                {"id": "c", "label": "Node C", "tone": "red"},
            ],
            "partitions": [
                {"t1": 3.0, "t2": 7.0, "between": ["b", "c"], "label": "B/C 网络分区"}
            ],
            "messages": [
                {"from": "a", "to": "b", "t1": 1.0, "t2": 2.5, "label": "虚线探测", "dashed": True},
                {"from": "b", "to": "c", "t1": 4.0, "t2": 6.0, "label": "丢弃心跳", "lost": True},
            ],
            "events": [
                {"node": "c", "t": 8.0, "t2": 11.5, "kind": "gc_pause", "label": "右侧长停顿"}
            ],
            "callouts": [
                {"node": "a", "t": 2.0, "text": "顶部提示气泡必须真实渲染出来", "side": "top", "tone": "blue"},
                {"node": "c", "t": 8.5, "text": "底部气泡同样按实际行数动态算高，不会撞到底注。", "side": "bottom", "tone": "amber"},
            ],
            "note": "验证顶部气泡、底部气泡与底注之间留白清晰。",
        }
        svg, errs = eng.render_spec(spec, "regress/spacetime.json")
        self.assertEqual(errs, [], f"unexpected errors: {errs}")
        self.assertIn("stroke-dasharray=", svg)
        self.assertIn("顶部提示气泡必须真实渲染出来", svg)
        self.assertIn("B/C 网络分区", svg)
        self.assertIn("丢弃心跳", svg)

    def test_quorum_ring_two_node_capsule_keys_and_no_overlap(self):
        spec = {
            "type": "quorum_ring",
            "mode": "ring",
            "width": 1120,
            "body_height": 470,
            "title": "两节点分组生成饱满胶囊，环上键与边标签避开节点无遮挡",
            "nodes": [
                {"id": "e1", "label": "Orch-East-1", "tag": "原Leader", "angle": 155, "r_scale": 0.95, "tone": "red", "icon": "crash"},
                {"id": "e2", "label": "Orch-East-2", "tag": "失联", "angle": 205, "r_scale": 0.95, "tone": "red", "icon": "server"},
                {"id": "c1", "label": "Orch-Cloud-1", "tag": "仲裁票", "angle": 90, "r_scale": 0.92, "tone": "amber"},
                {"id": "w1", "label": "Orch-West-1", "tag": "新Leader", "angle": 20, "r_scale": 0.95, "tone": "blue", "icon": "crown"},
                {"id": "w2", "label": "Orch-West-2", "tag": "投票", "angle": -35, "r_scale": 0.95, "tone": "blue"},
            ],
            "groups": [
                {"label": "失联少数派 (2/5)", "members": ["e1", "e2"], "tone": "red"},
                {"label": "新 Raft 多数派 (3/5)", "members": ["c1", "w1", "w2"], "tone": "blue"},
            ],
            "edges": [
                {"from": "e1", "to": "c1", "label": "100G 断联 43s", "tone": "red", "dashed": True, "curve": -25},
                {"from": "c1", "to": "w1", "label": "Raft Vote = 3/5", "tone": "blue", "curve": 20},
            ],
            "keys": [
                {"label": "k:order-42", "angle": -110, "target_node": "w2", "tone": "purple"},
            ],
            "side_notes": [
                {"title": "双平面错位", "text": "节点自动避让右侧便签区域，胶囊不会穿入便签。", "tone": "amber"}
            ],
        }
        svg, errs = eng.render_spec(spec, "regress/quorum.json")
        self.assertEqual(errs, [], f"unexpected errors: {errs}")
        self.assertIn("stroke-dasharray=", svg)
        self.assertIn("k:order-42", svg)
        self.assertIn("失联少数派 (2/5)", svg)

    def test_decision_tree_recommend_and_antipattern_kinds(self):
        spec = json.loads((EXAMPLES_DIR / "decision_tree.json").read_text(encoding="utf-8"))
        svg, errs = eng.render_spec(spec, "regress/dt.json")
        self.assertEqual(errs, [], f"unexpected errors: {errs}")
        # antipattern node renders with dashed stroke and recommend nodes get hachure pattern
        self.assertIn('stroke-dasharray="7 5"', svg)
        self.assertIn("pattern id=", svg)

    def test_log_tape_long_replica_label_and_cmd_stay_overlap_free(self):
        spec = {
            "type": "log_tape",
            "title": "长副本名与长槽位命令自动适配宽度与字号不重叠",
            "replicas": [
                {
                    "label": "Enactor-Primary-AZ-a",
                    "role": "Control Plane Writer",
                    "tone": "blue",
                    "icon": "crown",
                    "entries": [
                        {"idx": 1, "term": 1, "cmd": "旧计划 g100 覆盖 g112", "state": "conflict"},
                        {"idx": 2, "term": 2, "cmd": "无提交期 CAS 拦截", "state": "uncommitted"},
                        {"idx": 3, "term": 2, "cmd": "正常提交 v113", "state": "normal"},
                    ],
                }
            ],
        }
        svg, errs = eng.render_spec(spec, "regress/log_tape.json")
        self.assertEqual(errs, [], f"unexpected errors: {errs}")

    def test_state_machine_long_guard_wraps_cleanly(self):
        spec = json.loads((EXAMPLES_DIR / "state_machine.json").read_text(encoding="utf-8"))
        spec["guards"] = [
            "这条不变量特意写得很长，用来验证底部绿色约束盒会自动按画布宽度折行并扩展高度，绝不会戳破右边界或撞进底部灰色注释。"
        ]
        spec["note"] = "用于验证长约束折行后底注仍保持干净间距。"
        svg, errs = eng.render_spec(spec, "regress/sm_long_guard.json")
        self.assertEqual(errs, [], f"unexpected errors: {errs}")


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

            bad_svg = Path(td) / "overlap.svg"
            bad_svg.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" width="400" height="200" viewBox="0 0 400 200">'
                '<rect x="0" y="0" width="400" height="200" fill="#FCFBF7"/>'
                '<text x="80" y="90" font-size="14">Overlapping Label A</text>'
                '<text x="90" y="91" font-size="14">Overlapping Label B</text>'
                "</svg>",
                encoding="utf-8",
            )
            r_bad = self._run("lint", str(bad_svg))
            self.assertNotEqual(r_bad.returncode, 0)
            self.assertIn("E-OVERLAP", r_bad.stderr)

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
        # Frontmatter must not have top-level version (Agent Skills static lint)
        fm = re.search(r"^---\n(.*?)\n---", md, flags=re.DOTALL)
        self.assertIsNotNone(fm)
        fm_text = fm.group(1)
        self.assertIsNone(re.search(r"^version:", fm_text, flags=re.MULTILINE))
        self.assertIn('version: "0.2.0"', fm_text)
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
