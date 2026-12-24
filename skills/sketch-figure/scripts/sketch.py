#!/usr/bin/env python3
"""CLI for the sketch-figure skill (hand-drawn Excalidraw/sketchbook pure-SVG engine).

Subcommands:
  types                                      List all 7 diagram types and when to use each
  example <type> [--fields]                  Print a runnable example JSON or field summary
  build <spec.json> [-o out] [--preview]     Build one JSON spec to SVG (+ optional 2x PNG)
  batch --figures DIR --out DIR [--check]    Batch build or CI-check a directory of specs
  lint <file.svg>                            Check pure-SVG safety & rendered <text> overlaps
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
EXAMPLES_DIR = SKILL_DIR / "examples"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import sketch_svg as eng

TYPE_INFO: dict[str, dict[str, object]] = {
    "evolution_chain": {
        "zh": "演进因果链",
        "when": "技术演进、痛点→破局→新代价→多路分叉，配底部倾斜便签",
        "required": ["type", "title", "steps"],
        "optional": [
            "subtitle",
            "badge",
            "cols",
            "branches",
            "sticky_notes",
            "note",
            "width",
            "seed_salt",
        ],
        "fields": {
            "steps[]": "{era?, title, problem?, breakthrough?, new_pain?, tone?}",
            "branches[]": "{title, detail, tone?}",
            "sticky_notes[]": "{title?, text, tone?}",
        },
    },
    "spacetime": {
        "zh": "时序漫话",
        "when": "多节点/多服务按时间推进的消息交互、网络分区墙、停顿区间与对话气泡",
        "required": ["type", "title", "nodes"],
        "optional": [
            "subtitle",
            "badge",
            "messages",
            "events",
            "partitions",
            "callouts",
            "note",
            "width",
            "lane_height",
            "seed_salt",
        ],
        "fields": {
            "nodes[]": "{id, label, role?, tone?, icon?}",
            "messages[]": "{from, to, t1, t2, label?, tone?, dashed?, lost?, style?(solid|dashed|drop|slow), mono?}",
            "events[]": "{node, t, t2?, label, tone?, kind?(dot|commit|gc_pause|crash), pos?(above|below)}",
            "partitions[]": "{t1, t2, between:[idA,idB] | after_row:int, label?}",
            "callouts[]": "{node, t, text, side?(top|bottom), tone?}",
        },
    },
    "log_tape": {
        "zh": "日志/流水纸带",
        "when": "多帧展示复制日志、队列/缓冲区槽位变化、冲突截断与提交线推移",
        "required": ["type", "title", "panels (or replicas)"],
        "optional": [
            "subtitle",
            "badge",
            "callout",
            "note",
            "width",
            "seed_salt",
        ],
        "fields": {
            "panels[]": "{label?, replicas[], callout?}",
            "replicas[]": "{label, role?, icon?, tone?, commit_idx?, entries[]}",
            "entries[]": "{idx, term?, cmd, state?(normal|committed|conflict|ghost)}",
        },
    },
    "quorum_ring": {
        "zh": "拓扑/环与圈选",
        "when": "法定人数交集圈选、一致性哈希环、Gossip/分片拓扑与节点连线",
        "required": ["type", "title", "nodes"],
        "optional": [
            "subtitle",
            "badge",
            "mode",
            "groups",
            "edges",
            "keys",
            "side_notes",
            "center_label",
            "center_sub",
            "note",
            "width",
            "body_height",
            "seed_salt",
        ],
        "fields": {
            "mode": "'quorum' (default) | 'ring' | 'gossip'",
            "nodes[]": "{id, label, tag?, angle?(deg), r_scale?, x?(0-1), y?(0-1), tone?, icon?}",
            "groups[]": "{label, members:[node_id...], tone?}",
            "edges[]": "{from, to, label?, tone?, dashed?, curve?}",
            "keys[]": "{label, angle, target_node?, tone?} (ring mode)",
            "side_notes[]": "{title?, text, tone?}",
        },
    },
    "matrix_diff": {
        "zh": "手账对照矩阵",
        "when": "3–8 个方案/系统在多个维度上的横向对照，支持行角标与列权重",
        "required": ["type", "title", "columns", "rows"],
        "optional": [
            "subtitle",
            "badge",
            "name_col_title",
            "name_col_width",
            "col_weights",
            "note",
            "width",
            "seed_salt",
        ],
        "fields": {
            "columns[]": "数据列名列表（不含首列对象名）",
            "rows[]": "{name, subtitle?, badge?, tone?, cells:[str...]}",
        },
    },
    "decision_tree": {
        "zh": "手绘选型决策树",
        "when": "按关键约束逐层判断并落到明确推荐方案，可带红色反模式警示节点",
        "required": ["type", "title", "nodes", "edges"],
        "optional": [
            "subtitle",
            "badge",
            "note",
            "width",
            "seed_salt",
        ],
        "fields": {
            "nodes[]": "{id, kind?(question|recommend|antipattern), label, detail?, tone?}",
            "edges[]": "{from, to, label?, tone?}",
        },
    },
    "state_machine": {
        "zh": "状态机涂鸦",
        "when": "协议/对象状态流转、自环与触发条件，底部可附绿色不变量守卫盒",
        "required": ["type", "title", "states", "transitions"],
        "optional": [
            "subtitle",
            "badge",
            "guards",
            "guards_title",
            "note",
            "width",
            "row_height",
            "seed_salt",
        ],
        "fields": {
            "states[]": "{id, label, sub?, row, col, tone?, icon?}",
            "transitions[]": "{from, to, label?, tone?, dashed?, style?(solid|dashed), curve?}",
            "guards[]": "底部不变量 / 约束列表（自动折行）",
            "guards_title": "守卫盒标题（默认 '核心不变量（Safety Guards）'）",
        },
    },
}

TONES = list(eng.PALETTE.keys())
ICONS = ["server", "crown", "clock", "bolt", "crash", "zzz"]


def cmd_types(_args: argparse.Namespace) -> int:
    print("Available sketch-figure types (7):\n")
    for k, info in TYPE_INFO.items():
        print(f"  {k:<18} {info['zh']:<10} — {info['when']}")
    print(f"\nTones ({len(TONES)}): {', '.join(TONES)}")
    print(f"Icons ({len(ICONS)}): {', '.join(ICONS)}")
    return 0


def cmd_example(args: argparse.Namespace) -> int:
    kind = args.type
    if kind not in TYPE_INFO:
        print(
            f"unknown type {kind!r}; choose from {', '.join(TYPE_INFO)}",
            file=sys.stderr,
        )
        return 1
    if args.fields:
        info = TYPE_INFO[kind]
        print(f"Type: {kind} ({info['zh']})")
        print(f"When: {info['when']}")
        print(f"Required: {', '.join(info['required'])}")  # type: ignore[arg-type]
        print(f"Optional: {', '.join(info['optional'])}")  # type: ignore[arg-type]
        print("\nFields:")
        for fk, fv in info["fields"].items():  # type: ignore[union-attr]
            print(f"  {fk:<16} {fv}")
        print(f"\nTones: {', '.join(TONES)}")
        print(f"Icons: {', '.join(ICONS)}")
        return 0
    ex = EXAMPLES_DIR / f"{kind}.json"
    if not ex.is_file():
        print(f"example file missing: {ex}", file=sys.stderr)
        return 1
    print(ex.read_text(encoding="utf-8").rstrip())
    return 0


def _resolve_single_out(spec_path: Path, out_arg: str | None) -> Path:
    if not out_arg:
        return spec_path.with_suffix(".svg")
    p = Path(out_arg)
    if p.suffix.lower() == ".svg":
        return p
    return p / f"{spec_path.stem}.svg"


def cmd_build(args: argparse.Namespace) -> int:
    spec_path = Path(args.spec)
    if not spec_path.is_file():
        print(f"ERROR: spec file not found: {spec_path}", file=sys.stderr)
        return 1
    try:
        data = json.loads(spec_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERROR: invalid JSON in {spec_path}: {exc}", file=sys.stderr)
        return 1

    seed_key = args.seed or spec_path.name
    try:
        svg, errs = eng.render_spec(data, seed_key)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: render failed for {spec_path}: {exc}", file=sys.stderr)
        return 1

    if errs:
        for e in errs:
            print(f"ERROR {spec_path}: {e}", file=sys.stderr)
        return 1

    out_svg = _resolve_single_out(spec_path, args.out)
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    out_svg.write_text(svg, encoding="utf-8")
    print(f"OK {out_svg}")

    if args.preview:
        out_png = Path(args.preview_out) if args.preview_out else out_svg.with_suffix(".png")
        try:
            eng.render_png_preview(out_svg, out_png)
        except Exception as exc:  # noqa: BLE001
            print(f"ERROR: preview failed: {exc}", file=sys.stderr)
            return 2
        print(f"PREVIEW {out_png}")
    return 0


def _collect_batch_specs(fig_dir: Path, filt: str | None) -> list[tuple[Path, str, Path]]:
    """Return list of (spec_path, rel_seed_key, relative_svg_path)."""
    out: list[tuple[Path, str, Path]] = []
    # Book layout: <figures>/<chapter>/<NN>.json -> <out>/<chapter>/fig-<NN>.svg
    nested = sorted(fig_dir.glob("*/[0-9][0-9].json"))
    if nested:
        for sp in nested:
            if filt and not (
                sp.parent.name.startswith(filt) or sp.parent.name == filt
            ):
                continue
            rel_key = f"{fig_dir.name}/{sp.relative_to(fig_dir).as_posix()}"
            rel_svg = Path(sp.parent.name) / f"fig-{sp.stem}.svg"
            out.append((sp, rel_key, rel_svg))
        return out
    # Flat layout: <figures>/*.json -> <out>/*.svg
    for sp in sorted(fig_dir.glob("*.json")):
        if filt and not sp.stem.startswith(filt):
            continue
        rel_key = f"{fig_dir.name}/{sp.name}"
        out.append((sp, rel_key, Path(f"{sp.stem}.svg")))
    return out


def cmd_batch(args: argparse.Namespace) -> int:
    fig_dir = Path(args.figures)
    out_dir = Path(args.out)
    if not fig_dir.is_dir():
        print(f"ERROR: figures dir not found: {fig_dir}", file=sys.stderr)
        return 1
    items = _collect_batch_specs(fig_dir, args.filter)
    if not items:
        print("no figure specs found", file=sys.stderr)
        return 0 if args.check else 1

    errors = 0
    built = 0
    preview_dir = Path(args.preview_dir) if args.preview_dir else (fig_dir / ".preview")
    for sp, rel_key, rel_svg in items:
        data = json.loads(sp.read_text(encoding="utf-8"))
        svg, errs = eng.render_spec(data, rel_key)
        if errs:
            for e in errs:
                print(f"ERROR {rel_key}: {e}", file=sys.stderr)
            errors += len(errs)
            continue
        target = out_dir / rel_svg
        if args.check:
            if not target.is_file() or target.read_text(encoding="utf-8") != svg:
                print(f"STALE {target}", file=sys.stderr)
                errors += 1
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(svg, encoding="utf-8")
            built += 1
            if args.preview:
                png = preview_dir / rel_svg.with_suffix(".png")
                eng.render_png_preview(target, png)

    if errors:
        print(f"sketch batch failed with {errors} error(s)", file=sys.stderr)
        return 1
    if args.check:
        print(f"sketch batch --check OK ({len(items)} figures)")
    else:
        print(f"sketch batch built {built} figure(s)")
    return 0


def cmd_lint(args: argparse.Namespace) -> int:
    path = Path(args.svg)
    if not path.is_file():
        print(f"ERROR: file not found: {path}", file=sys.stderr)
        return 1
    svg_text = path.read_text(encoding="utf-8")
    errs = eng.check_svg_safety(svg_text) + eng.check_svg_text_overlaps(svg_text)
    if errs:
        for e in errs:
            print(f"ERROR {path}: {e}", file=sys.stderr)
        return 1
    print(f"LINT OK {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="sketch.py",
        description="Hand-drawn Excalidraw/sketchbook pure-SVG diagram generator.",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_types = sub.add_parser("types", help="List all 7 diagram types, tones, and icons")
    p_types.set_defaults(fn=cmd_types)

    p_ex = sub.add_parser("example", help="Print a runnable example spec or field table")
    p_ex.add_argument("type", help="Diagram type name")
    p_ex.add_argument("--fields", action="store_true", help="Show field summary instead of JSON")
    p_ex.set_defaults(fn=cmd_example)

    p_build = sub.add_parser("build", help="Render one JSON spec to pure SVG")
    p_build.add_argument("spec", help="Path to JSON spec file")
    p_build.add_argument("-o", "--out", help="Output .svg path or output directory")
    p_build.add_argument("--seed", help="Optional deterministic seed key (defaults to filename)")
    p_build.add_argument("--preview", action="store_true", help="Also render 2x PNG via headless Chrome")
    p_build.add_argument("--preview-out", help="Custom PNG output path when --preview is set")
    p_build.set_defaults(fn=cmd_build)

    p_batch = sub.add_parser("batch", help="Batch build or CI-check a directory of specs")
    p_batch.add_argument("--figures", required=True, help="Directory of JSON specs")
    p_batch.add_argument("--out", required=True, help="Directory for output SVGs")
    p_batch.add_argument("--filter", help="Optional chapter/prefix filter")
    p_batch.add_argument("--check", action="store_true", help="Verify SVGs match specs byte-for-byte")
    p_batch.add_argument("--preview", action="store_true", help="Also render 2x PNGs via headless Chrome")
    p_batch.add_argument("--preview-dir", help="Custom PNG preview directory")
    p_batch.set_defaults(fn=cmd_batch)

    p_lint = sub.add_parser("lint", help="Check an SVG file for pure-vector safety")
    p_lint.add_argument("svg", help="Path to SVG file")
    p_lint.set_defaults(fn=cmd_lint)

    args = ap.parse_args(argv)
    return int(args.fn(args))


if __name__ == "__main__":
    raise SystemExit(main())
