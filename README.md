# skills

一套给 Claude Code、Cursor 与 Codex 用的个人 agent skill，目前收了 15 个，覆盖写作、制图、工程循环与本机排障。

每个目录一份 `SKILL.md`，只做一件事：说清什么时候触发、怎么推进、拿什么脚本验收。写作、配图与校验都和发布平台解耦，可以单独拎一个来用，也可以按需拼成一条流水线。

## 安装

```bash
git clone https://github.com/zyaochen/skills.git
ln -s "$PWD/skills/skills/editorial-figure" ~/.claude/skills/editorial-figure
```

软链要指到 `skills/<name>` 本身，而不是外层的 `skills/` 目录；之后 `git pull` 即同步生效。需要哪个链哪个，不必一次全装。

## 技能一览

### 写作、制图与研究

与发布平台无关，本地 Markdown、博客、电子书、PPT 与在线文档都能直接用。

| skill | 做什么 |
|---|---|
| [writing-style-optimizer](skills/writing-style-optimizer/SKILL.md) | 先立骨架再修字句：按体裁与目标读者调整信息密度，检查主线推进并去掉模板腔 |
| [doc-source-gate](skills/doc-source-gate/SKILL.md) | 守住来源边界与交付底线：隔离每篇文档的引用白名单，统一跑完文风、图表数字与豁免检查 |
| [editorial-figure](skills/editorial-figure/SKILL.md) | 编辑部风格纯 SVG 制图：模型只写内容 spec，由脚本按 15 种图型确定性排版、走线并做几何校验 |
| [sketch-figure](skills/sketch-figure/SKILL.md) | 手绘手账风纯 SVG 配图：零第三方依赖，按 7 种图型生成深浅色通吃的 Excalidraw 风格图 |
| [md-book-series](skills/md-book-series/SKILL.md) | Markdown 电子书系列流水线：建仓脚手架、章节质量校验、多书模板同步与 MkDocs 站点生成 |
| [source-distillation](skills/source-distillation/SKILL.md) | 多源材料蒸馏：精读并核验原始材料，按需要收束为论证长文或纪念碑谷式可探索档案 |

### 飞书传输与系列维护

只在目标平台是飞书时按需挂载，把接口协议和防误操作规则收在一处。

| skill | 做什么 |
|---|---|
| [lark-doc-publish](skills/lark-doc-publish/SKILL.md) | 飞书文档与画板的安全写回层：基线快照、写前漂移比对、块级更新（禁 `overwrite`）与画板备份回滚 |
| [lark-series-builder](skills/lark-series-builder/SKILL.md) | 单版本飞书系列文档生产：统一整套主线、配图与文风，带线上漂移保护与独立事实审计 |
| [lark-dual-series](skills/lark-dual-series/SKILL.md) | 双版本飞书系列增量维护：一份源稿同时产出内部与公开两版，守住泄露防线、多索引同步与跨租户搬运 |

### 工程、排障与决策

| skill | 做什么 |
|---|---|
| [evidence-loop](skills/evidence-loop/SKILL.md) | 带机械裁判的自主工程循环：在独立 worktree 里逐轮验证，达标保留、不达标回滚，经人批准合入 |
| [session-resume](skills/session-resume/SKILL.md) | 跨会话续跑：检索本地 Claude Code 与 Cursor 会话记录，核对仓库现状后生成一页交接摘要 |
| [mac-doctor](skills/mac-doctor/SKILL.md) | 本机 Mac 只读诊断：拿系统日志定位异常重启、中断会话、基础网络、磁盘大户与 Cursor 临时文件堆积 |
| [grilling](skills/grilling/SKILL.md) | 方案压力测试：把决定展开成一棵设计树，逐轮追问直到没有遗留的隐含假设 |
| [skill-guide-writer](skills/skill-guide-writer/SKILL.md) | 技能与工具文档起稿：立足本地真实代码与命令行证据，写清上手路径与升级说明 |
| [life-decision-guide](skills/life-decision-guide/SKILL.md) | 生活选择参考：基于《高性价比人生指南》离线快照查证原文，说明成本、边界与出处 |

## 常见组合

- **写一篇本地长文或技术博客**：`writing-style-optimizer` + `doc-source-gate` + `editorial-figure`（或 `sketch-figure`）
- **在线改写飞书文档并配画板**：在上面这套基础上叠加 `lark-doc-publish`
- **维护公开 Markdown 电子书**：`md-book-series` + `editorial-figure` / `sketch-figure`

## 环境依赖

