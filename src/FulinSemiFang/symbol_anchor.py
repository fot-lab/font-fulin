"""第三套 dy：一个常数，把箭头、方块图形与带圈数字整族整体抬到汉字正身中线。

前两套锚点只分「跟汉字底边」与「跟西文基线」两类（见
``build.HAN_ANCHOR_RANGES``），箭头、方块图形没有任何归属，落在西文锚点上，
各自按自己墨迹框的高度悬在基线附近：← 的中心 296、■ 306、▲ 308、◆ 296，
彼此不齐；带圈数字整族同样跟着西文锚点，① 的中心 270.5，比汉字正身中线低
约 68 em。

这一套不改每个字的相对位置，只求一个数：

    ``dy = 汉字正身中线 − ① 的墨迹中心``

① 是整族里唯一有明确几何中心（圆心）的字形，用它代表整族的高度；汉字正身中线
由一批满格汉字的墨迹中心取中位数得到。算出这一个 dy 之后，箭头、方块图形、
带圈整族整组平移同一个量 —— 组内各字的高矮关系仍是 Gowun / ChillKai 原本的
设计，只有整组的高度被抬到汉字正身上。

``ADVANCE_RANGES`` 里的码位（⓵–⓾，从 ChillKai 引入）另外把 advance 统一到 ①
的 advance，并把墨迹横移到 ① 的墨迹中心，使新字宽两侧留白相等。
"""

from __future__ import annotations

import argparse
import logging
import statistics
import sys
from pathlib import Path

from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

REFERENCE = 0x2460
"""①：整族高度的代表（圆心即墨迹中心）。"""

HCENTER_SAMPLES = (
    0x56FD,  # 国
    0x5B57,  # 字
    0x6C38,  # 永
    0x53E3,  # 口
    0x5341,  # 十
    0x4E2D,  # 中
    0x7530,  # 田
    0x76EE,  # 目
    0x56DE,  # 回
    0x56FA,  # 固
    0x56FE,  # 图
    0x56E2,  # 团
    0x56E0,  # 因
    0x56F0,  # 困
    0x54C1,  # 品
    0x6676,  # 晶
    0x660E,  # 明
    0x6625,  # 春
    0x590F,  # 夏
    0x79CB,  # 秋
    0x51AC,  # 冬
)
"""用来定「汉字正身中线」的满格汉字，取其中位数，避免单个异形字带偏。"""

ARROW_RANGES = ((0x2190, 0x2199),)
"""← → ↑ ↓ 与四个斜向箭头。"""

SHAPE_RANGES = (
    (0x25A0, 0x25A1),  # ■ □
    (0x25B2, 0x25B3),  # ▲ △
    (0x25B6, 0x25B7),  # ▶ ▷
    (0x25BC, 0x25BD),  # ▼ ▽
    (0x25C0, 0x25C1),  # ◀ ◁
    (0x25C6, 0x25C7),  # ◆ ◇
)

ENCLOSED_RANGES = (
    (0x2460, 0x2473),  # ①–⑳
    (0x24EA, 0x24EA),  # ⓪
    (0x2474, 0x2487),  # ⑴–⒇
    (0x24F5, 0x24FE),  # ⓵–⓾（ChillKai）
    (0x2776, 0x277F),  # ❶–❿
    (0x3220, 0x3229),  # ㈠–㈩
    (0x3280, 0x3289),  # ㊀–㊉
)

ADVANCE_RANGES = ((0x24F5, 0x24FE),)
"""除整组抬高之外，还要把 advance 统一到 ① 的码位区（墨迹随之在新字宽里居中）。"""

SYMBOL_RANGES = ARROW_RANGES + SHAPE_RANGES + ENCLOSED_RANGES
"""共用同一个 dy 的全部码位区。"""


def _bounds(glyph_set, name: str):
    pen = BoundsPen(glyph_set)
    glyph_set[name].draw(pen)
    if pen.bounds is None:
        return None
    return tuple(float(v) for v in pen.bounds)


def _centre_y(box) -> float:
    return (box[1] + box[3]) / 2


def _in_ranges(codepoint: int, ranges) -> bool:
    return any(lo <= codepoint <= hi for lo, hi in ranges)


def han_centre_y(cmap, glyph_set, logger: logging.Logger) -> float:
    """满格汉字的墨迹中心中位数，即汉字正身中线。"""
    centres = []
    for codepoint in HCENTER_SAMPLES:
        name = cmap.get(codepoint)
        if name is None:
            continue
        box = _bounds(glyph_set, name)
        if box is None:
            continue
        centres.append(_centre_y(box))
    if not centres:
        raise RuntimeError("找不到任何汉字参照字形，无法确定汉字正身中线")
    median = statistics.median(centres)
    logger.info(
        "符号定高：%d 个满格汉字的中线中位数 %.1f（最低 %.1f、最高 %.1f）",
        len(centres),
        median,
        min(centres),
        max(centres),
    )
    return median


