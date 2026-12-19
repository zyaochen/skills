#!/usr/bin/env python3
"""Apply a draft to a Feishu doc block by block, keeping every unchanged block (and its comments) intact.

The draft must be built from an online snapshot fetched with block ids. Blocks that keep their id and
change content become block_replace; blocks without an id become block_insert_after the previous block;
ids missing from the draft become block_delete (only with --allow-delete). Order of existing blocks must
not change. Dry-run by default; pass --yes to write.

    python3 doc_patch.py <task_dir> <draft.xml> [--yes] [--accept-drift] [--allow-delete] [--show N]
"""

import argparse
import re
import sys
from pathlib import Path

import lark

ID_ATTR = re.compile(r'\s+(?:id|seq-marker)="[^"]*"')


def segments(xml):
    """Top-level blocks as dicts {tag, id, xml}; list items are their own blocks, title is skipped."""
    out = []
    for tag, attrs, s, e in lark.top_spans(xml):
        if tag == "title":
            continue
        if tag in ("ol", "ul"):
            inner_start = xml.index(">", s) + 1
            inner = xml[inner_start : e - len(f"</{tag}>")]
            for t, a, ls, le in lark.top_spans(inner):
                out.append({"tag": t, "id": lark.attr(a, "id"), "xml": inner[ls:le], "list": tag})
            continue
        out.append({"tag": tag, "id": lark.attr(attrs, "id"), "xml": xml[s:e], "list": None})
    return out


def content_of(seg):
    """XML to send for a new or replaced block: the block's own XML with every id stripped."""
    return ID_ATTR.sub("", seg["xml"])


def wrap_items(segs):
    """Join new segments for one insert; consecutive list items go back inside their <ol>/<ul>.

    New ordered items get seq="auto": Feishu otherwise restarts numbering at 1 mid-list (checked on a scratch doc).
    """
    out, open_list = [], None
    for seg in segs:
        if seg["list"] != open_list:
            if open_list:
                out.append(f"</{open_list}>")
            if seg["list"]:
                out.append(f"<{seg['list']}>")
            open_list = seg["list"]
        xml = content_of(seg)
        if seg["list"] == "ol" and not re.match(r"<li\b[^>]*\sseq=", xml):
            xml = '<li seq="auto"' + xml[3:]
        out.append(xml)
    if open_list:
        out.append(f"</{open_list}>")
    return "".join(out)


def diff_ops(online_xml, draft_xml):
    """Plan ops. Returns (ops, errors). Op: {op, id, anchor, content, old}."""
    online = segments(online_xml)
    draft = segments(draft_xml)
    by_id = {s["id"]: s for s in online if s["id"]}
    errors, ops = [], []
    kept_order = [s["id"] for s in draft if s["id"]]
    unknown = [i for i in kept_order if i not in by_id]
    if unknown:
        errors.append(f"draft has ids not in the online doc (stale snapshot?): {unknown[:5]}")
    online_order = [s["id"] for s in online if s["id"] in set(kept_order)]
    if [i for i in kept_order if i in by_id] != online_order:
        errors.append("existing blocks are reordered in the draft; doc_patch does not move blocks")
    anchor, pending = None, []

    def flush():
        if pending:
            if anchor is None:
                errors.append("new content before the first existing block is not supported")
            ops.append({"op": "insert", "id": None, "anchor": anchor, "content": wrap_items(pending), "old": None})
            pending.clear()

    for seg in draft:
        if not seg["id"]:
            pending.append(seg)
            continue
        flush()
        anchor = seg["id"]
        old = by_id.get(seg["id"])
        if old and old["xml"] != seg["xml"]:
            ops.append({"op": "replace", "id": seg["id"], "anchor": None, "content": wrap_items([seg]), "old": old})
    flush()
    draft_ids = set(kept_order)
    for s in online:
        if s["id"] and s["id"] not in draft_ids:
            ops.append({"op": "delete", "id": s["id"], "anchor": None, "content": None, "old": s})
    return ops, errors


