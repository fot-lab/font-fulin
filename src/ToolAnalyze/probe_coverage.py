#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""字体字符覆盖检测的统一入口。

区块表取自 Unicode 16.0.0 Blocks.txt，覆盖基本拉丁到增补私用区 B、CJK 扩展
A–I、Emoji、古文字等全部 338 个区块；编码集按「地区 / 标准族」组织，覆盖：

- 中文：GB 2312、GBK、GB 18030（双字节区 / 四字节区 / 全量）、Big5、
  Big5-HKSCS、CP950
- 日文：JIS X 0201 / 0208 / 0212 / 0213、Shift_JIS、Shift_JIS-2004、
  EUC-JP、EUC-JIS-2004
- 韩文：KS X 1001、EUC-KR、CP949（UHC）、Johab
- 汉字规范字表 / 国际汉字集（码位清单型，无编解码器）：通用规范汉字表
  （全表 8105 字，含一级 / 二级 / 三级）、IICore 国际表意文字核心
  （9810 字，含 A / B / C 级）
- 西欧 / 中欧 / 东欧 / 西里尔 / 希腊 / 土耳其 / 希伯来 / 阿拉伯：
  ISO 8859 全系、Windows-1250–1258、KOI8-R/U、CP437/850/852/866、
  Mac Roman/Cyrillic/Greek/Latin-2/Turkish/Icelandic
- 泰国 / 越南：TIS-620、CP874、Windows-1258

无法用运行环境编解码器枚举的标准（VISCII、TCVN 5712、CNS 11643、ISCII）
在 ``--list`` 中明确标注，不伪造覆盖率。

输入：Glyphs 包（.glyphspackage）、.glyphs 源码、UFO 目录、TTF/OTF/TTC。

用法（仓库根下）：

  .venv/Scripts/python.exe src/ToolAnalyze/probe_coverage.py \
      external/Chillkai-release/ChillKai/ChillKai.ttf

  .venv/Scripts/python.exe src/ToolAnalyze/probe_coverage.py \
      src/FulinScriptKai/build/out/FulinScriptKai-Regular.ttf \
      --only CJKUnified,CJKExtB,CJKExtI -o tmp/coverage.csv --json tmp/coverage.json

  .venv/Scripts/python.exe src/ToolAnalyze/probe_coverage.py \
      font.ttf --all-sets --sample 8 --sort gaps

  .venv/Scripts/python.exe src/ToolAnalyze/probe_coverage.py \
      font.ttf --gb --missing tmp/gb-gaps.csv

  .venv/Scripts/python.exe src/ToolAnalyze/probe_coverage.py \
      font.ttf --set TGH,TGH-1,IICore --missing tmp/han-std-gaps.csv

参数：
  --only PATTERNS   只统计匹配的区块：key、Unicode 区块名、或名称子串，
                    逗号分隔；例如 CJKUnified,Extension-B,Emoji
  --set KEYS        只统计指定编码集（逗号分隔，见 --list）；码位清单型标准
                    同样走 --set，如 TGH,TGH-1,IICore,IICore-A
  --gb              等价于 --set GB2312,GBK,GB18030，一次给出国标三套覆盖率
  --all-sets        统计全部编码集（含较慢的 GB18030 四字节全量）
  --no-sets         跳过编码集统计
  --no-blocks       跳过区块表，只看编码集
  --missing PATH    导出所选编码集的完整缺字清单 CSV（列见 GAP_COLUMNS），
                    并打印每套的「汉字 / 非汉字」缺口拆分
  --missing-limit N --missing 每个编码集最多导出 N 行，0 表示全部（默认 0）
  --sample N        每项样例数，默认 4
  --skip-empty      表格里隐藏实有字符数为 0 的区块（CSV 仍写全量）
  --sort MODE       key（按码位）/ gaps（覆盖率升序）/ covered（覆盖数降序）
  -o, --csv PATH    导出 CSV（UTF-8 BOM；列见 coverage_core.MATRIX_COLUMNS）
  --json PATH       导出 JSON（含汇总、CJK 表意字合计与完整行矩阵）
  --list            列出区块表与编码集后退出

