#!/usr/bin/env python3
"""Scaffold a book repository and its spec directory, or create the chapter stubs.

  python3 init_book.py <repo> --spec <spec> --prefix CTL --title SRE-Control \
      --stages 控制论底座,过载与准入 --github-user yourname [--author NAME] [--description TEXT]
  python3 init_book.py <repo> --spec <spec> --stubs

The first form writes book.json (unless it exists, then it is reused), copies the shared tools,
site and CI files into <repo>, and the brief templates into <spec>. Existing files are never
overwritten; they are reported as "keep". The second form reads section 4 of <spec>/MAINLINE.md
and creates book/NN-slug.md with only the H1 line for every chapter that does not exist yet.
"""

import argparse
import datetime
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
# Dot paths are stored without the dot so the skill packager keeps them.
RENAME = {"github": ".github", "gitignore": ".gitignore"}
SKIP = {"__pycache__", ".ruff_cache", ".DS_Store"}
STUB_LINE = re.compile(r"^- (?:总览：)?`(README\.md|\d\d-[a-z0-9-]+\.md)` → `(# [^`]+)`", re.MULTILINE)


def template_files(root):
    for p in sorted(root.rglob("*")):
        if p.is_file() and not SKIP & set(p.relative_to(root).parts):
            yield p


def target_of(rel):
    parts = list(rel.parts)
    parts[0] = RENAME.get(parts[0], parts[0])
    out = Path(*parts)
    return out.with_suffix("") if out.suffix == ".tmpl" else out


def render(text, values):
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", str(v))
    left = re.findall(r"\{\{(\w+)\}\}", text)
    if left:
        raise KeyError(f"unfilled placeholders {sorted(set(left))}")
    return text


def install(src_root, dst_root, values):
    for src in template_files(src_root):
        rel = src.relative_to(src_root)
        dst = dst_root / target_of(rel)
        if dst.exists():
            print(f"keep   {dst}")
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix == ".tmpl":
            dst.write_text(render(src.read_text(encoding="utf-8"), values), encoding="utf-8")
        else:
            shutil.copy2(src, dst)
        print(f"create {dst}")


def git_user():
    out = subprocess.run(["git", "config", "user.name"], capture_output=True, text=True, check=False)
    return out.stdout.strip()


def book_config(repo, a):
    path = repo / "book.json"
    if path.is_file():
        cfg = json.loads(path.read_text(encoding="utf-8"))
        print(f"keep   {path} (flags other than --spec are ignored)")
        return cfg
    missing = [f for f in ("prefix", "title", "stages", "github_user") if not getattr(a, f)]
    if missing:
        sys.exit(f"no book.json yet; pass --{' --'.join(m.replace('_', '-') for m in missing)}")
    cfg = {
        "title": a.title,
        "repo": repo.name,
        "github_user": a.github_user,
        "author": a.author or git_user(),
        "description": a.description or "（一句话简介）",
        "prefix": a.prefix,
        "stages": [s.strip() for s in a.stages.split(",") if s.strip()],
        "min_chars": 20000,
        "max_chars": 48000,
        "min_figs": 8,
        "min_refs": 15,
        "min_runbook_items": 8,
    }
    repo.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"create {path}")
    return cfg


def values_for(cfg, repo, spec):
    stages = cfg["stages"]
    min_chars, max_chars = cfg.get("min_chars", 20000), cfg.get("max_chars", 48000)
    return {
        "title": cfg["title"],
        "repo": cfg.get("repo", repo.name),
        "github_user": cfg["github_user"],
        "author": cfg.get("author", ""),
        "description": cfg.get("description", ""),
        "prefix": cfg["prefix"],
        "year": datetime.date.today().year,
        "nav_stages": "\n".join(f"    {s}: {s}" for s in [*stages, "索引"]),
        "stage_list": "、".join(f"`{s}`" for s in stages),
        "first_stage": stages[0],
        "figs": f"{cfg.get('min_figs', 8) + 1:02d}",
        "target_refs": cfg.get("min_refs", 15) + 1,
        "target_chars": f"{min_chars + 4000:,}–{max_chars - 10000:,}",
        "repo_dir": repo,
        "spec_dir": spec,
    }


def make_stubs(repo, spec):
    sys.path.insert(0, str(ASSETS / "repo" / "tools"))
    import check_book

    cfg = json.loads((repo / "book.json").read_text(encoding="utf-8"))
    check_book.configure(cfg)
    rows = STUB_LINE.findall((spec / "MAINLINE.md").read_text(encoding="utf-8"))
    rows = [(f, h) for f, h in rows if f != "01-example-slug.md"]
    if not rows:
        sys.exit("no `NN-slug.md` → `# title` lines in MAINLINE.md section 4")
    bad = 0
    for fname, head in rows:
        m = check_book.HEADING.match(head)
        if not m or (fname != "README.md" and m.group(1) != fname[:2]) or m.group(2) not in check_book.STAGES:
            print(f"bad    {fname}: {head}")
            bad += 1
            continue
        dst = repo / "book" / fname
        if dst.exists():
            print(f"keep   {dst}")
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(head + "\n", encoding="utf-8")
        print(f"create {dst}")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("repo")
    ap.add_argument("--spec", required=True)
    ap.add_argument("--stubs", action="store_true")
    ap.add_argument("--prefix")
    ap.add_argument("--title")
    ap.add_argument("--stages", help="comma-separated stage names in reading order, without 索引")
    ap.add_argument("--github-user")
    ap.add_argument("--author")
    ap.add_argument("--description")
    a = ap.parse_args(argv)
    repo, spec = Path(a.repo).expanduser().resolve(), Path(a.spec).expanduser().resolve()
    if a.stubs:
        return make_stubs(repo, spec)
    cfg = book_config(repo, a)
    values = values_for(cfg, repo, spec)
    install(ASSETS / "repo", repo, values)
    install(ASSETS / "spec", spec, values)
    for d in (repo / "book" / "assets", repo / "figures", spec / "calc", spec / "refs", spec / "findings"):
        d.mkdir(parents=True, exist_ok=True)
    print(f"next: fill {spec}/MAINLINE.md and CHAPTERS.md, then rerun with --stubs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
