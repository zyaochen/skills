"""Offline tests for lark-doc-publish (doc transport + whiteboard transport, zero lark-cli calls)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "skills" / "lark-doc-publish" / "scripts"
GATE = REPO / "skills" / "doc-source-gate" / "scripts"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "hooks"))
sys.path.insert(0, str(GATE))

import doc_drift
import doc_gate
import doc_patch
import doc_rebuild
import guard_lark
import lark
import new_task
import sources
import wb_publish

ONLINE = (
    '<title id="T">旧标题</title>'
    '<callout id="c1" emoji="💡"><p id="p0">摘要</p></callout>'
    '<h1 id="h1">一</h1><p id="p1">正文</p>'
    '<whiteboard id="w1" token="WBA"></whiteboard>'
    '<ol><li id="l1">甲</li><li id="l2">乙</li></ol>'
    '<img id="i1" name="x.png" src="IMGA" width="10"/>'
    '<hr id="r1"/><table id="t1"><tbody><tr><td><p>x</p></td></tr></tbody></table>'
)

FEISHU = "https://example.larkoffice.com"


class TopBlocks(unittest.TestCase):
    def test_list_items_are_blocks_and_title_skipped(self):
        blocks = lark.top_blocks(ONLINE)
        self.assertEqual([b["id"] for b in blocks], ["c1", "h1", "p1", "w1", "l1", "l2", "i1", "r1", "t1"])
        self.assertEqual(blocks[3]["token"], "WBA")
        self.assertEqual(blocks[6]["src"], "IMGA")

    def test_title_and_plain_lines(self):
        self.assertEqual(lark.title_of(ONLINE), "旧标题")
        self.assertIn("[WB WBA]", lark.plain_lines(ONLINE))

    def test_doc_token(self):
        self.assertEqual(lark.doc_token("https://x.larkoffice.com/docx/AbC123?from=y"), "AbC123")
        self.assertEqual(lark.doc_token("AbC123"), "AbC123")


class Rebuild(unittest.TestCase):
    def setUp(self):
        self.res = doc_rebuild.old_resources_of(lark.top_blocks(ONLINE))

    def test_placeholders_for_kept_resources_only(self):
        draft = (
            '<title>新标题</title><h1>一</h1><whiteboard token="WBA"></whiteboard>'
            '<whiteboard type="svg"><svg/></whiteboard><whiteboard token="NOPE"></whiteboard>'
        )
        title, body, ref, unknown = doc_rebuild.prepare_draft(draft, self.res)
        self.assertEqual(title, "新标题")
        self.assertIn("<p>@@RES:WBA@@</p>", body)
        self.assertIn('<whiteboard type="svg">', body)
        self.assertEqual((ref, unknown), (["WBA"], ["NOPE"]))
        self.assertNotIn("<title>", body)

    def test_image_reference(self):
        _, body, ref, _ = doc_rebuild.prepare_draft('<p>a</p><img src="IMGA"/>', self.res)
        self.assertEqual(ref, ["IMGA"])
        self.assertIn("@@RES:IMGA@@", body)

    def test_chunk_keeps_elements_whole_and_order(self):
        body = "".join(f"<h1>章{i}</h1><p>{'字' * 400}</p><ol><li>a</li><li>b</li></ol>" for i in range(6))
        parts = doc_rebuild.chunk(body, max_chars=1000)
        self.assertGreater(len(parts), 1)
        self.assertEqual("".join(parts), body)
        self.assertTrue(all(p.startswith("<h1>") for p in parts))


class Patch(unittest.TestCase):
    def test_replace_insert_delete_plan(self):
        draft = (
            ONLINE.replace(">正文<", ">新正文<")
            .replace('<li id="l2">乙</li>', '<li id="l2">乙二</li>')
            .replace("</ol>", '</ol><whiteboard type="svg"><svg/></whiteboard>')
            .replace('<hr id="r1"/>', "")
        )
        ops, errors = doc_patch.diff_ops(ONLINE, draft)
        self.assertEqual(errors, [])
        got = [(o["op"], o["id"] or o["anchor"]) for o in ops]
        self.assertEqual(got, [("replace", "p1"), ("replace", "l2"), ("insert", "l2"), ("delete", "r1")])
        # A replaced list item is sent inside its list, the same shape as inserts (both render in place).
        self.assertEqual(ops[1]["content"], '<ol><li seq="auto">乙二</li></ol>')

    def test_seq_marker_is_not_sent_back(self):
        # Newer fetches carry a read-only seq-marker on list items; it must not leak into replace content.
        online = ONLINE.replace('<li id="l2">', '<li id="l2" seq-marker="2. ">')
        ops, errors = doc_patch.diff_ops(online, online.replace(">乙<", ">乙二<"))
        self.assertEqual(errors, [])
        self.assertEqual([(o["op"], o["content"]) for o in ops], [("replace", '<ol><li seq="auto">乙二</li></ol>')])

    def test_inserted_list_items_keep_their_list(self):
        draft = ONLINE.replace('<li id="l1">甲</li>', '<li id="l1">甲</li><li>新</li>')
        ops, errors = doc_patch.diff_ops(ONLINE, draft)
        self.assertEqual(errors, [])
        self.assertEqual(
            [(o["op"], o["anchor"], o["content"]) for o in ops], [("insert", "l1", '<ol><li seq="auto">新</li></ol>')]
        )

    def test_rejects_stale_ids_and_reorder(self):
        _, errors = doc_patch.diff_ops(ONLINE, ONLINE.replace('id="p1"', 'id="zz"'))
        self.assertTrue(any("stale" in e for e in errors))
        swapped = ONLINE.replace('<hr id="r1"/>', "").replace("<h1", '<hr id="r1"/><h1')
        _, errors = doc_patch.diff_ops(ONLINE, swapped)
        self.assertTrue(any("reordered" in e for e in errors))


class Guard(unittest.TestCase):
    def test_blocks_overwrite(self):
        self.assertIsNotNone(guard_lark.check('lark-cli docs +update --doc X --command overwrite --content "a"'))

    def test_overwrite_only_at_command_position(self):
        self.assertIsNotNone(guard_lark.check("cd x && lark-cli docs +update --doc X --command=overwrite"))
        self.assertIsNone(guard_lark.check("echo 'lark-cli docs +update --command overwrite' | python3 hook.py"))

    def test_blocks_unsplit_flag_var(self):
        cmd = 'D="--as user --doc X"\nlark-cli docs +update $D --command append --content "a"'
        self.assertIsNotNone(guard_lark.check(cmd))

    def test_allows_single_value_and_quoted_and_split(self):
        self.assertIsNone(guard_lark.check("DOC=AbC\nlark-cli docs +fetch --as user --doc $DOC"))
        self.assertIsNone(guard_lark.check('D="--as user"\nlark-cli docs +fetch ${=D} --doc X'))
        self.assertIsNone(guard_lark.check("lark-cli docs +update --doc X --command append"))

    def test_blocks_doc_fetch_into_tmp(self):
        self.assertIsNotNone(guard_lark.check("lark-cli docs +fetch --as user --doc X > /tmp/cache/X.txt"))
        self.assertIsNotNone(guard_lark.check("cd a && lark-cli docs +search --query q | tee -a /tmp/s.json"))
        self.assertIsNotNone(guard_lark.check('lark-cli docs +fetch --doc X >"$TMPDIR/x"'))

    def test_allows_doc_fetch_into_task_and_stderr_to_tmp(self):
        self.assertIsNone(guard_lark.check("lark-cli docs +fetch --doc X 2>/tmp/e.err > ref/X.xml"))
        self.assertIsNone(guard_lark.check("lark-cli docs +update --doc X --command append > /tmp/out.json"))
        self.assertIsNone(guard_lark.check("echo 'lark-cli docs +fetch --doc X > /tmp/x'"))

    def test_hook_exit_codes(self):
        hook = ROOT / "hooks" / "guard_lark.py"
        bad = json.dumps({"tool_input": {"command": "lark-cli docs +update --command overwrite"}})
        ok = json.dumps({"tool_input": {"command": "ls"}})
        self.assertEqual(
            subprocess.run(
                [sys.executable, str(hook)], input=bad, text=True, check=False, capture_output=True
            ).returncode,
            2,
        )
        self.assertEqual(
            subprocess.run(
                [sys.executable, str(hook)], input=ok, text=True, check=False, capture_output=True
            ).returncode,
            0,
        )


class NewTaskAndDrift(unittest.TestCase):
    def test_new_task_uses_root_and_fills_template(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "new_task.py"),
                    "demo",
                    "--doc",
                    "https://x/docx/AbC",
                    "--root",
                    tmp,
                    "--genre",
                    "long-form",
                    "--no-fetch",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            task = Path(tmp) / "demo"
            body = (task / "TASK.md").read_text(encoding="utf-8")
            self.assertIn("--genre long-form", body)
            self.assertIn(str(GATE / "doc_gate.py"), body)
            self.assertIn(str(ROOT / "wb_publish.py"), body)
            self.assertNotIn("{", body)
            for sub in ("snap", "ref", "fig/out", "preview"):
                self.assertTrue((task / sub).is_dir())
            self.assertEqual(sources.load(task), {"self": ["AbC"], "sources": []})

    def test_new_task_from_parent_without_registry_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit) as cm:
                new_task.main(["demo", "--doc", "https://x/docx/AbC", "--root", tmp, "--from", tmp, "--no-fetch"])
            self.assertIn("adopt", str(cm.exception))

    def test_drift_resolves_relative_last_seen_path_outside_task_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            task = Path(tmp) / "t"
            (task / "snap").mkdir(parents=True)
            (task / "snap" / "orig_r1.xml").write_text("<title>T</title><p>old</p>")
            lark.save_state(
                task,
                {
                    "doc": f"{FEISHU}/docx/Doc1",
                    "last_seen_revision": 1,
                    "last_seen_path": "snap/orig_r1.xml",
                },
            )
            orig_fetch = doc_drift.lark.fetch
            doc_drift.lark.fetch = lambda doc: ("<title>T</title><p>new</p>", 2)
            try:
                self.assertEqual(doc_drift.main([str(task)]), 1)
            finally:
                doc_drift.lark.fetch = orig_fetch


class WhiteboardPublish(unittest.TestCase):
    def test_token_must_be_plain(self):
        for bad in ("abc\n", "a/b", "..", "../x", "a b", "", None, 123):
            with self.subTest(bad=bad), self.assertRaises(wb_publish.ToolError):
                wb_publish.check_token(bad)
        self.assertEqual(wb_publish.check_token("ok_Tok-1"), "ok_Tok-1")

    def test_bad_token_never_reaches_a_command_or_the_filesystem(self):
        with tempfile.TemporaryDirectory() as d:
            svg = os.path.join(d, "x.svg")
            Path(svg).write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"></svg>')
            calls = (
                lambda: wb_publish.put("../x", svg, dry=True),
                lambda: wb_publish.backup("../x"),
                lambda: wb_publish.restore("../x", svg),
                lambda: wb_publish.preview("../x", os.path.join(d, "o.png")),
            )
            for call in calls:
                with (
                    mock.patch.object(wb_publish, "_run", side_effect=AssertionError("must not run")),
                    mock.patch.object(wb_publish.shutil, "copy", side_effect=AssertionError("must not copy")),
                    self.assertRaises(wb_publish.ToolError),
                ):
                    call()

    def test_wrap_cli(self):
        with tempfile.TemporaryDirectory() as d:
            svg = os.path.join(d, "x.svg")
            Path(svg).write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"></svg>')
            r = subprocess.run(
                [sys.executable, str(ROOT / "wb_publish.py"), "wrap", svg],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(r.stdout.startswith('<whiteboard type="svg"><svg'))

    def test_put_respects_editorial_figure_lint_profiles(self):
        with tempfile.TemporaryDirectory() as d:
            free = os.path.join(d, "free.svg")
            Path(free).write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 400">'
                '<rect width="800" height="400" fill="#1E1B4B"/>'
                '<text x="40" y="60" font-size="20" fill="#FDE68A">自由图标题</text></svg>'
            )
            # full profile rejects custom palette before calling lark-cli
            r_full = subprocess.run(
                [sys.executable, str(ROOT / "wb_publish.py"), "put", "Tok1", free],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_full.returncode, 1)
            # render profile passes lint (would reach dry-run lark-cli -> tested via mock)
            with mock.patch.object(wb_publish, "put", return_value={"dry_run": True}) as m_put:
                rc = wb_publish.main(["put", "Tok1", free, "--profile", "render"])
            self.assertEqual(rc, 0)
            m_put.assert_called_once()


if __name__ == "__main__":
    unittest.main()
