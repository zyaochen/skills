"""Offline tests for doc-source-gate (Markdown & DocxXML, zero lark-cli calls)."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "doc-source-gate" / "scripts"
sys.path.insert(0, str(ROOT))

import ai_tone
import doc_gate
import sources

FEISHU = "https://example.larkoffice.com"


def link(tok, kind="docx"):
    return f'<a href="{FEISHU}/{kind}/{tok}">《{tok}》</a>'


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


class Sources(unittest.TestCase):
    """Shared /tmp cache case: a search hit cited across tasks the user never pointed at."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.fetched = {}
        self._fetch = sources._fetch_feishu
        sources._fetch_feishu = lambda doc: (
            f"<title>{sources.link_token(doc)}</title><p>{self.fetched.get(sources.link_token(doc), '')}</p>",
            7,
        )

    def tearDown(self):
        sources._fetch_feishu = self._fetch
        self._tmp.cleanup()

    def task(self, name, doc="SELF"):
        t = self.root / name
        t.mkdir()
        (t / ".docstate.json").write_text(json.dumps({"doc": f"{FEISHU}/docx/{doc}"}))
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


class MarkdownAndGateTests(unittest.TestCase):
    def test_pre_without_code_is_high(self):
        with tempfile.TemporaryDirectory() as tmp:
            draft = Path(tmp) / "draft.xml"
            draft.write_text('<h1>标题</h1><pre lang="bash">echo 1</pre>')
            findings = doc_gate.structure_findings(draft.read_text())
            self.assertTrue(any(s == "HIGH" and "<pre>" in m for s, m in findings))

    def test_missing_figures_dir_fails_instead_of_passing(self):
        with tempfile.TemporaryDirectory() as tmp:
            draft = Path(tmp) / "draft.xml"
            draft.write_text("<p>正文</p>")
            with self.assertRaises(SystemExit) as cm:
                doc_gate.main([tmp, str(draft), "--genre", "share", "--figures", "nope/"])
            self.assertIn("not a directory", str(cm.exception))

    def test_markdown_local_source_and_gate_pass_without_lark(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            notes = root / "notes.md"
            notes.write_text("# 压测基线\n\n实测 #42 延迟下降 30%。\n", encoding="utf-8")
            task = root / "blog-task"
            task.mkdir()
            sources.init(task, "blog-post.md")
            entry = sources.add(task, str(notes), origin="user")
            self.assertEqual(entry["status"], "approved")
            self.assertEqual(entry["path"], "ref/notes.md")
            self.assertTrue((task / "ref" / "notes.md").is_file())

            draft = task / "draft.md"
            draft.write_text(
                "# 核心结论：压测延迟下降 30%\n\n"
                "## 背景与基线\n\n"
                "2026-12-01 我在压测环境跑完基线测试 #42，改造后 P99 延迟从 100ms 降到 70ms，因此值得在主路径推广。\n\n"
                "## 边界与后续\n\n"
                "目前只在读流量验证过，写路径下月灰度再测。\n",
                encoding="utf-8",
            )
            rc = doc_gate.main([str(task), str(draft), "--genre", "short"])
            self.assertEqual(rc, 0)

    def test_markdown_skips_xml_only_findings(self):
        self.assertFalse(doc_gate._is_xml_draft("draft.md", "# Title\n\nSome text."))
        self.assertTrue(doc_gate._is_xml_draft("draft.xml", "<h1>Title</h1><p>Text</p>"))


if __name__ == "__main__":
    unittest.main()
