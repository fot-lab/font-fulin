#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 Unicode CJK 区块与中文编码字符集统计字体覆盖。

与 probe_script_coverage.py 的分工：那个工具做「全部 Unicode 区块」的粗粒度
体检；本工具聚焦 CJK，额外给出扩展 B–H 的覆盖、全部 CJK 表意字总量，以及
GB2312 / GBK / GB18030 双字节区 / Big5 / Big5-HKSCS 这些实际交付字符集的
缺口数与缺字示例，用来回答「这个字体中文够不够用」。

输入格式沿用 probe_script_coverage.py：Glyphs 包、.glyphs 源码、UFO 目录、
TTF/OTF/TTC 成品均可直接传入。

用法（仓库根下，任选其一）：

  .venv/Scripts/python.exe src/ToolAnalyze/probe_cjk_coverage.py \
      external/Chillkai-release/ChillKai/ChillKai.ttf

  .venv/Scripts/python.exe src/ToolAnalyze/probe_cjk_coverage.py \
      src/FulinScriptKai/build/out/FulinScriptKai-Regular.ttf \
      --json tmp/cjk-coverage.json --sample 8

  .venv/Scripts/python.exe src/ToolAnalyze/probe_cjk_coverage.py \
      external/Chillkai-release/ChillKai/ChillKai.ttf \
      --only CJKUnified,CJKExtA --set GB2312,GBK

常用参数：
  --json PATH      额外写一份 JSON（区块与编码集统计）
  --sample N       每项打印的样例字形数，默认 4
  --only KEYS      只看指定区块（逗号分隔，见 --list）
  --set NAMES      只看指定编码集（逗号分隔，见 --list）
  --skip-empty     不打印实有字数为 0 的区块
  --list           列出区块表与编码集后退出

