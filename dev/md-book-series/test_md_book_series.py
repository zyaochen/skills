from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL = REPO_ROOT / "skills" / "md-book-series"
sys.path.insert(0, str(SKILL / "scripts"))
import apply_findings
import init_book
import spawn
import sync_tools

MAINLINE_ROWS = """- `01-first-topic.md` → `# DEMO-01｜基础｜第一篇：副题`
- `02-second-topic.md` → `# DEMO-02｜进阶｜第二篇：副题`
"""


def quiet(fn, *args):
    out = io.StringIO()
    with redirect_stdout(out):
        rc = fn(*args)
    return rc, out.getvalue()


class BookTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / "sre-demo"
        self.spec = self.root / "spec"
        args = [str(self.repo), "--spec", str(self.spec), "--prefix", "DEMO", "--title", "SRE-Demo"]
        args += ["--stages", "基础,进阶", "--github-user", "someone", "--author", "A B"]
        quiet(init_book.main, args)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def fill_mainline(self, rows=MAINLINE_ROWS):
        p = self.spec / "MAINLINE.md"
        p.write_text(p.read_text(encoding="utf-8") + "\n" + rows, encoding="utf-8")
        (self.spec / "CHAPTERS.md").write_text("## 01 第一篇\n- 讲机制 A\n\n## 02 第二篇\n- 讲机制 B\n")


class InitBookTest(BookTestCase):
    def test_scaffold_layout_and_placeholders(self) -> None:
        cfg = json.loads((self.repo / "book.json").read_text(encoding="utf-8"))
        self.assertEqual((cfg["prefix"], cfg["stages"], cfg["repo"]), ("DEMO", ["基础", "进阶"], "sre-demo"))
        for rel in (".github/workflows/check.yml", ".gitignore", "tools/check_book.py", "docs-site/hooks.py"):
            self.assertTrue((self.repo / rel).is_file(), rel)
        self.assertFalse((self.repo / "github").exists())
        mk = (self.repo / "mkdocs.yml").read_text(encoding="utf-8")
        self.assertIn("site_url: https://someone.github.io/sre-demo/", mk)
        self.assertIn("    进阶: 进阶\n    索引: 索引", mk)
        brief = (self.spec / "WRITER_BRIEF.md").read_text(encoding="utf-8")
        self.assertIn("不少于 16 条参考文献", brief)
        self.assertIn("24,000–38,000", brief)
        for p in list(self.spec.glob("*.md")) + [
            self.repo / "mkdocs.yml",
            self.repo / "README.md",
            self.repo / "LICENSE",
        ]:
            self.assertNotIn("{{", p.read_text(encoding="utf-8"), p)
        self.assertTrue((self.repo / "tools" / "check_book.py").stat().st_mode & 0o100)

    def test_rerun_keeps_existing_files(self) -> None:
        (self.repo / "README.md").write_text("mine\n")
        rc, out = quiet(init_book.main, [str(self.repo), "--spec", str(self.spec)])
        self.assertEqual(rc, 0)
        self.assertEqual((self.repo / "README.md").read_text(), "mine\n")
        self.assertNotIn("create", out)

    def test_render_refuses_unfilled_placeholder(self) -> None:
        with self.assertRaises(KeyError):
            init_book.render("{{title}} {{nope}}", {"title": "x"})

    def test_stubs_from_mainline_and_bad_stage(self) -> None:
        self.fill_mainline(MAINLINE_ROWS + "- `03-bad.md` → `# DEMO-03｜别的｜坏阶段`\n")
        rc, out = quiet(init_book.main, [str(self.repo), "--spec", str(self.spec), "--stubs"])
        self.assertEqual(rc, 1)
        self.assertIn("bad    03-bad.md", out)
        self.assertEqual(
            (self.repo / "book" / "README.md").read_text(encoding="utf-8").strip(),
            "# DEMO-00｜索引｜SRE-Demo：地图、篇目与阅读路径",
        )
        self.assertTrue((self.repo / "book" / "02-second-topic.md").is_file())
        self.assertFalse((self.repo / "book" / "01-example-slug.md").exists())

    def test_scaffolded_repo_runs_its_own_tests_and_gate(self) -> None:
        self.fill_mainline()
        quiet(init_book.main, [str(self.repo), "--spec", str(self.spec), "--stubs"])
        unit = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tools"],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(unit.returncode, 0, unit.stderr[-500:])
        gate = subprocess.run(
            [sys.executable, "tools/check_book.py", "--all"], cwd=self.repo, capture_output=True, text=True, check=False
        )
        self.assertEqual(gate.returncode, 1)
        self.assertIn("OK   book/README.md", gate.stdout)
        self.assertIn("need at least 20000", gate.stdout)


