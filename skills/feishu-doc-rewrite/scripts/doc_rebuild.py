#!/usr/bin/env python3
"""Replace a Feishu doc's body with a local draft, keeping existing whiteboards and images.

Never uses overwrite. Steps: drift check -> append the draft in chunks (kept resources become
@@RES:<token>@@ placeholders) -> move each old whiteboard/image after its placeholder and drop the
placeholder -> verify the old range holds nothing referenced -> delete the old range -> update the
title -> snapshot. Dry-run by default; pass --yes to write.

    python3 doc_rebuild.py <task_dir> <draft.xml> [--yes] [--accept-drift] [--allow-drop]
"""

import argparse
import re
import sys
from pathlib import Path

import lark

PH = "@@RES:{}@@"
PH_RE = re.compile(r'<p id="(\w+)"[^>]*>@@RES:(\w+)@@</p>')
WB_REF = re.compile(r'<whiteboard token="(\w+)"\s*>\s*</whiteboard>')
IMG_REF = re.compile(r'<img\b[^>]*\bsrc="(\w+)"[^>]*/?>')


def prepare_draft(draft, old_resources):
    """Swap references to existing resources for placeholders.

    old_resources: {token_or_src: block_id}. Returns (title, body, referenced, unknown).
    Inline new whiteboards (<whiteboard type="svg">...) are left as content.
    """
    title = lark.title_of(draft)
    body = re.sub(r"<title[^>]*>.*?</title>", "", draft, flags=re.DOTALL).strip()
    referenced, unknown = [], []

    def swap(m):
        tok = m.group(1)
        if tok in old_resources:
            referenced.append(tok)
            return "<p>" + PH.format(tok) + "</p>"
        unknown.append(tok)
        return m.group(0)

    body = WB_REF.sub(swap, body)
    body = IMG_REF.sub(swap, body)
    return title, body, referenced, unknown


def chunk(body, max_chars=9000):
    """Split at top-level element boundaries, preferring to start chunks at <h1>."""
    spans = lark.top_spans(body)
    parts, cur, size = [], [], 0
    for tag, _attrs, s, e in spans:
        piece = body[s:e]
        boundary = tag == "h1" and size > max_chars // 3
        if cur and (size + len(piece) > max_chars or boundary):
            parts.append("".join(cur))
            cur, size = [], 0
        cur.append(piece)
        size += len(piece)
    if cur:
        parts.append("".join(cur))
    return parts


def old_resources_of(blocks):
    res = {}
    for b in blocks:
        if b["tag"] == "whiteboard" and b["token"]:
            res[b["token"]] = b["id"]
        elif b["tag"] == "img" and b["src"]:
            res[b["src"]] = b["id"]
    return res


def plan(task_dir, draft_path, accept_drift):
    state = lark.load_state(task_dir)
    doc = state.get("doc") or sys.exit("no doc in .docstate.json; run new_task.py or doc_snapshot.py")
    xml, rev = lark.fetch(doc)
    base = state.get("last_seen_revision")
    if base is not None and rev != base and not accept_drift:
        print(
            f"ABORT: online revision {base} -> {rev}. Run doc_drift.py, merge the author's edits "
            f"into the draft, then re-run (or --accept-drift once merged)."
        )
        sys.exit(1)
    blocks = lark.top_blocks(xml)
    if not blocks or any(b["id"] is None for b in blocks):
        sys.exit("ABORT: could not resolve ids for every top-level block; fetch with-ids changed shape?")
    res = old_resources_of(blocks)
    title, body, referenced, unknown = prepare_draft(Path(draft_path).read_text(), res)
    return {
        "doc": doc,
        "xml": xml,
        "rev": rev,
        "blocks": blocks,
        "res": res,
        "title": title,
        "old_title": lark.title_of(xml),
        "body": body,
        "referenced": referenced,
        "unknown": unknown,
        "dropped": [t for t in res if t not in referenced],
    }


def report(p, parts):
    print(f"doc revision {p['rev']}: {len(p['blocks'])} old blocks ({p['blocks'][0]['id']} .. {p['blocks'][-1]['id']})")
    print(
        f"draft: {len(parts)} chunks {[len(x) for x in parts]}; keeps {len(p['referenced'])} "
        f"resources; title {'changes' if p['title'] and p['title'] != p['old_title'] else 'unchanged'}"
    )
    if p["unknown"]:
        print(f"ERROR: draft references resources not in the doc: {p['unknown']}")
    if p["dropped"]:
        print(f"WARN: {len(p['dropped'])} old resources not referenced will be deleted: {p['dropped']}")
    dup = {t for t in p["referenced"] if p["referenced"].count(t) > 1}
    if dup:
        print(f"ERROR: resources referenced twice (a block can only move once): {sorted(dup)}")
    return not p["unknown"] and not dup


def execute(task_dir, p, parts):
    doc, first, last = p["doc"], p["blocks"][0]["id"], p["blocks"][-1]["id"]
    lark.save_snapshot(task_dir, "before_rebuild", p["xml"], p["rev"])
    for i, part in enumerate(parts, 1):
        print(f"append {i}/{len(parts)} -> r{lark.update(doc, 'append', content=part)}")
    xml, _ = lark.fetch(doc)
    placeholders = PH_RE.findall(xml)
    if len(placeholders) != len(p["referenced"]):
        sys.exit(
            f"ABORT before deleting anything: found {len(placeholders)} placeholders, "
            f"expected {len(p['referenced'])}. Old content is intact; inspect and clean up."
        )
    for ph_id, tok in placeholders:
        lark.update(doc, "block_move_after", block_id=ph_id, src_block_ids=p["res"][tok])
        lark.update(doc, "block_delete", block_id=ph_id)
        print(f"moved {tok[:8]}")
    xml, _ = lark.fetch(doc)
    seg = xml[xml.index(f'id="{first}"') : xml.index(f'id="{last}"')]
    kept = [t for t in p["referenced"] if t in seg]
    if kept or "@@RES:" in xml:
        sys.exit(f"ABORT: old range still holds kept resources {kept} or placeholders remain")
    print(f"delete old range -> r{lark.update(doc, 'block_delete', start_block_id=first, end_block_id=last)}")
    if p["title"] and p["title"] != p["old_title"]:
        lark.update(doc, "str_replace", pattern=p["old_title"], content=p["title"])
        print("title updated")
    xml, rev = lark.fetch(doc)
    path = lark.save_snapshot(task_dir, "after_rebuild", xml, rev)
    state = lark.load_state(task_dir)
    state["last_write_revision"] = rev
    lark.save_state(task_dir, state)
    print(f"done at revision {rev}; snapshot {path}; rollback: docs +history-revert to r{p['rev']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("task_dir")
    ap.add_argument("draft")
    ap.add_argument("--yes", action="store_true", help="write (default is dry-run)")
    ap.add_argument("--accept-drift", action="store_true")
    ap.add_argument("--allow-drop", action="store_true", help="allow deleting unreferenced old resources")
    ap.add_argument("--max-chars", type=int, default=9000)
    a = ap.parse_args(argv)
    p = plan(a.task_dir, a.draft, a.accept_drift)
    parts = chunk(p["body"], a.max_chars)
    ok = report(p, parts)
    if not ok or (p["dropped"] and not a.allow_drop):
        hint = "; pass --allow-drop if dropping those resources is intended" if p["dropped"] else ""
        print("not writing: fix the errors above" + hint)
        return 1
    if not a.yes:
        print("dry-run only; re-run with --yes to write")
        return 0
    execute(a.task_dir, p, parts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
