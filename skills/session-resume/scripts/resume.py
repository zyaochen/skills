#!/usr/bin/env python3
"""Find an earlier Claude Code / Cursor agent session and turn it into a handoff.

    resume.py list [--cwd DIR] [--all] [--limit N] [--source claude,cursor]
    resume.py show ID_OR_PREFIX [--requests N] [--commands N] [--json]

`list` prints recent top-level sessions, newest first. `show` replays one
session: user requests, final task list, files written, last shell commands,
the last assistant message and the latest compaction summary, then checks the
live git state of the session's working directory. Read-only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

CLAUDE_ROOT = Path(os.environ.get("RESUME_CLAUDE_ROOT", "~/.claude/projects")).expanduser()
CURSOR_ROOT = Path(os.environ.get("RESUME_CURSOR_ROOT", "~/.cursor/projects")).expanduser()

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit", "StrReplace"}
SHELL_TOOLS = {"Bash", "Shell"}
SUMMARY_PREFIX = "This session is being continued from a previous conversation"
# User-role lines that are injected by the harness rather than typed by the user.
AUTOMATED_PREFIXES = (
    "Base directory for this skill",
    "<task-notification",
    "<local-command",
    "<bash-input",
    "<bash-stdout",
    "Caveat:",
    "[Request interrupted",
    "Stop hook feedback",
)
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


@dataclass
class Session:
    source: str
    sid: str
    path: Path
    project: str
    mtime: float
    cwd: str = ""
    branch: str = ""
    started: str = ""
    ended: str = ""
    requests: list[str] = field(default_factory=list)
    summary: str = ""
    tasks: dict[str, dict] = field(default_factory=dict)
    todos: list[dict] = field(default_factory=list)
    edits: dict[str, int] = field(default_factory=dict)
    commands: list[str] = field(default_factory=list)
    last_text: str = ""
    turns: int = 0


def find_files(sources: list[str]) -> list[tuple[str, Path]]:
    out: list[tuple[str, Path]] = []
    if "claude" in sources and CLAUDE_ROOT.is_dir():
        out += [("claude", p) for p in CLAUDE_ROOT.glob("*/*.jsonl")]
    if "cursor" in sources and CURSOR_ROOT.is_dir():
        out += [("cursor", p) for p in CURSOR_ROOT.glob("*/agent-transcripts/*/*.jsonl")]
    return [(s, p) for s, p in out if UUID_RE.match(p.stem)]


def project_of(source: str, path: Path) -> str:
    return path.parent.name if source == "claude" else path.parents[2].name


def cwd_from_project(project: str) -> str:
    """Decode a project dir name back to a path.

    Both tools replace "/", "_" and "." with "-", so a name is ambiguous; probe the
    filesystem for a reading that exists. Only used when the transcript has no cwd.
    """
    parts: list[str] = []
    dot = False
    for p in project.lstrip("-").split("-"):
        if not p:  # "--x" came from "/.x"
            dot = True
            continue
        parts.append("." + p if dot else p)
        dot = False

    def walk(path: str, rest: list[str]) -> str | None:
        if not rest:
            return path
        for k in range(1, len(rest) + 1):
            for sep in ("-", "_", "."):
                cand = f"{path}/{sep.join(rest[:k])}"
                if os.path.isdir(cand):
                    found = walk(cand, rest[k:])
                    if found:
                        return found
                if k == 1:
                    break
        return None

    return walk("", parts) or "/" + "/".join(parts)


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(x.get("text", "") for x in content if isinstance(x, dict) and x.get("type") == "text")
    return ""


def clean_request(raw: str) -> str:
    txt = re.sub(r"<system-reminder>.*?</system-reminder>", "", raw, flags=re.DOTALL)
    m = re.search(r"<command-name>(.*?)</command-name>.*?<command-args>(.*?)</command-args>", txt, re.DOTALL)
    if m:
        txt = f"{m.group(1).strip()} {m.group(2).strip()}"
    txt = re.sub(r"<timestamp>.*?</timestamp>", "", txt, flags=re.DOTALL)
    txt = re.sub(r"</?user_query>", "", txt)
    return txt.strip()


def is_automated(txt: str) -> bool:
    return not txt or txt.startswith(AUTOMATED_PREFIXES)


def tool_result_text(block: dict) -> str:
    c = block.get("content")
    if isinstance(c, list):
        return "\n".join(x.get("text", "") for x in c if isinstance(x, dict))
    return c if isinstance(c, str) else ""


def parse(source: str, path: Path, *, full: bool) -> Session:
    s = Session(source=source, sid=path.stem, path=path, project=project_of(source, path), mtime=path.stat().st_mtime)
    pending_tasks: dict[str, dict] = {}
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("isSidechain"):
                continue
            role = d.get("type") or d.get("role")
            if role not in ("user", "assistant"):
                continue
            ts = d.get("timestamp", "")
            if ts:
                s.started = s.started or ts
                s.ended = ts
            s.cwd = d.get("cwd") or s.cwd
            s.branch = d.get("gitBranch") or s.branch
            content = (d.get("message") or {}).get("content")
            if role == "user":
                if isinstance(content, list):
                    for b in content:
                        if isinstance(b, dict) and b.get("type") == "tool_result":
                            task = pending_tasks.pop(b.get("tool_use_id", ""), None)
                            m = re.search(r"Task #(\d+) created", tool_result_text(b))
                            if task is not None and m:
                                s.tasks[m.group(1)] = task
                txt = clean_request(text_of(content))
                if txt.startswith(SUMMARY_PREFIX):
                    s.summary = txt
                elif not is_automated(txt) and not d.get("isMeta"):
                    s.requests.append(txt)
                continue
            s.turns += 1
            if not full:
                continue
            for b in content or []:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "text" and b.get("text", "").strip():
                    s.last_text = b["text"].strip()
                if b.get("type") != "tool_use":
                    continue
                name, inp = b.get("name", ""), b.get("input") or {}
                if name in EDIT_TOOLS:
                    p = inp.get("file_path") or inp.get("path") or inp.get("notebook_path")
                    if p:
                        s.edits[p] = s.edits.get(p, 0) + 1
                elif name in SHELL_TOOLS and inp.get("command"):
                    s.commands.append(inp["command"])
                elif name == "TaskCreate":
                    pending_tasks[b.get("id", "")] = {"subject": inp.get("subject", ""), "status": "pending"}
                elif name == "TaskUpdate":
                    t = s.tasks.get(str(inp.get("taskId")))
                    if t is not None and inp.get("status"):
                        t["status"] = inp["status"]
                elif name == "TodoWrite" and isinstance(inp.get("todos"), list):
                    s.todos = inp["todos"]
    if not s.cwd:
        s.cwd = cwd_from_project(s.project)
    return s


def short(txt: str, n: int) -> str:
    txt = " ".join(txt.split())
    return txt if len(txt) <= n else txt[: n - 1] + "…"


def fmt_time(epoch: float) -> str:
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(epoch))


def git(cwd: str, *args: str) -> str:
    try:
        r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"(git failed: {exc})"
    return (r.stdout if r.returncode == 0 else r.stderr).strip()


def touched_repos(s: Session, limit: int = 4) -> list[str]:
    """Git toplevels of the cwd and of the most-edited files, most-edited first."""
    seen: list[str] = []
    dirs = [os.path.dirname(p) for p, _ in sorted(s.edits.items(), key=lambda x: -x[1])] + [s.cwd]
    for d in dirs:
        while d and not os.path.isdir(d):
            d = os.path.dirname(d)
        if not d:
            continue
        top = git(d, "rev-parse", "--show-toplevel")
        if top.startswith("/") and top not in seen:
            seen.append(top)
        if len(seen) >= limit:
            break
    return seen


def local_time(iso: str) -> str:
    try:
        epoch = time.mktime(time.strptime(iso[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone
    except ValueError:
        return iso[:16]
    return fmt_time(epoch)


def cmd_list(a: argparse.Namespace) -> int:
    want = os.path.realpath(os.path.expanduser(a.cwd or os.getcwd()))
    rows = []
    for source, path in sorted(find_files(a.source), key=lambda x: x[1].stat().st_mtime, reverse=True):
        s = parse(source, path, full=False)
        if not s.requests:
            continue
        if not a.all and os.path.realpath(s.cwd) != want:
            continue
        rows.append(s)
        if len(rows) >= a.limit:
            break
    if not rows:
        print(f"no sessions found for {want} (use --all to search every project)")
        return 1
    for s in rows:
        print(f"{s.sid}  {s.source:6}  {fmt_time(s.mtime)}  turns={s.turns:<5} cwd={s.cwd}")
        print(f"    first: {short(s.requests[0], 110)}")
        if len(s.requests) > 1:
            print(f"    last : {short(s.requests[-1], 110)}")
    return 0


def resolve(key: str, sources: list[str]) -> tuple[str, Path]:
    hits = [(s, p) for s, p in find_files(sources) if p.stem.startswith(key.lower())]
    if not hits:
        sys.exit(f"no session id starts with {key!r}")
    if len({p.stem for _, p in hits}) > 1:
        sys.exit("ambiguous prefix, candidates:\n" + "\n".join(f"  {p.stem} ({s})" for s, p in hits))
    return hits[0]


def handoff(s: Session, a: argparse.Namespace) -> str:
    out = [f"## Handoff — session {s.sid}", ""]
    out.append(f"- source: {s.source}, transcript: `{s.path}`")
    out.append(f"- cwd: `{s.cwd}`" + (f", branch at the time: `{s.branch}`" if s.branch else ""))
    span = f"{local_time(s.started)} → {local_time(s.ended)}" if s.started else f"last write {fmt_time(s.mtime)}"
    out.append(f"- time: {span}, assistant turns: {s.turns}")
    out += ["", f"### User requests ({len(s.requests)})"]
    reqs = s.requests if len(s.requests) <= a.requests else s.requests[:1] + s.requests[-(a.requests - 1) :]
    for i, r in enumerate(reqs, 1):
        if len(s.requests) > a.requests and i == 2:
            out.append(f"- … {len(s.requests) - a.requests} more …")
        out.append(f"- {short(r, 400)}")
    if s.tasks or s.todos:
        out += ["", "### Task list at the end"]
        live = sorted(((int(k), v) for k, v in s.tasks.items() if v["status"] != "deleted"), key=lambda x: x[0])
        done = [x for x in live if x[1]["status"] == "completed"]
        if len(done) > 5:
            out.append(f"- {len(done)} completed; the last 5:")
        shown = {tid for tid, _ in done[-5:]} | {tid for tid, t in live if t["status"] != "completed"}
        for tid, t in live:
            if tid in shown:
                mark = "x" if t["status"] == "completed" else ("~" if t["status"] == "in_progress" else " ")
                out.append(f"- [{mark}] #{tid} {t['subject']} ({t['status']})")
        for t in s.todos:
            mark = "x" if t.get("status") == "completed" else " "
            out.append(f"- [{mark}] {t.get('content', '')} ({t.get('status', '')})")
    if s.edits:
        out += ["", f"### Files written ({len(s.edits)})"]
        for p, n in sorted(s.edits.items(), key=lambda x: -x[1])[:40]:
            state = "" if os.path.exists(p) else "  (missing now)"
            out.append(f"- `{p}` ×{n}{state}")
    if s.commands:
        out += ["", f"### Last {min(a.commands, len(s.commands))} shell commands"]
        out += [f"- `{short(c, 200)}`" for c in s.commands[-a.commands :]]
    if s.summary:
        out += ["", "### Latest compaction summary (truncated)", short(s.summary, 2500)]
    if s.last_text:
        out += ["", "### Last assistant message", short(s.last_text, 1500)]
    out += ["", "### Live state now"]
    repos = touched_repos(s)
    if not repos:
        out.append(f"no git repository at `{s.cwd}` or under the files written")
    for repo in repos:
        out += [f"`{repo}`", "```", git(repo, "status", "-sb") or "(clean)", "--- recent commits"]
        out += [git(repo, "log", "-5", "--date=format:%m-%d %H:%M", "--format=%h %ad %s"), "```"]
    out.append("")
    out.append("Transcript facts are as of the session end; re-check anything you act on.")
    return "\n".join(out)


def cmd_show(a: argparse.Namespace) -> int:
    source, path = resolve(a.id, a.source)
    s = parse(source, path, full=True)
    if a.json:
        payload = {k: v for k, v in s.__dict__.items() if k != "path"}
        payload["path"] = str(s.path)
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(handoff(s, a))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", default="claude,cursor", type=lambda v: [x.strip() for x in v.split(",") if x.strip()])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list", help="recent sessions, newest first")
    p.add_argument("--cwd", help="only sessions started in this directory (default: current dir)")
    p.add_argument("--all", action="store_true", help="every project")
    p.add_argument("--limit", type=int, default=8)
    p = sub.add_parser("show", help="handoff for one session")
    p.add_argument("id", help="session id or unique prefix")
    p.add_argument("--requests", type=int, default=12, help="max user requests to print")
    p.add_argument("--commands", type=int, default=10, help="last N shell commands")
    p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    return cmd_list(a) if a.cmd == "list" else cmd_show(a)


if __name__ == "__main__":
    sys.exit(main())