覆盖率有两种分母：跨度（区块完整码位，含未分配码位）与已分配（运行环境 UCD
已分配的码位）。后者依赖当前 Python 的 unicodedata 版本；比运行环境更新的区块
（如 16.0 新增的 Garay、Todhri）会显示「—」，表示运行时 UCD 尚未收录。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

import coverage_core as core
from coverage_core import (
    BLOCKS,
    CJK_BLOCK_KEYS,
    CJK_ENCODING_KEYS,
    SPEC_BY_KEY,
    STANDARD_SETS,
    UNSUPPORTED_STANDARDS,
    CoverageReport,
    ListSpec,
    analyze,
    encoding_gap,
    resolve_block_patterns,
    resolve_encoding_keys,
    resolve_path,
    write_gap_csv,
)

GB_KEYS = ("GB2312", "GBK", "GB18030")
"""--gb 的展开结果：国标三套（GB 2312 全集在 GBK、GB 18030 内均被包含）。"""


# ---------------------------------------------------------------- 文本渲染


def _fmt_percent(value: Optional[float]) -> str:
    return "—" if value is None else f"{value:.1%}"


def _truncate(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 1] + "…"


def render_blocks(report: CoverageReport, *, skip_empty: bool, sort: str, title: str = "区块") -> None:
    rows = list(report.blocks)
    if skip_empty:
        rows = [row for row in rows if row.covered]
    if sort == "gaps":
        rows.sort(key=lambda r: (r.coverage_span, -r.span))
    elif sort == "covered":
        rows.sort(key=lambda r: (-r.covered, r.block.start))
    else:
        rows.sort(key=lambda r: r.block.start)

    name_width = min(max((len(row.block.display) for row in rows), default=12) + 1, 60)
    header = (
        f"{title:<{name_width}}{'码位范围':<19}{'覆盖':>7}{'跨度':>8}{'已分配':>8}"
        f"{'覆盖/跨度':>10}{'覆盖/已分配':>13}  样例"
    )
    print(header)
    for row in rows:
        display = _truncate(f"{row.block.display} ({row.block.key})", name_width - 1)
        print(
            f"{display:<{name_width}}"
            f"{f'U+{row.block.start:04X}-U+{row.block.end:04X}':<19}"
            f"{row.covered:>7,}{row.span:>8,}{row.assigned:>8,}"
            f"{row.coverage_span:>9.1%}{_fmt_percent(row.coverage_assigned):>13}  "
            f"{', '.join(row.samples)}"
        )


def render_encodings(report: CoverageReport) -> None:
    if not report.encodings:
        return
    name_width = min(
        max((len(item.spec.name) + len(item.spec.key) + 4 for item in report.encodings), default=12) + 1, 56
    )
    print()
    print(f"{'地区 / 标准':<{name_width}}{'收录':>11}{'覆盖':>9}{'缺字':>11}{'覆盖率':>9}  缺字样例")
    current_group = None
    for item in report.encodings:
        if item.spec.group != current_group:
            current_group = item.spec.group
            print(f"  [{current_group}]")
        display = _truncate(f"{item.spec.name} ({item.spec.key})", name_width - 3)
        print(
            f"  {display:<{name_width - 2}}{item.total:>11,}{item.covered:>9,}{item.missing:>11,}"
            f"{item.coverage:>8.1%}  {', '.join(item.missing_samples)}"
        )


