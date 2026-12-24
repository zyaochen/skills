#!/usr/bin/env python3
"""Writer and auditor prompts for one chapter, and a launcher for headless sessions.

  python3 spawn.py prompt write --spec S --repo R 03       # print the prompt (for the Agent tool)
  python3 spawn.py start write --spec S --repo R 03 05     # one detached `claude -p` per chapter
  python3 spawn.py start audit --spec S --repo R 03 --dry  # show the command, start nothing

The chapter's file name and H1 come from section 4 of <spec>/MAINLINE.md, its direction from the
"## NN " block of <spec>/CHAPTERS.md. `start` runs `claude -p --model $BOOK_AGENT_MODEL` (default
opus) with a fixed tool allowlist; logs go to <spec>/logs/<role>-NN.log, the pid next to it.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

FIGURE_SKILL = Path.home() / ".claude" / "skills" / "editorial-figure"
TOOLS = [
    "Read", "Write", "Edit", "Glob", "Grep", "WebFetch", "WebSearch",
    "Bash(python3:*)", "Bash(curl:*)", "Bash(cd:*)", "Bash(ls:*)", "Bash(grep:*)",
    "Bash(awk:*)", "Bash(wc:*)", "Bash(head:*)", "Bash(tail:*)", "Bash(cat:*)",
    "Bash(sed -n:*)", "Bash(mkdir:*)", "Bash(cut:*)", "Bash(sort:*)", "Bash(echo:*)",
]  # fmt: skip


def chapter_info(spec, nn):
    main = (spec / "MAINLINE.md").read_text(encoding="utf-8")
    m = re.search(rf"^- `({nn}-[a-z0-9-]+)\.md` → `(# [^`]+)`", main, re.MULTILINE)
    if not m:
        sys.exit(f"chapter {nn} is not listed in {spec}/MAINLINE.md section 4")
    chap = (spec / "CHAPTERS.md").read_text(encoding="utf-8")
    g = re.search(rf"^## {nn} .*?(?=^## \d\d |\Z)", chap, re.MULTILINE | re.DOTALL)
    return m.group(1), m.group(2), (g.group(0).strip() if g else "")


def prompt(role, spec, repo, nn):
    cfg = json.loads((repo / "book.json").read_text(encoding="utf-8"))
    prefix, name = cfg["prefix"], cfg["title"]
    slug, title, guide = chapter_info(spec, nn)
    head = (
        f"变量：<REPO> = {repo}；<SPEC> = {spec}；<SERIES> = {repo.parent}；"
        f"NN = {nn}；slug = {slug}；PREFIX = {prefix}。\n本篇标题（一字不差）：`{title}`\n\n"
    )
    if role == "write":
        return (
            f"你是公开中文电子书《{name}》的写手，只写一篇：{prefix}-{nn}。\n\n{head}"
            "第一步：完整读 <SPEC>/WRITER_BRIEF.md 并严格照做；再读 <SPEC>/MAINLINE.md 和 <SPEC>/STYLE.md。\n\n"
            f"主编给本篇的方向（具体事实以你核实到的来源为准）：\n\n{guide}\n\n"
            "只写任务书列出的交付路径，不改其他篇和工具脚本，不 git commit。完成后按任务书第 7 节汇报。"
        )
    return (
        f"你是公开中文电子书《{name}》的独立事实核查员，审一篇：{prefix}-{nn}。\n\n{head}"
        "完整读 <SPEC>/AUDIT_BRIEF.md 并严格照做，输出写到 <SPEC>/findings/NN.json。不改稿件。"
    )


def command(role, spec, repo, nn, model):
    cmd = ["claude", "-p", prompt(role, spec, repo, nn), "--model", model, "--permission-mode", "acceptEdits"]
    for d in (spec, repo.parent, FIGURE_SKILL):
        if d.is_dir():
            cmd += ["--add-dir", str(d)]
    return cmd + ["--allowedTools", *TOOLS]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=["prompt", "start"])
    ap.add_argument("role", choices=["write", "audit"])
    ap.add_argument("chapters", nargs="+", help="two-digit chapter numbers")
    ap.add_argument("--spec", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--model", default=os.environ.get("BOOK_AGENT_MODEL", "opus"))
    ap.add_argument("--dry", action="store_true", help="print the command instead of starting it")
    a = ap.parse_args(argv)
    spec, repo = Path(a.spec).expanduser().resolve(), Path(a.repo).expanduser().resolve()
    for nn in a.chapters:
        if a.action == "prompt":
            print(prompt(a.role, spec, repo, nn))
            continue
        cmd = command(a.role, spec, repo, nn, a.model)
        if a.dry:
            print(" ".join(cmd[:2]) + " <prompt> " + " ".join(cmd[3:]))
            continue
        logs = spec / "logs"
        logs.mkdir(exist_ok=True)
        env = dict(os.environ)
        # A launcher preset may pin subagents to a small model; the writer must not inherit it.
        env.pop("CLAUDE_CODE_SUBAGENT_MODEL", None)
        with open(logs / f"{a.role}-{nn}.log", "w") as log:
            p = subprocess.Popen(
                cmd, cwd=repo, env=env, stdout=log, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL, start_new_session=True,
            )  # fmt: skip
        (logs / f"{a.role}-{nn}.pid").write_text(str(p.pid))
        print(f"{a.role} {nn} pid {p.pid} log {logs / f'{a.role}-{nn}.log'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
