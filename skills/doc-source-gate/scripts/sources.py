#!/usr/bin/env python3
"""Per-task source registry: which documents a draft may cite and quote (Markdown & DocxXML).

ref/SOURCES.json lists every source the task may use. Only `approved` sources feed the draft;
search hits wait as `candidate` until the user confirms them; `revoked` sources must never appear
again, and derived tasks inherit that verdict. doc_gate.py fails a draft that links anything else.

Platform-agnostic: works with local Markdown/text files, generic URLs, and (via optional sibling
lark-doc-publish) Feishu/Lark URLs.

    python3 sources.py add <task> <url-or-file> [--origin user|search] [--title T] [--alias TOKEN] [--no-fetch]
    python3 sources.py approve <task> <token>... [--no-fetch]
    python3 sources.py revoke <task> <token> --reason R
    python3 sources.py inherit <task> --from <parent_task>
    python3 sources.py adopt <task> <draft>
    python3 sources.py list <task> [--paths]
"""

import argparse
import datetime
import json
import os
import re
import shutil
import sys
from pathlib import Path

SOURCES_FILE = Path("ref") / "SOURCES.json"
CANDIDATE_DIR = Path("ref") / "candidates"
STATE_FILE = ".docstate.json"
ORIGINS = ("user", "search", "derived", "adopted")

FEISHU_LINK = re.compile(
    r'(?:href="|]\()(https?://[^"/)\s]*(?:larkoffice|feishu|larksuite)\.[a-z.]+/'
    r'(?:docx|docs|wiki|sheets|base|file|mindnotes|slides)/([A-Za-z0-9]+)[^")\s]*)'
)
CITE_DOC = re.compile(r'<cite\b[^>]*\btype="doc"[^>]*>')
CASE_ID = re.compile(r"(?<![\w&#])#(\d{1,4})(?![\dA-Za-z])")


class SourceFetchError(RuntimeError):
    pass


def _load_state(task_dir):
    p = Path(task_dir) / STATE_FILE
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _attr(tag, name):
    m = re.search(rf'\b{name}="([^"]*)"', tag)
    return m.group(1) if m else None


def _title_of(text):
    m = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.DOTALL)
    if m:
        return re.sub(r"<[^>]+>", "", m.group(1)).strip()
    m = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    return m.group(1).strip() if m else ""


def _resolve_lark_module():
    candidates = []
    env = os.environ.get("LARK_DOC_PUBLISH_SCRIPTS")
    if env:
        candidates.append(Path(env))
    candidates.append(Path(__file__).resolve().parents[2] / "lark-doc-publish" / "scripts")
    candidates.append(Path.home() / ".claude" / "skills" / "lark-doc-publish" / "scripts")
    for d in candidates:
        if (d / "lark.py").is_file():
            if str(d) not in sys.path:
                sys.path.insert(0, str(d))
            import lark
            return lark
    raise SourceFetchError("lark.py not found; install lark-doc-publish (or pass --no-fetch for offline registration)")


def _is_feishu_url(url):
    return bool(re.search(r"https?://[^/]*(?:larkoffice|feishu|larksuite)\.[a-z.]+/", str(url or "")))


def link_token(url):
    s = str(url or "")
    m = re.search(r"/(?:docx|docs|wiki|sheets|base|file|mindnotes|slides)/([A-Za-z0-9]+)", s)
    if m:
        return m.group(1)
    p = Path(s)
    if not s.startswith("http") and p.name:
        return re.sub(r"[^A-Za-z0-9_.-]+", "-", p.stem).strip("-") or "local"
    return s


def path_of(task_dir):
    return Path(task_dir) / SOURCES_FILE


