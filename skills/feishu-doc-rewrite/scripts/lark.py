"""Shared helpers for Feishu doc tasks: lark-cli calls, top-level block parsing, task state."""

import difflib
import json
import os
import re
import subprocess
import time
from pathlib import Path

LARK_ENV = {"LARKSUITE_CLI_NO_UPDATE_NOTIFIER": "1", "LARKSUITE_CLI_NO_SKILLS_NOTIFIER": "1"}
STATE_FILE = ".docstate.json"
VOID_TAGS = {"br", "col", "hr", "img"}
TAG_RE = re.compile(r"<(/?)(\w+)([^>]*?)(/?)>")


class LarkError(RuntimeError):
    pass


def doc_token(doc):
    """Accept a URL or a bare token; return the token."""
    m = re.search(r"/(?:docx|wiki)/(\w+)", doc)
    return m.group(1) if m else doc


def run_cli(args, retries=3, pause=2.0):
    """Run lark-cli with an argument list (never a shell string) and return parsed JSON."""
    env = dict(os.environ, **LARK_ENV)
    last = ""
    for _ in range(retries):
        proc = subprocess.run(["lark-cli"] + args, capture_output=True, text=True, env=env, check=False)
        last = (proc.stdout or "") + (proc.stderr or "")
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            time.sleep(pause)
            continue
        if data.get("ok"):
            return data
        err = data.get("error") or {}
        if "unknown flag" in str(err) or "permission" in str(err).lower():
            break
        time.sleep(pause)
    raise LarkError(f"lark-cli {' '.join(args[:4])} failed: {last[:600]}")


def fetch(doc, with_ids=True):
    args = ["docs", "+fetch", "--as", "user", "--doc", doc_token(doc)]
    if with_ids:
        args += ["--detail", "with-ids"]
    d = run_cli(args)["data"]["document"]
    return d["content"], d.get("revision_id")


def update(doc, command, **kw):
    """docs +update; kw keys map to flags (block_id -> --block-id). Returns new revision."""
    args = ["docs", "+update", "--as", "user", "--doc", doc_token(doc), "--command", command]
    for k, v in kw.items():
        if v is not None:
            args += ["--" + k.replace("_", "-"), str(v)]
    return run_cli(args)["data"]["document"].get("revision_id")


def top_spans(xml):
    """Top-level elements as (tag, attrs, start, end) spans."""
    spans, depth, start, head = [], 0, 0, None
    for m in TAG_RE.finditer(xml):
        close, tag, attrs, selfclose = m.groups()
        if close:
            depth -= 1
            if depth == 0 and head:
                spans.append((head[0], head[1], start, m.end()))
                head = None
            continue
        if depth == 0:
            start, head = m.start(), (tag, attrs)
            if selfclose or tag in VOID_TAGS:
                spans.append((tag, attrs, start, m.end()))
                head = None
                continue
        if not (selfclose or tag in VOID_TAGS):
            depth += 1
    return spans


def attr(attrs, name):
    m = re.search(rf'\b{name}="([^"]*)"', attrs)
    return m.group(1) if m else None


def top_blocks(xml):
    """Real top-level docx blocks (list items are blocks; <ol>/<ul> wrappers are not).

    Returns dicts: {tag, id, token, src}. The title block is skipped.
    """
    out = []
    for tag, attrs, s, e in top_spans(xml):
        if tag == "title":
            continue
        if tag in ("ol", "ul"):
            inner = xml[s:e]
            for li in re.finditer(r"<li\b([^>]*)>", inner):
                out.append({"tag": "li", "id": attr(li.group(1), "id"), "token": None, "src": None})
            continue
        out.append({"tag": tag, "id": attr(attrs, "id"), "token": attr(attrs, "token"), "src": attr(attrs, "src")})
    return out


def title_of(xml):
    m = re.search(r"<title[^>]*>(.*?)</title>", xml, re.DOTALL)
    return m.group(1) if m else None


def plain_lines(xml):
    """Readable text lines for diffs: resources become [WB token]/[IMG src], links keep text."""
    t = re.sub(r' id="\w+"', "", xml)
    t = re.sub(r'<whiteboard[^>]*token="(\w+)"[^>]*>(</whiteboard>)?', r"\n[WB \1]\n", t)
    t = re.sub(r'<img[^>]*src="(\w+)"[^>]*/?>', r"\n[IMG \1]\n", t)
    t = re.sub(r'<a href="[^"]*">(.*?)</a>', r"\1⟨L⟩", t)
    t = re.sub(r"</(p|li|h\d|tr|callout|title|th|td)>", "\n", t)
    t = re.sub(r"<(h\d)[^>]*>", lambda m: "#" * int(m.group(1)[1]) + " ", t)
    t = re.sub(r"<[^>]+>", "", t)
    return [ln.strip() for ln in t.split("\n") if ln.strip()]


def text_diff(old_xml, new_xml, context=0):
    return list(
        difflib.unified_diff(plain_lines(old_xml), plain_lines(new_xml), "before", "now", lineterm="", n=context)
    )


def load_state(task_dir):
    p = Path(task_dir) / STATE_FILE
    return json.loads(p.read_text()) if p.exists() else {}


def save_state(task_dir, state):
    p = Path(task_dir) / STATE_FILE
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1))


def save_snapshot(task_dir, tag, xml, revision):
    snap = Path(task_dir) / "snap"
    snap.mkdir(parents=True, exist_ok=True)
    path = snap / f"{tag}_r{revision}.xml"
    path.write_text(xml)
    state = load_state(task_dir)
    state.setdefault("snapshots", []).append({"tag": tag, "revision": revision, "path": str(path)})
    state["last_seen_revision"] = revision
    state["last_seen_path"] = str(path)
    save_state(task_dir, state)
    return path
