"""Offline tests for feishu-doc-rewrite scripts (no lark-cli calls). Run: python3 -m unittest dev/feishu-doc-rewrite/test_doctools.py"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "feishu-doc-rewrite" / "scripts"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "hooks"))

import ai_tone
import doc_drift
import doc_gate
import doc_patch
import doc_rebuild
import guard_lark
import lark
import new_task
import sources

ONLINE = (
    '<title id="T">旧标题</title>'
    '<callout id="c1" emoji="💡"><p id="p0">摘要</p></callout>'
    '<h1 id="h1">一</h1><p id="p1">正文</p>'
    '<whiteboard id="w1" token="WBA"></whiteboard>'
    '<ol><li id="l1">甲</li><li id="l2">乙</li></ol>'
    '<img id="i1" name="x.png" src="IMGA" width="10"/>'
    '<hr id="r1"/><table id="t1"><tbody><tr><td><p>x</p></td></tr></tbody></table>'
)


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


class Tone(unittest.TestCase):
    def test_flags_template_prose_and_missing_links(self):
        draft = (
            "<p>这不是工具问题，而是组织问题。它不是成本，而是投资。</p><p>回到主线：下一幕。</p>"
            '<p>见《甲方案》和<a href="https://x">《乙方案》</a>。</p>'
        )
        msgs = " ".join(m for _, m in ai_tone.check(draft))
        self.assertIn("不是…而是", msgs)
        self.assertIn("回到主线", msgs)
        self.assertIn("甲方案", msgs)
        self.assertNotIn("乙方案", msgs)

    def test_refs_linked_only_at_the_end(self):
        tail = (
            '<h1>参考文档</h1><ol><li><a href="https://a">《甲》</a></li><li><a href="https://b">《乙》</a></li></ol>'
        )
        bad = "<p>我们按甲方案推进。</p>" + tail
        good = '<p>我们按<a href="https://a">《甲》</a>和<a href="https://b">《乙》</a>推进。</p>' + tail
        self.assertIn("2/2 份参考文档只在文末", " ".join(m for _, m in ai_tone.check(bad)))
        self.assertEqual(ai_tone.check(good), [])

    def test_style_rules_skip_revision_log(self):
        draft = "<p>9 月演练查出 29 条问题。</p><h1>修订记录</h1><p>v5.1：删掉章尾的回到主线。</p>"
        self.assertEqual(ai_tone.check(draft), [])

    def test_clean_prose(self):
        draft = '<p>9 月 25 日演练查出 29 条问题，见<a href="https://x">《复盘》</a>。</p>'
        self.assertEqual(ai_tone.check(draft), [])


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


class GateAndTask(unittest.TestCase):
    def test_pre_without_code_is_high(self):
        bad = '<pre lang="bash">a<br/>b</pre>'
        good = '<pre lang="bash"><code>a<br/>b</code></pre>'
        self.assertEqual([f[0] for f in doc_gate.structure_findings(bad)], ["HIGH"])
        self.assertEqual(doc_gate.structure_findings(good), [])
        self.assertTrue(doc_gate.structure_findings("<p>x &lt;br/&gt; y</p>"))

    def test_missing_figures_dir_fails_instead_of_passing(self):
        with tempfile.TemporaryDirectory() as tmp:
            draft = Path(tmp) / "draft.xml"
            draft.write_text("<title>t</title><p>x</p>")
            with self.assertRaises(SystemExit) as cm:
                doc_gate.main([tmp, str(draft), "--genre", "share", "--figures", "nope/"])
            self.assertIn("not a directory", str(cm.exception))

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
            body = (task / "TASK.md").read_text()
            self.assertIn("--genre long-form", body)
            self.assertIn(str(ROOT / "doc_gate.py"), body)
            self.assertNotIn("{", body)
            for sub in ("snap", "ref", "fig/out", "preview"):
                self.assertTrue((task / sub).is_dir())
            self.assertEqual(sources.load(task), {"self": ["AbC"], "sources": []})

    def test_new_task_from_parent_without_registry_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit) as cm:
                new_task.main(["demo", "--doc", "https://x/docx/AbC", "--root", tmp, "--from", tmp, "--no-fetch"])
            self.assertIn("adopt", str(cm.exception))


FEISHU = "https://example.larkoffice.com"


def link(tok, kind="docx"):
    return f'<a href="{FEISHU}/{kind}/{tok}">《{tok}》</a>'


class Sources(unittest.TestCase):
    """Shared /tmp cache case: a search hit cited across tasks the user never pointed at."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.fetched = {}
        self._fetch = sources.lark.fetch
        sources.lark.fetch = lambda doc, with_ids=True: (
            f"<title>{lark.doc_token(doc)}</title><p>{self.fetched.get(lark.doc_token(doc), '')}</p>",
            7,
        )

    def tearDown(self):
        sources.lark.fetch = self._fetch
        self._tmp.cleanup()

    def task(self, name, doc="SELF"):
        t = self.root / name
        t.mkdir()
        lark.save_state(t, {"doc": f"{FEISHU}/docx/{doc}"})
        sources.init(t, f"{FEISHU}/docx/{doc}")
        return t

    def sev(self, task, xml):
        return sorted(s for s, _ in sources.findings(task, xml))

    def test_user_ref_is_approved_and_search_hit_waits(self):
        t = self.task("a")
        self.fetched["DocA"] = "#40 cache drop 24h"
        user = sources.add(t, f"{FEISHU}/docx/DocA")
        hit = sources.add(t, f"{FEISHU}/wiki/WikiB", origin="search")
        self.assertEqual((user["status"], user["path"]), ("approved", "ref/DocA.xml"))
        self.assertEqual((hit["status"], hit["path"]), ("candidate", "ref/candidates/WikiB.xml"))
        self.assertEqual(self.sev(t, f"<p>见{link('DocA')}，#40。</p>"), [])
        self.assertEqual(self.sev(t, f"<p>见{link('WikiB', 'wiki')}。</p>"), ["MED"])
        sources.approve(t, "WikiB")
        self.assertTrue((t / "ref/WikiB.xml").exists())
        self.assertEqual(self.sev(t, f"<p>见{link('WikiB', 'wiki')}。</p>"), [])

    def test_unregistered_link_cite_and_self_link(self):
        t = self.task("a")
        cite = '<cite doc-id="Zz9" file-type="docx" title="外部" type="doc"></cite>'
        msgs = [m for _, m in sources.findings(t, f"<p>{link('Xx1')}{cite}{link('SELF')}</p>")]
        self.assertEqual(len(msgs), 2)
        self.assertTrue(any("Xx1" in m for m in msgs) and any("外部" in m for m in msgs))

    def test_revoked_is_high_and_cannot_come_back(self):
        t = self.task("a")
        sources.add(t, f"{FEISHU}/wiki/WikiB", origin="search")
        sources.revoke(t, "WikiB", "v1.1 dropped it")
        self.assertFalse((t / "ref/candidates/WikiB.xml").exists())
        # Revoking a token that was never registered labels it as a search hit, not as user-given.
        self.assertEqual(sources.revoke(t, "DocC", "leaked")["origin"], "search")
        self.assertEqual(self.sev(t, f"<p>{link('WikiB', 'wiki')}</p>"), ["HIGH"])
        with self.assertRaises(ValueError):
            sources.add(t, f"{FEISHU}/wiki/WikiB")
        with self.assertRaises(ValueError):
            sources.approve(t, "WikiB")

    def test_derived_task_inherits_approved_drops_candidates_and_sees_later_revokes(self):
        parent = self.task("full", doc="Parent1")
        sources.add(parent, f"{FEISHU}/docx/Ref1")
        sources.add(parent, f"{FEISHU}/wiki/WikiB", origin="search")
        sources.approve(parent, "WikiB")
        sources.add(parent, f"{FEISHU}/docx/Cand", origin="search")
        child = self.task("brief", doc="Child1")
        taken = sources.inherit(child, parent)
        self.assertEqual(sorted(e["token"] for e in taken), ["Ref1", "WikiB"])
        self.assertTrue(all(e["origin"] == "derived" for e in taken))
        self.assertTrue((child / "ref/Ref1.xml").exists())
        draft = f"<p>{link('Ref1')}{link('WikiB', 'wiki')}{link('Parent1')}</p>"
        self.assertEqual(self.sev(child, draft), [])
        self.assertEqual(self.sev(child, f"<p>{link('Cand')}</p>"), ["MED"])
        # Revoked upstream after the child was created: the child gate turns red without re-running inherit.
        sources.revoke(parent, "WikiB", "user never gave it")
        self.assertEqual(self.sev(child, draft), ["HIGH"])
        sources.inherit(child, parent)
        self.assertEqual(sources.find(sources.load(child), "WikiB")["status"], "revoked")
        self.assertFalse((child / "ref/WikiB.xml").exists())

    def test_case_ids_must_come_from_approved_text(self):
        t = self.task("a")
        self.fetched["Ref1"] = "#22 CacheDB IPv6"
        sources.add(t, f"{FEISHU}/docx/Ref1")
        (t / "snap").mkdir()
        (t / "snap/orig_r1.xml").write_text("<p>#61 failover drill</p>")
        msgs = [m for s, m in sources.findings(t, '<p>#22、#61、#40 和 <span style="color:#40a0ff">x</span></p>')]
        self.assertEqual(msgs, ["sources: case id(s) #40 appear in no approved source or original snapshot"])

    def test_missing_registry_only_matters_when_draft_links_docs(self):
        t = self.root / "old"
        t.mkdir()
        self.assertEqual(sources.findings(t, "<p>x</p>"), [])
        self.assertEqual(self.sev(t, f"<p>{link('A')}</p>"), ["MED"])
        added = sources.adopt(t, f"<p>{link('A')}{link('A')}{link('B', 'wiki')}</p>")
        first = added[0]
        self.assertEqual((first["origin"], first["status"], first["title"]), ("adopted", "candidate", "《A》"))
        self.assertEqual(len(added), 2)
        # Approving an adopted link fetches its text so case ids can be checked against it.
        self.fetched["A"] = "#7 事故"
        self.assertEqual(sources.approve(t, "A")["path"], "ref/A.xml")
        self.assertEqual(self.sev(t, f"<p>{link('A')} #7</p>"), [])

    def test_stray_ref_file_is_reported(self):
        t = self.task("a")
        (t / "ref").mkdir(exist_ok=True)
        (t / "ref/NOTES.md").write_text("notes")
        (t / "ref/WikiB.txt").write_text("cached")
        self.assertEqual(
            [m for _, m in sources.findings(t, "<p>x</p>")], ["sources: unregistered file(s) in ref/: ref/WikiB.txt"]
        )

    def test_list_paths_gives_only_approved_files(self):
        t = self.task("a")
        sources.add(t, f"{FEISHU}/docx/Ok1")
        sources.add(t, f"{FEISHU}/docx/Cand", origin="search")
        out = subprocess.run(
            [sys.executable, str(ROOT / "sources.py"), "list", str(t), "--paths"],
            capture_output=True,
            text=True,
            check=False,
        ).stdout.split()
        self.assertEqual(out, [str((t / "ref/Ok1.xml").resolve())])