def render_summary(report: CoverageReport) -> None:
    cjk = report.cjk_ideograph_summary()
    print(f"输入: {report.path}")
    print(
        f"格式: {report.fmt}    唯一映射码位: {report.unique_codepoints:,}"
        f"    非 BMP 码位: {report.non_bmp:,}    无 unicode 的字形: {report.unmapped:,}"
    )
    nonempty = sum(1 for row in report.blocks if row.covered)
    print(
        f"区块: {nonempty}/{len(report.blocks)} 个非空（本表统计范围）"
        f"    区块外码位: {report.outside_covered:,}"
    )
    print(
        f"UCD: Unicode {report.ucd_version}（已分配数依赖运行环境）"
        f"    区块表: Unicode {core.UNICODE_VERSION}"
    )
    print(
        f"CJK 表意字合计: {cjk['covered']:,} / 跨度 {cjk['span']:,}（{cjk['coverage_span']:.1%}）"
        f" / 已分配 {cjk['assigned']:,}"
        f"（{_fmt_percent(cjk['coverage_assigned'])}）"
    )
    print()


# ---------------------------------------------------------------- 参数与主流程


def _build_parser(preset: str) -> argparse.ArgumentParser:
    title = "按 Unicode 区块与编码集统计字体覆盖"
    if preset == "cjk":
        title = "按 CJK 区块与中文编码集统计字体覆盖"
    elif preset == "gb":
        title = "统计国标编码覆盖率（GB 2312 / GBK / GB 18030）"
    parser = argparse.ArgumentParser(description=title)
    parser.add_argument("path", nargs="?", type=Path, help="字体源码或成品路径")
    parser.add_argument("--only", help="只统计匹配的区块（key / 区块名 / 子串，逗号分隔）")
    parser.add_argument("--set", dest="sets", help="只统计指定编码集（逗号分隔，见 --list）")
    parser.add_argument("--gb", action="store_true", help="等价于 --set GB2312,GBK,GB18030（国标三套）")
    parser.add_argument("--all-sets", action="store_true", help="统计全部编码集（含 GB18030 四字节全量）")
    parser.add_argument("--no-sets", action="store_true", help="跳过编码集统计")
    parser.add_argument("--missing", type=Path, help="导出所选编码集的完整缺字清单 CSV")
    parser.add_argument("--missing-limit", type=int, default=0, help="每个编码集最多导出多少条缺字，0 为全部")
    parser.add_argument("--all-blocks", action="store_true", help="CJK 预设下改为统计全部区块")
    parser.add_argument("--no-blocks", action="store_true", help="跳过区块表，只看编码集")
    parser.add_argument("--sample", type=int, default=4, help="每项样例数，默认 4")
    parser.add_argument("--skip-empty", action="store_true", help="表格隐藏实有字符为 0 的区块")
    parser.add_argument("--sort", choices=("key", "gaps", "covered"), default="key", help="区块排序方式")
    parser.add_argument("-o", "--csv", type=Path, help="导出 CSV")
    parser.add_argument("--json", type=Path, help="导出 JSON")
    parser.add_argument("--list", "--list-blocks", dest="list_", action="store_true", help="列出区块表与编码集后退出")
    return parser


def print_list(preset: str) -> None:
    keys = None if preset != "cjk" else set(CJK_BLOCK_KEYS)
    if preset != "gb":
        for block in BLOCKS:
            if keys is not None and block.key not in keys:
                continue
            print(f"{block.key:<26}{block.name:<52}U+{block.start:04X}-U+{block.end:04X}  ({block.span} 码位)")
        print()
    current_group = None
    for spec in STANDARD_SETS:
        if preset == "cjk" and spec.key not in CJK_ENCODING_KEYS:
            continue
        if spec.group != current_group:
            current_group = spec.group
            print(f"[{current_group}]")
        note = "（较慢，需 --all-sets 或显式 --set）" if spec.expensive else ""
        if isinstance(spec, ListSpec):
            note = f"（码位清单 {spec.file}{'，' + spec.level + ' 级' if spec.level else ''}）"
        print(f"  {spec.key:<22}{spec.name}{note}")
    print()
    print("暂不支持（运行环境无对应编解码器，无法枚举码位）：")
    for name in UNSUPPORTED_STANDARDS:
        print(f"  {name}")


