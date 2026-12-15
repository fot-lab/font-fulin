"""用 ①–⑩ 的圆圈与 一–十 的汉字拼出 ㊀–㊉（U+3280–3289）。

㊀ ㊁ … ㊉（CIRCLED IDEOGRAPH ONE…TEN）与 ㈠–㈩ 是一对：都是「圈住一个汉字」，只是一个
用括号、一个用圆圈。zhuque、Gowun、ChillKai 都没有这十个字形，做法沿用 ㈠–㈩ 的
copy-替换：

1. 圆圈取自成品自己的 ①（U+2460）：整字里横向占位最宽的两条轮廓就是圆环的内外两个
   圆，原样搬过来，位置、形状、粗细都不动；圆圈里的阿拉伯数字不取；
2. 尺寸取自内圆：内圆的半径就是可容纳汉字的空间，圆心就是汉字的落点；
3. 汉字取 一–十 里墨迹对角最长的（十），按「内圆直径 × :data:`CIRCLE_FIT` ÷ 对角长」得
   统一比例，十个字共用——这样十个字的墨迹框都落在圆内且留同样的余量；
4. 每个汉字按该比例放大后，墨迹中心对到圆心，整字 advance 与 ① 一致。

字形写成简单字形，命名以 :data:`NAME_SUFFIX` 结尾。
"""

from __future__ import annotations

import argparse
import logging
import math
import sys
from pathlib import Path

from fontTools.misc.transform import Transform
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).resolve().parent))

from parenthesized_ideographs import (  # noqa: E402
    _bounds,
    _draw_paths,
    _set_cmap_entry,
    _subpaths,
)

LOGGER = logging.getLogger("circled_ideographs")

TEMPLATE = 0x2460
"""①：圆环形状与整字宽度的参照。"""

CIRCLED_DIGITS = tuple(range(0x2460, 0x246A))
"""①–⑩：同一套圆环，用来核对取到的圆环尺寸一致。"""

HANZI_NUMBERS = (
    (0x3280, 0x4E00),  # ㊀ 一
    (0x3281, 0x4E8C),  # ㊁ 二
    (0x3282, 0x4E09),  # ㊂ 三
    (0x3283, 0x56DB),  # ㊃ 四
    (0x3284, 0x4E94),  # ㊄ 五
    (0x3285, 0x516D),  # ㊅ 六
    (0x3286, 0x4E03),  # ㊆ 七
    (0x3287, 0x516B),  # ㊇ 八
    (0x3288, 0x4E5D),  # ㊈ 九
    (0x3289, 0x5341),  # ㊉ 十
)
"""目标码位与对应汉字。"""

NAME_SUFFIX = ".ideocircle"
"""拼装字形的命名后缀。"""

RING_MIN_WIDTH = 0.70
"""轮廓 bbox 宽度达到整字宽度的 70%，即视为圆环（内外两个圆各一条）。"""

CIRCLE_FIT = 0.92
"""汉字墨迹框的对角线占内圆直径的比例，余下的 8% 是汉字与圆环之间的留白。"""


def _ring_paths(font: TTFont, glyph_set, name: str, advance: int):
    """取出圆环（落在整字宽度上的两条轮廓），按宽度从小到大返回。"""
    rings = [
        (path, box)
        for path, box in _subpaths(glyph_set, name)
        if box[2] - box[0] >= advance * RING_MIN_WIDTH
    ]
    rings.sort(key=lambda item: item[1][2] - item[1][0])
    if len(rings) != 2:
        raise RuntimeError(
            f"字形 {name} 里识别出 {len(rings)} 条圆环轮廓，与预期的内外两圆不符"
        )
    return rings


def _ring_geometry(rings):
    """内圆的圆心与半径。"""
    _, inner = rings[0]
    centre_x = (inner[0] + inner[2]) / 2
    centre_y = (inner[1] + inner[3]) / 2
    radius = min(inner[2] - inner[0], inner[3] - inner[1]) / 2
    return centre_x, centre_y, radius


