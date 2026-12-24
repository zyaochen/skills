# skills

我在用的 15 个 agent skill，给 Claude Code / Cursor / Codex 加手脚——写和改技术文档、画编辑部风与手绘风纯 SVG、出 Markdown 电子书、安全写回飞书文档与画板、跑自主工程循环、排本机故障，也顺手追问方案、答生活决策。每个目录一份 `SKILL.md`，规定 agent 什么时候触发、怎么干、怎么算干完。

## 装

```bash
git clone https://github.com/zyaochen/skills.git
ln -s "$PWD/skills/skills/editorial-figure" ~/.claude/skills/editorial-figure
```

不要软链 `skills/` 整层，要链到 `skills/<name>` 本身；`git pull` 即生效。

## 一览

### 写作、配图与研究（平台无关）

| skill | 干什么 |
|---|---|
| [writing-style-optimizer](skills/writing-style-optimizer/SKILL.md) | 技术写作与文风门禁：按体裁（长文/方案/复盘/分享/汇报/SOP/README）与受众分档（`exec`/`partner`/`expert`）做结构、去 AI 腔、降密与主线速读检查 |
| [doc-source-gate](skills/doc-source-gate/SKILL.md) | 文档来源隔离与交付门禁（Markdown & DocxXML 通用）：每任务独立 `SOURCES.json` 白名单、去 AI 腔、图表数字对账与 `.docgate_waivers` 豁免 |
| [editorial-figure](skills/editorial-figure/SKILL.md) | 编辑部风格纯 SVG 技术配图：模型只写内容 spec，脚本按 15 种图型确定性排版、配色、走线与 lint 校验（博客/电子书/README/飞书通用） |
| [sketch-figure](skills/sketch-figure/SKILL.md) | 手绘风纯 SVG 配图：零依赖标准库，按 7 种图型生成确定性 Excalidraw 风格图与 Chrome 预览 |
| [md-book-series](skills/md-book-series/SKILL.md) | GitHub Markdown 电子书系列流水线：建仓脚手架、章节质量门禁、计算校验与 MkDocs 站点生成 |
| [source-distillation](skills/source-distillation/SKILL.md) | 多源材料蒸馏（长文主线与纪念碑谷档案双模式）：把多源原始材料收束为主线长文或可探索档案 |

### 飞书传输与系列托管（按需组合）

| skill | 干什么 |
|---|---|
| [lark-doc-publish](skills/lark-doc-publish/SKILL.md) | 飞书文档与画板统一安全传输层：基线快照、线上漂移检查、块级写回（禁 `overwrite`）、画板覆写备份回滚（`wb_publish.py`）与防错 hook |
| [lark-series-builder](skills/lark-series-builder/SKILL.md) | 飞书单版本系列文档生产：整套起稿、重写、批量提质、线上漂移防线与独立事实审计 |
| [lark-dual-series](skills/lark-dual-series/SKILL.md) | 飞书双版本系列（`w`/`p`）增量维护：泄露防线、多角色索引同步、块级 `.STOP` 推送与跨租户搬运 |

### 工程、工具与决策

| skill | 干什么 |
|---|---|
| [evidence-loop](skills/evidence-loop/SKILL.md) | 自主工程循环：机械裁判按约定判定做完，每次改动要么保留要么回滚 |
| [session-resume](skills/session-resume/SKILL.md) | 跨会话续跑：检索本地 Claude Code / Cursor 会话记录，提炼可验证的 Handoff 上下文 |
| [mac-doctor](skills/mac-doctor/SKILL.md) | 本机 Mac 通用只读诊断：关机/强重启/panic、重启前中断的 Claude Code 会话、Wi-Fi/路由/DNS 探测、开发磁盘大户与 `cursor-hooks` |
| [grilling](skills/grilling/SKILL.md) | 按 design tree 逐轮追问方案、决策或想法，直到没有隐含假设（含「grill me」触发） |
| [skill-guide-writer](skills/skill-guide-writer/SKILL.md) | 给已有 skill、工具、插件写 Quick Start 和升级说明，本地证据优先 |
| [life-decision-guide](skills/life-decision-guide/SKILL.md) | 基于《高性价比人生指南》离线快照回答生活选择，注明出处 |

## 依赖

按上手门槛从高到低：

