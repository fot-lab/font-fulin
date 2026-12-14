#!/usr/bin/env python3
"""补 Ⅺ Ⅻ（U+216A/B）与 ⅺ ⅻ（U+217A/B）：以前导字母 + Ⅰ 的既有间距拼装。

现状是罗马数字只到 Ⅹ / ⅹ，Ⅺ Ⅻ 与 ⅺ ⅻ 缺失。Ⅵ 里的 Ⅴ 与 Ⅰ 在顶部衬线处已连成
一条轮廓，因此按几何关系重新拼装一个字形：

1. 左墨迹对齐：把 Ⅹ 平移到 Ⅵ 首字母 Ⅴ 的 xMin 上；
2. 宽度补偿：Ⅹ 比 Ⅴ 窄 delta，Ⅰ 的墨迹左缘随之平移 delta，
   维持 Ⅵ 里「Ⅰ 左缘 − Ⅴ 右缘」的间距；
3. 第二个 Ⅰ：按 Ⅶ 与 Ⅵ 的 advance 差作为步距接在后面（Ⅻ 用）。

小写系列（ⅺ ⅻ）走同一套规则，参照件换成 ⅰ ⅴ ⅵ ⅶ ⅹ。整字写成简单字形，
轮廓合并到字形本身；cmap 只往现有的 format 4 / format 12 子表里加条目。

用法：
    python src/FulinSemiFang/roman_numerals.py --font in.ttf --out out.ttf
    python src/FulinSemiFang/roman_numerals.py --font in.ttf --out out.ttf --lowercase
"""

from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

LOGGER = logging.getLogger("roman_numerals")


@dataclass(frozen=True)
class Series:
    """一套罗马数字（大写或小写）里拼装所需的码位。"""

    label: str
    one: int        # Ⅰ / ⅰ
    five: int       # Ⅴ / ⅴ
    six: int        # Ⅵ / ⅵ
    seven: int      # Ⅶ / ⅶ
    ten: int        # Ⅹ / ⅹ
    eleven: int     # Ⅺ / ⅺ
    twelve: int     # Ⅻ / ⅻ


UPPER = Series("大写", 0x2160, 0x2164, 0x2165, 0x2166, 0x2169, 0x216A, 0x216B)
LOWER = Series("小写", 0x2170, 0x2174, 0x2175, 0x2176, 0x2179, 0x217A, 0x217B)


def _bounds(font: TTFont, glyph_set, name: str) -> tuple[int, int, int, int]:
    pen = BoundsPen(glyph_set)
    glyph_set[name].draw(pen)
    if pen.bounds is None:
        raise RuntimeError(f"字形 {name} 没有轮廓")
    x_min, y_min, x_max, y_max = pen.bounds
    return round(x_min), round(y_min), round(x_max), round(y_max)


def _draw(pen: TTGlyphPen, glyph_set, name: str, dx: float) -> None:
    glyph_set[name].draw(TransformPen(pen, Transform(1, 0, 0, 1, dx, 0)))


def _add_cmap_entry(font: TTFont, codepoint: int, name: str) -> None:
    for table in font["cmap"].tables:
        if table.format not in (4, 12):
            continue
        if table.format == 4 and codepoint > 0xFFFF:
            continue
        table.cmap[codepoint] = name