def _resolve_encoding_selection(args, preset: str) -> Optional[List[str]]:
    if args.no_sets and (args.sets or args.gb):
        raise SystemExit("--no-sets 与 --set/--gb 不能同时使用")
    if args.no_sets:
        return []
    if args.gb and args.sets:
        raise SystemExit("--gb 已指定 GB2312/GBK/GB18030，不能再叠加 --set")
    if args.gb:
        return list(GB_KEYS)
    if args.sets:
        return resolve_encoding_keys(args.sets.split(","))
    if preset == "gb" and not args.all_sets:
        return list(GB_KEYS)
    if preset == "cjk" and not args.all_sets:
        return [key for key in CJK_ENCODING_KEYS if not SPEC_BY_KEY[key].expensive]
    return [spec.key for spec in STANDARD_SETS if args.all_sets or not spec.expensive]


def render_gap_summary(report: CoverageReport) -> None:
    """打印每套编码的缺口拆分：汉字 / 非汉字，以及缺口最集中的区块。"""
    if not report.encodings:
        return
    print()
    print(f"{'编码集':<34}{'收录':>11}{'缺字':>10}{'汉字':>9}{'非汉字':>10}  缺口最多的区块")
    for item in report.encodings:
        gap = encoding_gap(report.codes, item.spec)
        top = sorted(gap["by_block"].items(), key=lambda kv: -kv[1])[:3]
        top_text = "、".join(f"{key} {count:,}" for key, count in top) or "—"
        print(
            f"{item.spec.name:<34}{gap['total']:>11,}{len(gap['missing']):>10,}"
            f"{gap['han']:>9,}{gap['non_han']:>10,}  {top_text}"
        )


def run(argv: Optional[List[str]] = None, preset: str = "all") -> int:
    parser = _build_parser(preset)
    args = parser.parse_args(argv)

    if args.list_:
        print_list(preset)
        return 0

    path = resolve_path(args.path)
    block_keys: Optional[List[str]] = None
    if args.no_blocks and args.only:
        raise SystemExit("--no-blocks 与 --only 不能同时使用")
    if args.no_blocks:
        block_keys = []
    elif args.only:
        block_keys = resolve_block_patterns(args.only.split(","))
        if not block_keys:
            raise SystemExit(f"--only 未匹配任何区块：{args.only}")
    elif preset == "cjk" and not args.all_blocks:
        block_keys = [b.key for b in BLOCKS if b.key in CJK_BLOCK_KEYS]
    elif preset == "gb":
        block_keys = []

    encoding_keys = _resolve_encoding_selection(args, preset)

    report = analyze(
        path,
        block_keys=block_keys,
        encoding_keys=encoding_keys,
        sample=args.sample,
        collect_missing=bool(args.missing),
    )

    render_summary(report)
    if block_keys != []:
        render_blocks(report, skip_empty=args.skip_empty, sort=args.sort)
    render_encodings(report)

    if args.missing:
        specs = [item.spec for item in report.encodings]
        if not specs:
            raise SystemExit("--missing 需要至少一个编码集，请配合 --set / --gb / --all-sets 使用")
        summaries = write_gap_csv(args.missing, report.codes, specs, limit=max(0, args.missing_limit))
        render_gap_summary(report)
        print(f"\n缺字清单已写入: {args.missing}（{len(specs)} 个编码集，共 "
              f"{sum(item['missing_count'] for item in summaries):,} 条缺字）")

    if args.csv:
        report.write_csv(args.csv)
        print(f"\nCSV 已写入: {args.csv}")
    if args.json:
        report.write_json(args.json, extra={"preset": preset})
        print(f"JSON 已写入: {args.json}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    return run(argv, preset="all")


if __name__ == "__main__":
    sys.exit(main())
