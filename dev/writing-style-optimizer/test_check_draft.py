#!/usr/bin/env python3
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "..", "skills", "writing-style-optimizer", "scripts",
))
import check_draft as cd  # noqa: E402
from draft_rules import TABLE_MARK  # noqa: E402


def findings(raw, **kw):
    return cd.analyze(raw, **kw)[3]


def msgs(raw, **kw):
    return [m for _, m in findings(raw, **kw)]


def has(raw, needle, **kw):
    return any(needle in m for m in msgs(raw, **kw))


def sev_of(raw, needle, **kw):
    return [s for s, m in findings(raw, **kw) if needle in m]


FLAT = """In today's world, caching is very important.

Many teams use caching and it helps a lot with performance.

Caching can be good but also can be bad in some cases.

In conclusion, caching is important for performance.
"""

SHARP = """P99 fell from 1200ms to 340ms after one change: we stopped caching per request.

At bottom, a cache is a bet that the past predicts the future.

I burned two days in 2023 on a stale-key bug before seeing this.

Of course, write-heavy workloads break the bet; there, skip the cache.
"""

FIGURE_MD = "```mermaid\ngraph LR\nA --> B\n```"


ORPHAN = "do not end with a prose judgement"
LIST_END = "- 命中率\n- 回源量"
TABLE_END = "| 指标 | 值 |\n|---|---|\n| 命中率 | 91% |"


def long_doc(back=True, extras=True, ending=None):
    """Six chapters; `back` adds a 回到主线 line, `ending` is appended after it."""
    parts = ["# Title", "一句话结论：容量决定上限，数据质量决定利用率，在 7B 以上成立。"]
    if extras:
        parts += ["阅读地图：见下表。", FIGURE_MD]
    for i in range(1, 7):
        parts += [f"## {i} Chapter {i}", f"Body of chapter {i} with 3 examples."]
        if back:
            parts.append(f"🔁 回到主线：本章证明了前提 {i}，下一章从它出发。")
        if ending:
            parts.append(ending)
    if extras:
        parts += ["## 诚实清单", "1. 未验证：2026 规格。", "## 修订记录", "v2.0"]
    return "\n\n".join(parts)


def thick_doc(figured=(1, 2, 3, 4, 5, 6), thin=()):
    """Six chapters of ~600 chars; chapters in `figured` carry a figure."""
    parts = ["# Title", "一句话结论：容量决定上限，在 7B 以上成立。", "阅读地图：见下表。"]
    for i in range(1, 7):
        filler = "要点" if i in thin else "这一章用一个真实算例说明前提为什么成立。" * 30
        parts += [f"## 第 {i} 章", filler]
        if i in figured:
            parts.append(FIGURE_MD)
        parts.append(f"回到主线：本章给出前提 {i}，当然它有边界。")
    parts += ["## 诚实清单", "未验证：2026 规格。", "## 修订记录", "v1"]
    return "\n\n".join(parts)


class ShortForm(unittest.TestCase):
    def test_flat_draft_flags_core_gaps(self):
        self.assertTrue(has(FLAT, "throat-clearing"))
        self.assertTrue(has(FLAT, "intensifiers"))
        self.assertTrue(has(FLAT, "No concrete figure"))
        self.assertTrue(has(FLAT, "No first-person"))

    def test_sharp_draft_is_mostly_clean(self):
        m = msgs(SHARP)
        self.assertFalse(any("throat-clearing" in x or "No concrete figure" in x
                             or "No first-person" in x for x in m), m)

    def test_placeholder_is_high(self):
        f = cd.analyze(SHARP + "\n\nLatency [need a real figure here].")[3]
        self.assertIn(("HIGH",), [(s,) for s, x in f if "placeholder" in x])

    def test_caliber_less_adjective(self):
        draft = "项目进展顺利，效果明显。\n\n我在 2024 年踩坑。当然有例外。"
        self.assertTrue(has(draft, "caliber"))


class Register(unittest.TestCase):
    def test_hype_is_med(self):
        self.assertEqual(sev_of(SHARP + "\n\n这套方案业界领先，超越同类。", "Hype"), ["MED"])
        self.assertFalse(has(SHARP, "Hype"))

    def test_stock_connectives_need_three_hits(self):
        two = SHARP + "\n\n综上所述，缓存有用。值得注意的是它有边界。"
        self.assertFalse(has(two, "Stock connectives"))
        self.assertEqual(sev_of(two + "不难发现这一点。", "Stock connectives"), ["LOW"])

    def test_hype_inside_code_is_ignored(self):
        self.assertFalse(has(SHARP + "\n\nRun `echo 遥遥领先`.", "Hype"))

    def test_model_tier_wording_is_not_hype(self):
        self.assertFalse(has(SHARP + "\n\n把最强模型留给第一次探路。", "Hype"))

    def test_blame_wording_is_low(self):
        draft = SHARP + "\n\n容量评估不准，存储团队不替业务兜底，也不想再扯皮。"
        self.assertEqual(sev_of(draft, "Blame wording"), ["LOW"])
        self.assertFalse(has(SHARP, "Blame wording"))

    def test_routing_verb_is_not_blame(self):
        self.assertFalse(has(SHARP + "\n\n网关把请求推给下游的存储服务。", "Blame wording"))

    def test_borrowed_voice_is_low(self):
        draft = SHARP + "\n\n正如那位作者所说，系统会在边界上失败。"
        self.assertEqual(sev_of(draft, "Borrowed voice"), ["LOW"])
        self.assertFalse(has(SHARP + "\n\n正如预期，命中率升到 91%。", "Borrowed voice"))