| skill | 需要 |
|---|---|
| lark-doc-publish、lark-series-builder、lark-dual-series | 登录后的 `lark-cli`（`--as user` 身份）；画板 `wb-check` 可选 Node（`npx @larksuite/whiteboard-cli`） |
| lark-series-builder 本地预览 | macOS Quick Look |
| evidence-loop | Python 3.8+、git 2.20+；形式化模式另需 Java 11+ |
| md-book-series | Python 3.10+、git；本地预览静态站另需 MkDocs Material |
| editorial-figure、sketch-figure | Python 3.10+ 标准库；本地导 PNG 预览另需 Chrome / Chromium（`editorial-figure` 亦支持 `rsvg-convert`） |
| source-distillation | Pillow 可选；macOS 上未装则回退 `sips` |
| mac-doctor | macOS + Python 3.8+ 标准库 |
| writing-style-optimizer、doc-source-gate、session-resume、skill-guide-writer、life-decision-guide、grilling | Python 3.8+ 标准库即可 |

## 测试

在仓库根目录跑：

```bash
python3 scripts/check_privacy.py                            # 敏感信息与本机路径扫描（已接 .githooks/pre-commit）
python3 -B -m unittest discover -s dev/evidence-loop/tests -p 'test_*.py'
python3 -B -m unittest discover -s dev/editorial-figure     -p 'test_*.py'
python3 dev/editorial-figure/gen_spec_doc.py --check
python3 -B -m unittest discover -s dev/sketch-figure        -p 'test_*.py'
python3 -B -m unittest discover -s dev/session-resume       -p 'test_*.py'
python3 -B -m unittest discover -s dev/md-book-series       -p 'test_*.py'
python3 -B -m unittest discover -s skills/md-book-series/assets/repo/tools -p 'test_*.py'
python3 -B -m unittest discover -s skills/md-book-series/assets/repo/docs-site -p 'test_*.py'
python3 -B -m unittest discover -s dev/source-distillation  -p 'test_*.py'
python3 -B -m unittest discover -s dev/writing-style-optimizer -p 'test_*.py'
python3 -B -m unittest discover -s dev/doc-source-gate      -p 'test_*.py'
python3 -B -m unittest discover -s dev/lark-doc-publish     -p 'test_*.py'
python3 -B -m unittest discover -s dev/lark-series-builder/tests -p 'test_*.py'
bash skills/lark-series-builder/scripts/selftest.sh         # 期望输出 SELFTEST OK
python3 -B -m unittest discover -s dev/lark-dual-series/tests -p 'test_*.py'
python3 skills/lark-dual-series/scripts/lint_hardcode.py    # 期望输出 hardcode 0
python3 -B -m unittest discover -s dev/mac-doctor           -p 'test_*.py'
python3 -B -m unittest discover -s dev/life-decision-guide  -p 'test_*.py'
```

测试放在 `dev/<name>/`，靠相对路径反向引用 `skills/<name>`。装的时候不用带。

## 限制

- 所有写飞书的动作都在你确认后才真写：`lark-doc-publish` 的 `doc_patch.py`、`doc_rebuild.py`、`wb_publish.py put` 默认 dry-run，加 `--yes` 才落笔。
- `evidence-loop` 在独立 worktree 跑长任务，回主分支前等你批准。
- `dev/editorial-figure/eval/results/` 是 2026 年评测的原始输出，说明当时表现，不是效果承诺。
- `grilling` 期间模型只问不答；`evidence-loop` 的裁判只校验约定达成，不评价代码好坏。

## 排障

| 现象 | 怎么办 |
|---|---|
| 装了不触发 | 软链要指到 `skills/<name>` 目录本身而不是父目录，再开一个新会话 |
| 测试找不到 skill | 必须在仓库根目录跑，`dev/<name>` 靠相对路径引用 `skills/<name>` |
| 写飞书报权限错 | `lark-cli auth status`，确认 user 已登录且有文档和画板的写权限 |

## 许可

自写部分 MIT，见 [LICENSE](LICENSE)。

两个改编自上游的 skill 沿用上游许可：

- `life-decision-guide` — [eternity4719/HowToLiveBetter](https://github.com/eternity4719/HowToLiveBetter) @ `24e3d67` · Unlicense
- `grilling` — [mattpocock/skills](https://github.com/mattpocock/skills) 早期快照 · MIT
