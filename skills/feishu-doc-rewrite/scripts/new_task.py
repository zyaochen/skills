#!/usr/bin/env python3
"""Create a doc task directory with the standard layout and a first snapshot.

    python3 new_task.py <slug> --doc <url> [--genre share] [--audience partner] [--root DIR] [--ref URL ...] [--from PARENT] [--no-fetch]

The task goes to <root>/<slug>; root is --root, else $DOC_TASK_ROOT, else the current directory.
Layout: TASK.md (checklist), .docstate.json, ref/SOURCES.json, snap/ ref/ fig/out/ preview/.
--ref registers a document the user gave as an approved source (repeatable); --from inherits the
approved sources and revocations of an earlier task this doc is derived from (see sources.py).
"""

import argparse
import datetime
import os
import sys
from pathlib import Path

import lark
import sources

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "TASK.md"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("slug")
    ap.add_argument("--doc", required=True)
    ap.add_argument("--genre", default="share")
    ap.add_argument("--audience", default="partner", choices=["exec", "partner", "expert"])
    ap.add_argument("--root", default=os.environ.get("DOC_TASK_ROOT") or ".")
    ap.add_argument("--ref", action="append", default=[], help="reference doc the user gave (approved source)")
    ap.add_argument("--from", dest="parent", help="earlier task dir whose sources this task inherits")
    ap.add_argument("--no-fetch", action="store_true")
    a = ap.parse_args(argv)
    task = Path(a.root).expanduser().resolve() / a.slug
    if (task / lark.STATE_FILE).exists():
        sys.exit(f"{task} already has {lark.STATE_FILE}; reuse it")
    if a.parent and sources.load(Path(a.parent).expanduser()) is None:
        sys.exit(f"--from {a.parent}: no {sources.SOURCES_FILE}; run `sources.py adopt` there first")
    for sub in ("snap", "ref", "fig/out", "preview"):
        (task / sub).mkdir(parents=True, exist_ok=True)
    (task / "TASK.md").write_text(
        TEMPLATE.read_text().format(
            slug=a.slug,
            doc=a.doc,
            genre=a.genre,
            audience=a.audience,
            date=datetime.date.today().isoformat(),
            tools=HERE,
        )
    )
    lark.save_state(task, {"doc": a.doc, "genre": a.genre, "audience": a.audience})
    sources.init(task, a.doc)
    print(f"created {task}")
    if a.parent:
        for e in sources.inherit(task, Path(a.parent).expanduser()):
            print(f"inherited {e['status']}: {e['token']} {e.get('title') or ''}".rstrip())
    for url in a.ref:
        e = sources.add(task, url, "user", fetch=not a.no_fetch)
        print(f"ref approved: {e['token']} {e.get('title') or ''}".rstrip())
    if not a.no_fetch:
        xml, rev = lark.fetch(a.doc)
        print("snapshot", lark.save_snapshot(task, "orig", xml, rev))
        print(
            f"title: {lark.title_of(xml)} | whiteboards {xml.count('<whiteboard')} "
            f"| images {xml.count('<img')} | links {xml.count('<a href')}"
        )


if __name__ == "__main__":
    main()
