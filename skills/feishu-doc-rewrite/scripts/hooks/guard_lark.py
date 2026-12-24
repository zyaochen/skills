#!/usr/bin/env python3
"""PreToolUse hook for Bash: block lark-cli patterns that have broken doc tasks before.

Exit 2 blocks the call and feeds stderr back to the model; exit 0 allows it.
"""

import json
import re
import sys

# lark-cli at command position only, so the same text inside an echo/printf string is not blocked
OVERWRITE = re.compile(
    r"(?:^|[;&|(]|\bthen\b|\bdo\b)\s*lark-cli\s+docs\s+\+update\b[^|;&\n]*--command[ =]overwrite", re.MULTILINE
)
# Doc text fetched or searched into a shared temp dir outlives the task and leaks into later ones
# (e.g. /tmp/cache: one search hit ends up cited across unrelated docs). Stderr redirects (2>) are fine.
DOC_READ = re.compile(r"(?:^|[;&|(]|\bthen\b|\bdo\b)\s*lark-cli\s+docs\s+\+(?:fetch|search)\b")
TMP_SINK = re.compile(
    r"""(?:(?<![2&])>>?|\btee\b(?:\s+-a)?|--output[ =]|\s-o\s)\s*["']?(?:/tmp/|/private/tmp/|\$\{?TMPDIR\b)"""
)
ASSIGN = re.compile(r"""(?:^|[\s;&])(?:export\s+)?([A-Za-z_]\w*)=(["'])(.*?)\2""", re.DOTALL)


def multi_flag_vars(cmd):
    """Variables assigned a value that holds several words including a --flag."""
    return {name for name, _q, val in ASSIGN.findall(cmd) if re.search(r"(^|\s)--?\w", val) and " " in val.strip()}


def unquoted_use(cmd, name):
    """$NAME / ${NAME} expanded outside double quotes on a lark-cli line (zsh won't split it)."""
    for line in cmd.splitlines():
        if "lark-cli" not in line:
            continue
        for m in re.finditer(r"\$\{?" + re.escape(name) + r"\}?(?!\w)", line):
            if line[: m.start()].count('"') % 2 == 0:
                return True
    return False


def check(cmd):
    if "lark-cli" not in cmd:
        return None
    if OVERWRITE.search(cmd):
        return (
            "docs +update --command overwrite drops images, whiteboards and comments. Use "
            "feishu-doc-rewrite doc_patch.py (block-level) or doc_rebuild.py (append + move resources + delete old range)."
        )
    for line in cmd.splitlines():
        if DOC_READ.search(line) and TMP_SINK.search(line):
            return (
                "doc text fetched/searched into /tmp outlives the task and leaks into later tasks. Save it inside "
                "the task dir instead: user-given refs via `sources.py add <task> <url>`, search hits via "
                "`sources.py add <task> <url> --origin search` (they wait in ref/candidates/ until the user approves)."
            )
    for name in sorted(multi_flag_vars(cmd)):
        if unquoted_use(cmd, name):
            return (
                f"${name} holds several flags but zsh does not word-split unquoted variables, so "
                f"lark-cli receives them as one argument ('unknown flag'). Write the flags out, "
                f"or use ${{={name}}} if you really mean splitting."
            )
    return None


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    msg = check((payload.get("tool_input") or {}).get("command") or "")
    if msg:
        print(f"blocked by feishu-doc-rewrite guard_lark.py: {msg}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