def load(task_dir):
    p = path_of(task_dir)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def save(task_dir, reg):
    p = path_of(task_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def init(task_dir, doc):
    """Create an empty registry; the task's own doc is always allowed."""
    reg = load(task_dir)
    if reg is None:
        reg = {"self": [link_token(doc)] if doc else [], "sources": []}
        save(task_dir, reg)
    return reg


def tokens_of(entry):
    return [entry["token"]] + entry.get("aliases", [])


def find(reg, token):
    return next((e for e in reg["sources"] if token in tokens_of(e)), None)


def today():
    return datetime.date.today().isoformat()


def _fetch_feishu(url):
    lark = _resolve_lark_module()
    try:
        return lark.fetch(url, with_ids=False)
    except lark.LarkError as exc:
        raise SourceFetchError(str(exc)) from exc


def add(task_dir, url, origin="user", title=None, aliases=(), fetch=True, note=None):
    """Register a source (local file, URL, or Feishu URL). user -> approved; search -> candidate."""
    if origin not in ORIGINS:
        raise ValueError(f"origin must be one of {ORIGINS}")
    reg = load(task_dir) or init(task_dir, _load_state(task_dir).get("doc"))
    token = link_token(url)
    entry = find(reg, token)
    if entry and entry["status"] == "revoked":
        raise ValueError(f"{token} was revoked ({entry.get('reason')}); un-revoke it by hand only if the user asks")
    status = "approved" if origin == "user" else "candidate"
    if entry is None:
        entry = {"token": token, "url": url, "origin": origin, "status": status, "added": today()}
        reg["sources"].append(entry)
    elif origin == "user" and entry["status"] == "candidate":
        entry.update(origin="user", status="approved", approved=today())
    for a in aliases:
        if a not in tokens_of(entry):
            entry.setdefault("aliases", []).append(a)
    if title:
        entry["title"] = title
    if note:
        entry["note"] = note

    src_path = Path(str(url)).expanduser()
    if fetch and not str(url).startswith("http") and src_path.is_file():
        folder = Path("ref") if entry["status"] == "approved" else CANDIDATE_DIR
        (Path(task_dir) / folder).mkdir(parents=True, exist_ok=True)
        rel = folder / src_path.name
        shutil.copy2(src_path, Path(task_dir) / rel)
        entry["path"] = str(rel)
        entry.setdefault("title", _title_of(src_path.read_text(encoding="utf-8", errors="replace")) or src_path.stem)
    elif fetch and _is_feishu_url(url):
        xml, rev = _fetch_feishu(url)
        folder = Path("ref") if entry["status"] == "approved" else CANDIDATE_DIR
        (Path(task_dir) / folder).mkdir(parents=True, exist_ok=True)
        rel = folder / f"{token}.xml"
        (Path(task_dir) / rel).write_text(xml, encoding="utf-8")
        entry.update(path=str(rel), revision=rev)
        entry.setdefault("title", _title_of(xml))
    save(task_dir, reg)
    return entry


def approve(task_dir, token, fetch=True):
    """candidate -> approved. Moves the text out of ref/candidates/, or fetches it if there is none yet."""
    reg = load(task_dir)
    entry = reg and find(reg, token)
    if not entry:
        raise ValueError(f"{token} is not registered")
    if entry["status"] == "revoked":
        raise ValueError(f"{token} is revoked; it cannot be approved")
    entry.update(status="approved", approved=today())
    old = entry.get("path")
    if old and Path(old).parts[:2] == CANDIDATE_DIR.parts:
        new = Path("ref") / Path(old).name
        (Path(task_dir) / old).rename(Path(task_dir) / new)
        entry["path"] = str(new)
    elif not old and fetch and _is_feishu_url(entry.get("url", "")):
        xml, rev = _fetch_feishu(entry["url"])
        rel = Path("ref") / f"{entry['token']}.xml"
        (Path(task_dir) / rel).write_text(xml, encoding="utf-8")
        entry.update(path=str(rel), revision=rev)
        entry.setdefault("title", _title_of(xml))
    save(task_dir, reg)
    return entry


def revoke(task_dir, token, reason, origin="search"):
    """Block a source for good. origin only labels a token that was never registered (usually a search hit)."""
    reg = load(task_dir) or init(task_dir, _load_state(task_dir).get("doc"))
    entry = find(reg, token)
    if entry is None:
        entry = {"token": token, "url": None, "origin": origin, "added": today()}
        reg["sources"].append(entry)
    entry.update(status="revoked", reason=reason, revoked=today())
    old = entry.pop("path", None)
    if old and (Path(task_dir) / old).exists():
        (Path(task_dir) / old).unlink()
    save(task_dir, reg)
    return entry


def inherit(task_dir, parent_dir):
    """Carry approved sources (as derived, copying their text) and revocations; drop candidates."""
    parent = load(parent_dir)
    if parent is None:
        raise ValueError(f"{parent_dir} has no {SOURCES_FILE}; run `sources.py adopt` there first")
    reg = load(task_dir) or init(task_dir, _load_state(task_dir).get("doc"))
    reg["self"] = sorted(set(reg["self"]) | set(parent.get("self", [])))
    up = str(Path(parent_dir).resolve())
    if up not in reg.setdefault("parents", []):
        reg["parents"].append(up)
    taken = []
    for pe in parent["sources"]:
        mine = find(reg, pe["token"])
        if mine and pe["status"] == "revoked" and mine["status"] != "revoked":
            mine.update(status="revoked", reason=pe.get("reason"), revoked=pe.get("revoked"), inherited_from=up)
            old = mine.pop("path", None)
            if old and (Path(task_dir) / old).exists():
                (Path(task_dir) / old).unlink()
            taken.append(mine)
        if pe["status"] == "candidate" or mine:
            continue
        entry = {k: v for k, v in pe.items() if k != "path"}
        entry.update(inherited_from=up, added=today())
        if pe["status"] == "approved":
            entry["origin"] = "derived"
            src = pe.get("path") and Path(parent_dir) / pe["path"]
            if src and src.exists():
                dst = Path("ref") / src.name
                (Path(task_dir) / "ref").mkdir(parents=True, exist_ok=True)
                (Path(task_dir) / dst).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
                entry["path"] = str(dst)
        reg["sources"].append(entry)
        taken.append(entry)
    save(task_dir, reg)
    return taken


def doc_refs(text):
    """(token, url-or-title) for every doc link and doc cite in a Markdown or DocxXML draft."""
    out = [(tok, url) for url, tok in FEISHU_LINK.findall(text)]
    for m in CITE_DOC.finditer(text):
        tok = _attr(m.group(0), "doc-id")
        if tok:
            out.append((tok, _attr(m.group(0), "title") or tok))
    return out


def adopt(task_dir, draft_text):
    """Bootstrap a registry for a task that predates it: every linked doc becomes a candidate."""
    reg = load(task_dir) or init(task_dir, _load_state(task_dir).get("doc"))
    added = []
    for tok, url in doc_refs(draft_text):
        if tok in reg["self"] or find(reg, tok):
            continue
        entry = {"token": tok, "url": url, "origin": "adopted", "status": "candidate", "added": today()}
        m = re.search(r'href="' + re.escape(url) + r'"[^>]*>(.*?)</a>', draft_text, re.DOTALL)
        if m and re.sub(r"<[^>]+>", "", m.group(1)).strip():
            entry["title"] = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        reg["sources"].append(entry)
        added.append(entry)
    save(task_dir, reg)
    return added


def corpus(task_dir, reg):
    """Text a fact may come from: approved sources plus original snapshots of the doc itself."""
    parts = []
    for e in reg["sources"]:
        p = e.get("path") and Path(task_dir) / e["path"]
        if e["status"] == "approved" and p and p.exists():
            parts.append(p.read_text(encoding="utf-8", errors="replace"))
    snap_dir = Path(task_dir) / "snap"
    if snap_dir.is_dir():
        for pat in ("orig_*.xml", "orig_*.md", "orig_*.txt"):
            parts += [p.read_text(encoding="utf-8", errors="replace") for p in sorted(snap_dir.glob(pat))]
    return "\n".join(parts)


def _plain(text):
    return re.sub(r"<[^>]+>", " ", text)


def upstream_revoked(reg, depth=5, seen=None):
    """Revocations recorded in parent tasks, read live so a later revoke upstream still turns this gate red."""
    seen = seen if seen is not None else set()
    out = {}
    for parent in reg.get("parents", []):
        if parent in seen or depth == 0:
            continue
        seen.add(parent)
        preg = load(parent)
        if preg is None:
            continue
        out.update(upstream_revoked(preg, depth - 1, seen))
        for e in preg["sources"]:
            if e["status"] == "revoked":
                out.update({t: dict(e, inherited_from=parent) for t in tokens_of(e)})
    return out


def findings(task_dir, draft_text):
    """Gate findings as (severity, message)."""
    reg = load(task_dir)
    refs = doc_refs(draft_text)
    if reg is None:
        if not refs:
            return []
        n = len({t for t, _ in refs})
        msg = f"sources: draft cites {n} doc(s) but {SOURCES_FILE} is missing; "
        return [("MED", msg + "run `sources.py adopt . <draft>` and have the user approve each one")]
    out, seen = [], set()
    upstream = upstream_revoked(reg)
    for tok, label in refs:
        if tok in seen or tok in reg["self"]:
            continue
        seen.add(tok)
        e = find(reg, tok)
        if tok in upstream and (e is None or e["status"] != "revoked"):
            u = upstream[tok]
            out.append(("HIGH", f"sources: {label} was revoked upstream in {u['inherited_from']} ({u.get('reason')})"))
        elif e is None:
            out.append(("MED", f"sources: {label} is not in {SOURCES_FILE}; register it (`sources.py add`) or drop it"))
        elif e["status"] == "revoked":
            out.append(("HIGH", f"sources: {label} was revoked on {e.get('revoked')} ({e.get('reason')}); remove it"))
        elif e["status"] == "candidate":
            out.append(
                ("MED", f"sources: {label} is still a candidate (origin: {e['origin']}); the user has not approved it")
            )
    text = _plain(corpus(task_dir, reg))
    missing = sorted({c for c in CASE_ID.findall(_plain(draft_text)) if not re.search(rf"#{c}(?!\d)", text)}, key=int)
    if missing:
        ids = ", ".join("#" + c for c in missing)
        out.append(("LOW", f"sources: case id(s) {ids} appear in no approved source or original snapshot"))
    stray = [
        str(p.relative_to(task_dir))
        for p in sorted((Path(task_dir) / "ref").glob("*"))
        if p.is_file()
        and p.name not in ("SOURCES.json", "NOTES.md")
        and not any(e.get("path") == str(p.relative_to(task_dir)) for e in reg["sources"])
    ]
    if stray:
        out.append(("LOW", f"sources: unregistered file(s) in ref/: {', '.join(stray)}"))
    return out


def table(reg):
    rows = ["| 文档 | 来源 | 状态 | 备注 |", "|---|---|---|---|"]
    label = {"user": "用户给的", "search": "搜索召回", "derived": "上游任务继承", "adopted": "旧草稿里已有"}
    for e in reg["sources"]:
        name = e.get("title") or e["token"]
        note = e.get("reason") or e.get("note") or ""
        rows.append(f"| {name} ({e['token']}) | {label.get(e['origin'], e['origin'])} | {e['status']} | {note} |")
    return "\n".join(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("task")
    p.add_argument("url")
    p.add_argument("--origin", default="user", choices=["user", "search"])
    p.add_argument("--title")
    p.add_argument("--alias", action="append", default=[])
    p.add_argument("--note")
    p.add_argument("--no-fetch", action="store_true")
    p = sub.add_parser("approve")
    p.add_argument("task")
    p.add_argument("tokens", nargs="+")
    p.add_argument("--no-fetch", action="store_true")
    p = sub.add_parser("revoke")
    p.add_argument("task")
    p.add_argument("token")
    p.add_argument("--reason", required=True)
    p.add_argument("--origin", default="search", choices=["user", "search", "adopted"])
    p = sub.add_parser("inherit")
    p.add_argument("task")
    p.add_argument("--from", dest="parent", required=True)
    p = sub.add_parser("adopt")
    p.add_argument("task")
    p.add_argument("draft")
    p = sub.add_parser("list")
    p.add_argument("task")
    p.add_argument("--paths", action="store_true", help="only approved files, one per line (sub-agent read list)")
    a = ap.parse_args(argv)

    try:
        if a.cmd == "add":
            e = add(a.task, a.url, a.origin, a.title, a.alias, not a.no_fetch, a.note)
            print(f"{e['status']}: {e['token']} {e.get('title') or ''} {e.get('path') or ''}".rstrip())
        elif a.cmd == "approve":
            for tok in a.tokens:
                print("approved:", approve(a.task, tok, not a.no_fetch)["token"])
        elif a.cmd == "revoke":
            print("revoked:", revoke(a.task, a.token, a.reason, a.origin)["token"])
        elif a.cmd == "inherit":
            for e in inherit(a.task, a.parent):
                print(f"{e['status']}: {e['token']} {e.get('title') or ''}".rstrip())
        elif a.cmd == "adopt":
            added = adopt(a.task, Path(a.draft).read_text(encoding="utf-8"))
            for e in added:
                print(f"candidate: {e['token']} {e.get('title') or ''} {e['url']}")
            print(f"{len(added)} candidate(s); ask the user once with the whole list, then `approve` / `revoke`")
        elif a.cmd == "list":
            reg = load(a.task)
            if reg is None:
                sys.exit(f"{path_of(a.task)} not found")
            if a.paths:
                for e in reg["sources"]:
                    if e["status"] == "approved" and e.get("path"):
                        print(Path(a.task).resolve() / e["path"])
            else:
                print(table(reg))
    except (ValueError, SourceFetchError) as err:
        sys.exit(str(err))
    return 0


if __name__ == "__main__":
    sys.exit(main())
