#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""字体内部结构体检：glyphOrder / cmap 对比、命名规范、Unicode 区块分布、plane 覆盖。

与 probe_cjk_coverage / probe_script_coverage 的分工：那两个看「字体覆盖了哪些字、
缺了哪些字」，本工具看「字体内部怎么组织这些字」——glyphOrder 总数 vs cmap 码位差、
有 glyf 但无 cmap 的 orphan 字形、字形名前缀规范、Unicode 区块分布、plane 分布、
CJK 核心区（URO / Ext-A / Ext-B / Ext-G / Ext-H / PUA-B）覆盖率。

支持 TTF / OTF / TTC。TTC 会逐面展开。

用法（仓库根下）：

  .venv/Scripts/python.exe src/ToolAnalyze/probe_font_structure.py \\
      tmp/cns11643/extract/TW-Kai.ttf

  .venv/Scripts/python.exe src/ToolAnalyze/probe_font_structure.py \\
      tmp/arplkai/dist/FulinArplKai.ttc

  .venv/Scripts/python.exe src/ToolAnalyze/probe_font_structure.py \\
      TW-Kai-Ext-B.ttf --json tmp/extb-structure.json --only-plane 2

参数：
  --json PATH        额外写一份 JSON 报告
  --only-plane N     只聚焦指定 plane（如 2 = Ext-B, 3 = Ext-G, 15 = PUA-B）
  --orphans          额外列出所有有 glyf 但无 cmap 的字形名
  --CJK-only         只显示 CJK 相关区块
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from fontTools.ttLib import TTCollection, TTFont

# Unicode 区块精简表（覆盖常见区块，足够做结构体检）
BLOCKS: list[tuple[int, int, str]] = [
    (0x0000, 0x007F, "Basic Latin"),
    (0x0080, 0x00FF, "Latin-1 Supplement"),
    (0x0100, 0x017F, "Latin Extended-A"),
    (0x0180, 0x024F, "Latin Extended-B"),
    (0x0250, 0x02AF, "IPA Extensions"),
    (0x02B0, 0x02FF, "Spacing Modifier Letters"),
    (0x0300, 0x036F, "Combining Diacritical Marks"),
    (0x0370, 0x03FF, "Greek and Coptic"),
    (0x0400, 0x04FF, "Cyrillic"),
    (0x2000, 0x206F, "General Punctuation"),
    (0x20A0, 0x20CF, "Currency Symbols"),
    (0x2100, 0x214F, "Letterlike Symbols"),
    (0x2150, 0x218F, "Number Forms"),
    (0x2190, 0x21FF, "Arrows"),
    (0x2200, 0x22FF, "Mathematical Operators"),
    (0x2300, 0x23FF, "Miscellaneous Technical"),
    (0x2460, 0x24FF, "Enclosed Alphanumerics"),
    (0x2500, 0x257F, "Box Drawing"),
    (0x2580, 0x259F, "Block Elements"),
    (0x25A0, 0x25FF, "Geometric Shapes"),
    (0x2600, 0x26FF, "Miscellaneous Symbols"),
    (0x2700, 0x27BF, "Dingbats"),
    (0x27C0, 0x27EF, "Misc Math Symbols-A"),
    (0x27F0, 0x27FF, "Supplemental Arrows-A"),
    (0x2800, 0x28FF, "Braille Patterns"),
    (0x2900, 0x297F, "Supplemental Arrows-B"),
    (0x2980, 0x29FF, "Misc Math Symbols-B"),
    (0x2A00, 0x2AFF, "Supplemental Math Operators"),
    (0x2B00, 0x2BFF, "Misc Symbols and Arrows"),
    (0x2E80, 0x2EFF, "CJK Radicals Supplement"),
    (0x2F00, 0x2FDF, "Kangxi Radicals"),
    (0x2FF0, 0x2FFF, "Ideographic Description Characters"),
    (0x3000, 0x303F, "CJK Symbols and Punctuation"),
    (0x3040, 0x309F, "Hiragana"),
    (0x30A0, 0x30FF, "Katakana"),
    (0x3100, 0x312F, "Bopomofo"),
    (0x3130, 0x318F, "Hangul Compatibility Jamo"),
    (0x3190, 0x319F, "Kanbun"),
    (0x31A0, 0x31BF, "Bopomofo Extended"),
    (0x31C0, 0x31EF, "CJK Strokes"),
    (0x3200, 0x32FF, "Enclosed CJK Letters and Months"),
    (0x3300, 0x33FF, "CJK Compatibility"),
    (0x3400, 0x4DBF, "CJK Ext-A"),
    (0x4E00, 0x9FFF, "CJK URO"),
    (0xF900, 0xFAFF, "CJK Compat Ideographs"),
    (0xFE00, 0xFE0F, "Variation Selectors"),
    (0xFE10, 0xFE1F, "Vertical Forms"),
    (0xFE30, 0xFE4F, "CJK Compatibility Forms"),
    (0xFE50, 0xFE6F, "Small Form Variants"),
    (0xFF00, 0xFFEF, "Halfwidth and Fullwidth Forms"),
    (0x20000, 0x2A6DF, "CJK Ext-B"),
    (0x2A700, 0x2B73F, "CJK Ext-C"),
    (0x2B740, 0x2B81F, "CJK Ext-D"),
    (0x2B820, 0x2CEAF, "CJK Ext-E"),
    (0x2CEB0, 0x2EBEF, "CJK Ext-F"),
    (0x2EBF0, 0x2EE7F, "CJK Ext-Supp"),
    (0x30000, 0x3134F, "CJK Ext-G"),
    (0x31350, 0x323AF, "CJK Ext-H"),
    (0x323B0, 0x323BF, "CJK Ext-I"),
]

