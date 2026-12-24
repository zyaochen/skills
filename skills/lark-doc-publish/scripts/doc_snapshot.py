#!/usr/bin/env python3
"""Fetch a Feishu doc (with block ids) into <task>/snap/ and record it as the drift baseline.

python3 doc_snapshot.py <task_dir> [--doc URL] [--tag before]
"""

import argparse
import sys

import lark


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("task_dir")
    ap.add_argument("--doc", help="URL or token; defaults to the one in .docstate.json")
    ap.add_argument("--tag", default="snap")
    a = ap.parse_args(argv)
    state = lark.load_state(a.task_dir)
    doc = a.doc or state.get("doc")
    if not doc:
        sys.exit("no --doc and no doc in .docstate.json")
    if a.doc and not state.get("doc"):
        state["doc"] = a.doc
        lark.save_state(a.task_dir, state)
    xml, rev = lark.fetch(doc)
    path = lark.save_snapshot(a.task_dir, a.tag, xml, rev)
    blocks = lark.top_blocks(xml)
    print(f"revision {rev} -> {path}")
    print(f"title: {lark.title_of(xml)}")
    print(
        f"blocks {len(blocks)} | whiteboards {xml.count('<whiteboard')} | images {xml.count('<img')} "
        f"| links {xml.count('<a href')} | tables {xml.count('<table')}"
    )


if __name__ == "__main__":
    main()
