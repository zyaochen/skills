# 新增内容的完整流程

这份清单和飞书上的维护手册（registry.json 的 `maintenance_doc`）一致。手册是给人看的版本，这里是 Agent 执行时逐项勾的版本。命令里的 `$S` 指本 skill 的 `scripts/dual_variant/` 目录，所有命令在数据目录 `$SERIES_HOME` 下跑。

## 目录

- [0. 先问清楚](#0-先问清楚)
- [1. 新建还是并入](#1-新建还是并入)
- [2. 调研](#2-调研)
- [3. 写稿](#3-写稿)
- [4. 发布和登记（新建）](#4-发布和登记新建)
- [5. 改索引和旧文档（新建）](#5-改索引和旧文档新建)
- [6. 并入已有文档](#6-并入已有文档)
- [7. 交付前检查](#7-交付前检查)
- [8. 跨账号搬运（可选）](#8-跨账号搬运可选)
- [9. 淘汰文档](#9-淘汰文档)

## 0. 先问清楚

开工前拿到这几项，缺了就问发起人：

- 主题：这篇要回答读者的什么问题，一句话
- 资料：论文、博客、报告链接
- 目标读者：算法、推理、应用开发、平台或管理者
- 是否含内部内容，含的话是哪些段落
- 发起人倾向新建、并入还是交给你判断

## 1. 新建还是并入

| 情形 | 处理 |
|---|---|
| 主题落在某篇已有文档的范围里，读者会去那篇找 | 并入，宿主新开一章或一节 |
| 预计正文不到约 0.8 万字，或参考文献不到 10 条 | 并入 |
| 回答一个独立的读者问题，有自己的一组文献，0.7 万字以上，塞进任何一篇都会打乱宿主结构 | 新建 |
| 只有几篇值得记录的新资料，撑不起一章 | 进 `roles.papers`（参考清单文档）新开小节 |
| 整篇都是内部系统、内部数据或内部链接 | 新建只有 w 版的文档，标题末尾加“（内部案例）”，不出 p 版 |
| 公开主题里夹着一两段内部实践 | 照常新建或并入，内部段落标 w_only，只进 w 版 |

拿不准就把两种方案都列给发起人。把结论、理由、拟定标题（或宿主文档和章节）、预计章数和字数发出去，**等确认再写**。

已并入专题的落点可以在维护手册第二节查到。新内容和这些专题相关时，优先接在那些章节后面。

## 2. 调研

分段草稿先起骨架，会在 `work/drafts/NN/` 下生成 facts.md、refs.py、s00..sNN.xml、charts.md：

```bash
python3 $S/new_draft.py 69 '提示词优化：先定评测集再调提示词' --layer 工程
```

然后按 `research_brief.md` 写 `work/drafts/NN/facts.md`。并行调研时，每个子 Agent 拿一张 `task_template.md` 生成的任务卡。facts.md 里标 UNVERIFIED 的事实一律不进正文。

## 3. 写稿

两种写法，产出的文件格式一样，选一种：

| 写法 | 适合 | 命令 |
|---|---|---|
| doclib 源稿 | 一个 Agent 从头写到尾 | `python3 work/gen69.py`，用法见 `$S/doclib.py` 顶部注释 |
| 分段草稿 | 多个写作 Agent 并行，主编统稿 | `python3 $S/build_draft.py work/drafts/69 69`，格式见 `write_brief.md` |

两条路都产出 `work/w_69.xml`、`work/p_69.xml`、`work/meta_69.json`，并打印字数、图数、未引用文献、文风和泄露告警。告警清零再往下走。

```bash
python3 $S/linkcheck.py work/drafts/69        # 或 work/gen69.py
python3 $S/check.py --style work/w_69.xml work/p_69.xml
python3 $S/style_profile.py work/w_69.xml      # 文风与结构基线参照（PUNCT/QUOTE 与硬结构需清零；词频与统计区间按可读性酌处）
```

图按 `chart_brief.md` 的统一样式，优先用 `lark-figure`（或 `svg_kit.py`）出 SVG 写进 charts.md 或 `d.SVG()`。mermaid 只当草图，发布后用 `wb_style.py put` 原位重画。

## 4. 发布和登记（新建）

```bash
bash $S/create.sh work/w_69.xml               # 打印 document_id 和链接
bash $S/create.sh work/p_69.xml               # 内部案例跳过这步
python3 $S/register.py 69 --w W_TOKEN --p P_TOKEN --layer 工程
python3 $S/fetch.py w69 p69
python3 $S/stat.py w69 p69                    # “导读 + N 章 / N 张图 / 约 X 万字”，填总览（roles.hub）用
```

lark-cli 登录的是哪个账号，文档就落在哪个账号的默认目录。w、p 分属两个账号时，给 create.sh 加 `--profile`，profile 名是 lark-cli 里配好的名字：

```bash
bash $S/create.sh work/w_69.xml --profile WORK_PROFILE
bash $S/create.sh work/p_69.xml --profile PUBLIC_PROFILE
```

工作账号的文档统一放在 registry.json 的 `w_folder` 文件夹。`create.sh` 遇到 `w_*.xml` 会带 `--parent-token` 直接建进去；p 版落各自账号的默认目录。登记后跑一次核对，别处建的、旧的 w 版用 `--fix` 挪进去：

```bash
python3 $S/folder_check.py          # 列出不在 w_folder 的现行 w 版和维护手册
python3 $S/folder_check.py --fix    # 逐篇 drive +move --type docx 进 w_folder
```

裸写 `lark-cli docs +create` 容易落错账号和文件夹，一律经 create.sh。已经建错账号的，用 `port_tenant.py` 搬到对的账号（见第 8 节），旧的按第 9 节淘汰。

## 5. 改索引和旧文档（新建）

w 和 p 是两套独立文档，下面每一项两边各做一次。w 只引用 w 的文档，p 只引用 p 的文档。

### 5.1 总览（`roles.hub`）的八个位置

先 `python3 $S/fetch.py w00 p00`，用 `blocks.py` 按锚点找块：

| 位置 | 改什么 | 锚点 |
|---|---|---|
| 顶部 callout | 总篇数、万字、图数、新写篇数 | “一句话进展” |
| 一、系列地图 | 总篇数、新加入篇数，加一句新篇归哪层 | “篇文档按” |
| 二、清单引言 | 篇号列表补新号 | “以下均为” |
| 清单表格 | 表尾追加一行，状态“✅ 已完成（新写）” | 当前最后一行 |
| 三、推荐阅读顺序 | 新号加进小切口专题那句，补一句读法 | “下图把” |
| 四、章节速览 | 对应层最后一个 grid 补卡片，层标题“（N 篇）”加 1 | 层级 h2 |
| 五、进展与下一步 | 分层计数、图总数、参考文献说明，末尾加带日期的更新记录 | “已完成：” |
| 六、版本说明（只有 w） | 加一条“第 69 篇于某日加入” | 版本说明列表 |

锚点要挑够长、只出现一次的原文。`block_with()` 先去掉标签再匹配，返回包含锚点的最内层块，所以短锚点可能落进某个表格单元格，replace 掉的是单元格而不是你想改的段落。写完片段先 `cat` 一眼核对块的开头。

推送用 `bash $S/push.sh TOKEN work/edits69_w00`：

- 组内顺序固定为先删（d_）、再换（r_）、最后插（s_），避免新插的块打乱同批定位
- 单块失败重试 4 次，间隔 10、20、30 秒，EOF、connection reset 这类瞬时错误一般第二次就过
- 返回 `degrade_code=1011` 表示内容和现状一致，按成功处理
- 每成功一块在 `work/.push_done/目录名/` 下写一个标记，中断后重跑会跳过已完成的块
- 四次仍失败，在目录旁写 `目录名.STOP` 并退出。先重新 fetch 查原因，改好片段、删掉 `.STOP` 再跑
- replace 会给块换新 id，同一文档下一批之前必须重新 fetch

表格行和卡片的 XML 写法、各层卡片配色见 `hub_snippets.md`。p 版的层计数和 w 版不同（只有 w 版的篇号不计入），两边分别算。**总览文档中既有的组织/归属声明块一字不动。**

### 5.2 参考清单（`roles.papers`，收录了论文/文献时）

- 对应章节末尾之后新开小节，标题是一句判断
- 表格四列：判断（已落地 / 值得跟进 / 有争议）、论文（名称（会议 年份）加引用号）、新在哪里、读它为了什么。列宽 80/170/270/200，表头底色 rgb(240,244,255)
- 节末加 📎 延伸阅读指向新文档
- 参考文献接现有最后一条往后编号
- 同步更新顶部 callout 与章引言中的篇数和文档列表

### 5.3 专题全景（`roles.efficiency`，效率相关时）

涉及成本、能耗、吞吐、显存或压缩时，在 `roles.efficiency` 对应章节末尾加 📎 延伸阅读。无关就跳过。

### 5.4 旧文档的延伸阅读

挑 2 到 6 篇读者最可能从那里过来的旧文档，在相关章节末尾插一段：

```xml
<p>📎 延伸阅读：一句话说新篇讲什么，见 <cite doc-id="TOKEN" file-type="docx" title="完整标题" type="doc"></cite>。</p>
```

`no_edit` 里的篇号不改。`pointer_only` 里的篇号只许加这种指针，正文不动。

## 6. 并入已有文档

- 宿主 w 版：fetch 后在目标位置 `insert_after` 插新章或新节，章节号顺延，新文献接宿主现有编号排在末尾
- 宿主导读的章节表加一行，🎯 callout“使用方式”里的章节指引一并改
- 宿主 p 版同样改一遍，内部段落不进 p 版
- 宿主在 `no_edit` 里时不能改，换宿主或改为新建
- 总览（`roles.hub`）：宿主那一行的章节、图、字数，宿主卡片的统计行和章节要点，顶部 callout 和“已完成”段的总字数、图数，更新记录加一条“某主题并入 <PREFIX>-NN 第 X 章”。篇数和层计数不变
- 收录论文按 5.2 改 `roles.papers`，效率相关按 5.3 改 `roles.efficiency`
- 相关旧文档的延伸阅读指向宿主
- 不占编号。宿主标题改了就 `register.py NN --retitle '新标题'`，再 `fetch.py --all` 和 `check.py` 找出 STALE 引用逐个改

## 7. 交付前检查

```bash
python3 $S/fetch.py --roles                    # 总览、论文清单、效率全景图（registry roles）的两版
python3 $S/fetch.py w69 p69                   # 新文档，再加上本次改过的其他文档
python3 $S/check.py                           # 期望 problems 0
python3 $S/wb_style.py check w69 p69          # 期望 issues 0（~SIZE 是提示，预览确认即可）
python3 $S/stat.py --hub                      # 期望 w、p 两行末尾都是 OK
python3 $S/check.py --style work/edits69_*/*.xml
python3 $S/lint_hardcode.py                  # 动过脚本时：期望 hardcode 0
python3 $S/style_profile.py --fa w37 w69      # 新文档发布后的版本和样板并排对照（标点/硬结构需清零，统计漂移按需评估）
```

`style_profile.py` 里 PUNCT、QUOTE 与硬结构错误（开篇/导读/callout 颜色/参考文献）需清零；词汇统计与篇幅区间作为基线参照，读起来自然合理即可保留。早期长文的结构豁免写在 registry `style.exceptions`（或 `references/style_exceptions.json`）。

| check.py 输出 | 含义 | 处理 |
|---|---|---|
| DEAD | 引用指向已归档的文档 | 换成现行文档 |
| STALE | 引用标题和登记表不一致 | 按登记表改标题 |
| UNKNOWN | 出现登记表里没有的系列前缀链接 | 查明来源，补登记或删掉 |
| CROSS | w 引用了 p 的文档，或反过来 | 换成本账号的文档，known_exceptions 列出但不计数 |
| LEAK | p 版出现内部名词、内部链接，或标题带“内部案例” | 必须改掉才能交付 |
| REPO | 出现配套代码仓库的旧地址（config `code_repo.stale`） | w 换成 `code_repo.url`，p 只写仓库名和目录 |

`stat.py --hub` 核对四个数相等：顶部 callout 的篇数、清单表格行数、各层“（N 篇）”之和、卡片数。

最后回发起人：新文档的 w、p 链接，改了哪些文档的哪些块，检查结果，遗留问题。

## 8. 跨账号搬运（可选）

源文档在 A 账号，要在 B 账号放一份内容相同的副本：

```bash
python3 $S/port_tenant.py SRC_TOKEN --src-profile A --dst-profile B --out work/port69
python3 $S/verify_port.py SRC_TOKEN NEW_TOKEN --profile-a A --profile-b B
```

画板以 SVG 内联带过去，还有〔图位〕占位的文档拒绝搬运。`--src-profile`、`--dst-profile` 是 lark-cli 里配好的 profile 名，脚本不写死任何账号。

## 9. 淘汰文档

当前账号可能没有删除权限。淘汰的文档用 `drive +move` 移到 `archive_folder`，标题改成“【已并入·待删除】原标题”，由用户手动删除，token 从 registry.json 的 `current` 挪到 `archived`，键加“旧”前缀，后面的篇号前移补齐，步骤见 `registry.md` 的改号一节。