CJK_NAME_KEYS = ("CJK", "Bopomofo", "Kanbun", "Kangxi", "Radical", "Stroke", "Ideographic", "Hangul")


def classify_plane(cp: int) -> str:
    plane = cp >> 16
    labels = {
        0: "BMP (plane 0)",
        1: "SMP (plane 1)",
        2: "SIP (plane 2, CJK Ext-B)",
        3: "TIP (plane 3, CJK Ext-G)",
        4: "MIP (plane 4)",
        14: "PUA-A (plane 14)",
        15: "PUA-B (plane 15)",
    }
    return labels.get(plane, f"Plane {plane}")


def classify_block(cp: int) -> str:
    for lo, hi, name in BLOCKS:
        if lo <= cp <= hi:
            return name
    plane = cp >> 16
    if plane >= 15:
        return classify_plane(cp)
    return f"Unclassified (U+{cp:04X})"


def _all_cmap_codepoints(font: TTFont) -> dict[int, str]:
    """遍历全部 cmap 子表，返回码位→字形名的并集字典。

    fontTools 的 getBestCmap() 只挑一个子表，对多平面字体（有 fmt12）会漏掉非 BMP。
    """
    merged: dict[int, str] = {}
    for sub in font["cmap"].tables:
        for cp, nm in sub.cmap.items():
            if cp not in merged:  # 第一个遇到的就保留
                merged[cp] = nm
    return merged


def analyze_font(font: TTFont, cjk_only: bool = False, only_plane: int | None = None) -> dict:
    """对单个 TTFont 做结构体检，返回可打印 + 可 JSON 序列化的报告。"""
    name = font["name"].getDebugName(1) or "(unknown)"
    order = list(font.getGlyphOrder())
    cmap = _all_cmap_codepoints(font)

    reserved = [g for g in order if g.startswith(".")]
    non_reserved = [g for g in order if not g.startswith(".")]
    cmap_values = set(cmap.values())
    orphans = [g for g in non_reserved if g not in cmap_values]

    # 字形名前缀分布
    prefix = Counter()
    for g in non_reserved:
        if g.startswith("uni"):
            prefix["uniXXXX"] += 1
        elif g.startswith("u"):
            prefix["uXXXX"] += 1
        elif g.startswith("cid"):
            prefix["cid"] += 1
        elif g in (
            "A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M",
            "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z",
            "a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m",
            "n", "o", "p", "q", "r", "s", "t", "u", "v", "w", "x", "y", "z",
        ):
            prefix["latin"] += 1
        else:
            prefix["other"] += 1

    # Plane 分布
    plane_dist = Counter()
    for cp in cmap:
        plane_dist[cp >> 16] += 1

    PLANE_LABELS = {
        0: "BMP (plane 0)",
        1: "SMP (plane 1)",
        2: "SIP (plane 2, CJK Ext-B)",
        3: "TIP (plane 3, CJK Ext-G)",
        4: "MIP (plane 4)",
        14: "PUA-A (plane 14)",
        15: "PUA-B (plane 15)",
    }
    plane_summary = {
        PLANE_LABELS.get(plane, f"Plane {plane}"): cnt
        for plane, cnt in sorted(plane_dist.items())
    }

    # 区块分布
    block_counts: list[dict] = []
    total_cjk = 0
    total_non_cjk = 0
    for lo, hi, bname in BLOCKS:
        cnt = sum(1 for cp in cmap if lo <= cp <= hi)
        if cnt == 0:
            continue
        is_cjk = any(k in bname for k in CJK_NAME_KEYS)
        if only_plane is not None:
            block_plane = lo >> 16
            if block_plane != only_plane:
                continue
        if cjk_only and not is_cjk:
            continue
        block_counts.append({
            "range": f"U+{lo:04X}-{hi:04X}",
            "count": cnt,
            "name": bname,
            "is_cjk": is_cjk,
        })
        if is_cjk:
            total_cjk += cnt
        else:
            total_non_cjk += cnt

    # CJK 核心区覆盖率
    coverage: list[dict] = []
    for lo, hi, bname in BLOCKS:
        full = hi - lo + 1
        cnt = sum(1 for cp in cmap if lo <= cp <= hi)
        if full > 0 and cnt > 0 and cnt < full:
            coverage.append({
                "block": bname,
                "range": f"U+{lo:04X}-{hi:04X}",
                "covered": cnt,
                "total": full,
                "rate": round(cnt / full * 100, 1),
            })

    return {
        "family": name,
        "glyph_order_total": len(order),
        "reserved": reserved,
        "non_reserved_total": len(non_reserved),
        "cmap_entries": len(cmap),
        "orphans_count": len(orphans),
        "orphans_sample": orphans[:30],
        "prefix_distribution": dict(sorted(prefix.items())),
        "plane_distribution": plane_summary,
        "block_distribution": block_counts,
        "cjk_total": total_cjk,
        "non_cjk_total": total_non_cjk,
        "coverage": coverage,
    }


