#!/usr/bin/env python3
"""Apply audit findings (spec/findings/NN.json) to a book repo, with guards.

  python3 apply_findings.py <repo> <findings.json> [--dry] [--reject id,id] [--only id,id]

Each finding: {file, kind, severity, old, new, why, evidence}. Ids are "<NN>#<index>".
Guards: `old` must occur exactly once in the target file; a non-cite/case/fact/math finding
must keep every number of `old`; a finding that is not kind "cite" must keep every [[n]](url).
"""

import json
import re
import sys
from pathlib import Path

NUM = re.compile(r"\d+(?:[.,]\d+)*")
CITE = re.compile(r"\[\[\d+\]\]\([^)]+\)")


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    repo, fpath = Path(argv[0]), Path(argv[1])
    dry = "--dry" in argv
    reject = set()
    only = None
    for i, a in enumerate(argv):
        if a == "--reject":
            reject = set(argv[i + 1].split(","))
        if a == "--only":
            only = set(argv[i + 1].split(","))
    stem = fpath.stem
    items = json.loads(fpath.read_text(encoding="utf-8"))
    ok = bad = skipped = 0
    for i, f in enumerate(items):
        fid = f"{stem}#{i}"
        if fid in reject or (only is not None and fid not in only):
            skipped += 1
            continue
        target = repo / f["file"]
        if not target.is_file():
            print(f"MISS {fid} no file {f['file']}")
            bad += 1
            continue
        text = target.read_text(encoding="utf-8")
        old, new, kind = f["old"], f["new"], f.get("kind", "")
        n = text.count(old)
        if n != 1:
            print(f"SKIP {fid} old occurs {n} times: {old[:60]!r}")
            bad += 1
            continue
        if kind not in ("cite", "case", "fact", "math"):
            lost = set(NUM.findall(old)) - set(NUM.findall(new))
            if lost:
                print(f"SKIP {fid} drops numbers {sorted(lost)}")
                bad += 1
                continue
        if kind != "cite" and set(CITE.findall(old)) - set(CITE.findall(new)):
            print(f"SKIP {fid} drops citations")
            bad += 1
            continue
        if not dry:
            target.write_text(text.replace(old, new, 1), encoding="utf-8")
        ok += 1
        print(f"{'DRY ' if dry else 'OK  '}{fid} [{kind}/{f.get('severity')}] {f['why'][:80]}")
    print(f"{ok} applied, {bad} failed, {skipped} skipped")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