class LongForm(unittest.TestCase):
    def test_complete_long_doc_has_no_long_form_findings(self):
        m = msgs(long_doc())
        self.assertFalse(any("long-form-docs" in x for x in m), m)

    def test_orphans_flagged(self):
        self.assertEqual(sev_of(long_doc(back=False, ending=LIST_END), ORPHAN), ["MED"])

    def test_missing_closing_blocks(self):
        m = msgs(long_doc(extras=False))
        self.assertTrue(any("honest list" in x for x in m))
        self.assertTrue(any("revision log" in x for x in m))
        self.assertTrue(any("reading map" in x for x in m))

    def test_no_first_person_is_low_in_long_form(self):
        f = cd.analyze(long_doc())[3]
        self.assertTrue(all(s == "LOW" for s, x in f if "first-person" in x))

    def test_boilerplate_back_lines_flagged(self):
        doc = long_doc().replace("前提 2", "前提 1").replace("前提 3", "前提 1")
        self.assertEqual(sev_of(doc, "same sentence"), ["MED"])

    def test_back_signal_without_content_is_an_orphan(self):
        doc = "\n\n".join(["# T", "一句话：x 在 7B 以上成立。"]
                          + [f"## {i} C{i}\n\n正文 {i}。\n\n### 小结" for i in range(1, 7)])
        self.assertTrue(has(doc, "6/6 chapters " + ORPHAN))

    def test_genre_long_form_forces_spine_checks(self):
        self.assertFalse(has(SHARP, "No thesis signal"))
        self.assertTrue(has(SHARP, "No thesis signal", genre="long-form"))

    def test_genre_short_skips_spine_checks(self):
        self.assertFalse(has(long_doc(back=False, ending=LIST_END), ORPHAN, genre="short"))


def label_free_doc(endings):
    """Chapters with no back-to-thesis label; chapter i ends with endings[i]."""
    parts = ["# 缓存服务调研", "一句话结论：预热和淘汰策略决定命中率，在读多写少时成立。",
             "阅读地图：见下表。", FIGURE_MD]
    for i, ending in enumerate(endings, 1):
        parts += [f"## {i} 第 {i} 部分", f"这一部分给出 {i} 组测量和一个算例。", ending]
    parts += ["## 诚实清单", "未验证：写多读少的场景。", "## 修订记录", "v1"]
    return "\n\n".join(parts)


CLOSERS = [f"预热后命中率升到 9{i}%，所以下一个问题是第 {i + 1} 步。后面是补充说明。"
           for i in range(1, 7)]


class LabelFree(unittest.TestCase):
    def test_prose_closers_are_not_orphans_and_skim_reads_them(self):
        doc = label_free_doc(CLOSERS)
        self.assertFalse(has(doc, ORPHAN))
        self.assertFalse(has(doc, "same sentence"))
        _, backs = cd.skim(*_text_sections(doc))
        self.assertEqual([line for _, line in backs],
                         [c.split("。")[0] + "。" for c in CLOSERS])

    def test_list_or_table_endings_are_orphans(self):
        for ending in (LIST_END, TABLE_END, "1. 第一步\n2. 第二步", "```\nmake build\n```"):
            doc = label_free_doc([CLOSERS[0] + "\n\n" + ending] * 6)
            self.assertEqual(sev_of(doc, "6/6 chapters " + ORPHAN), ["MED"], ending)

    def test_earlier_prose_does_not_rescue_a_list_ending(self):
        doc = label_free_doc([c + "\n\n" + LIST_END for c in CLOSERS])
        _, backs = cd.skim(*_text_sections(doc))
        self.assertEqual({line for _, line in backs}, {""})

    def test_figure_caption_and_short_endings_are_orphans(self):
        for ending in (FIGURE_MD, FIGURE_MD + "\n\n图 3：命中率随 TTL 变化的曲线", "（完）"):
            self.assertEqual(cd.closing_line(CLOSERS[0] + "\n\n" + ending), "", ending)

    def test_horizontal_rule_and_decimal_start_are_prose(self):
        self.assertEqual(cd.closing_line("x\n\n3.5 倍的回源量来自冷启动。其余略。\n\n---"),
                         "3.5 倍的回源量来自冷启动。")
        self.assertEqual(cd.closing_line("Warm-up pays off. P99 fell 40%."),
                         "Warm-up pays off.")

    def test_xml_table_ending_is_an_orphan(self):
        table = ("<table><tr><td><p>命中率</p></td><td><p>预热后命中率稳定在九成以上</p></td>"
                 "</tr></table>")
        xml = "<title>T</title>" + "".join(
            f"<h1>C{i}</h1><p>{CLOSERS[i - 1]}</p>{table}" for i in range(1, 7))
        self.assertEqual(sev_of(xml, "6/6 chapters " + ORPHAN), ["MED"])
        self.assertNotIn(TABLE_MARK, " ".join(cd.paragraphs(cd.stats(xml)["text"])))

    def test_labelled_chapters_keep_the_label_line(self):
        doc = long_doc(ending=CLOSERS[0])
        _, backs = cd.skim(*_text_sections(doc))
        self.assertIn("前提 4", backs[3][1])
        self.assertFalse(has(doc, ORPHAN))
        self.assertFalse(has(long_doc(ending=LIST_END), ORPHAN))

    def test_same_inferred_sentence_is_repeated(self):
        doc = label_free_doc(CLOSERS[:4] + [CLOSERS[0], CLOSERS[1]])
        self.assertEqual(sev_of(doc, "4 chapters return to the thesis with the same"),
                         ["MED"])


