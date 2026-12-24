#!/usr/bin/env python3
"""Feishu/Lark whiteboard safe transport: wrap, wb-check, put (dry-run -> backup -> write), preview, restore.

Decoupled transport layer for editorial-figure / custom SVGs: handles all lark-cli & whiteboard-cli
interactions, token validation, pre-put lint (reusing sibling editorial-figure), automatic backup,
and post-write preview export.

  wb_publish.py wrap k1.svg [-o wrapped.xml]
  wb_publish.py wb-check k1.svg [-o preview.png]
  wb_publish.py put TOKEN k1.svg [--profile full|render] [--yes]
  wb_publish.py preview TOKEN -o k1.lark.png
  wb_publish.py restore TOKEN BACKUP.json --yes
"""
import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

WBCLI = shlex.split(os.environ.get('LFIG_WBCLI', 'npx -y @larksuite/whiteboard-cli@^0.2.12'))
LARK = shlex.split(os.environ.get('LFIG_LARK_CLI', 'lark-cli'))
STATE = os.path.expanduser(os.environ.get('LFIG_STATE', '~/.cache/lark-figure'))
TRIES = 3
TOKEN = re.compile(r'[A-Za-z0-9_-]+')


class ToolError(RuntimeError):
    pass


def _print(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=1))


def _resolve_lfig_lint():
    """Import lfig.lint from sibling editorial-figure (or EDITORIAL_FIGURE_SCRIPTS)."""
    candidates = []
    env = os.environ.get('EDITORIAL_FIGURE_SCRIPTS') or os.environ.get('LARK_FIGURE_SCRIPTS')
    if env:
        candidates.append(Path(env))
    skills_root = Path(__file__).resolve().parents[2]
    candidates.append(skills_root / 'editorial-figure' / 'scripts')
    candidates.append(Path.home() / '.claude' / 'skills' / 'editorial-figure' / 'scripts')
    for d in candidates:
        if (d / 'lfig' / 'lint.py').is_file():
            if str(d) not in sys.path:
                sys.path.insert(0, str(d))
            from lfig.lint import PROFILES, lint, summarize
            return lint, summarize, PROFILES
    return None, None, ('full', 'render')


def check_token(token):
    """Tokens end up in file names under /tmp and the backup dir, so anything but [A-Za-z0-9_-] is refused."""
    if not isinstance(token, str) or not TOKEN.fullmatch(token):
        raise ToolError(
            f'whiteboard token {token!r} is not valid; expected letters, digits, "_" or "-" only '
            '(copy it from <whiteboard token="…"> in `lark-cli docs +fetch` output)'
        )
    return token


def _run(cmd, timeout=180):
    try:
        return subprocess.run(cmd, cwd='/tmp', capture_output=True, text=True, timeout=timeout, check=False)
    except FileNotFoundError as e:
        raise ToolError(f'{cmd[0]} not found; install it (see references/whiteboard.md)') from e
    except subprocess.TimeoutExpired as e:
        raise ToolError(f'{" ".join(cmd[:4])} timed out after {timeout}s') from e


def render_png(svg_path, png_path):
    r = _run(WBCLI + ['-i', os.path.abspath(svg_path), '-f', 'svg', '-o', os.path.abspath(png_path)])
    if r.returncode or not os.path.exists(png_path):
        raise ToolError(f'whiteboard-cli render failed: {(r.stderr or r.stdout)[-400:]}')
    return png_path


def wb_check(svg_path):
    """whiteboard-cli --check: the board's own text-overflow / node-overlap detector. Returns list of issues."""
    r = _run(WBCLI + ['-i', os.path.abspath(svg_path), '-f', 'svg', '--check'])
    out = (r.stdout or '').strip()
    try:
        data = json.loads(out[out.index('{'):]) if '{' in out else {}
    except ValueError:
        data = {}
    if r.returncode and not data:
        raise ToolError(f'whiteboard-cli --check failed: {(r.stderr or r.stdout)[-400:]}')
    check = (data.get('data') or {}).get('check') or {}
    return check.get('issues') or []


def _lark(*args):
    return _run(LARK + list(args))


def _ok(r):
    try:
        return json.loads(r.stdout).get('ok') is True
    except ValueError:
        return '"ok": true' in (r.stdout or '')


def backup(token):
    """Save the board's current raw nodes so a bad put can be rolled back with `wb_publish.py restore`."""
    check_token(token)
    os.makedirs(os.path.join(STATE, 'bak'), exist_ok=True)
    dst = os.path.join(STATE, 'bak', f'{token}-{int(time.time())}.json')
    tmp = f'/tmp/lfig_bak_{token}.json'
    r = _lark('whiteboard', '+query', '--whiteboard-token', token, '--output_as', 'raw', '--output', tmp,
              '--overwrite', '--as', 'user')
    if r.returncode or not os.path.exists(tmp):
        raise ToolError(f'backup of {token} failed (need read permission?): {(r.stderr or r.stdout)[-300:]}')
    shutil.move(tmp, dst)
    return dst