class SyncToolsTest(BookTestCase):
    def test_fresh_repo_matches_template(self) -> None:
        rc, out = quiet(sync_tools.main, [str(self.repo)])
        self.assertEqual(rc, 0)
        self.assertNotIn("differs", out)

    def test_differs_then_yes_restores(self) -> None:
        p = self.repo / "tools" / "build_figures.py"
        p.write_text(p.read_text() + "# local\n")
        (self.repo / "docs-site" / "hooks.py").unlink()
        rc, out = quiet(sync_tools.main, [str(self.repo)])
        self.assertEqual(rc, 1)
        self.assertIn("differs (+0 -1)    tools/build_figures.py", out)
        self.assertIn("missing", out)
        rc, _ = quiet(sync_tools.main, [str(self.repo), "--yes"])
        self.assertEqual(rc, 0)
        self.assertEqual(quiet(sync_tools.main, [str(self.repo)])[0], 0)
        self.assertTrue(p.stat().st_mode & 0o100)

    def test_without_book_json_check_book_is_legacy_and_untouched(self) -> None:
        (self.repo / "book.json").unlink()
        cb = self.repo / "tools" / "check_book.py"
        cb.write_text("# old inline constants\n")
        _, out = quiet(sync_tools.main, [str(self.repo), "--yes"])
        self.assertIn("legacy             tools/check_book.py", out)
        self.assertEqual(cb.read_text(), "# old inline constants\n")


LEGACY = """import re
STAGES = {"地基", "韧性", "索引"}
MIN_CHARS, MAX_CHARS = 25000, 45000
MIN_FIGS, MIN_REFS, MIN_RUNBOOK_ITEMS = 8, 20, 5
HEADING = re.compile(r"^# SRE-(\\d{2})｜([^｜]+)｜(.+)$")
print("OK   book/README.md")
"""