class Chapters(unittest.TestCase):
    def test_every_major_chapter_figured_is_clean(self):
        self.assertFalse(has(thick_doc(), "major chapters have no figure"))

    def test_bare_chapters_scale_severity(self):
        needle = "major chapters have no figure"
        self.assertEqual(sev_of(thick_doc(figured=(1, 2, 3, 4)), needle), [])
        self.assertEqual(sev_of(thick_doc(figured=(1, 2, 3)), "3/6 major"), ["LOW"])
        self.assertEqual(sev_of(thick_doc(figured=(1, 2)), "4/6 major"), ["MED"])

    def test_zero_figures_reported_once(self):
        m = msgs(thick_doc(figured=()))
        self.assertTrue(any("No figures at all" in x for x in m))
        self.assertFalse(any("major chapters have no figure" in x for x in m))

    def test_thin_chapter_is_low(self):
        self.assertEqual(sev_of(thick_doc(thin=(4,)), "Thin chapters"), ["LOW"])
        self.assertFalse(has(thick_doc(), "Thin chapters"))

    def test_short_chapters_are_not_major(self):
        self.assertFalse(has(long_doc(), "major chapters have no figure"))
        self.assertFalse(has(long_doc(), "Thin chapters"))


class FigureNumbers(unittest.TestCase):
    def test_mermaid_number_missing_from_body(self):
        doc = SHARP + "\n\n```mermaid\ngraph LR\nA[41 篇] --> B[340ms]\n```"
        self.assertEqual(sev_of(doc, "never appear in the body"), ["MED"])
        self.assertTrue(has(doc, "figure #1: 41"))
        self.assertFalse(has(doc, "340"))

    def test_figure_numbers_present_in_body_pass(self):
        doc = SHARP + "\n\n```mermaid\ngraph LR\nA[1200ms] --> B[340ms]\n```"
        self.assertFalse(has(doc, "never appear in the body"))

    def test_inline_svg_reads_labels_not_coordinates(self):
        xml = ('<title>T</title><h1>A</h1><p>Rate is 91.45% across 1,426 services.</p>'
               '<whiteboard type="svg"><svg viewBox="0 0 1200 640">'
               '<text x="512" y="88">91.45% (1426)</text><text x="40" y="700">47 篇</text>'
               '</svg></whiteboard><h1>B</h1><p>Body.</p>')
        self.assertTrue(has(xml, "figure #1: 47"))
        self.assertFalse(has(xml, "512"))
        self.assertFalse(has(xml, "1426"))

    def test_numbers_skip_dates_years_ids_and_small_ordinals(self):
        self.assertEqual(
            cd.numbers("2026-11-16 P99 us-east-1 v3.0 第 3 步 2027 年 9 月 24 日 1,533 个 60.0%"),
            {"1533", "60"})

    def test_external_spec_and_svg(self):
        with tempfile.TemporaryDirectory() as d:
            spec = {"title": "规整率 91.67%", "per_row": 40, "numbered": True,
                    "steps": [{"title": "单任务 500 services", "value": 63.0}]}
            with open(os.path.join(d, "a.json"), "w", encoding="utf-8") as f:
                json.dump(spec, f, ensure_ascii=False)
            with open(os.path.join(d, "a.report.json"), "w", encoding="utf-8") as f:
                f.write('{"lint": 999}')
            with open(os.path.join(d, "b.svg"), "w", encoding="utf-8") as f:
                f.write('<svg width="1200"><text x="77">1,533 个</text></svg>')
            figs = cd.load_figures([d])
        self.assertEqual([n for n, _ in figs], ["a.json", "b.svg"])
        body = SHARP + "\n\n规整率 91.67%，63 天，共 1533 个。"
        m = msgs(body, figures=figs)
        self.assertTrue(any("1 figure(s)" in x and "a.json: 500. " in x for x in m), m)

    def test_bad_spec_fails_loud(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "bad.json")
            with open(path, "w", encoding="utf-8") as f:
                f.write("{not json")
            with self.assertRaises(SystemExit) as ctx:
                cd.load_figures([path])
        self.assertIn("bad.json", str(ctx.exception))