按额外依赖从高到低排列：

| skill | 依赖 |
|---|---|
| `lark-doc-publish`、`lark-series-builder`、`lark-dual-series` | 已登录的 `lark-cli`（`--as user`）；画板离线溢出检查可选 Node（`@larksuite/whiteboard-cli`） |
| `lark-series-builder` 本地预览 | macOS Quick Look |
| `evidence-loop` | Python 3.8+、git 2.20+；叠加 TLA+/TLC 形式化验证另需 Java 11+ |
| `md-book-series` | Python 3.10+、git；本地预览站点另需 MkDocs Material |
| `editorial-figure`、`sketch-figure` | Python 3.10+ 标准库；导出本地 PNG 预览需 Chrome / Chromium（`editorial-figure` 亦支持 `rsvg-convert`） |
| `source-distillation` | Pillow 可选（macOS 缺省时回退 `sips`） |
| `mac-doctor` | macOS + Python 3.8+ 标准库 |
| 其余 skill | Python 3.8+ 标准库即可 |

## 运行测试

测试代码统一放在 `dev/<name>/`，按相对路径引用 `skills/<name>`，日常安装无需携带。在仓库根目录执行：

```bash
python3 scripts/check_privacy.py
python3 -B -m unittest discover -s dev/evidence-loop/tests -p 'test_*.py'
python3 -B -m unittest discover -s dev/editorial-figure -p 'test_*.py'
python3 dev/editorial-figure/gen_spec_doc.py --check
python3 -B -m unittest discover -s dev/sketch-figure -p 'test_*.py'
python3 -B -m unittest discover -s dev/session-resume -p 'test_*.py'
python3 -B -m unittest discover -s dev/md-book-series -p 'test_*.py'
python3 -B -m unittest discover -s skills/md-book-series/assets/repo/tools -p 'test_*.py'
python3 -B -m unittest discover -s skills/md-book-series/assets/repo/docs-site -p 'test_*.py'
python3 -B -m unittest discover -s dev/source-distillation -p 'test_*.py'
python3 -B -m unittest discover -s dev/writing-style-optimizer -p 'test_*.py'
python3 -B -m unittest discover -s dev/doc-source-gate -p 'test_*.py'
python3 -B -m unittest discover -s dev/lark-doc-publish -p 'test_*.py'
python3 -B -m unittest discover -s dev/lark-series-builder/tests -p 'test_*.py'
bash skills/lark-series-builder/scripts/selftest.sh
python3 -B -m unittest discover -s dev/lark-dual-series/tests -p 'test_*.py'
python3 skills/lark-dual-series/scripts/lint_hardcode.py
python3 -B -m unittest discover -s dev/mac-doctor -p 'test_*.py'
python3 -B -m unittest discover -s dev/life-decision-guide -p 'test_*.py'
```

## 边界与限制

- **所有线上写操作默认只预览**：`lark-doc-publish` 的 `doc_patch.py`、`doc_rebuild.py` 与 `wb_publish.py put` 均默认 dry-run，显式传入 `--yes` 才真正落盘。
- **长程改动隔离执行**：`evidence-loop` 在独立 worktree 内迭代，所有结果经人批准后才合回主分支。
- **只读诊断不越权**：`mac-doctor` 只收集日志证据并打印建议命令，不自动删除文件或重启服务。
- **评测数据仅供参考**：`dev/editorial-figure/eval/results/` 记录的是 2026 年的原始评测输出，反映当时表现，不作为效果承诺。
- **角色职责不越界**：`grilling` 追问期间只提问不代答；`evidence-loop` 的裁判只校对约定是否满足，不替人评判代码品位。

## 排障

| 现象 | 处理方式 |
|---|---|
| 安装后不触发 | 确认软链指向 `skills/<name>` 目录本身而非父目录，然后重开一个会话 |
| 单测找不到 skill | 需在仓库根目录执行，测试脚本靠相对路径定位 `skills/<name>` |
| 写飞书报权限错误 | 先跑 `lark-cli auth status`，确认以 user 身份登录且具备文档与画板写权限 |

## 许可

自写部分采用 MIT 许可，详见 [LICENSE](LICENSE)。

两个改编自上游的 skill 沿用原仓库许可：

- `life-decision-guide` — [eternity4719/HowToLiveBetter](https://github.com/eternity4719/HowToLiveBetter) @ `24e3d67`（Unlicense）
- `grilling` — [mattpocock/skills](https://github.com/mattpocock/skills) 早期快照（MIT）