def print_report(report: dict) -> None:
    """把 analyze_font 的 dict 打印成可读报告。"""
    n = report
    print(f"\n{'=' * 64}")
    print(f"  {n['family']}")
    print(f"{'=' * 64}")

    print(f"\n--- 总体 ---")
    print(f"  glyphOrder 总数:       {n['glyph_order_total']}")
    print(f"    保留名 (.开头):      {len(n['reserved'])}  → {n['reserved']}")
    print(f"    普通字形:            {n['non_reserved_total']}")
    print(f"  cmap 总码位:           {n['cmap_entries']}")
    diff = n['glyph_order_total'] - n['cmap_entries']
    tag = "⚠ 不一致" if diff != 0 else "✓ 一致"
    print(f"  glyf / cmap 差:        {diff} ({tag})")
    print(f"  有 glyf 但无 cmap:     {n['orphans_count']}")
    if n['orphans_sample']:
        print(f"    样例: {', '.join(n['orphans_sample'][:10])}")

    print(f"\n--- 字形名前缀 ---")
    for k, v in n['prefix_distribution'].items():
        print(f"  {k:<16} {v:>6}")

    print(f"\n--- Plane 分布 ---")
    for label, cnt in n['plane_distribution'].items():
        print(f"  {label:<22} {cnt:>6}")

    print(f"\n--- Unicode 区块 ({len(n['block_distribution'])} 个) ---")
    for b in n['block_distribution']:
        tag = "[CJK]" if b['is_cjk'] else "[符号]"
        print(f"  {b['range']:<16} {tag:<7} {b['count']:>6}  {b['name']}")
    if n['cjk_total'] or n['non_cjk_total']:
        print(f"  {'-' * 40}")
        print(f"  CJK 汉字相关: {n['cjk_total']}")
        print(f"  非 CJK 符号:  {n['non_cjk_total']}")

    if n['coverage']:
        print(f"\n--- CJK 核心区覆盖率 ---")
        for c in n['coverage']:
            print(f"  {c['block']:<16} {c['covered']:>6}/{c['total']:<6}  {c['rate']}%  ({c['range']})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="字体内部结构体检工具")
    parser.add_argument("font", type=Path, help="TTF / OTF / TTC 文件")
    parser.add_argument("--json", type=Path, default=None, help="额外写一份 JSON 报告")
    parser.add_argument("--only-plane", type=int, default=None, help="只聚焦指定 plane")
    parser.add_argument("--orphans", action="store_true", help="额外列出全部 orphan 字形")
    parser.add_argument("--cjk-only", action="store_true", help="只显示 CJK 相关区块")
    args = parser.parse_args(argv)

    if not args.font.is_file():
        print(f"错误：文件不存在 {args.font}", file=sys.stderr)
        return 1

    reports: list[dict] = []
    path_str = str(args.font)

    # 判断 TTC
    try:
        with TTCollection(path_str, lazy=True) as coll:
            num_faces = len(coll.fonts)
            if num_faces > 1:
                print(f"TTC 包含 {num_faces} 个面，逐面分析...")
            for i in range(num_faces):
                ft = coll.fonts[i]
                rep = analyze_font(ft, cjk_only=args.cjk_only, only_plane=args.only_plane)
                rep["face_index"] = i
                reports.append(rep)
                print_report(rep)
            coll.close()
    except (Exception,):
        # 不是 TTC，按单文件处理
        ft = TTFont(path_str, lazy=False)
        rep = analyze_font(ft, cjk_only=args.cjk_only, only_plane=args.only_plane)
        reports.append(rep)
        print_report(rep)
        ft.close()

    # JSON 导出
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(reports if len(reports) > 1 else reports[0], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"\nJSON 报告: {args.json}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
