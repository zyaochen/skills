from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "skills" / "session-resume" / "scripts" / "resume.py"
sys.path.insert(0, str(SCRIPT.parent))
import resume

SID = "11111111-2222-3333-4444-555555555555"
CURSOR_SID = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"


def user(text, **extra):
    return {"type": "user", "message": {"role": "user", "content": text}, **extra}


def assistant(*blocks, **extra):
    return {"type": "assistant", "message": {"role": "assistant", "content": list(blocks)}, **extra}


def tool(name, tid, **inp):
    return {"type": "tool_use", "id": tid, "name": name, "input": inp}


def result(tid, text):
    return {
        "type": "user",
        "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tid, "content": text}]},
    }


class ResumeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.work = root / "work"
        self.work.mkdir()
        subprocess.run(["git", "init", "-q", str(self.work)], check=True)
        self.claude = root / "claude"
        self.cursor = root / "cursor"
        proj = self.claude / "-tmp-work"
        proj.mkdir(parents=True)
        edited = self.work / "a.py"
        edited.write_text("x = 1\n", encoding="utf-8")
        cwd = {"cwd": str(self.work), "gitBranch": "main", "timestamp": "2026-12-01T02:00:00.000Z"}
        lines = [
            user("<system-reminder>ctx</system-reminder>修好 a.py 的 bug", **cwd),
            assistant(tool("TaskCreate", "t1", subject="fix a.py"), **cwd),
            result("t1", "Task #1 created successfully: fix a.py"),
            assistant(tool("TaskCreate", "t2", subject="write tests"), **cwd),
            result("t2", "Task #2 created successfully: write tests"),
            assistant(tool("Edit", "e1", file_path=str(edited)), tool("Bash", "b1", command="pytest -q"), **cwd),
            assistant(tool("TaskUpdate", "u1", taskId="1", status="completed"), **cwd),
            user("Base directory for this skill: /x", **cwd),
            user([{"type": "text", "text": "[Request interrupted by user]"}], **cwd),
            assistant({"type": "text", "text": "subagent noise"}, isSidechain=True, **cwd),
            user("顺便把 README 也改了", **cwd),
            assistant({"type": "text", "text": "a.py 已修，测试还没写。"}, **cwd),
        ]
        (proj / f"{SID}.jsonl").write_text(
            "\n".join(json.dumps(x, ensure_ascii=False) for x in lines) + "\n", encoding="utf-8"
        )
        cproj = self.cursor / "tmp-work" / "agent-transcripts" / CURSOR_SID
        cproj.mkdir(parents=True)
        clines = [
            {
                "role": "user",
                "message": {
                    "content": [
                        {
                            "type": "text",
                            "text": "<timestamp>x</timestamp>\n<user_query>\n继续未完成的任务\n</user_query>",
                        }
                    ]
                },
            },
            {
                "role": "assistant",
                "message": {"content": [{"type": "tool_use", "name": "StrReplace", "input": {"path": "/nope/b.md"}}]},
            },
        ]
        (cproj / f"{CURSOR_SID}.jsonl").write_text(
            "\n".join(json.dumps(x, ensure_ascii=False) for x in clines) + "\n", encoding="utf-8"
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_script(self, *args: str) -> subprocess.CompletedProcess:
        env = dict(os.environ, RESUME_CLAUDE_ROOT=str(self.claude), RESUME_CURSOR_ROOT=str(self.cursor))
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=env, cwd=self.work, check=False
        )

    def test_show_builds_handoff_from_claude_transcript(self) -> None:
        r = self.run_script("show", SID[:8])
        self.assertEqual(r.returncode, 0, r.stderr)
        out = r.stdout
        self.assertIn("修好 a.py 的 bug", out)
        self.assertIn("顺便把 README 也改了", out)
        self.assertNotIn("Base directory", out)
        self.assertNotIn("Request interrupted", out)
        self.assertNotIn("subagent noise", out)
        self.assertIn("- [x] #1 fix a.py (completed)", out)
        self.assertIn("- [ ] #2 write tests (pending)", out)
        self.assertIn("a.py` ×1", out)
        self.assertIn("`pytest -q`", out)
        self.assertIn("a.py 已修，测试还没写。", out)
        self.assertIn(str(self.work.resolve()), out)

    def test_show_json_and_cursor_transcript(self) -> None:
        r = self.run_script("show", CURSOR_SID, "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertEqual(data["source"], "cursor")
        self.assertEqual(data["requests"], ["继续未完成的任务"])
        self.assertEqual(data["edits"], {"/nope/b.md": 1})

    def test_list_filters_by_cwd(self) -> None:
        r = self.run_script("list", "--cwd", str(self.work))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(SID, r.stdout)
        self.assertNotIn(CURSOR_SID, r.stdout)
        r = self.run_script("list", "--all")
        self.assertIn(CURSOR_SID, r.stdout)

    def test_unknown_and_ambiguous_ids(self) -> None:
        self.assertNotEqual(self.run_script("show", "ffff").returncode, 0)
        other = self.claude / "-tmp-work" / f"{SID[:8]}-9999-3333-4444-555555555555.jsonl"
        other.write_text(json.dumps(user("x")) + "\n", encoding="utf-8")
        r = self.run_script("show", SID[:8])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ambiguous", r.stderr)

    def test_cwd_from_project_probes_separators(self) -> None:
        base = Path(self.tmp.name)
        (base / "a_b" / ".c" / "d-e").mkdir(parents=True)
        encoded = str(base).replace("/", "-") + "-a-b--c-d-e"
        self.assertEqual(resume.cwd_from_project(encoded), str(base / "a_b" / ".c" / "d-e"))


if __name__ == "__main__":
    unittest.main()