class Consistency(unittest.TestCase):
    CJK = long_doc() + "\n\n我们用 Redis 做缓存，redis 的水位是 60%。"

    def test_case_variant_in_cjk_doc(self):
        self.assertEqual(sev_of(self.CJK, "spelled more than one way"), ["LOW"])
        self.assertTrue(has(self.CJK, "Redis×1 / redis×1"))

    def test_plain_capitalisation_in_english_is_not_drift(self):
        doc = SHARP + "\n\nCache keys expire. The cache is small."
        self.assertFalse(has(doc, "spelled more than one way", genre="long-form"))

    def test_hyphen_underscore_and_camel_variants(self):
        doc = SHARP + "\n\nWe ship DocStore and Docstore; run check-draft or check_draft."
        m = msgs(doc, genre="long-form")
        self.assertTrue(any("2 term(s) spelled more than one way" in x for x in m), m)

    def test_code_urls_and_headings_are_ignored(self):
        doc = (long_doc() + "\n\n## 7 REDIS 水位\n\n回到主线：前提 7 成立。\n\n我们用 Redis，"
               "配置在 `redis.conf`，见 https://x.com/redis 。")
        self.assertFalse(has(doc, "spelled more than one way"))

    def test_glossary_flags_non_canonical_and_masks_substrings(self):
        terms = [["组件规整率", "规整率"], ["多活率", "多活部署率"]]
        doc = SHARP + "\n\n组件规整率 93%，多活部署率 80%，多活部署率不达标。"
        self.assertEqual(sev_of(doc, "non-canonical", terms=terms), ["MED"])
        self.assertTrue(has(doc, "多活率 ← 多活部署率×2", terms=terms))
        self.assertFalse(has(doc, "规整率×", terms=terms))

    def test_load_terms_parses_groups_and_comments(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "g.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write("# glossary\n多活率 = 多活部署率, 多活比例  # canonical first\n孤词\n")
            self.assertEqual(cd.load_terms(path), [["多活率", "多活部署率", "多活比例"]])

    def test_precision_drift_and_threshold_exemption(self):
        self.assertEqual(cd.precision_drift("规整率 91%，上周 91.45%。"), ["91% vs 91.45%"])
        self.assertEqual(cd.precision_drift("阈值 ≥90%，实际 90.4%。"), [])
        self.assertEqual(cd.precision_drift("60% 与 75.5% 是两个指标。"), [])

    def test_short_auto_skips_consistency(self):
        self.assertFalse(has(SHARP + "\n\nRedis and redis.", "spelled more than one way"))


SHARE_GOOD = thick_doc().replace(
    "阅读地图：见下表。", "阅读地图：见下表。\n\n背景：存储治理原先靠人肉。"
) + """

## 第 7 章

这件事 2025 年靠人肉，一轮要两周。最初我们只有一张清单，后来清单过期，接着改成每天重算。

关键决策：拍板让平台执行变更；为什么不让模型直接改线上，因为没有回滚。

回到主线：听众可以带走三步，照着做即可复用到自己的领域。
"""

BRIEF_GOOD = """# 汇报

结论：规整率从 80% 升到 93%，剩余 7% 卡在资源。

## 要点一

资源缺口 120 台，集中在一个机房。当然这是 11 月口径。

## 诉求

需要领导决策：是否批准 120 台临时资源。
"""

SOP_GOOD = """# 治理 SOP

## 目标与范围

要解决的问题：水位超标无人处理。目标：超标项 7 天内闭环率 90%。适用范围：核心链路，不覆盖离线。

## 角色

负责人执行，审批方签字。

## 主流程

```mermaid
graph LR
A --> B
```

每步的验收：工单关闭且水位回落。

## 例外与升级

资源不足时上升委员会决策。

## 修订记录

v1
"""

README_GOOD = """# check-draft

用来检查长文结构的小工具，适合交付前自查。

## 快速开始

```bash
python3 check_draft.py draft.md
```

## 限制

只看表层信号，不支持判断语义。

## 常见问题

报错先看 `--help`。
"""

PROPOSAL_GOOD = """\
# 存储数据恢复治理方案

## 目标与范围

核心结论：本方案优先覆盖 4 类重保核心存储（P0 列表），目标是将断流 N 小时后的追平时间控制在 N/3 小时内并保留 3 天日志，
非目标是不对离线分析库做无差别 3 倍冗余扩容，成本与稳定性冲突按优先级分级取舍。

## 问题频次

2026 年 7 起脑裂集中在 RDS，6 起主从延迟波及 RDS 与 Redis，跨故障域积压回放缺限流。

## 治理清单

| 问题类别 | 负责团队 | 优先级 | 验收标准 |
|---|---|---|---|
| 【观测】脑裂与延迟指标看板 | Infra | P0 | 上线监控面板与拓扑查询接口 |
| 旧主禁写保障 | Infra | P0 | 新主接写后旧主业务写入成功数为 0 |
| 低优同步链路限流 | SyncSvc | P0 | 提供限流 OpenAPI 并在演练验收 |

## 排期对齐与后续 Action

本月底与 Infra、SyncSvc 逐项对齐已完成/未完成状态与 2027 年排期，后续通过双周会 Track 进度。
"""

POSTMORTEM_GOOD = """\
# 主机房断网演练复盘（2026-12-10）

## 0. TL;DR

核心结论：本次演练验证范围为核心交易链路（非范围：测试环境），微服务切出率仅 60% 低于 95% 目标，判定未达标，P0 问题 1 项（R1）。

## 3. 执行时间线与影响

15:00 开始切流，15:33 接入层切至 92%，16:36 注入断网 15 分钟，17:21 完成回切；业务方确认故障定级未达 P4。

## 5. 问题与根因分析

### P0

> 🔴 **R1：微服务切出率仅 60%，异步残余滞留本机房**
> - **现象**：微服务整体切出 60%，残余 35% 集中在本机房。
> - **影响**：主机房全断假设下形成流量暴露，MQ 95% 未切空。
> - **根因**：异步流量在本机房内部循环，缺备机房至主机房的反向切流能力。
> - **为何演练前没发现**：接入层与微服务双层切流不联动，缺微服务侧切出率监控盲区。
> - **临时处理**：16:45 对核心网关执行单独补切。
> - **长期修复**：先补齐微服务切出率监控（T+7），再建设异步反向切流机制（T+30）。
> - **Owner**：@张三（微服务平台）
> - **DDL**：2027-01-15
> - **验证标准**：微服务切出率 ≥ 90%，新主接写后旧主写入成功数为 0。

## 8. 下次演练准入标准

R1 关闭：微服务切出率 ≥ 90% 且反向切流验收通过。
"""


class Genres(unittest.TestCase):
    def test_proposal_good_is_clean(self):
        self.assertEqual(msgs(PROPOSAL_GOOD, genre="proposal"), [])

    def test_postmortem_good_is_clean(self):
        self.assertEqual(msgs(POSTMORTEM_GOOD, genre="postmortem"), [])

    def test_postmortem_missing_blocks_flagged_and_skips_first_person(self):
        bad = (
            "# 故障记录\n\n"
            "昨天机房出现了 1 次网络抖动，业务侧收到了告警，目前已经恢复，当然仍需观察。\n\n"
            "## 经过\n\n"
            "运维人员介入重启后恢复正常。\n"
        )
        m = msgs(bad, genre="postmortem")
        for needle in (
            "scope and conclusion",
            "no timeline or impact",
            "no root-cause",
            "why the issue was not caught earlier",
            "no owners",
            "no DDL",
            "no falsifiable verification",
            "no problem priority",
        ):
            self.assertTrue(any(needle in x for x in m), (needle, m))
        self.assertFalse(any("first-person" in x for x in m), m)

    def test_proposal_diagnosis_only_flags_missing_delivery_blocks(self):
        bad = (
            "# 故障分析\n\n"
            "2026 年出现了 7 起切主异常，但具体原因复杂，需要继续观察。\n\n"
            "## 现象\n\n"
            "主从延迟高，网络抖动多。\n"
        )
        m = msgs(bad, genre="proposal")
        for needle in (
            "goal and coverage scope",
            "no owners",
            "no priorities",
            "no falsifiable acceptance",
            "no alignment / schedule",
            "no non-goals",
            "no observability",
        ):
            self.assertTrue(any(needle in x for x in m), (needle, m))
        self.assertFalse(any("first-person" in x for x in m), m)

    def test_share_good_has_no_share_findings(self):
        m = msgs(SHARE_GOOD, genre="share")
        self.assertFalse(any("share-out" in x for x in m), m)

    def test_share_inventory_flags_time_decisions_and_takeaway(self):
        m = msgs(thick_doc(), genre="share")
        for needle in ("time anchors", "explicit decisions", "reusable takeaway",
                       "no background"):
            self.assertTrue(any(needle in x for x in m), (needle, m))

    def test_share_runs_spine_checks_on_short_docs(self):
        self.assertTrue(has(SHARP, "No thesis signal", genre="share"))

    def test_briefing_good_is_clean(self):
        self.assertEqual(msgs(BRIEF_GOOD, genre="briefing"), [])

    def test_briefing_needs_ask_and_written_register(self):
        bad = BRIEF_GOOD.replace("需要领导决策：是否批准 120 台临时资源。", "说白了就是缺机器吧。")
        bad = bad.replace("## 诉求", "## 其他")
        m = msgs(bad, genre="briefing")
        self.assertTrue(any("No explicit ask" in x for x in m), m)
        self.assertEqual(sev_of(bad, "Colloquial", genre="briefing"), ["MED"])

    def test_briefing_budget(self):
        long_brief = BRIEF_GOOD.replace("集中在一个机房。", "集中在一个机房。" + "补充说明。" * 400)
        self.assertEqual(sev_of(long_brief, "spoken units", genre="briefing", minutes=5),
                         ["MED"])
        self.assertEqual(sev_of(long_brief, "spoken units", genre="briefing"), [])
        backup = BRIEF_GOOD + "\n\n## 备查 Q&A\n\n" + "细节。" * 2000
        self.assertEqual(sev_of(backup, "spoken units", genre="briefing", minutes=5), [])

    def test_briefing_too_many_points(self):
        many = BRIEF_GOOD + "".join(f"\n\n## 要点 {i}\n\n内容 {i}0%。" for i in range(2, 7))
        self.assertTrue(has(many, "top-level sections", genre="briefing"))

    def test_sop_good_is_clean(self):
        self.assertEqual(msgs(SOP_GOOD, genre="sop"), [])

    def test_sop_missing_parts(self):
        bad = "# SOP\n\n## 流程\n\n先看图，再处理。\n"
        m = msgs(bad, genre="sop")
        for needle in ("problem it solves", "not quantified", "no scope", "no roles",
                       "escalation", "acceptance", "no figure", "no change log"):
            self.assertTrue(any(needle in x for x in m), (needle, m))

    def test_readme_good_is_clean(self):
        self.assertEqual(msgs(README_GOOD, genre="readme"), [])

    def test_readme_missing_parts_and_hype(self):
        bad = "# Tool\n\n业界领先的平台。\n"
        m = msgs(bad, genre="readme")
        for needle in ("what the thing does", "quick-start", "copy-paste", "no limitations",
                       "troubleshooting", "Hype"):
            self.assertTrue(any(needle in x for x in m), (needle, m))

    def test_reference_genres_skip_essay_checks(self):
        for genre, doc in (("sop", SOP_GOOD), ("readme", README_GOOD)):
            m = msgs(doc, genre=genre)
            self.assertFalse(any("first-person" in x or "Opening doesn't lead" in x
                                 or ORPHAN in x for x in m), m)


class Skim(unittest.TestCase):
    def test_skim_returns_thesis_and_back_lines_in_order(self):
        thesis, backs = cd.skim(*_text_sections(long_doc()))
        self.assertIn("容量决定上限", thesis)
        self.assertEqual(len(backs), 6)
        self.assertIn("前提 3", backs[2][1])

    def test_skim_marks_orphans_and_reads_line_under_heading(self):
        tail = "\n\n## 7 Last\n\n正文。\n\n### 小结\n\n所以前提七成立，接上主张。"
        doc = long_doc(back=False, ending=LIST_END) + tail
        _, backs = cd.skim(*_text_sections(doc))
        self.assertEqual(backs[0][1], "")
        self.assertEqual(backs[-1][1], "所以前提七成立，接上主张。")


def _text_sections(raw):
    st = cd.stats(raw)
    return st["text"], cd.top_sections(st["text"], st["headings"])


class XmlAndBaseline(unittest.TestCase):
    XML_OLD = ('<title>T</title><h2>A</h2><p>See <a href="https://a.com/x">x</a> and '
               '<a href="https://b.com/y?p=1&amp;q=2">y</a>.</p><whiteboard token="w1"/>'
               '<h2>B</h2><p>Body 3 ms.</p>')
    XML_NEW = ('<title>T</title><h2>A</h2><p>See <a href="https://a.com/x">x</a>.</p>'
               '<h2>B</h2><p>Body 3 ms.</p>')

    def test_xml_headings_parsed(self):
        st = cd.stats(self.XML_OLD)
        self.assertEqual([h[1] for h in st["headings"]], ["A", "B"])
        self.assertIn("https://b.com/y?p=1&q=2", st["links"])
        self.assertEqual(st["whiteboards"], 1)

    def test_baseline_catches_dropped_link_and_figure(self):
        f = cd.baseline_findings(cd.stats(self.XML_OLD), cd.stats(self.XML_NEW))
        text = " ".join(m for _, m in f)
        self.assertIn("https://b.com/y?p=1&q=2", text)
        self.assertIn("whiteboards dropped 1 → 0", text)

    def test_xml_figures_become_marks_in_their_section(self):
        xml = ('<title>T</title><h1>A</h1><p>One.</p>'
               '<whiteboard id="a" token="t"></whiteboard><whiteboard token="w"/>'
               '<h1>B</h1><p>Two.</p><img id="i" caption="cap" height="3"/><h1>C</h1><p>x</p>')
        st = cd.stats(xml)
        counts = [b.count(cd.FIG_MARK) for _, b in cd.top_sections(st["text"], st["headings"])]
        self.assertEqual(counts, [2, 1, 0])
        self.assertEqual(st["figure_texts"], ["cap"])
        self.assertNotIn(cd.FIG_MARK, " ".join(cd.paragraphs(st["text"])))

    def test_svg_image_inside_whiteboard_is_not_a_doc_image(self):
        xml = ('<title>T</title><h1>A</h1><p>x</p><whiteboard type="svg"><svg>'
               '<image href="a.png"/></svg></whiteboard><h1>B</h1><p>y</p>')
        st = cd.stats(xml)
        self.assertEqual((st["whiteboards"], st["images"]), (1, 0))

    def test_inline_code_is_kept_out_of_term_checks(self):
        xml = ('<title>T</title><h1>A</h1><p>用 Redis，字段 <code>redis_qps</code> 与 '
               '<code>redis</code>。</p><h1>B</h1><p>y</p>')
        self.assertFalse(has(xml, "spelled more than one way", genre="long-form"))


class DensityChecks(unittest.TestCase):
    def test_overloaded_bullets_flagged_as_med_and_short_bullets_pass(self):
        heavy = (
            "# 方案\n\n目标覆盖 3 类存储，边界限于核心库。\n\n"
            + "\n".join(
                f"- 条目{i}：" + "这是塞入多个机制与案例细节的超长列表项用于测试信息密度轰炸检测阈值" * 4
                for i in range(3)
            )
        )
        self.assertEqual(sev_of(heavy, "Overloaded bullets"), ["MED"])
        clean = (
            "# 方案\n\n目标覆盖 3 类存储，边界限于核心库。\n\n"
            "- 脑裂：切主后旧主未禁写。\n"
            "- 延迟：从库追平慢导致无法接管。\n"
        )
        self.assertFalse(has(clean, "Overloaded bullets"))

    def test_cases_stacked_in_prose_flagged_but_tables_exempt(self):
        in_prose = (
            "# 故障\n\n核心结论：覆盖 4 类存储，边界为重保库。\n\n"
            "切主脑裂多次发生：0314 分叉 320 条；0618 主库 OOM 后 2 分片脑裂；0912 代理写旧主异常。\n\n"
            "冷启动也出现多次：0219 掉电 18 小时；0507 网关手切；1022 网络丢包 15%。\n"
        )
        self.assertEqual(sev_of(in_prose, "Cases stacked in prose"), ["MED"])
        in_table = (
            "# 故障\n\n核心结论：覆盖 4 类存储，边界为重保库。\n\n"
            "切主后旧主未禁写会导致双写分叉。\n\n"
            "| Case | 影响 |\n|---|---|\n"
            "| 0314 / 0618 / 0912 | 分叉与异常 |\n"
        )
        self.assertFalse(has(in_table, "Cases stacked in prose"))

    def test_long_headings_and_sparse_anchors_flagged(self):
        long_h = (
            "# 整区域故障：切流几十分钟，数据恢复耗时小时级花在机器重启全量重建依赖修复和校验\n\n"
            "核心结论：数据恢复耗时 18 小时，边界限于单机房区域。\n\n"
            + ("这是一段没有二级标题切分的连续说明文字，包含 12 个节点。" * 130)
        )
        self.assertTrue(has(long_h, "Long top-level headings"))
        self.assertTrue(has(long_h, "Sparse heading anchors"))

    def test_parenthetical_clutter_and_slash_chains_flagged(self):
        clutter = (
            "# 方案\n\n目标覆盖 4 类存储，边界为重保库。\n\n"
            + "\n\n".join(
                f"第 {i} 点涉及 MySQL/PostgreSQL/Redis/Kafka/ClickHouse、SyncSvc、MQ（这是一段长达二十多字被硬塞进括号里面的补充说明和历史背景详情）。"
                for i in range(4)
            )
        )
        self.assertTrue(has(clutter, "Parenthetical clutter"))
        self.assertTrue(has(clutter, "Slash/list-chain overload"))

    def test_multi_layer_opening_summary_flagged_in_xml(self):
        xml = (
            "<title>方案</title>"
            "<callout><p>结论：</p><ul>"
            + "".join(f"<li>第{i}条超长结论摘要覆盖多类存储组件与指标和边界条件说明。</li>" * 2 for i in range(4))
            + "</ul></callout>"
            "<table><thead><tr><th><p>章节</p></th><th><p>核心问题</p></th></tr></thead>"
            "<tbody><tr><td><p>1 故障</p></td><td><p>脑裂</p></td></tr></tbody></table>"
            "<h1>背景</h1><p>2026 年共 5 起事故，边界限于核心库。</p>"
        )
        self.assertTrue(has(xml, "Multi-layer opening summary"))

    def test_audience_profiles_tighten_for_exec_and_relax_for_expert(self):
        # 75-char bullets: clean for partner (90) and expert (110), MED for exec (65, >=2).
        mid_bullets = (
            "# 方案\n\n目标覆盖 3 类存储，边界限于核心库。\n\n"
            + "\n".join(
                f"- 条目{i}：" + "用于验证不同受众档位对单条列表字数阈值差异的一段中等长度说明文字正好七十多字" * 2
                for i in range(2)
            )
        )
        exec_f = cd.analyze(mid_bullets, audience="exec")[3]
        partner_f = cd.analyze(mid_bullets, audience="partner")[3]
        expert_f = cd.analyze(mid_bullets, audience="expert")[3]
        self.assertTrue(any(s == "MED" and "Overloaded bullets" in m for s, m in exec_f))
        self.assertFalse(any("Overloaded bullets" in m for _, m in partner_f))
        self.assertFalse(any("Overloaded bullets" in m for _, m in expert_f))


class WritingPreferencesV110(unittest.TestCase):
    def test_bare_jielun_matches_thesis_and_opener(self):
        doc = (
            "# 方案\n\n"
            "结论：先补查询接口再改调度，覆盖 3 类存储，边界限于核心库。\n\n"
            "## 第一章\n\n去年线上超时 12 秒，排查发现缺索引。本章确认索引缺失是瓶颈。\n\n"
            "## 诚实清单\n\n1. 待核实。\n"
        )
        self.assertFalse(has(doc, "Opening doesn't lead", genre="long-form"))
        self.assertFalse(has(doc, "No thesis signal", genre="long-form"))

    def test_jargon_flagged_as_low_in_prose_and_chart_labels(self):
        prose_doc = "# 方案\n\n结论：补齐接口参数与 3 项检查，去掉兜底和体感判断，边界为内网。\n"
        self.assertEqual(sev_of(prose_doc, "Insider jargon"), ["LOW"])
        chart_doc = (
            "<title>方案</title>"
            "<h2>背景</h2><p>结论：接口耗时 20 ms，边界限于本机房。</p>"
            "<whiteboard type='svg'><svg><text>上线前门禁</text></svg></whiteboard>"
        )
        self.assertEqual(sev_of(chart_doc, "Insider jargon"), ["LOW"])

    def test_defensive_threshold_and_boundary_disjoint(self):
        mild = "# 结论\n\n新增 0 条，边界在于只查了最近 7 天，并非所有环境都受影响。\n"
        self.assertFalse(has(mild, "Defensive phrasing"))
        self.assertFalse(has(mild, "No boundary-marking"))

        heavy = (
            "# 结论\n\n新增 0 条，当然仍有边界。"
            "这不能证明接口失效，不足以说明下游异常，也不代表配置错误，不一定需要回滚。\n"
        )
        self.assertEqual(sev_of(heavy, "Defensive phrasing"), ["LOW"])

    def test_token_wan_flagged_as_low_while_k_passes(self):
        bad = "# 成本\n\n结论：单次消耗 20 万 token，边界限于测试集。\n"
        good = "# 成本\n\n结论：单次消耗 200k token，边界限于测试集。\n"
        self.assertEqual(sev_of(bad, "Token counts written with"), ["LOW"])
        self.assertFalse(has(good, "Token counts written with"))

    def test_process_narration_flagged_in_body_but_skipped_in_revision_log(self):
        in_body = (
            "# 方案\n\n结论：超时降到 80 ms，边界限于读链路。\n\n"
            "之前我误判了缓存命中率，经过多轮反复讨论后改成了现在的方案。\n"
        )
        self.assertEqual(sev_of(in_body, "Process / revision narration"), ["LOW"])
        in_rev = (
            "# 方案\n\n结论：超时降到 80 ms，边界限于读链路。\n\n"
            "## 修订记录\n\n- v2：本次之所以调整结构，是为了对齐评审意见。\n"
        )
        self.assertFalse(has(in_rev, "Process / revision narration"))

    def test_inline_code_restraint_flags_non_code_and_allows_real_code(self):
        bad_md = (
            "# 成本\n\n结论：切换到 `Claude Opus` 后消耗 `200k` 和 `$12`，状态 `已上线`，边界为灰度。\n\n"
            "```bash\n# $12 Claude Opus 已上线\necho 200k\n```\n"
        )
        self.assertEqual(sev_of(bad_md, "Inline code wrapping non-code"), ["LOW"])
        good_md = (
            "# 成本\n\n结论：切换到 Claude Opus 后消耗 200k 和 $12，字段 `cover_uri` 经 `/api/v1/bind` "
            "由 `lark-cli --as user` 写入，退出码 `0`，边界为灰度。\n"
        )
        self.assertFalse(has(good_md, "Inline code wrapping non-code"))

    def test_symbol_chaining_and_stacked_pipe_title(self):
        doc = (
            "# 存储治理｜跨团队方案｜Q4 执行版\n\n"
            "结论：耗时 10 ms，边界限于核心库。\n\n"
            "请求进入网关→路由→代理→主库→备库后返回结果。\n"
        )
        self.assertEqual(sev_of(doc, "Telegraphic symbol chaining"), ["LOW"])
        self.assertEqual(sev_of(doc, "Stacked-pipe title"), ["LOW"])

    def test_closing_line_strips_bold_lead(self):
        body = "第一段讲背景。\n\n**关键判断**：预热缓存把命中率拉到了 91%。后面补充细节。"
        self.assertEqual(cd.closing_line(body), "关键判断：预热缓存把命中率拉到了 91%。")

    def test_baseline_downgrades_honest_list_when_absent_in_original(self):
        import io
        from contextlib import redirect_stdout
        from pathlib import Path
        from tempfile import TemporaryDirectory

        doc = (
            "<title>分享</title>"
            "<h2>背景</h2><p>结论：2026 年改完耗时 10 ms，我查了日志，边界限于单机房。</p>"
            "<h2>决策</h2><p>我们做了选择，改用新方案，这一步把耗时压到 10 ms。</p>"
            "<h2>结果</h2><p>最终上线稳定运行 30 天，核心指标达标。</p>"
        )
        with TemporaryDirectory() as td:
            old_p = Path(td) / "old.xml"
            new_p = Path(td) / "new.xml"
            old_p.write_text(doc, encoding="utf-8")
            new_p.write_text(doc, encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                cd.main([str(new_p), "--genre", "long-form", "--baseline", str(old_p)])
            out = buf.getvalue()
            self.assertIn("[LOW] No honest list", out)
            self.assertIn("absent in baseline", out)


        # 3 dated cases in 1 block: clean for expert (min 4), flagged for partner (3) and exec (2).
        cases_3 = (
            "# 方案\n\n目标覆盖 3 类存储，边界限于核心库。\n\n"
            "切主脑裂发生在 0314、0618 与 0912 三起事故中，原因均为旧主未彻底禁写。\n"
        )
        self.assertTrue(any(s == "MED" and "Cases stacked in prose" in m for s, m in cd.analyze(cases_3, audience="exec")[3]))
        self.assertTrue(any(s == "LOW" and "Cases stacked in prose" in m for s, m in cd.analyze(cases_3, audience="partner")[3]))
        self.assertFalse(any("Cases stacked in prose" in m for _, m in cd.analyze(cases_3, audience="expert")[3]))

    def test_exec_flags_heavy_prose_section(self):
        heavy_sec = (
            "# 目标与取舍\n\n覆盖 3 类核心存储，边界限于核心库。\n\n"
            "## 一、背景细节\n\n"
            + ("这是一段面向执行层的详细机制展开，包含节点拓扑与副本同步状态机细节。" * 35)
        )
        self.assertTrue(any("Heavy sections for exec" in m for _, m in cd.analyze(heavy_sec, audience="exec")[3]))
        self.assertFalse(any("Heavy sections for exec" in m for _, m in cd.analyze(heavy_sec, audience="partner")[3]))


class Cli(unittest.TestCase):
    def run_cli(self, text, *flags):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "draft.md")
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cd.main([path, *flags])
        return code, out.getvalue()

    def test_default_exit_is_zero_even_with_findings(self):
        code, out = self.run_cli(FLAT)
        self.assertEqual(code, 0)
        self.assertIn("[HIGH]", out)

    def test_fail_on_levels(self):
        med_only = SHARP + "\n\n这套方案业界领先。"
        self.assertEqual(self.run_cli(med_only, "--strict")[0], 0)
        self.assertEqual(self.run_cli(med_only, "--fail-on", "high")[0], 0)
        self.assertEqual(self.run_cli(med_only, "--fail-on", "med")[0], 1)
        self.assertEqual(self.run_cli(FLAT, "--strict")[0], 1)

    def test_fail_on_low_passes_clean_draft(self):
        code, out = self.run_cli(BRIEF_GOOD, "--genre", "briefing", "--fail-on", "low")
        self.assertEqual(code, 0, out)
        self.assertIn("No structural red flags", out)

    def test_skim_prints_lines_and_mode(self):
        code, out = self.run_cli(long_doc(), "--skim")
        self.assertEqual(code, 0)
        self.assertIn("Skim test", out)
        self.assertIn("thesis: 一句话结论：容量决定上限", out)
        self.assertIn("[6] 6 Chapter 6 → 本章证明了前提 6", out)
        self.assertIn("long-form, 8 sections", out)

    def test_genre_shown_in_header(self):
        self.assertIn("|  sop, ", self.run_cli(SOP_GOOD, "--genre", "sop")[1])

    def test_audience_flag_shown_in_header_and_enforced(self):
        mid_bullets = (
            "# 方案\n\n目标覆盖 3 类存储，边界限于核心库。\n\n"
            + "\n".join(
                f"- 条目{i}：" + "用于验证不同受众档位对单条列表字数阈值差异的一段中等长度说明文字正好七十多字" * 2
                for i in range(2)
            )
        )
        code_p, out_p = self.run_cli(mid_bullets, "--audience", "partner")
        code_e, out_e = self.run_cli(mid_bullets, "--audience", "exec", "--fail-on", "med")
        self.assertEqual(code_p, 0)
        self.assertNotIn("audience=", out_p)
        self.assertEqual(code_e, 1, out_e)
        self.assertIn("audience=exec", out_e)


if __name__ == "__main__":
    unittest.main()