def _check_ring_consistency(font: TTFont, glyph_set, cmap) -> None:
    """①–⑩ 用的是同一套圆环，尺寸应当一致。"""
    baseline = None
    for codepoint in CIRCLED_DIGITS:
        name = cmap.get(codepoint)
        if name is None:
            raise RuntimeError(f"缺参照字形 U+{codepoint:04X}（①–⑩）")
        rings = _ring_paths(font, glyph_set, name, font["hmtx"][name][0])
        boxes = tuple(tuple(round(v) for v in box) for _, box in rings)
        if baseline is None:
            baseline = (codepoint, boxes)
        elif boxes != baseline[1]:
            raise RuntimeError(
                f"U+{codepoint:04X} 的圆环 {boxes} 与 U+{baseline[0]:04X} 的 {baseline[1]} 不一致"
            )


def compose_circled_ideographs(font: TTFont, logger: logging.Logger) -> list[int]:
    """用 ① 的圆圈与 一–十 拼出 ㊀–㊉，返回写入的码位。"""
    cmap = font.getBestCmap()
    glyph_set = font.getGlyphSet()
    hmtx = font["hmtx"]
    glyf = font["glyf"]

    template_name = cmap.get(TEMPLATE)
    if template_name is None:
        raise RuntimeError(f"缺圆圈参照字形 U+{TEMPLATE:04X}（①）")

    advance = hmtx[template_name][0]
    rings = _ring_paths(font, glyph_set, template_name, advance)
    _check_ring_consistency(font, glyph_set, cmap)
    centre_x, centre_y, radius = _ring_geometry(rings)

    missing = [f"U+{cp:04X}" for _, cp in HANZI_NUMBERS if cp not in cmap]
    if missing:
        raise RuntimeError(f"缺汉字部件：{' '.join(missing)}")

    hanzi_boxes = {cp: _bounds(glyph_set, cmap[cp]) for _, cp in HANZI_NUMBERS}
    ruler_cp = max(
        (cp for _, cp in HANZI_NUMBERS),
        key=lambda cp: math.hypot(
            hanzi_boxes[cp][2] - hanzi_boxes[cp][0],
            hanzi_boxes[cp][3] - hanzi_boxes[cp][1],
        ),
    )
    ruler_diagonal = math.hypot(
        hanzi_boxes[ruler_cp][2] - hanzi_boxes[ruler_cp][0],
        hanzi_boxes[ruler_cp][3] - hanzi_boxes[ruler_cp][1],
    )
    scale = 2 * radius * CIRCLE_FIT / ruler_diagonal

    order = list(font.getGlyphOrder())
    taken = set(order)
    installed: list[int] = []
    for codepoint, hanzi in HANZI_NUMBERS:
        pen = TTGlyphPen(glyph_set)
        _draw_paths(pen, rings)

        x_min, y_min, x_max, y_max = hanzi_boxes[hanzi]
        dx = centre_x - scale * (x_min + x_max) / 2
        dy = centre_y - scale * (y_min + y_max) / 2
        glyph_set[cmap[hanzi]].draw(TransformPen(pen, Transform(scale, 0, 0, scale, dx, dy)))

        glyph = pen.glyph()
        glyph.recalcBounds(glyf)
        name = f"uni{codepoint:04X}{NAME_SUFFIX}"
        suffix = 1
        while name in taken:
            suffix += 1
            name = f"uni{codepoint:04X}{NAME_SUFFIX}{suffix}"
        taken.add(name)
        order.append(name)
        glyf.glyphs[name] = glyph
        hmtx.metrics[name] = (advance, glyph.xMin)
        _set_cmap_entry(font, codepoint, name)
        installed.append(codepoint)

    font.setGlyphOrder(order)
    logger.info(
        "带圈汉字数字：拼出 %d 个（U+%04X–%04X），圆圈取自 U+%04X；"
        "内圆半径 %d、圆心 (%d, %d)，汉字取 %s 对角 %d，scale %.6f，advance %d",
        len(installed),
        HANZI_NUMBERS[0][0],
        HANZI_NUMBERS[-1][0],
        TEMPLATE,
        round(radius),
        round(centre_x),
        round(centre_y),
        chr(ruler_cp),
        round(ruler_diagonal),
        scale,
        advance,
    )
    return installed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--font", type=Path, required=True, help="待补字的 TTF")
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
    font = TTFont(str(args.font), lazy=False)
    made = compose_circled_ideographs(font, LOGGER)
    out = args.out or args.font
    font.save(str(out))
    print(f"{out}: 新增 {len(made)} 个字形")
    return 0


if __name__ == "__main__":
    sys.exit(main())