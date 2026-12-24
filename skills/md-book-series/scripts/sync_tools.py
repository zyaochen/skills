#!/usr/bin/env python3
"""Compare the shared tools, site and CI files of a book repository with this skill's template.

  python3 sync_tools.py <repo>           # report: same / differs (+a -b) / missing
  python3 sync_tools.py <repo> --diff    # also print the unified diff of each changed file
  python3 sync_tools.py <repo> --yes     # copy the template version over changed and missing files
  python3 sync_tools.py <repo> --init-config   # write book.json from a legacy check_book.py

Book-specific files (book.json, mkdocs.yml, README.md, LICENSE, tools/arith.py) are never
touched. tools/check_book.py and its test are shared only once the repository has a book.json;
an older book keeps its constants inline and is reported as legacy. --init-config reads those
constants (and the site name and GitHub user from mkdocs.yml) into book.json. With --yes,
`check_book.py --all` runs before and after the copy; any change in its output is printed and
makes the exit code 1, so a migration that changes a verdict is never silent.
Exit 0 when everything matches (or after a --yes that kept the check output), 1 otherwise.
"""

import argparse
import difflib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "repo"
RENAME = {"github": ".github", "gitignore": ".gitignore"}
SKIP = {"__pycache__", ".ruff_cache", ".DS_Store"}
NEEDS_CONFIG = {"tools/check_book.py", "tools/test_check_book.py"}


def shared_files():
    for src in sorted(ASSETS.rglob("*")):
        rel = src.relative_to(ASSETS)
        if src.is_file() and src.suffix != ".tmpl" and not SKIP & set(rel.parts):
            parts = list(rel.parts)
            parts[0] = RENAME.get(parts[0], parts[0])
            yield src, Path(*parts).as_posix()


def legacy_config(repo):
    """book.json fields recovered from an inline-constant check_book.py and mkdocs.yml."""
    src = (repo / "tools" / "check_book.py").read_text(encoding="utf-8")
    prefix = re.search(r'HEADING = re\.compile\(r"\^# (\w+)-', src)
    stages = re.search(r"STAGES = \{(.*?)\}", src, re.DOTALL)
    if not prefix or not stages:
        sys.exit(f"{repo}/tools/check_book.py has no HEADING/STAGES constants to read")
    cfg = {}
    mk = repo / "mkdocs.yml"
    if mk.is_file():
        text = mk.read_text(encoding="utf-8")
        name = re.search(r"^site_name: (.+)$", text, re.MULTILINE)
        url = re.search(r"^repo_url: https://github\.com/([^/\s]+)/([^/\s]+)", text, re.MULTILINE)
        if name:
            cfg["title"] = name.group(1).strip()
        if url:
            cfg["github_user"], cfg["repo"] = url.group(1), url.group(2)
    cfg["prefix"] = prefix.group(1)
    cfg["stages"] = [s for s in re.findall(r'"([^"]+)"', stages.group(1)) if s != "索引"]
    pairs = {
        "MIN_CHARS, MAX_CHARS": ("min_chars", "max_chars"),
        "MIN_FIGS, MIN_REFS, MIN_RUNBOOK_ITEMS": ("min_figs", "min_refs", "min_runbook_items"),
        "MAX_INLINE_BOLD": ("max_inline_bold",),
    }
    for names, keys in pairs.items():
        m = re.search(rf"^{names} = ([\d, ]+)$", src, re.MULTILINE)
        if m:
            cfg.update(zip(keys, (int(v) for v in m.group(1).split(","))))
    return cfg


def check_output(repo):
    cmd = [sys.executable, "tools/check_book.py", "--all"]
    return subprocess.run(cmd, cwd=repo, capture_output=True, text=True, check=False).stdout


def compare(repo, show_diff):
    """Rows of (status, rel, src, dst)."""
    has_config = (repo / "book.json").is_file()
    rows = []
    for src, rel in shared_files():
        dst = repo / rel
        if rel in NEEDS_CONFIG and not has_config:
            rows.append(("legacy", rel, src, dst))
            continue
        if not dst.is_file():
            rows.append(("missing", rel, src, dst))
            continue
        new, old = src.read_text(encoding="utf-8"), dst.read_text(encoding="utf-8")
        if new == old:
            rows.append(("same", rel, src, dst))
            continue
        diff = list(
            difflib.unified_diff(old.splitlines(), new.splitlines(), f"repo/{rel}", f"template/{rel}", lineterm="")
        )
        plus = sum(1 for ln in diff if ln.startswith("+") and not ln.startswith("+++"))
        minus = sum(1 for ln in diff if ln.startswith("-") and not ln.startswith("---"))
        rows.append((f"differs (+{plus} -{minus})", rel, src, dst))
        if show_diff:
            print("\n".join(diff))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("repo")
    ap.add_argument("--diff", action="store_true")
    ap.add_argument("--yes", action="store_true", help="write the template version")
    ap.add_argument("--init-config", action="store_true", help="write book.json from legacy constants")
    a = ap.parse_args(argv)
    repo = Path(a.repo).expanduser().resolve()
    if not (repo / "book").is_dir():
        sys.exit(f"{repo} has no book/ directory")
    if a.init_config:
        path = repo / "book.json"
        if path.exists():
            sys.exit(f"{path} already exists")
        path.write_text(json.dumps(legacy_config(repo), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {path}; review it, then run with --yes")
        return 0
    rows = compare(repo, a.diff)
    gated = a.yes and any(r[1] == "tools/check_book.py" and r[0] not in ("same", "legacy") for r in rows)
    before = check_output(repo) if gated else None
    changed = 0
    for status, rel, src, dst in rows:
        print(f"{status:<18} {rel}")
        if status == "legacy":
            continue
        if status != "same":
            changed += 1
            if a.yes:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
    if any(r[0] == "legacy" for r in rows):
        print("legacy: add book.json (prefix, stages, thresholds from the old constants), then sync again")
    if a.yes:
        print(f"wrote {changed} file(s); run the repo's tests before committing")
        if before is None:
            return 0
        after = check_output(repo)
        if after == before:
            print("check_book.py --all output unchanged")
            return 0
        print("check_book.py --all output changed:")
        print("\n".join(difflib.unified_diff(before.splitlines(), after.splitlines(), "before", "after", lineterm="")))
        print("fix the book or set the threshold in book.json before committing")
        return 1
    print(f"{changed} file(s) differ" + ("; rerun with --diff to read them, --yes to write" if changed else ""))
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main())