class LegacyMigrationTest(BookTestCase):
    def make_legacy(self, body=LEGACY):
        (self.repo / "book.json").unlink()
        (self.repo / "tools" / "check_book.py").write_text(body, encoding="utf-8")

    def test_init_config_reads_constants_and_mkdocs(self) -> None:
        self.make_legacy()
        rc, _ = quiet(sync_tools.main, [str(self.repo), "--init-config"])
        self.assertEqual(rc, 0)
        cfg = json.loads((self.repo / "book.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["prefix"], "SRE")
        self.assertEqual(cfg["stages"], ["地基", "韧性"])
        self.assertEqual(
            (cfg["min_chars"], cfg["max_chars"], cfg["min_refs"], cfg["min_runbook_items"]), (25000, 45000, 20, 5)
        )
        self.assertNotIn("max_inline_bold", cfg)
        self.assertEqual((cfg["title"], cfg["github_user"], cfg["repo"]), ("SRE-Demo", "someone", "sre-demo"))
        with self.assertRaises(SystemExit):
            sync_tools.main([str(self.repo), "--init-config"])

    def test_yes_reports_changed_check_output(self) -> None:
        self.make_legacy()
        quiet(sync_tools.main, [str(self.repo), "--init-config"])
        rc, out = quiet(sync_tools.main, [str(self.repo), "--yes"])
        self.assertEqual(rc, 1)
        self.assertIn("check_book.py --all output changed", out)

    def test_yes_with_same_verdicts_passes(self) -> None:
        template = (SKILL / "assets" / "repo" / "tools" / "check_book.py").read_text(encoding="utf-8")
        self.make_legacy(template + "\n# legacy copy\n")
        (self.repo / "book.json").write_text(
            json.dumps({"prefix": "DEMO", "stages": ["基础", "进阶"]}), encoding="utf-8"
        )
        rc, out = quiet(sync_tools.main, [str(self.repo), "--yes"])
        self.assertIn("check_book.py --all output unchanged", out)
        self.assertEqual(rc, 0)


class SpawnTest(BookTestCase):
    def test_prompts_carry_title_paths_and_direction(self) -> None:
        self.fill_mainline()
        text = spawn.prompt("write", self.spec, self.repo, "02")
        self.assertIn("《SRE-Demo》的写手，只写一篇：DEMO-02", text)
        self.assertIn("`# DEMO-02｜进阶｜第二篇：副题`", text)
        self.assertIn("讲机制 B", text)
        self.assertNotIn("讲机制 A", text)
        self.assertIn(f"<SERIES> = {self.root}", text)
        self.assertIn("findings/NN.json", spawn.prompt("audit", self.spec, self.repo, "01"))

    def test_dry_start_prints_command_without_launching(self) -> None:
        self.fill_mainline()
        rc, out = quiet(
            spawn.main,
            ["start", "write", "01", "--spec", str(self.spec), "--repo", str(self.repo), "--model", "m", "--dry"],
        )
        self.assertEqual(rc, 0)
        self.assertIn("claude -p <prompt> --model m", out)
        self.assertFalse((self.spec / "logs").exists())

    def test_unknown_chapter_exits(self) -> None:
        self.fill_mainline()
        with self.assertRaises(SystemExit):
            spawn.chapter_info(self.spec, "09")


class ApplyFindingsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        (self.repo / "book").mkdir()
        self.doc = self.repo / "book" / "01-a.md"
        self.doc.write_text("延迟 120 ms[[1]](https://a.example)。重复句。重复句。总是这样。\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_findings(self, items, *extra):
        f = self.repo / "01.json"
        f.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
        return quiet(apply_findings.main, [str(self.repo), str(f), *extra])

    def finding(self, old, new, kind="overclaim"):
        return {
            "file": "book/01-a.md",
            "kind": kind,
            "severity": "low",
            "old": old,
            "new": new,
            "why": "w",
            "evidence": "e",
        }

    def test_guards_and_apply(self) -> None:
        items = [
            self.finding("总是这样", "多数情况下这样"),
            self.finding("重复句", "x"),
            self.finding("延迟 120 ms", "延迟很高"),
            self.finding("120 ms[[1]](https://a.example)", "120 ms", kind="case"),
            self.finding("延迟 120 ms", "延迟 150 ms", kind="fact"),
        ]
        rc, out = self.run_findings(items, "--reject", "01#4")
        self.assertEqual(rc, 1)
        self.assertIn("SKIP 01#1 old occurs 2 times", out)
        self.assertIn("SKIP 01#2 drops numbers ['120']", out)
        self.assertIn("SKIP 01#3 drops citations", out)
        self.assertIn("1 applied, 3 failed, 1 skipped", out)
        self.assertIn("多数情况下这样", self.doc.read_text(encoding="utf-8"))

    def test_dry_run_writes_nothing(self) -> None:
        before = self.doc.read_text(encoding="utf-8")
        rc, out = self.run_findings([self.finding("总是这样", "多数情况下这样")], "--dry")
        self.assertEqual(rc, 0)
        self.assertIn("DRY 01#0", out)
        self.assertEqual(self.doc.read_text(encoding="utf-8"), before)


if __name__ == "__main__":
    unittest.main()
