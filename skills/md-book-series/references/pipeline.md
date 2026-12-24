# 流水线：从选题到上线

一本书一个仓库（`<SERIES>/<repo>`，公开）加一个工作区（`<SPEC>`，不进仓库）。主编（主会话）定规范、派活、验收；写手和审计员各管一篇。

## 0. 脚手架

```bash
K=~/.claude/skills/md-book-series/scripts
python3 $K/init_book.py <SERIES>/<repo> --spec <SPEC> --prefix BK --title System-Handbook \
    --stages 基础原理,工程实践,运维演进 --github-user <user> --description "一句话简介"
```

生成的东西：

| 位置 | 文件 | 谁改 |
|---|---|---|
| 仓库 | `book.json` | 主编：前缀、阶段、门禁阈值 |
| 仓库 | `tools/check_book.py`、`tools/test_check_book.py`、`tools/build_figures.py` | 不改，改模板后用 `sync_tools.py` 同步 |
| 仓库 | `docs-site/`、`.github/workflows/` | 不改，同上 |
| 仓库 | `mkdocs.yml`、`README.md`、`LICENSE` | 主编：`nav_stages` 的分组标题、简介 |
| 工作区 | `MAINLINE.md`、`CHAPTERS.md` | 主编填 |
| 工作区 | `WRITER_BRIEF.md`、`AUDIT_BRIEF.md`、`STYLE.md`、`CASES.md`、`PROGRESS.md` | 模板，按本书微调 |
| 工作区 | `calc/`、`refs/`、`findings/`、`logs/` | 写手、审计员产出 |

## 1. 主线与篇目（主编亲写）

- `MAINLINE.md`：一句话主张与读者、核心维度表、与兄弟书的边界、锁定的文件名和 H1、单位口径。第 4 节的行格式固定，`init_book.py --stubs` 和 `spawn.py` 都按它解析。
- `CHAPTERS.md`：每篇一节 `## NN 标题`，写要讲的机制、算例、候选来源（写手必须自己打开核实）、边界。
- 跑 `init_book.py <repo> --spec <SPEC> --stubs` 生成占位文件，标题和阶段不合 `book.json` 的会报 `bad`。

## 2. 试点一篇

先只写一篇（最能代表全书主张的那篇），主编逐段读、重算、核引用，把它写进 `MAINLINE.md` 第 6 节当样板。试点暴露的问题（图型字段、引用格式、文风）改进任务书再放量。

## 3. 写手

```bash
python3 $K/spawn.py prompt write --spec <SPEC> --repo <REPO> 03   # 交给 Agent 工具，或：
python3 $K/spawn.py start write --spec <SPEC> --repo <REPO> 03 05  # 独立 claude -p 进程
```

- 同时最多 3 篇，留余量给主编自己的会话。
- 交付物：正文、`figures/NN-slug/*.json` 和构建好的 SVG、`<SPEC>/calc/NN.py`、`<SPEC>/refs/NN.tsv`。
- 每篇写完在 `PROGRESS.md` 记一行：字符数、引用数、图数、核实过的公开事故、留给审计的疑点。

## 4. 主编验收（每篇）

```bash
cd <REPO>
python3 tools/check_book.py book/NN-slug.md
python3 tools/build_figures.py --check
python3 <SPEC>/calc/NN.py
awk -F'\t' '$3!=200' <SPEC>/refs/NN.tsv
```

门禁绿只是下限。主编还要：读全文；挑关键数字用 python 重算；公开事故逐条打开复盘原文对时间、时长、根因；图上的数字在正文里能找到。

## 5. 审计与回填

```bash
python3 $K/spawn.py start audit --spec <SPEC> --repo <REPO> 03
python3 $K/apply_findings.py <REPO> <SPEC>/findings/03.json --dry
python3 $K/apply_findings.py <REPO> <SPEC>/findings/03.json --reject 03#4,03#7
```

`apply_findings.py` 的护栏：`old` 必须在文件里恰好出现一次；`cite/case/fact/math` 以外的条目不能丢数字；非 `cite` 条目不能丢 `[[n]](url)`。护栏挡不住审计员自己说错，见 [lessons.md](lessons.md)，每条 high 都要主编复核后再放行。

## 6. 索引卷与收尾

- 倒数两篇是索引卷：排障清单总表加案例库、算术速查加 `tools/arith.py`（只用标准库，把各篇 `calc/NN.py` 合并成子命令，配 `test_arith.py` 断言书中算例）。
- 案例库由主编从全书原文自己抽，逐条核时长；子 Agent 抽会漏、会转述走样。
- `book/README.md`（NN-00 总览）、仓库 `README.md` 的篇数、图数、清单数与实际一致。

## 7. 上线

- 分支 + PR，CI（ruff、单测、`check_book.py --all`、`mkdocs build --strict`）绿后等用户一句「合入」。
- 新阶段的篇目上线时，在 `mkdocs.yml` 的 `extra.nav_stages` 加回该阶段。
- 合入后复查线上页面；系列首页和个人主页的卡片如果统计篇数、图数，同步改。

## 维护已有的书

```bash
python3 $K/sync_tools.py <REPO>          # same / differs / missing / legacy
python3 $K/sync_tools.py <REPO> --diff
python3 $K/sync_tools.py <REPO> --yes    # 再跑仓库自己的单测和 check_book.py --all
```

`legacy` 表示这本书的 `check_book.py` 还把前缀和阈值写在常量里。迁移：

```bash
python3 $K/sync_tools.py <REPO> --init-config   # 从旧常量和 mkdocs.yml 写出 book.json，读一遍
python3 $K/sync_tools.py <REPO> --yes           # 换成模板版本，前后各跑一次 check_book.py --all
```

`--yes` 会比较替换前后 `check_book.py --all` 的输出，有变化就打印差异并以 1 退出。旧书的规则更少，迁移后可能多出 ERROR：在同一个 PR 里修正文，或在 `book.json` 里把对应阈值（如 `max_inline_bold`）设成现状并在 PR 里写明，不要拆开。
