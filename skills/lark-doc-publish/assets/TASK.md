# {slug}

- 文档：{doc}
- 体裁：{genre}（check_draft `--genre {genre}`）
- 受众：{audience}（check_draft `--audience {audience}`）
- 创建：{date}

## 0. 先弄清楚
- [ ] 读者是谁（`exec` 管理层 / `partner` 跨团队合作方 / `expert` 领域同行 / 混合分层），默认知道什么、禁用哪些内部代号，读完要做什么决定或动作：
- [ ] 一句话主张（作者的，不是我的）：
- [ ] 舍弃清单（Cut List，动笔前定）：3～5 条手里有但故意不进正文的材料及去向（删 / 沉表 / 入附录 / 只留链接）：
- [ ] 用户给的参照文档已用 `python3 {gate_tools}/sources.py add . <url>` 登记并抓到 `ref/`；`ref/NOTES.md` 写了要借的叙事、结构、文风（各 3 条以内）；对照参照方案优化我方文档时，加写两栏差集对账（参照补齐的我方盲区 + 我方需保留、不向参照退化的长板）
- [ ] 自己搜到的文档用 `--origin search` 登记，等用户确认后再 `approve`；不用的 `revoke --reason`
- [ ] 这篇是从别的任务派生的：`python3 {gate_tools}/sources.py inherit . --from <上游任务目录>`
- [ ] 原文快照 `snap/`；原文的链接、画板、图片清单已记下；线上的删除线、未解决评论及用户是否手动调过画板已先确认

## 1. 骨架（动笔前给用户看或自查）
- [ ] 按体裁搭骨架（writing-style-optimizer `references/genres.md`）
- [ ] 每章标题是判断句；每章末一句交代这一章留给下一章的问题
- [ ] 每章一张图的计划：图的主标题（判断句）+ 图里的数字出处

## 2. 草稿
- [ ] 草稿用 `build_*.py` 生成 `draft.xml`，可重跑（不手改线上大段）；正文只呈最终结果与当前状态，不写调试过程
- [ ] 飞书 XML 规范：正文从 `<h2 seq="auto">` 起（不叠手写编号、不把 `<li>` 放进标题）、表格按 ~820px 分配 `<col width>`、克制行内 `<code>`、Token 用 `k` 不用「万」
- [ ] 数字都有出处；原文没有的不补；推断标明是推断
- [ ] 引用文档首次出现就加行内链接（`<cite type="doc" doc-id="..."/>`，知识库加 `file-type="wiki"`；父文档已挂目录时不重复列关联文档）；任务挂 `<task task-id="..."/>`；提到人用 `<cite type="user" user-id="ou_xxx"/>`；只引用 `sources.py list .` 里 approved 的文档
- [ ] 派子 Agent 时，任务书里贴 `sources.py list . --paths` 的输出，写明不扫目录、不读 /tmp、不自己搜索
- [ ] 图：`fig/*.json` → `figure.py build`，Read 看 png；图中数字正文都有，图表标签不用黑话和自造缩写

## 3. 门禁
- [ ] `python3 {gate_tools}/doc_gate.py . draft.xml --genre {genre} --audience {audience} --figures fig/ --baseline snap/<原文>.xml` 为 PASS
- [ ] 读 skim 打印的主线句：能连成一篇短文
- [ ] 读者删减自检（Reader Cut Test）：逐章确认每段对目标受众的决策有直接增量，其余移入小表/附录/链接
- [ ] 豁免项写进 `.docgate_waivers`，原因写进交付说明

## 4. 写入
- [ ] `python3 {tools}/doc_drift.py .` 无漂移；有漂移先把作者改动并进草稿
- [ ] 画板：`python3 {tools}/wb_publish.py put <token> out/x.svg`（先 dry-run）→ `--yes` → `preview` 并 Read；用户已手动调好的画板不覆写；覆写后交付时提醒用户刷新页面
- [ ] 正文：润色 / 加图用 `python3 {tools}/doc_patch.py . draft.xml`，整篇换骨架才用 `doc_rebuild.py`；都先 dry-run 再 `--yes`
- [ ] 用了 `doc_rebuild.py` 的，提醒用户块级评论会丢
- [ ] 写入后统一用 `--detail with-ids` 回读全文（`doc_snapshot.py . --tag final`）再跑一次 `doc_gate.py`：确认 `seq="auto"` 无双编号、列宽合理、引用与任务挂载正常、链接/画板数不少于原文

## 5. 交付说明
- 改了什么（结构层面）、门禁结果和 skim 句、豁免项及原因、来源表（`sources.py list .`）、没核实的、回滚方式（revision 号 + 画板备份路径）
