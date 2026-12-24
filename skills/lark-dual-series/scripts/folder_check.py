"""核对工作账号文档是否都在 registry.json 的 w_folder 里。

  python3 folder_check.py          只读：列出不在 w_folder 里的 w 版文档和维护手册
  python3 folder_check.py --fix    把它们 drive +move 进 w_folder

p 版和 archived 不管：p 版归公开账号，淘汰文档在 archive_folder。只用用户身份。
"""
import json, sys, time
from _common import registry, lark_doc


def list_folder(folder):
    files, pt = [], ''
    while True:
        p = {'folder_token': folder, 'page_size': 200}
        if pt:
            p['page_token'] = pt
        d = lark_doc('drive', 'files', 'list', '--params', json.dumps(p))
        if not d.get('ok', True) or 'data' not in d:
            sys.exit(f'列文件夹失败：{json.dumps(d, ensure_ascii=False)[:400]}')
        files += d['data'].get('files', [])
        if not d['data'].get('has_more'):
            return files
        pt = d['data']['next_page_token']


def main():
    R = registry()
    folder = R.get('w_folder')
    if not folder:
        sys.exit('registry.json 没有 w_folder，先补上文件夹 token')
    inside = {f['token'] for f in list_folder(folder)}
    want = {f'w{k}': t for k, t in R['current']['w'].items()}
    if R.get('maintenance_doc'):
        want['维护手册'] = R['maintenance_doc']
    miss = {k: t for k, t in want.items() if t not in inside}
    print(f'w_folder 里 {len(inside)} 个文件，应在 {len(want)} 篇，缺 {len(miss)} 篇')
    for k, t in miss.items():
        print('  OUTSIDE', k, R['titles'].get(k[1:], ''))
    if not miss or '--fix' not in sys.argv:
        sys.exit(1 if miss else 0)
    bad = 0
    for k, t in miss.items():
        d = lark_doc('drive', '+move', '--file-token', t, '--type', 'docx', '--folder-token', folder)
        ok = d.get('ok', True) and 'error' not in json.dumps(d).lower()
        bad += not ok
        print('  MOVE', k, 'OK' if ok else f'FAIL {json.dumps(d, ensure_ascii=False)[:200]}')
        time.sleep(1)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