注意：区块覆盖率的分母是该区块的完整码位跨度（含未分配码位），只作横向
比较；编码集覆盖率的分母才是该字符集自身收录的字符，更接近实际缺字体感。
"""

from __future__ import annotations

import argparse
import json
import sys
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from probe_script_coverage import read_codepoints  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]

# (key, 中文名, 起始码位, 结束码位)；CJK 相关区块，按码位升序
BLOCKS: Tuple[Tuple[str, str, int, int], ...] = (
    ("CJKRadicalsSupp", "CJK 部首补充", 0x2E80, 0x2EFF),
    ("KangxiRadicals", "康熙部首", 0x2F00, 0x2FDF),
    ("CJKSymbols", "CJK 符号和标点", 0x3000, 0x303F),
    ("Hiragana", "平假名", 0x3041, 0x309F),
    ("Katakana", "片假名", 0x30A1, 0x30FF),
    ("Bopomofo", "注音符号", 0x3100, 0x312F),
    ("CJKStrokes", "CJK 笔画", 0x31C0, 0x31EF),
    ("EnclosedCJK", "带圈 CJK", 0x3200, 0x32FF),
    ("CJKCompat", "CJK 兼容字符", 0x3300, 0x33FF),
    ("CJKExtA", "CJK 扩展-A", 0x3400, 0x4DBF),
    ("CJKUnified", "CJK 统一汉字（基本区）", 0x4E00, 0x9FFF),
    ("HangulSyllables", "韩文音节", 0xAC00, 0xD7A3),
    ("CJKCompatIdeographs", "CJK 兼容汉字", 0xF900, 0xFAFF),
    ("VerticalForms", "竖排形式", 0xFE10, 0xFE1F),
    ("CJKCompatForms", "CJK 兼容形式", 0xFE30, 0xFE4F),
    ("SmallFormVariants", "小写变体形式", 0xFE50, 0xFE6F),
    ("HalfwidthFullwidth", "半角与全角形式", 0xFF00, 0xFFEF),
    ("CJKExtB", "CJK 扩展-B", 0x20000, 0x2A6DF),
    ("CJKExtC", "CJK 扩展-C", 0x2A700, 0x2B73F),
    ("CJKExtD", "CJK 扩展-D", 0x2B740, 0x2B81F),
    ("CJKExtE", "CJK 扩展-E", 0x2B820, 0x2CEAF),
    ("CJKExtF", "CJK 扩展-F", 0x2CEB0, 0x2EBEF),
    ("CJKCompatIdeographsSupp", "CJK 兼容汉字补充", 0x2F800, 0x2FA1F),
    ("CJKExtG", "CJK 扩展-G", 0x30000, 0x3134F),
    ("CJKExtH", "CJK 扩展-H", 0x31350, 0x323AF),
)

# CJK 表意字（汉字）区块：用于「全部汉字」总量统计
IDEOGRAPH_KEYS = frozenset(
    {
        "CJKExtA",
        "CJKUnified",
        "CJKExtB",
        "CJKExtC",
        "CJKExtD",
        "CJKExtE",
        "CJKExtF",
        "CJKExtG",
        "CJKExtH",
        "CJKCompatIdeographs",
        "CJKCompatIdeographsSupp",
    }
)

# (key, 说明, 解码器, 首字节范围, 尾字节范围, 需要跳过的尾字节判定)
# 双字节编码集：遍历字节对并用 Python 解码器校验，得到该字符集全部字符。
ENCODINGS: Tuple[Tuple[str, str, str, Tuple[int, int], Tuple[int, int]], ...] = (
    ("GB2312", "GB 2312-1980", "gb2312", (0xA1, 0xF7), (0xA1, 0xFE)),
    ("GBK", "GBK", "gbk", (0x81, 0xFE), (0x40, 0xFE)),
    ("GB18030-2B", "GB 18030 双字节区", "gb18030", (0x81, 0xFE), (0x40, 0xFE)),
    ("Big5", "Big5", "big5", (0xA1, 0xF9), (0x40, 0xFE)),
    ("Big5-HKSCS", "Big5-HKSCS", "big5hkscs", (0x87, 0xFE), (0x40, 0xFE)),
)


def _skip_tail(codec: str, first: int, tail: int) -> bool:
    """排除 GBK 系列里落在 0x7F 的空洞，以及 Big5 系列不用的中间字节。"""
    if tail == 0x7F:
        return True
    if codec in {"big5", "big5hkscs"}:
        return 0x7F <= tail <= 0xA0
    if codec == "big5hkscs" and first < 0x87:
        return True
    return False


@lru_cache(maxsize=None)
def encoding_chars(codec: str, first_range: Tuple[int, int], tail_range: Tuple[int, int]) -> Tuple[int, ...]:
    """枚举某双字节编码集能解码出的全部字符码位（结果缓存）。"""
    chars = set()
    for first in range(first_range[0], first_range[1] + 1):
        for tail in range(tail_range[0], tail_range[1] + 1):
            if _skip_tail(codec, first, tail):
                continue
            try:
                text = bytes((first, tail)).decode(codec)
            except (UnicodeDecodeError, ValueError):
                continue
            if len(text) == 1:
                chars.add(ord(text))
    return tuple(sorted(chars))


def block_of(code: int) -> str | None:
    for key, _label, start, end in BLOCKS:
        if start <= code <= end:
            return key
    return None


def summarize(codes: Sequence[int], sample: int) -> Dict[str, dict]:
    stats = {key: {"count": 0, "samples": []} for key, *_ in BLOCKS}
    outside = 0
    for code in codes:
        key = block_of(code)
        if key is None:
            outside += 1
            continue
        stats[key]["count"] += 1
        if len(stats[key]["samples"]) < sample:
            stats[key]["samples"].append(f"U+{code:04X}")
    stats["_outside"] = {"count": outside, "samples": []}
    return stats


def encoding_stats(codes: set, names: Sequence[Tuple[str, str, str, tuple, tuple]] | None, sample: int) -> Dict[str, dict]:
    out = {}
    for key, desc, codec, first_range, tail_range in ENCODINGS:
        if names is not None and key not in names:
            continue
        charset = encoding_chars(codec, first_range, tail_range)
        missing = [cp for cp in charset if cp not in codes]
        covered = len(charset) - len(missing)
        out[key] = {
            "description": desc,
            "total": len(charset),
            "covered": covered,
            "missing": len(missing),
            "coverage": covered / len(charset) if charset else 0.0,
            "missing_samples": [f"U+{cp:04X}" for cp in missing[:sample]],
        }
    return out


def ideograph_total(codes: set) -> Tuple[int, int]:
    span = sum(end - start + 1 for key, _l, start, end in BLOCKS if key in IDEOGRAPH_KEYS)
    covered = sum(1 for cp in codes if block_of(cp) in IDEOGRAPH_KEYS)
    return covered, span


def render(path: Path, fmt: str, codes: set, unmapped: int, stats, enc_stats, only, skip_empty) -> None:
    print(f"输入: {path}")
    print(f"格式: {fmt}    唯一映射码位: {len(codes):,}    无 unicode 的字形: {unmapped:,}")
    print(f"非 BMP 码位: {sum(1 for cp in codes if cp > 0xFFFF):,}")
    covered, span = ideograph_total(codes)
    print(f"CJK 表意字合计: {covered:,} / {span:,}（{covered / span:.1%}，分母含未分配码位）")
    print()
    print(f"{'区块':<34}{'码位范围':<20}{'字数':>7}{'覆盖率':>9}  样例")
    for key, label, start, end in BLOCKS:
        if only and key not in only:
            continue
        count = stats[key]["count"]
        if skip_empty and count == 0:
            continue
        span_len = end - start + 1
        samples = ", ".join(stats[key]["samples"])
        print(f"{f'{label} ({key})':<34}{f'U+{start:04X}-{end:04X}':<20}{count:>7,}{count / span_len:>8.1%}  {samples}")
    if not only:
        print(f"{'其它（区块外码位）':<34}{'—':<20}{stats['_outside']['count']:>7,}")

    if enc_stats:
        print()
        print(f"{'编码集':<34}{'收录':>7}{'覆盖':>8}{'缺字':>7}{'覆盖率':>9}  缺字样例")
        for key, item in enc_stats.items():
            print(
                f"{f'{item['description']} ({key})':<34}{item['total']:>7,}{item['covered']:>8,}"
                f"{item['missing']:>7,}{item['coverage']:>8.1%}  {', '.join(item['missing_samples'])}"
            )


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="按 Unicode CJK 区块与中文编码集统计字体覆盖")
    parser.add_argument("path", nargs="?", type=Path, help="字体源码或成品路径")
    parser.add_argument("--json", type=Path, help="额外输出 JSON 统计")
    parser.add_argument("--sample", type=int, default=4, help="每项样例数，默认 4")
    parser.add_argument("--only", help="只看指定区块，逗号分隔的 key")
    parser.add_argument("--set", dest="sets", help="只看指定编码集，逗号分隔的 key")
    parser.add_argument("--skip-empty", action="store_true", help="隐藏实有字数为 0 的区块")
    parser.add_argument("--list", action="store_true", help="列出区块表与编码集后退出")
    args = parser.parse_args(argv)

    if args.list:
        for key, label, start, end in BLOCKS:
            print(f"{key:<26}{label:<20}U+{start:04X}-U+{end:04X}  ({end - start + 1} 码位)")
        print()
        for key, desc, codec, first_range, tail_range in ENCODINGS:
            print(f"{key:<26}{desc}")
        return 0

    if args.path is None:
        parser.error("缺少输入路径（或使用 --list）")
    path = args.path if args.path.is_absolute() else (Path.cwd() / args.path).resolve()
    if not path.exists():
        raise SystemExit(f"路径不存在：{path}")

    entries, unmapped, fmt = read_codepoints(path)
    codes = {code for _name, code in entries}
    only = {k.strip() for k in args.only.split(",") if k.strip()} if args.only else None
    names = {k.strip() for k in args.sets.split(",") if k.strip()} if args.sets else None

    stats = summarize(codes, args.sample)
    enc_stats = encoding_stats(codes, names, args.sample)
    render(path, fmt, codes, unmapped, stats, enc_stats, only, args.skip_empty)

    if args.json:
        covered, span = ideograph_total(codes)
        out = {
            "path": str(path),
            "format": fmt,
            "unique_mapped_codepoints": len(codes),
            "unmapped_glyphs": unmapped,
            "non_bmp_codepoints": sum(1 for cp in codes if cp > 0xFFFF),
            "cjk_ideographs": {"covered": covered, "span": span, "coverage": covered / span},
            "blocks": {
                key: {
                    "label": label,
                    "range": f"U+{start:04X}-U+{end:04X}",
                    "count": stats[key]["count"],
                    "span": end - start + 1,
                    "coverage": stats[key]["count"] / (end - start + 1),
                    "samples": stats[key]["samples"],
                }
                for key, label, start, end in BLOCKS
                if not only or key in only
            },
            "encodings": enc_stats,
            "outside": stats["_outside"]["count"],
        }
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nJSON 已写入: {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