def put(token, svg_path, dry=False):
    """Overwrite a whiteboard with an SVG. Always dry-runs first; real write only when dry=False."""
    check_token(token)
    staged = f'/tmp/lfig_put_{token}.svg'
    shutil.copy(os.path.abspath(svg_path), staged)
    base = ['whiteboard', '+update', '--whiteboard-token', token, '--source', '@' + staged,
            '--input_format', 'svg', '--overwrite', '--as', 'user']
    r = _lark(*base, '--dry-run')
    if r.returncode:
        raise ToolError(f'dry-run rejected: {(r.stderr or r.stdout)[-400:]}')
    if dry:
        return {'dry_run': True, 'request': r.stdout[-600:]}
    bak = backup(token)
    err = ''
    for i in range(TRIES):
        r = _lark(*base)
        if _ok(r):
            return {'ok': True, 'token': token, 'backup': bak}
        err = (r.stderr or r.stdout)[-400:]
        time.sleep(4 * (i + 1))
    raise ToolError(f'put failed after {TRIES} tries (backup at {bak}): {err}')


def restore(token, raw_path):
    check_token(token)
    staged = f'/tmp/lfig_restore_{token}.json'
    with open(raw_path, encoding='utf-8') as f:
        data = json.load(f)
    with open(staged, 'w', encoding='utf-8') as f:
        json.dump(data if 'nodes' in data else {'nodes': data}, f, ensure_ascii=False)
    r = _lark('whiteboard', '+update', '--whiteboard-token', token, '--source', '@' + staged,
              '--input_format', 'raw', '--overwrite', '--as', 'user')
    if not _ok(r):
        raise ToolError(f'restore failed: {(r.stderr or r.stdout)[-400:]}')
    return {'ok': True}


def preview(token, out_path):
    """Export what Lark actually renders. Retries once after 2 s: a fresh write is not always readable at once."""
    check_token(token)
    stem = f'/tmp/lfig_prev_{token}_{int(time.time())}'
    for i in range(TRIES):
        _lark('whiteboard', '+query', '--whiteboard-token', token, '--output_as', 'image', '--output', stem,
              '--overwrite', '--as', 'user')
        for ext in ('.jpg', '.png', ''):
            if os.path.exists(stem + ext) and os.path.getsize(stem + ext) > 0:
                shutil.move(stem + ext, out_path)
                return out_path
        time.sleep(2 * (i + 1))
    raise ToolError(f'preview export of {token} failed; check read permission and token')


def cmd_wrap(a):
    with open(a.svg, encoding='utf-8') as f:
        svg = f.read().strip()
    wrapped = '<whiteboard type="svg">' + svg + '</whiteboard>'
    if a.out:
        out_path = os.path.abspath(a.out)
        os.makedirs(os.path.dirname(out_path) or '.', exist_ok=True)
        with open(out_path, 'w', encoding='utf-8') as f:
            f.write(wrapped + '\n')
        _print({'ok': True, 'out': out_path, 'bytes': len(wrapped.encode('utf-8'))})
        return 0
    print(wrapped)
    return 0


def cmd_wb_check(a):
    try:
        issues = wb_check(a.svg)
        filtered = [i for i in issues if i.get('type') != 'node-overlap']
        res = {'ok': not filtered, 'wb_check': filtered, 'wb_overlaps': len(issues) - len(filtered)}
        if a.out:
            res['png'] = render_png(a.svg, a.out)
        _print(res)
        return 0 if res['ok'] else 1
    except ToolError as e:
        _print({'ok': False, 'error': str(e)})
        return 2


def cmd_put(a):
    lint_fn, summarize_fn, _ = _resolve_lfig_lint()
    if lint_fn is not None:
        with open(a.svg, encoding='utf-8') as f:
            summary = summarize_fn(lint_fn(f.read(), a.profile))
        if not summary['ok']:
            _print({'ok': False, 'stage': 'lint', 'profile': a.profile, 'lint': summary})
            return 1
    try:
        res = put(a.token, a.svg, dry=not a.yes)
    except ToolError as e:
        _print({'ok': False, 'stage': 'put', 'error': str(e)})
        return 2
    _print(res)
    return 0


def cmd_preview(a):
    try:
        out = preview(a.token, a.out)
    except ToolError as e:
        _print({'ok': False, 'error': str(e)})
        return 2
    _print({'ok': True, 'out': out})
    return 0


def cmd_restore(a):
    if not a.yes:
        _print({'dry_run': True, 'token': a.token, 'backup': a.backup, 'note': 'pass --yes to restore'})
        return 0
    try:
        _print(restore(a.token, a.backup))
        return 0
    except ToolError as e:
        _print({'ok': False, 'error': str(e)})
        return 2


def main(argv=None):
    _, _, profiles = _resolve_lfig_lint()
    p = argparse.ArgumentParser(prog='wb_publish.py', description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('wrap')
    s.add_argument('svg')
    s.add_argument('-o', '--out')
    s.set_defaults(fn=cmd_wrap)
    s = sub.add_parser('wb-check')
    s.add_argument('svg')
    s.add_argument('-o', '--out', help='optional PNG preview output path')
    s.set_defaults(fn=cmd_wb_check)
    s = sub.add_parser('put')
    s.add_argument('token')
    s.add_argument('svg')
    s.add_argument('--profile', choices=profiles, default='full')
    s.add_argument('--yes', action='store_true', help='actually write (without this, only dry-runs)')
    s.set_defaults(fn=cmd_put)
    s = sub.add_parser('preview')
    s.add_argument('token')
    s.add_argument('-o', '--out', required=True)
    s.set_defaults(fn=cmd_preview)
    s = sub.add_parser('restore')
    s.add_argument('token')
    s.add_argument('backup')
    s.add_argument('--yes', action='store_true')
    s.set_defaults(fn=cmd_restore)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == '__main__':
    sys.exit(main())
