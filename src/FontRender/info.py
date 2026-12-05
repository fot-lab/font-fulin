#!/usr/bin/env python3
"""Print font metrics: hhea / OS/2 / vhea / head，支持 TTC 选面。

用法：
    python src/FontRender/info.py tmp/cns11643/extract/TW-Kai.ttf
    python src/FontRender/info.py tmp/cns11643/extract/ukai.ttc --face CN
    python src/FontRender/info.py tmp/cns11643/extract/ukai.ttc --face all
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from fontTools.ttLib import TTCollection, TTFont


def load_font(path: Path, face: str | int) -> TTFont:
    """支持 .ttf/.otf/.ttc。TTC 用面名（CN/HK/TW/TWMBE）或索引。"""
    suffix = path.suffix.lower()
    if suffix in (".ttf", ".otf"):
        font = TTFont(str(path), lazy=True)
        return font
    if suffix == ".ttc":
        col = TTCollection(str(path), lazy=False)
        if isinstance(face, int):
            col.fonts[face].lazy = True
            return col.fonts[face]
        # 按面名匹配
        for idx, f in enumerate(col.fonts):
            name = f["name"].getDebugName(1) or ""
            if face.lower() in name.lower():
                f.lazy = True
                return f
        raise ValueError(f"TTC 中没有包含 {face!r} 的面")
    raise ValueError(f"不支持的后缀：{suffix}")


def show_font(font: TTFont, label: str) -> str:
    """返回一份度量摘要文本。"""
    lines = [f"== {label} =="]
    head = font["head"]
    lines.append(f"  upem:        {head.unitsPerEm}")
    lines.append(f"  bbox:        ({head.xMin}, {head.yMin}, {head.xMax}, {head.yMax})")
    lines.append(f"  numGlyphs:   {font['maxp'].numGlyphs}")

    if "hhea" in font:
        h = font["hhea"]
        lines.append(
            f"  hhea:        ascent={h.ascent}, descent={h.descent}, "
            f"lineGap={h.lineGap}, totalAscent={h.ascent + h.lineGap}"
        )

    os2 = font.get("OS/2")
    if os2 is not None:
        lines.append(
            f"  OS/2 win:    asc={os2.usWinAscent}, desc={os2.usWinDescent}"
        )
        lines.append(
            f"  OS/2 typo:   asc={os2.sTypoAscender}, desc={os2.sTypoDescender}, "
            f"lineGap={os2.sTypoLineGap}"
        )
        lines.append(
            f"  OS/2 xHeight={os2.sxHeight}, capHeight={os2.sCapHeight}, "
            f"version={os2.version}"
        )

    if "vhea" in font:
        v = font["vhea"]
        lines.append(
            f"  vhea:        ascent={v.ascent}, descent={v.descent}, lineGap={v.lineGap}"
        )

    if "cmap" in font:
        best = font.getBestCmap()
        lines.append(f"  cmap best:   {len(best)} codepoints")

    return "\n".join(lines)


def list_ttc(path: Path) -> None:
    """打印 TTC 所有面的 name ID 1。"""
    col = TTCollection(str(path), lazy=False)
    print(f"TTC 共 {len(col.fonts)} 个面：")
    for idx, f in enumerate(col.fonts):
        name = f["name"].getDebugName(1) or "(无 name)"
        ps = f["name"].getDebugName(6) or ""
        print(f"  [{idx}] {name}  ({ps})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font", type=Path, help=".ttf / .otf / .ttc")
    parser.add_argument("--face", default=None,
                        help="TTC 面：CN/HK/TW/TWMBE 或数字索引；all 列出所有面；默认第 0 面")
    args = parser.parse_args(argv)

    if not args.font.is_file():
        print(f"找不到：{args.font}", file=sys.stderr)
        return 1

    if args.face == "all":
        list_ttc(args.font)
        return 0

    face: str | int = 0
    if args.face is not None:
        face = args.face
        try:
            face = int(face)
        except ValueError:
            pass

    font = load_font(args.font, face)
    label = args.font.name
    if ".ttc" in args.font.suffix.lower() and isinstance(face, (int, str)):
        name = font["name"].getDebugName(1) or ""
        label = f"{args.font.name} -> {name}"
    print(show_font(font, label))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
