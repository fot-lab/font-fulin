#!/usr/bin/env python3
"""比较两个字体的字形差异：字形名、轮廓 bbox、advanceWidth。

支持 --only-chars 指定关注字符；--sample N 随机抽样 N 个同码位字。

用法：
    python src/FontRender/glyph_diff.py TW-Kai.ttf ukai.ttc --face2 CN
    python src/FontRender/glyph_diff.py TW-Kai.ttf ukai.ttc --only-chars 及充关
    python src/FontRender/glyph_diff.py TW-Kai.ttf ukai.ttc --face2 CN --sample 20
"""

from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

from fontTools.ttLib import TTCollection, TTFont


def _load(path: Path, face: str | int | None) -> TTFont:
    suffix = path.suffix.lower()
    if suffix in (".ttf", ".otf"):
        return TTFont(str(path), lazy=False)
    if suffix == ".ttc":
        col = TTCollection(str(path), lazy=False)
        if face is None:
            face = 0
        if isinstance(face, int):
            return col.fonts[face]
        for idx, f in enumerate(col.fonts):
            name = f["name"].getDebugName(1) or ""
            if face.lower() in name.lower():
                return col.fonts[idx]
        raise ValueError(f"TTC 中没有匹配 {face!r} 的面")
    raise ValueError(f"不支持：{suffix}")


def _bbox(font: TTFont, name: str) -> tuple[int, int, int, int] | None:
    """展开复合字形后取 bbox；返回 None 表示字形缺失。"""
    if name not in font["glyf"]:
        return None
    g = font["glyf"][name]
    if g.isComposite():
        g.expand(font["glyf"])
    return (g.xMin, g.yMin, g.xMax, g.yMax)


def _advance(font: TTFont, name: str) -> int:
    return font["hmtx"].metrics.get(name, (0, 0))[0]


def diff_fonts(
    font_a: TTFont,
    font_b: TTFont,
    label_a: str,
    label_b: str,
    only_chars: str | None = None,
    sample: int | None = None,
) -> str:
    a_cmap = font_a.getBestCmap()
    b_cmap = font_b.getBestCmap()

    common_cps = sorted(set(a_cmap) & set(b_cmap))
    only_a = sorted(set(a_cmap) - set(b_cmap))
    only_b = sorted(set(b_cmap) - set(a_cmap))

    lines = [
        f"## 字体 A: {label_a}  ({len(font_a.getGlyphOrder())} glyphs, cmap {len(a_cmap)})",
        f"## 字体 B: {label_b}  ({len(font_b.getGlyphOrder())} glyphs, cmap {len(b_cmap)})",
        f"同码位: {len(common_cps)}  |  仅 A: {len(only_a)}  |  仅 B: {len(only_b)}",
        "",
    ]

    # 先看哪些同码位字形名不同
    namediff = [(cp, a_cmap[cp], b_cmap[cp]) for cp in common_cps if a_cmap[cp] != b_cmap[cp]]
    lines.append(f"同码位、不同字形名: {len(namediff)} 个")

    # 如果没指定 --only-chars 也没 --sample，列出前 30 个命名差异
    if only_chars is None and sample is None:
        for cp, an, bn in namediff[:30]:
            ch = chr(cp) if 0x20 <= cp <= 0x10FFFF else "?"
            lines.append(f"  U+{cp:04X}({ch})  A={an}  B={bn}")
        if len(namediff) > 30:
            lines.append(f"  ... 共 {len(namediff)} 个")

    # 挑出需要深入比较的码位
    target_cps: list[int]
    if only_chars is not None:
        target_cps = sorted({ord(ch) for ch in only_chars})
        # 过滤掉两边都有的
        target_cps = [cp for cp in target_cps if cp in common_cps]
        # 同时打印命名差异和 bbox 差异
    elif sample is not None:
        random.seed(42)
        target_cps = sorted(random.sample(common_cps, min(sample, len(common_cps))))
    else:
        target_cps = common_cps

    # 深入比较：bbox、advance
    lines.append("")
    lines.append("### bbox 与 advance 差异")
    lines.append(f"{'码位':>8} {'字':<4} {'A yMin':>7} {'B yMin':>7} {'Δy':>6} "
                 f"{'A aw':>6} {'B aw':>6} {'AWΔ':>5}  字形名")

    y_deltas: list[int] = []
    aw_deltas: list[int] = []

    for cp in target_cps:
        aname = a_cmap[cp]
        bname = b_cmap[cp]
        ab = _bbox(font_a, aname)
        bb = _bbox(font_b, bname)
        aaw = _advance(font_a, aname)
        baw = _advance(font_b, bname)

        y_delta = (bb[1] if bb else 0) - (ab[1] if ab else 0)  # B.yMin - A.yMin
        aw_delta = baw - aaw

        y_deltas.append(y_delta)
        aw_deltas.append(aw_delta)

        ch = chr(cp) if 0x20 <= cp <= 0x10FFFF else "?"
        lines.append(
            f"U+{cp:04X} {ch:<4} "
            f"{ab[1] if ab else '-':>7} {bb[1] if bb else '-':>7} {y_delta:+>6} "
            f"{aaw:>6} {baw:>6} {aw_delta:>+5}  "
            f"A={aname}  B={bname}" if aname != bname else f"A={aname}"
        )

    # 统计
    if y_deltas:
        avg_y = sum(y_deltas) / len(y_deltas)
        nonzero_y = sum(1 for d in y_deltas if d != 0)
        lines.append("")
        lines.append(f"### 统计（{len(y_deltas)} 个抽样）")
        lines.append(f"yMin Δ: 均值 {avg_y:+.1f}  |  非零 {nonzero_y}/{len(y_deltas)}")
        if aw_deltas:
            avg_aw = sum(aw_deltas) / len(aw_deltas)
            nonzero_aw = sum(1 for d in aw_deltas if d != 0)
            lines.append(f"advanceWidth Δ: 均值 {avg_aw:+.1f}  |  非零 {nonzero_aw}/{len(aw_deltas)}")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font_a", type=Path)
    parser.add_argument("font_b", type=Path)
    parser.add_argument("--face1", default=None, help="A 是 TTC 时用（CN/HK/TW/TWMBE 或数字）")
    parser.add_argument("--face2", default=None, help="B 是 TTC 时用")
    parser.add_argument("--only-chars", default=None, help="只比较这些字符的码位")
    parser.add_argument("--sample", type=int, default=None, help="随机抽样 N 个同码位字")
    args = parser.parse_args(argv)

    if not args.font_a.is_file() or not args.font_b.is_file():
        print(f"文件不存在：{args.font_a} 或 {args.font_b}", file=sys.stderr)
        return 1

    font_a = _load(args.font_a, args.face1)
    font_b = _load(args.font_b, args.face2)
    label_a = args.font_a.name
    label_b = args.font_b.name
    if ".ttc" in args.font_a.suffix.lower():
        label_a += " -> " + (font_a["name"].getDebugName(1) or "")
    if ".ttc" in args.font_b.suffix.lower():
        label_b += " -> " + (font_b["name"].getDebugName(1) or "")

    try:
        print(diff_fonts(font_a, font_b, label_a, label_b, args.only_chars, args.sample))
    except Exception as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
