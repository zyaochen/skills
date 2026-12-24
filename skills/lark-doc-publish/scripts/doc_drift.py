#!/usr/bin/env python3
"""Check whether the online doc changed since our last snapshot or write.

Run before every write. Exit 0 = unchanged, 1 = someone edited it (diff printed),
2 = no baseline. Edits by the author are intent: merge them into the draft, never overwrite.

    python3 doc_drift.py <task_dir>
"""

import argparse
import sys
from pathlib import Path

import lark


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("task_dir")
    ap.add_argument("--save", action="store_true", help="save the current online version as a snapshot")
    a = ap.parse_args(argv)
    state = lark.load_state(a.task_dir)
    if not state.get("doc") or not state.get("last_seen_path"):
        print("no baseline: run doc_snapshot.py first")
        return 2
    xml, rev = lark.fetch(state["doc"])
    base_rev = state.get("last_seen_revision")
    if rev == base_rev:
        print(f"unchanged at revision {rev}")
        return 0
    old_path = Path(state["last_seen_path"])
    if not old_path.is_absolute():
        old_path = Path(a.task_dir) / old_path
    old = old_path.read_text()
    diff = lark.text_diff(old, xml)
    print(f"DRIFT: revision {base_rev} -> {rev}; {len(diff)} diff lines (text level)")
    for line in diff:
        print(line[:200])
    if not diff:
        print("(text identical: likely format-only or figure edits; still re-check figures)")
    if a.save:
        print("saved", lark.save_snapshot(a.task_dir, "drift", xml, rev))
    return 1


if __name__ == "__main__":
    sys.exit(main())