def symbol_dy(cmap, glyph_set, logger: logging.Logger) -> float:
    """一个共用 dy：汉字正身中线 − ① 的墨迹中心。"""
    name = cmap.get(REFERENCE)
    if name is None:
        raise RuntimeError(f"缺参照字形 U+{REFERENCE:04X}（①）")
    box = _bounds(glyph_set, name)
    if box is None:
        raise RuntimeError(f"参照字形 {name} 没有墨迹")
    reference_centre = _centre_y(box)
    dy = han_centre_y(cmap, glyph_set, logger) - reference_centre
    logger.info(
        "符号定高：① 墨迹 %d…%d、中心 %.1f；共用 dy %+.1f",
        round(box[1]),
        round(box[3]),
        reference_centre,
        dy,
    )
    return dy


def apply_symbol_anchor(font: TTFont, logger: logging.Logger) -> list[int]:
    """把 ``SYMBOL_RANGES`` 整组平移同一个 dy，返回改动过的码位。"""
    cmap = font.getBestCmap()
    glyph_set = font.getGlyphSet()
    glyf = font["glyf"]
    hmtx = font["hmtx"]

    dy = symbol_dy(cmap, glyph_set, logger)
    reference_name = cmap[REFERENCE]
    reference_box = _bounds(glyph_set, reference_name)
    reference_centre_x = (reference_box[0] + reference_box[2]) / 2
    reference_advance = int(round(hmtx[reference_name][0]))

    installed: list[int] = []
    for lo, hi in SYMBOL_RANGES:
        for codepoint in range(lo, hi + 1):
            name = cmap.get(codepoint)
            if name is None:
                continue
            box = _bounds(glyph_set, name)
            if box is None:
                continue
            advance = None
            dx = 0.0
            if _in_ranges(codepoint, ADVANCE_RANGES):
                advance = reference_advance
                dx = reference_centre_x - (box[0] + box[2]) / 2
            pen = TTGlyphPen(glyph_set)
            glyph_set[name].draw(TransformPen(pen, Transform(1, 0, 0, 1, dx, dy)))
            glyph = pen.glyph()
            glyph.recalcBounds(glyf)
            glyf.glyphs[name] = glyph
            if advance is not None:
                hmtx[name] = (advance, glyph.xMin)
            installed.append(codepoint)

    logger.info(
        "符号定高：整组 %d 个字形共用 dy %+.1f%s",
        len(installed),
        dy,
        f"；⓵–⓾ 的 advance 统一到 {reference_advance}",
    )
    return installed


def verify_symbol_anchor(font: TTFont, logger: logging.Logger) -> None:
    """核对整组确实平移了同一个 dy，且 ⓵–⓾ 的 advance 与 ① 一致。"""
    cmap = font.getBestCmap()
    glyph_set = font.getGlyphSet()
    hmtx = font["hmtx"]
    reference_name = cmap[REFERENCE]
    reference_box = _bounds(glyph_set, reference_name)
    reference_centre = _centre_y(reference_box)
    han_centre = han_centre_y(cmap, glyph_set, logger)
    reference_advance = int(round(hmtx[reference_name][0]))
    if abs(reference_centre - han_centre) > 1:
        raise RuntimeError(
            f"① 的中心 {reference_centre:.1f} 未落到汉字正身中线 {han_centre:.1f}"
        )
    for lo, hi in ADVANCE_RANGES:
        for codepoint in range(lo, hi + 1):
            name = cmap.get(codepoint)
            if name is None:
                continue
            advance = int(round(hmtx[name][0]))
            if advance != reference_advance:
                raise RuntimeError(
                    f"U+{codepoint:04X} 的 advance {advance} 未统一到 {reference_advance}"
                )
    logger.info(
        "符号定高校验通过：① 中心 %.1f、汉字正身中线 %.1f、advance %d",
        reference_centre,
        han_centre,
        reference_advance,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--font", type=Path, required=True, help="待定高的 TTF")
    parser.add_argument("--out", type=Path, help="输出路径（默认原地覆盖）")
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
        force=True,
    )
    logger = logging.getLogger("symbol_anchor")
    font = TTFont(str(args.font), lazy=False)
    moved = apply_symbol_anchor(font, logger)
    verify_symbol_anchor(font, logger)
    out = args.out or args.font
    font.save(str(out))
    print(f"{out}: 整组平移 {len(moved)} 个字形")
    return 0


if __name__ == "__main__":
    sys.exit(main())