def build_series(font: TTFont, series: Series, logger: logging.Logger) -> dict[int, dict]:
    """把 series 里的 Ⅺ Ⅻ 拼出来；返回新建字形的参数记录。"""
    cmap = font.getBestCmap()
    targets = {series.eleven: 1, series.twelve: 2}
    todo = {cp: count for cp, count in targets.items() if cp not in cmap}
    if not todo:
        logger.info(
            "%s罗马数字 %s 已存在，跳过",
            series.label,
            "、".join(f"U+{cp:04X}" for cp in targets),
        )
        return {}

    references = {
        "Ⅰ": series.one,
        "Ⅴ": series.five,
        "Ⅵ": series.six,
        "Ⅶ": series.seven,
        "Ⅹ": series.ten,
    }
    absent = [f"{label}(U+{cp:04X})" for label, cp in references.items() if cp not in cmap]
    if absent:
        raise RuntimeError(f"{series.label}罗马数字缺参照字形：{' '.join(absent)}")

    glyph_set = font.getGlyphSet()
    hmtx = font["hmtx"].metrics
    names = {label: cmap[cp] for label, cp in references.items()}

    i_box = _bounds(font, glyph_set, names["Ⅰ"])
    v_box = _bounds(font, glyph_set, names["Ⅴ"])
    vi_box = _bounds(font, glyph_set, names["Ⅵ"])
    x_box = _bounds(font, glyph_set, names["Ⅹ"])

    i_width = i_box[2] - i_box[0]
    i_rsb = hmtx[names["Ⅰ"]][0] - i_box[2]
    shift_x = v_box[0] - x_box[0]                       # 左墨迹对齐
    width_delta = (x_box[2] + shift_x) - v_box[2]       # Ⅹ 比 Ⅴ 窄，负值
    i_left_in_vi = vi_box[2] - i_width                  # Ⅵ 里 Ⅰ 的墨迹左缘
    i_left = i_left_in_vi + width_delta
    pitch = hmtx[names["Ⅶ"]][0] - hmtx[names["Ⅵ"]][0]  # 多一个 Ⅰ 的 advance 增量

    glyph_order = list(font.getGlyphOrder())
    made: dict[int, dict] = {}
    for codepoint, count in sorted(todo.items()):
        lefts = [i_left + index * pitch for index in range(count)]
        pen = TTGlyphPen(glyph_set)
        _draw(pen, glyph_set, names["Ⅹ"], shift_x)
        for left in lefts:
            _draw(pen, glyph_set, names["Ⅰ"], left - i_box[0])
        glyph = pen.glyph()

        name = f"uni{codepoint:04X}"
        suffix = 1
        while name in font["glyf"].glyphs:
            suffix += 1
            name = f"uni{codepoint:04X}.{suffix}"

        font["glyf"].glyphs[name] = glyph
        glyph.recalcBounds(font["glyf"])
        advance = round(lefts[-1] + i_width + i_rsb)
        lsb = round(min(x_box[0] + shift_x, lefts[0]))
        hmtx[name] = (advance, lsb)
        glyph_order.append(name)
        _add_cmap_entry(font, codepoint, name)
        made[codepoint] = {
            "glyph": name,
            "letters": 1 + count,
            "advance": advance,
            "x_shift": round(shift_x),
            "width_delta": round(width_delta),
            "i_left": [round(left) for left in lefts],
            "ink": [glyph.xMin, glyph.yMin, glyph.xMax, glyph.yMax],
        }
        logger.info(
            "补 U+%04X：%d 个字母，adv %d，Ⅹ 平移 %+d，宽度差 %+d，Ⅰ 左缘 %s，墨迹 %d,%d,%d,%d",
            codepoint,
            1 + count,
            advance,
            round(shift_x),
            round(width_delta),
            "、".join(str(round(left)) for left in lefts),
            glyph.xMin, glyph.yMin, glyph.xMax, glyph.yMax,
        )

    font.setGlyphOrder(glyph_order)
    return made


def add_missing_roman_numerals(
    font: TTFont,
    logger: logging.Logger | None = None,
    *,
    lowercase: bool = False,
) -> dict[str, dict[int, dict]]:
    """在给定字体上补 Ⅺ Ⅻ（可选同时补 ⅺ ⅻ）。返回各套系列的构造参数。"""
    emit = logger or LOGGER
    result = {"uppercase": build_series(font, UPPER, emit)}
    if lowercase:
        result["lowercase"] = build_series(font, LOWER, emit)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--font", type=Path, required=True, help="待补字的 TTF")
    parser.add_argument("--out", type=Path, help="输出路径（默认原地覆盖）")
    parser.add_argument("--lowercase", action="store_true", help="同时补 ⅺ ⅻ")
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
        force=True,
    )
    font = TTFont(str(args.font), lazy=False)
    made = add_missing_roman_numerals(font, LOGGER, lowercase=args.lowercase)
    out = args.out or args.font
    font.save(str(out))
    total = sum(len(items) for items in made.values())
    print(f"{out}: 新增 {total} 个字形")
    return 0


if __name__ == "__main__":
    sys.exit(main())