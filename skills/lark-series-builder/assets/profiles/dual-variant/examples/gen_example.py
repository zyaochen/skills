"""doclib 源稿的最小样例。对着模板 registry 试跑：

    export SERIES_HOME=/tmp/llm-series-demo   # 兼容 LLM_SERIES_HOME
    python3 <skill>/scripts/dual_variant/init_home.py
    python3 <skill>/assets/profiles/dual-variant/examples/gen_example.py

产出 $SERIES_HOME/work/w_69.xml、p_69.xml、meta_69.json（账号前缀取 config series.variants）。公开版里不会出现 w_only 段落。
69、68 是模板 registry（assets/profiles/dual-variant/registry.example.json）里的篇号；标题、导读、章标题、📎 段的固定文案都走 config template，不在源稿里手写。
正式源稿照这个结构写，篇幅和章节数按 references/dual-variant/write_brief.md。
样例只有两章，结尾的 style_profile 会报标了 [篇幅] 的 DRIFT，句子太少时 sent_p90 也会偏低，这些是预期的；其余结构类 DRIFT 应为 0。
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / 'scripts' / 'dual_variant'))
from doclib import Doc, C, TPL, title_of

REFS = [
    ('Agrawal et al. GEPA: Reflective Prompt Evolution Can Outperform Reinforcement Learning. arXiv (2025)',
     'https://arxiv.org/abs/2507.19457'),
    ('Khattab et al. DSPy: Compiling Declarative Language Model Calls into Self-Improving Pipelines. arXiv (2023)',
     'https://arxiv.org/abs/2310.03714'),
]

d = Doc(69, title_of(69, '工程', '提示词优化：先定评测集再调提示词'), REFS)
r = d.r

d.opening([
    '提示词靠手改，改完说不清好在哪里，换了模型又要重来。',
    '使用方式：先读导读，要动手的读第 1 章，要上线的读第 2 章。文中版本和基准分数核对于 2026 年 10 月 11 日。',
])

d.guide()
d.UL([
    '<b>反思式改写在小样本上追得上强化学习</b>。GEPA 用模型自己的错误分析改写提示词' + r(1) + '。',
    '<b>把提示词当成可编译的程序更好维护</b>。DSPy 把调用链写成模块，再按指标搜索提示词' + r(2) + '。',
])
d.WB('flowchart LR\n  A["评测集"] --> B["优化循环"]\n  B --> C["留出集验收"]')
d.P(TPL['split_pointer'] + '：评测指标怎么定见 ' + C(68) + ' 第 2 章。')

d.chapter(1, '评测集决定优化方向')
d.P('先有一组固定样本，才能说清一次改动是变好还是变坏。')
d.P(TPL['read_more'] + C(68) + ' 第 2 章（指标和打分方式）。')
d.H2('1.1 优化循环')
d.P('每一轮都用同一组样本打分，分数涨了才保留改动' + r(1, 2) + '。')
d.WB('flowchart LR\n  A["评测集"] --> B["跑一轮"]\n  B --> C["错误分析"]\n  C --> D["改写提示词"]\n  D --> B')
d.P('这一段只给内部读者看，p 版会被去掉。', w_only=True)
d.pitfall('拿优化时用过的样本验收。分数只说明提示词记住了这些题。')

d.chapter(2, TPL['last_chapter_title'])
d.P('优化用过的样本不能再拿来验收，上线前要有一组没见过的样本。')
d.checklist(None, ['留出 20% 样本不参与优化。', '上线前只看留出集的分数。'])
d.summary('先定评测集和留出集，再谈提示词怎么改。', head='全文小结')

d.finish()
