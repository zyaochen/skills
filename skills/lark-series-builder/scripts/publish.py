"""Publish one doc: lint, overwrite the Lark doc in place, fetch back, export figure previews.

    python3 publish.py 05             # lint -> overwrite -> drafts/05/pv/figNN.jpg
    python3 publish.py 05 --dry       # lint only
    python3 publish.py 05 --previews  # re-export previews of what is live
    python3 publish.py 05 --force     # overwrite even though the live doc was edited online since the last sync

The token comes from the registry (spec/series.json); never pass one by hand. The live version before the
overwrite is saved to drafts/NN/live_before.xml. drafts/NN/live_synced.xml is the live doc as of the last
publish or pull; if the live doc no longer matches it, someone edited it online and the overwrite would drop
those edits, so publish refuses until they are pulled into the segments (or --force).
A response with result != success (e.g. partial_success
'ViewType(oneof)') usually means unsupported tags slipped in: run normalize.py, rebuild, publish again.
lark-cli runs as --as user only.
"""
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _series import ddir, docs, lark, load  # noqa: E402


def fetch(tok, cwd):
    return lark(['docs', '+fetch', '--as', 'user', '--doc', tok], cwd)['data']['document']['content']


def _flat(xml):
    return re.sub(r'\s+', '', xml)


def guard_online_edits(cur, d, num):
    """Refuse to overwrite edits made online since the last publish/pull, unless --force."""
    synced = os.path.join(d, 'live_synced.xml')
    if not os.path.exists(synced):
        print(f'NOTE no {synced}: cannot tell whether the live doc was edited online; it is saved to live_before.xml')
        return
    with open(synced, encoding='utf-8') as f:
        if _flat(f.read()) == _flat(cur) or '--force' in sys.argv:
            return
    sys.exit(f'the live doc changed since the last publish/pull ({synced}): it was edited online. '
             f'Diff live_before.xml against it, carry those edits into seg/*.xml (or pull.py {num} --force), '
             f'rebuild, then publish. --force overwrites the online edits.')


def previews(tok, d):
    pv = os.path.join(d, 'pv')
    os.makedirs(pv, exist_ok=True)
    xml = fetch(tok, d)
    open(os.path.join(d, 'live.xml'), 'w', encoding='utf-8').write(xml)
    toks = re.findall(r'<whiteboard token="([^"]+)"', xml)
    for i, t in enumerate(toks, 1):
        lark(['whiteboard', '+query', '--as', 'user', '--whiteboard-token', t, '--output_as', 'image',
              '--output', f'./pv/fig{i:02d}.jpg', '--overwrite'], d)
    print(json.dumps({'doc': tok, 'figures': len(toks), 'previews': [f'pv/fig{i:02d}.jpg' for i in range(1, len(toks) + 1)],
                      'live_chars': len(xml)}, ensure_ascii=False))


def main():
    cfg = load()
    num = sys.argv[1]
    d = ddir(cfg, num)
    tok = docs(cfg)[num]['token']
    if '--previews' in sys.argv:
        return previews(tok, d)
    here = os.path.dirname(os.path.abspath(__file__))
    lint = subprocess.run([sys.executable, os.path.join(here, 'lint_doc.py'), num], capture_output=True, text=True)
    print('\n'.join(ln for ln in lint.stdout.splitlines() if ln.startswith(('ERROR', 'SUMMARY'))))
    if lint.returncode != 0:
        sys.exit('lint has ERROR lines; fix the segments, rebuild, then publish')
    if '--dry' in sys.argv:
        return
    cur = fetch(tok, d)
    open(os.path.join(d, 'live_before.xml'), 'w', encoding='utf-8').write(cur)
    guard_online_edits(cur, d, num)
    j = lark(['docs', '+update', '--as', 'user', '--doc', tok, '--command', 'overwrite', '--content', '@doc.xml'], d)
    json.dump(j, open(os.path.join(d, 'publish_resp.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    data = j.get('data', {})
    new = data.get('document', {}).get('new_blocks', [])
    print(json.dumps({'ok': j.get('ok'), 'result': data.get('result'), 'warnings': data.get('warnings'),
                      'new_whiteboards': len([b for b in new if b.get('block_type') == 'whiteboard'])}, ensure_ascii=False))
    if not j.get('ok') or data.get('result') not in (None, 'success'):
        sys.exit('overwrite did not fully succeed, see publish_resp.json (run normalize.py, rebuild, retry)')
    previews(tok, d)
    shutil.copyfile(os.path.join(d, 'live.xml'), os.path.join(d, 'live_synced.xml'))


if __name__ == '__main__':
    main()
