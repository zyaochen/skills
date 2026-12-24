# 索引文档（hub / papers）的 XML 片段

改索引文档时照抄这些结构。`TOKEN` 和标题用 `doclib.cite(NN, 'w')` 或 `cite(NN, 'p')` 生成，不手写。用法：

```python
import sys; sys.path.insert(0, '<skill>/scripts')
from doclib import cite
from blocks import Doc
d = Doc('w00')
b = d.block_with('一句话进展')
d.replace(b, d.rep(d.xml_of(b), '共 68 篇', '共 69 篇'))   # 同一块的多处修改合并成一次
d.write('edits69_w00')                                    # 然后 bash $S/push.sh <w00 token> work/edits69_w00
```

## 总览（`roles.hub`）清单表格的一行

```xml
<tr><td vertical-align="top"><p>69</p></td><td vertical-align="top"><p><cite doc-id="TOKEN" file-type="docx" title="完整标题" type="doc"></cite></p></td><td vertical-align="top"><p>导读 + 7 章</p></td><td vertical-align="top"><p>3</p></td><td vertical-align="top"><p>约 0.8 万</p></td><td vertical-align="top"><p>✅ 已完成（新写）</p></td></tr>
```

章节、图、字数取 `stat.py w69 p69` 的结果。表尾按编号追加：对当前最后一行 `insert_after`，或整表 `replace`。

## 总览（`roles.hub`）章节速览的卡片

```xml
<callout background-color="rgb(240,251,239)" border-color="rgb(142,224,133)" emoji="📄"><p><b>69.</b> <cite doc-id="TOKEN" file-type="docx" title="完整标题" type="doc"></cite></p><p><span text-color="rgb(143,149,158)">导读 + 7 章 · 3 张图 · 约 0.8 万字</span></p><ul><li>第 1 章标题</li><li>第 2 章标题</li></ul></callout>
```

卡片颜色跟同层已有卡片走：

| 层 | 底色 / 边框 |
|---|---|
| 地基 | 蓝 rgb(240,244,255) / rgb(130,167,252) |
| 系统 | 绿 rgb(240,251,239) / rgb(142,224,133) |
| 工程 | 蓝、绿、紫 rgb(246,241,254) / rgb(173,130,247) 轮换 |
| 场景 | 蓝或橙 rgb(255,245,235) / rgb(255,186,107) |

grid 每行两列，列宽比 0.5。最后一行还有空列就填进去（整块 `replace` 那个 grid，cite 原样保留）。最后一行已满，就在它后面 `insert_after` 一个新的两列 grid，空列放一个空段落。

层标题的“（N 篇）”同步加 1。p 版的层计数和 w 版分别算，`w_only` 里的篇号不计入 p 版。

## 总览（`roles.hub`）更新记录

“五、进展与下一步”末尾追加一条：

```xml
<li>2026-10-22：第 69 篇《主题：副标题》加入工程层。</li>
```

并入时写“某主题并入 <PREFIX>-NN 第 X 章”。

## 参考清单（`roles.papers`）新节

```xml
<h2>7.15 一句判断</h2>
<p>一两句说这组论文为什么放在一起。</p>
<table><colgroup><col width="80"/><col width="170"/><col width="270"/><col width="200"/></colgroup><thead><tr><th background-color="rgb(240,244,255)" vertical-align="top"><p>判断</p></th><th background-color="rgb(240,244,255)" vertical-align="top"><p>论文</p></th><th background-color="rgb(240,244,255)" vertical-align="top"><p>新在哪里</p></th><th background-color="rgb(240,244,255)" vertical-align="top"><p>读它为了什么</p></th></tr></thead><tbody><tr><td vertical-align="top"><p>值得跟进</p></td><td vertical-align="top"><p>论文名（会议 2026）<a href="URL">[145]</a></p></td><td vertical-align="top"><p>…</p></td><td vertical-align="top"><p>…</p></td></tr></tbody></table>
<p>📎 延伸阅读：一句话，见 <cite doc-id="TOKEN" file-type="docx" title="完整标题" type="doc"></cite>。</p>
```

判断一栏只用“已落地”“值得跟进”“有争议”。参考文献接现有最后一条往后编号，追加在参考文献章末尾。

## 旧文档的延伸阅读指针

```xml
<p>📎 延伸阅读：一句话说新篇讲什么，见 <cite doc-id="TOKEN" file-type="docx" title="完整标题" type="doc"></cite>。</p>
```

插在相关章节末尾：`d.insert_after(d.last_block_before('第 3 章'), xml)`。
