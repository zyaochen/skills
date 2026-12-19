"""对比两份文档的正文、画板数和标签分布，用于跨账号搬运后的验收，或核对 w、p 两版只差内部段落。
用法：python3 verify_port.py TOKEN_A TOKEN_B [--profile-a A] [--profile-b B]
输出 text equal/DIFF（DIFF 时给出第一个差异点前后 30 字）、画板数、标签计数差异。
"""
import argparse, json, os, re, subprocess
from collections import Counter
from _common import LARK_CLI, assert_profile

ap = argparse.ArgumentParser()
ap.add_argument('a'); ap.add_argument('b')
ap.add_argument('--profile-a'); ap.add_argument('--profile-b')
x = ap.parse_args()
assert_profile(x.profile_a); assert_profile(x.profile_b)
ENV = dict(os.environ, LARKSUITE_CLI_NO_UPDATE_NOTIFIER='1', LARKSUITE_CLI_NO_SKILLS_NOTIFIER='1')


def fetch(doc, profile):
    cmd = [LARK_CLI] + (['--profile', profile] if profile else []) + ['docs', '+fetch', '--as', 'user', '--doc', doc]
    r = subprocess.run(cmd, capture_output=True, text=True, env=ENV)
    try:
        return json.loads(r.stdout)['data']['document']['content']
    except Exception:
        raise SystemExit(f'fetch {doc} 失败:\n{r.stdout[-600:]}\n{r.stderr[-600:]}')


p, w = fetch(x.a, x.profile_a), fetch(x.b, x.profile_b)
tp, tw = [re.sub(r'\s+', '', re.sub(r'<[^>]+>', '', s)) for s in (p, w)]
print('text', len(tp), len(tw), 'equal' if tp == tw else 'DIFF')
if tp != tw:
    i = next((k for k in range(min(len(tp), len(tw))) if tp[k] != tw[k]), min(len(tp), len(tw)))
    print(' first diff at', i, '|', tp[max(0, i - 30):i + 30], '|', tw[max(0, i - 30):i + 30])
print('whiteboards', p.count('<whiteboard'), w.count('<whiteboard'))
cp, cw = Counter(re.findall(r'<(\w+)', p)), Counter(re.findall(r'<(\w+)', w))
print('tag diffs', {k: (cp[k], cw[k]) for k in set(cp) | set(cw) if cp[k] != cw[k]})
