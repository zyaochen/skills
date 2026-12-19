"""硬编码检查：脚本和样例的代码里不许再出现应该放在 config / registry 的字面量。

  python3 lint_hardcode.py          # 扫 scripts/*.py、scripts/*.sh、examples/*.py，有命中就退出码 1

只看代码和字符串，不看注释和 docstring（说明文字可以举例）。
确实要留的行在行尾加 `# hardcode-ok: 理由`。
命中项该去哪里：
  配色（rgb()、#RRGGBB）         config palette / board
  系列前缀加篇号（LLM-NN）       title_of() / registry roles
  外部工具路径、数据目录          config paths（环境变量可覆盖）
  模板文案和 emoji                config template
"""
import glob, io, os, re, sys, tokenize
from pathlib import Path

SKILL = str(Path(__file__).resolve().parents[2])
RULES = {
    '配色': r'rgb\(\d|#[0-9A-Fa-f]{6}\b',
    '篇号': r'\bLLM-\d',
    '路径': r'/Users/|/home/|/opt/plugins',
    'emoji': '[\U0001F3AF\U0001F4A1\U0001F511\U0001F4CC\U0001F4CE]',
    '模板文案': r'导读 ·|第 \d+ 章 ·|参考文献',
}
PAT = re.compile('|'.join(f'(?P<r{i}>{p})' for i, p in enumerate(RULES.values())))
NAMES = list(RULES)
OK = 'hardcode-ok'


def py_spans(src):
    """返回 Python 文件里需要检查的 (行号, 文本)：字符串字面量（docstring 除外）和其余代码，跳过注释。"""
    out, prev = [], tokenize.NEWLINE
    toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    for i, t in enumerate(toks):
        if t.type == tokenize.COMMENT:
            continue
        if t.type == tokenize.STRING:
            nxt = next((x.type for x in toks[i + 1:] if x.type not in (tokenize.NL, tokenize.COMMENT)), None)
            if prev in (tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT) and nxt in (tokenize.NEWLINE, tokenize.ENDMARKER):
                prev = t.type
                continue   # docstring
        if t.type not in (tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER):
            for k, line in enumerate(t.string.split('\n')):
                out.append((t.start[0] + k, line))
        if t.type not in (tokenize.NL, tokenize.COMMENT):
            prev = t.type
    return out


def sh_spans(src):
    return [(i, ln) for i, ln in enumerate(src.split('\n'), 1) if not ln.lstrip().startswith('#')]


def main():
    files = sorted(
        glob.glob(f'{SKILL}/scripts/dual_variant/*.py')
        + glob.glob(f'{SKILL}/scripts/dual_variant/*.sh')
        + glob.glob(f'{SKILL}/assets/profiles/dual-variant/examples/*.py')
    )
    n = 0
    for f in files:
        if os.path.basename(f) == 'lint_hardcode.py':
            continue
        src = open(f, encoding='utf-8').read()
        lines = src.split('\n')
        spans = py_spans(src) if f.endswith('.py') else sh_spans(src)
        for ln, text in spans:
            if OK in lines[ln - 1]:
                continue
            for m in PAT.finditer(text):
                rule = NAMES[int(m.lastgroup[1:])]
                print(f'{os.path.relpath(f, SKILL)}:{ln} [{rule}] {lines[ln - 1].strip()[:100]}')
                n += 1
    print(f'hardcode {n}')
    sys.exit(1 if n else 0)


if __name__ == '__main__':
    main()
