#!/usr/bin/env python3
"""Static privacy & anti-leak scanner for the public skills repository.

Checks all tracked/workspace text files under skills/ and dev/ for:
  - Hardcoded secrets / private keys / chat/open IDs
  - Corporate domains, internal tools, and employer identifiers
  - Personal emails, usernames, local home paths, and real corporate doc links

Usage:
  python3 scripts/check_privacy.py              # scan entire repo
  python3 scripts/check_privacy.py --staged     # scan git-staged files (for pre-commit)
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".pytest_cache", ".ruff_cache"}
SKIP_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".pdf", ".zip", ".pyc", ".woff2", ".ico"}
SELF_PATH = "scripts/check_privacy.py"

RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "private_key",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    ),
    (
        "hardcoded_secret",
        re.compile(
            r"""(?i)(?:api[_-]?key|cli_secret|app_secret|client_secret|access_token|bearer)\s*[:=]\s*["'][A-Za-z0-9_\-\.]{20,}["']"""
        ),
    ),
    (
        "corp_email",
        re.compile(r"[A-Za-z0-9._%+-]+@(?:bytedance\.com|tiktok\.com|larksuite\.com)", re.I),
    ),
    (
        "corp_domain",
        re.compile(
            r"(?:code\.byted\.org|byted\.org|bytedance\.(?:net|com|my\.larkoffice\.com|sg\.larkoffice\.com|larkoffice\.com|feishu\.cn)|byteintl\.net|tiktok-row\.net|bytetech\.info|gf-preview)",
            re.I,
        ),
    ),
    (
        "corp_tool_or_brand",
        re.compile(
            r"\b(?:bytedcli|bytenpm|bnpm|ttarch|aeolus|ByteDoc|ByteCloud|ByteDTS|Volcengine|CorpLink|llm-relay|agentbuddy|mira-cli|VGeo|VRegion|Abase2?)\b",
            re.I,
        ),
    ),
    (
        "real_feishu_doc_url",
        re.compile(
            r"https?://[a-zA-Z0-9.-]*(?:feishu\.cn|larkoffice\.com|larksuite\.com)/(?:docx|wiki|base|sheets|drive|file|mindnotes)/[A-Za-z0-9]{15,}"
        ),
    ),
    (
        "lark_entity_id",
        re.compile(r"\b(?:ou|oc|on|om)_[0-9a-f]{20,}\b"),
    ),
    (
        "local_home_path",
        re.compile(r"/Users/(?:bytedance|chenziyao)|~/aiops(?:/|\b)"),
    ),
    (
        "personal_handle",
        re.compile(r"\b(?:chenziyao|ziyao\.chen)\b|陈子尧", re.I),
    ),
    (
        "private_ip",
        re.compile(r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b"),
    ),
]

# Known safe false positives (e.g., medical Cochrane Database in life-decision-guide).
ALLOWLIST: list[tuple[str, re.Pattern[str]]] = [
    ("skills/life-decision-guide/", re.compile(r"Database", re.I)),
    ("skills/feishu-doc-rewrite/SKILL.md", re.compile(r"ou_xxx")),
]


def is_allowed(rel: str, rule: str, line: str) -> bool:
    for prefix, pat in ALLOWLIST:
        if rel.startswith(prefix) and pat.search(line):
            return True
    return False


def collect_files(staged: bool) -> list[Path]:
    if staged:
        res = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
            cwd=REPO_ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        out = []
        for raw in res.stdout.splitlines():
            p = REPO_ROOT / raw.strip()
            if p.is_file() and raw.strip() != SELF_PATH and p.suffix.lower() not in SKIP_EXTS:
                out.append(p)
        return out

    files: list[Path] = []
    for sub in ("skills", "dev", "README.md"):
        target = REPO_ROOT / sub
        if target.is_file():
            files.append(target)
        elif target.is_dir():
            for p in sorted(target.rglob("*")):
                if any(part in SKIP_DIRS for part in p.parts):
                    continue
                if p.is_file() and p.suffix.lower() not in SKIP_EXTS:
                    files.append(p)
    return files


def scan_file(path: Path) -> list[tuple[str, int, str, str]]:
    rel = path.relative_to(REPO_ROOT).as_posix()
    findings: list[tuple[str, int, str, str]] = []
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return findings
    for idx, line in enumerate(text.splitlines(), 1):
        for rule_name, pat in RULES:
            m = pat.search(line)
            if m and not is_allowed(rel, rule_name, line):
                findings.append((rel, idx, rule_name, m.group(0)))
    return findings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Scan public skills repo for corporate/private leaks.")
    ap.add_argument("--staged", action="store_true", help="only scan git-staged files")
    args = ap.parse_args(argv)

    all_findings: list[tuple[str, int, str, str]] = []
    for path in collect_files(args.staged):
        all_findings.extend(scan_file(path))

    if not all_findings:
        scope = "staged files" if args.staged else "skills/, dev/, README.md"
        print(f"check_privacy: PASS (0 findings across {scope})")
        return 0

    print(f"check_privacy: FAIL ({len(all_findings)} finding(s))", file=sys.stderr)
    for rel, idx, rule, match in all_findings:
        print(f"  {rel}:{idx} [{rule}] {match}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
