# registry.json 字段说明

registry.json 放在数据目录 `$SERIES_HOME`，是全部脚本的事实来源。它含真实文档 token，**不进代码仓库**。新环境先跑 `python3 scripts/init_home.py`，会从 `assets/registry.example.json` 复制模板，再向维护者要现行的 registry.json 覆盖。

| 字段 | 类型 | 含义 |
|---|---|---|
| current.w / current.p | {篇号: token} | 现行文档。w 是工作账号版，p 是公开版（键名取 config `series.variants`）。篇号用不补零的字符串，00 写成 "0" |
| archived.w / archived.p | {旧NN: token} | 已并入或淘汰的旧文档，键带“旧”前缀，不占现行编号；check.py 据此报 DEAD |
| titles | {篇号: 标题} | 完整标题，check.py 据此报 STALE。w、p 共用一个标题 |
| layers | {层级: [篇号]} | 地基、系统、工程、场景、索引 |
| next_number | int | 下一个新编号，register.py 用掉后加 1 |
| renumbered | {日期: {旧号: 新号}} | 改号记录，补齐空号时追加一条 |
| w_only | [篇号] | 只有 w 版的文档（内部案例等），p 版没有这个号 |
| no_edit | [篇号] | 只能引用、不能编辑的文档 |
| pointer_only | [篇号] | 只许加延伸阅读指针、正文不动的文档 |
| known_exceptions | {说明: [token]} | 已知且接受的跨账号引用，check.py 列出但不计数 |
| roles | {职能: 篇号} | 有固定职能的篇：`hub` 总览、`papers` 论文清单、`efficiency` 效率全景图。stat.py、fetch.py --roles、new_draft.py 按职能取篇号，缺了直接退出，不猜 |
| hub_anchors | {名称: 正则或子串} | `stat.py --hub` 在总览正文里定位用：`count` 顶部“共 N 篇”，`list_after` 清单表格之后的节标题，`cards_from`、`cards_to` 卡片区的起止节标题，`layer_count` 各层标题里的“（N 篇）”。总览改了节标题就改这里 |
| style | object | `baseline_range` 建文风基线的篇号区间（如 "17-39"，取工作版），`exemplars` 写新稿对照的样板篇，`exceptions` {文档键: [指标名或 structure]} 早期长文的结构豁免，没写时回落到 references/style_exceptions.json。新稿不许加豁免 |
| hub_blocks | {文档键: {名称: block id}} | 总览、论文清单关键块的参考 id。block id 会漂移，只作参考，动手前按文字锚点重新定位 |
| leak_patterns | [正则] | 内部系统名、内部域名等，和 config `leak.base` 的通用模式合起来扫 p 版。内部名词只写在这里 |
| maintenance_doc | token | 飞书上的维护手册 |
| archive_folder | token | 淘汰文档的归档文件夹 |
| w_folder | token | 工作账号现行文档（w 版和维护手册）统一存放的文件夹。`create.sh` 建 w 版时默认落这里，`folder_check.py` 核对和归位 |

## config.json

和篇号无关的规则放 config。默认值在 skill 的 `assets/config.default.json`，数据目录下的 `config.json` 只写要改的键，按键深合并覆盖默认值。环境变量 `SERIES_HOME`、`LARK_WB_CLI`、`LARK_CLI_BIN` 优先于 config。

| 键 | 内容 |
|---|---|
| series | `prefix` 标题前缀，`variants` 工作版、公开版的账号前缀，`extra_title_layers` 不在 layers 里但允许出现在标题里的层级（总览），`internal_case_marker` 整篇内部案例的标题标记 |
| paths | 数据目录默认值、文档参考目录、画板用的 lark-cli wrapper、lark-cli 可执行文件 |
| code_repo | 配套练习代码仓库：`name` 仓库名，`url` 仓库地址（w 版链接用），`stale` 旧地址列表（check.py 报 REPO）。仓库迁移时改 `url`，把旧的 `命名空间/仓库名` 加进 `stale`，再跑 check.py 找出要改的块 |
| template | 导读、章标题（`chapter_h1` 里 `{n}` 是章号）、参考文献、📎 指针、开篇 callout 首段标签、章内 callout 的 emoji 和标签、最后一章标题、章节表表头和列宽、默认章数 |
| palette | callout 配色、表头底色、总览各层卡片配色 |
| board | 画板宽度、圆角、标题/副标题/来源的位置和字号、尺寸范围、五个色系和中性灰、禁用的 SVG 元素 |
| style | 文风红线 `red`、密度项 `soft`、半角标点、直引号、标题禁用模式 |
| leak | `base` 公开版泄露的通用模式（内部案例标记会自动加进去） |
| limits | 每批块数、push 重试与退避、画板重试、跨租户分块大小、链接检查并发和超时、arXiv 标题相似度阈值 |

例：把每批上限改成 6，`config.json` 写 `{"limits": {"batch_ops": 6}}` 就够了。

## 改登记表的时机

- 新建：`register.py NN --w W --p P --layer 层级`，自动写 current、titles、layers、w_only、next_number。
- 改标题：`register.py NN --retitle '新标题'`，然后 `fetch.py --all` 加 `check.py` 找 STALE。
- 补另一版：登记时只建了 w（或 p），后来补建了另一版，用 `register.py NN --merge-p P`（或 `--merge-w W`）。会把篇号移出 w_only，已有 token 的不覆盖。
- 淘汰：token 从 current 挪到 archived，键写成“旧NN”，从 layers 里删掉，再按下面的步骤改号补齐。改完跑一次 `check.py`。

## 改号

编号要从 0 连续排到最后一篇。中间空出号时，把后面的文档依次前移：

1. 定映射，比如 68→65、72→66，写进 `renumbered`，`next_number` 改成最后一篇加 1。
2. w、p 两篇都改标题：`docs +update --command block_replace --block-id <文档 token> --content '<title>新标题</title>'`。别的文档里的 cite 标题由飞书自动刷新，不用逐个改。
3. registry.json 里同步 current、titles、layers。archived 里和新号撞上的键先加“旧”前缀。
4. 改正文里手写的篇号：总览（`roles.hub`）的卡片 `<b>NN.</b>`、表格编号列、阅读指引和“第 X–Y 篇”这类区间，参考清单（`roles.papers`）开头的范围。版本说明里的历史段落保留旧号，另加一条改号说明。
5. `fetch.py` 重拉改过的文档，`check.py` problems 0，再用旧号 grep 一遍 work/fa，剩下的只能是论文编号、篇数这类无关数字。
- 新发现的内部名词：加进 leak_patterns，跑 `check.py` 看 p 版有没有已经漏出去的。