def report(ops, title_change, show):
    counts = {k: sum(o["op"] == k for o in ops) for k in ("replace", "insert", "delete")}
    print(
        f"plan: {counts['replace']} replace, {counts['insert']} insert, {counts['delete']} delete"
        + (f", title -> {title_change[1]!r}" if title_change else "")
    )
    for o in ops[:show]:
        if o["op"] == "replace":
            old = lark.plain_lines(o["old"]["xml"])
            new = lark.plain_lines(o["content"])
            print(f"  ~ {o['id']}: {' '.join(old)[:70]}")
            print(f"    → {' '.join(new)[:70]}")
        elif o["op"] == "insert":
            kind = "whiteboard(svg)" if "<whiteboard" in o["content"] else o["content"][:40]
            print(f"  + after {o['anchor']}: {kind} ({len(o['content'])} chars)")
        else:
            print(f"  - {o['id']} <{o['old']['tag']}>")
    if len(ops) > show:
        print(f"  ... {len(ops) - show} more")


def execute(task_dir, doc, rev, xml, ops, title_change):
    lark.save_snapshot(task_dir, "before_patch", xml, rev)
    # Inserts first: their anchors are original ids, which replace/delete would invalidate.
    for o in sorted(ops, key=lambda o: {"insert": 0, "replace": 1, "delete": 2}[o["op"]]):
        if o["op"] == "insert":
            r = lark.update(doc, "block_insert_after", block_id=o["anchor"], content=o["content"])
        elif o["op"] == "replace":
            r = lark.update(doc, "block_replace", block_id=o["id"], content=o["content"])
        else:
            r = lark.update(doc, "block_delete", block_id=o["id"])
        print(f"{o['op']:7} {o['id'] or o['anchor']} -> r{r}")
    if title_change:
        lark.update(doc, "str_replace", pattern=title_change[0], content=title_change[1])
        print("title updated")
    new_xml, new_rev = lark.fetch(doc)
    path = lark.save_snapshot(task_dir, "after_patch", new_xml, new_rev)
    state = lark.load_state(task_dir)
    state["last_write_revision"] = new_rev
    lark.save_state(task_dir, state)
    print(f"done at revision {new_rev}; snapshot {path}; rollback: docs +history-revert to r{rev}")
    return new_xml


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("task_dir")
    ap.add_argument("draft")
    ap.add_argument("--yes", action="store_true", help="write (default is dry-run)")
    ap.add_argument("--accept-drift", action="store_true")
    ap.add_argument("--allow-delete", action="store_true")
    ap.add_argument("--show", type=int, default=12, help="ops to print in the plan")
    a = ap.parse_args(argv)
    state = lark.load_state(a.task_dir)
    doc = state.get("doc") or sys.exit("no doc in .docstate.json")
    xml, rev = lark.fetch(doc)
    base = state.get("last_seen_revision")
    if base is not None and rev != base and not a.accept_drift:
        print(f"ABORT: online revision {base} -> {rev}. Run doc_drift.py and rebuild the draft from a fresh snapshot.")
        return 1
    draft = Path(a.draft).read_text()
    ops, errors = diff_ops(xml, draft)
    old_title, new_title = lark.title_of(xml), lark.title_of(draft)
    title_change = (old_title, new_title) if new_title and new_title != old_title else None
    report(ops, title_change, a.show)
    for e in errors:
        print("ERROR:", e)
    deletes = [o for o in ops if o["op"] == "delete"]
    if errors or (deletes and not a.allow_delete):
        print("not writing" + ("; pass --allow-delete if removing those blocks is intended" if deletes else ""))
        return 1
    if not ops and not title_change:
        print("nothing to do")
        return 0
    if not a.yes:
        print("dry-run only; re-run with --yes to write")
        return 0
    execute(a.task_dir, doc, rev, xml, ops, title_change)
    return 0


if __name__ == "__main__":
    sys.exit(main())
