"""初始化数据目录：python3 init_home.py
已有 registry.json 时只检查字段，不覆盖。新环境会从 assets/profiles/dual-variant/registry.example.json 复制一份模板，
里面的 token 都是占位，要换成真实值（向维护者要现行的 registry.json，或按 references/dual-variant/registry.md 逐项填）。
"""
import json, os, shutil
from _common import HOME, WORK, FA, SKILL, VARIANTS

os.makedirs(FA, exist_ok=True)
p = os.path.join(HOME, 'registry.json')
if not os.path.exists(p):
    shutil.copy(os.path.join(SKILL, 'assets', 'profiles', 'dual-variant', 'registry.example.json'), p)
    print('已复制模板到', p, '，token 是占位，填好再用')
R = json.load(open(p))
need = ['current', 'archived', 'titles', 'layers', 'next_number', 'roles', 'style',
        'w_only', 'no_edit', 'pointer_only', 'known_exceptions']
miss = [k for k in need if k not in R]
print('HOME', HOME)
print('文档数', *[f'{v} {len(R.get("current", {}).get(v, {}))}' for v in VARIANTS], 'next_number', R.get('next_number'))
print('缺字段', miss or '无')
print('w_folder', R.get('w_folder') or '未配置（create.sh 会把 w 版落在默认目录）')
print('leak_patterns', len(R.get('leak_patterns', [])), '条' + ('' if R.get('leak_patterns') else '（建议补上内部系统名）'))