class DriftAndProposalGenre(unittest.TestCase):
    def test_drift_resolves_relative_last_seen_path_outside_task_dir(self):
        with tempfile.TemporaryDirectory() as td:
            task = Path(td) / "demo-task"
            (task / "snap").mkdir(parents=True)
            (task / "snap/orig_r1.xml").write_text("<title>T</title><p>old</p>")
            lark.save_state(
                task,
                {
                    "doc": "https://example.larkoffice.com/docx/Doc1",
                    "last_seen_revision": 1,
                    "last_seen_path": "snap/orig_r1.xml",
                },
            )
            orig_fetch = lark.fetch
            lark.fetch = lambda _doc: ("<title>T</title><p>new</p>", 2)
            try:
                rc = doc_drift.main([str(task)])
            finally:
                lark.fetch = orig_fetch
            self.assertEqual(rc, 1)

    def test_doc_gate_accepts_proposal_genre(self):
        with tempfile.TemporaryDirectory() as td:
            task = Path(td)
            draft = task / "draft.xml"
            draft.write_text(
                "<title>存储数据恢复方案</title>"
                "<h1>目标与范围</h1>"
                "<p>核心结论：优先覆盖 4 类重保存储，断流 N 小时于 N/3 小时内追平，非目标是不对离线库做 3 倍冗余扩容。</p>"
                "<h1>治理清单</h1>"
                "<p>负责团队：Infra，P0：【观测】指标看板与拓扑查询接口；旧主禁写验收：写入成功数为 0。</p>"
                "<h1>后续排期</h1>"
                "<p>月底与 Infra 对齐 2027 年排期，双周会 Track。</p>"
            )
            rc = doc_gate.main([str(task), str(draft), "--genre", "proposal"])
            self.assertEqual(rc, 0)

    def test_new_task_and_doc_gate_propagate_audience(self):
        with tempfile.TemporaryDirectory() as td:
            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "new_task.py"),
                    "exec-brief",
                    "--doc",
                    "https://x/docx/AbC",
                    "--root",
                    td,
                    "--genre",
                    "proposal",
                    "--audience",
                    "exec",
                    "--no-fetch",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            task = Path(td) / "exec-brief"
            task_md = (task / "TASK.md").read_text()
            self.assertIn("--audience exec", task_md)
            self.assertIn("舍弃清单", task_md)
            self.assertIn("Reader Cut Test", task_md)
            self.assertEqual(lark.load_state(task).get("audience"), "exec")

            # 75-char bullets pass under partner (90-char soft cap), fail under exec (65-char cap, >=2 -> MED).
            draft = task / "draft.xml"
            draft.write_text(
                "<title>存储数据恢复方案</title>"
                "<h1>目标与范围</h1>"
                "<p>核心结论：优先覆盖 4 类重保存储，断流 N 小时于 N/3 小时内追平，非目标是不对离线库做 3 倍冗余扩容。</p>"
                "<ul>"
                "<li>条目1：用于验证不同受众档位对单条列表字数阈值差异的一段中等长度说明文字正好七十多字用于验证不同受众档位对单条列表字数阈值差异的一段中等长度说明文字</li>"
                "<li>条目2：用于验证不同受众档位对单条列表字数阈值差异的一段中等长度说明文字正好七十多字用于验证不同受众档位对单条列表字数阈值差异的一段中等长度说明文字</li>"
                "</ul>"
                "<h1>治理清单</h1>"
                "<p>负责团队：Infra，P0：【观测】指标看板与拓扑查询接口；旧主禁写验收：写入成功数为 0。</p>"
                "<h1>后续排期</h1>"
                "<p>月底与 Infra 对齐 2027 年排期，双周会 Track。</p>"
            )
            self.assertEqual(doc_gate.main([str(task), str(draft), "--genre", "proposal", "--audience", "partner"]), 0)
            # Without explicit --audience, doc_gate picks up audience="exec" from .docstate.json and blocks.
            self.assertEqual(doc_gate.main([str(task), str(draft), "--genre", "proposal"]), 1)

    def test_structure_findings_hard_and_soft_xml_checks(self):
        # Hard MED defects: double numbering on seq="auto", and <li> nested in heading.
        hard_xml = (
            '<title>方案</title>'
            '<h2 seq="auto">1. 背景与目标</h2>'
            '<h2 seq="auto"><li>方案细节</li></h2>'
        )
        hard_f = doc_gate.structure_findings(hard_xml)
        self.assertTrue(any(s == "MED" and "manual numbering" in m for s, m in hard_f))
        self.assertTrue(any(s == "MED" and "nested <li>" in m for s, m in hard_f))

        # Soft LOW advisories: body <h1>, multi-H2 missing seq="auto", non-code <code>,
        # table col width missing/off-band, plain @name and task ID.
        soft_xml = (
            "<title>方案</title>"
            "<h1>正文标题</h1>"
            "<h2>第一章</h2><h2>第二章</h2>"
            "<p>消耗 <code>200k</code>，状态 <code>已上线</code>，产品 <code>Claude Opus</code>，"
            "联系人 @张三，任务 t12345；合法字段 <code>cover_uri</code> 与邮箱 a@b.com、退出码 <code>0</code>。</p>"
            '<pre lang="bash"><code>echo 200k @李四 t99999</code></pre>'
            "<table><tr><td>无 colgroup</td></tr></table>"
            '<table><colgroup><col width="100"/><col width="100"/></colgroup><tr><td>a</td><td>b</td></tr></table>'
        )
        soft_f = doc_gate.structure_findings(soft_xml)
        sevs = {s for s, _ in soft_f}
        self.assertEqual(sevs, {"LOW"})
        joined = "\n".join(m for _, m in soft_f)
        self.assertIn("body <h1>", joined)
        self.assertIn('omit seq="auto"', joined)
        self.assertIn("inline <code> wraps", joined)
        self.assertNotIn("cover_uri", joined)
        self.assertIn("table column width", joined)
        self.assertIn("@张三", joined)
        self.assertNotIn("@李四", joined)
        self.assertIn("t12345", joined)
        self.assertNotIn("t99999", joined)

        # Clean native Feishu XML produces zero structure findings.
        clean_xml = (
            "<title>方案</title>"
            '<h2 seq="auto">背景与目标</h2>'
            '<h2 seq="auto">技术详设</h2>'
            '<p>字段 <code>cover_uri</code> 经 <code>/api/v1/bind</code> 更新，'
            '负责人 <cite type="user" user-id="ou_123"/>，跟踪 <task task-id="guid-1"/>。</p>'
            '<table><colgroup><col width="140"/><col width="420"/><col width="260"/></colgroup>'
            "<tr><td>a</td><td>b</td><td>c</td></tr></table>"
        )
        self.assertEqual(doc_gate.structure_findings(clean_xml), [])

    def test_doc_gate_dedups_inline_code_and_passes_on_low_only(self):
        import io
        from contextlib import redirect_stdout

        with tempfile.TemporaryDirectory() as td:
            task = Path(td)
            draft = task / "draft.xml"
            draft.write_text(
                "<title>存储数据恢复方案</title>"
                '<h2 seq="auto">目标与范围</h2>'
                "<p>结论：优先覆盖 4 类重保存储，消耗 <code>200k</code>，非目标是不对离线库做 3 倍冗余扩容。</p>"
                '<h2 seq="auto">治理清单</h2>'
                "<p>负责团队：Infra，P0：【观测】指标看板与拓扑查询接口；旧主禁写验收：写入成功数为 0。</p>"
                '<h2 seq="auto">后续排期</h2>'
                "<p>月底与 Infra 对齐 2027 年排期，双周会 Track。</p>"
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = doc_gate.main([str(task), str(draft), "--genre", "proposal"])
            out = buf.getvalue()
            self.assertEqual(rc, 0)
            self.assertIn("xml: inline <code> wraps", out)
            self.assertNotIn("check_draft: Inline code wrapping non-code", out)


if __name__ == "__main__":
    unittest.main()
