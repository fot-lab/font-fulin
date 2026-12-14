"""用 ⑴–⒇ 的括号与 一–十 的汉字拼出 ㈠–㈩（U+3220–3229）。

㈠ ㈡ … ㈩（PARENTHESIZED IDEOGRAPH ONE…TEN）是 GB 2312 里最后十个缺口，zhuque、
Gowun、ChillKai 都没有。它们的结构其实与 ⑴–⒇ 同构：同一对括号，中间放一个数字。

1. 括号取自成品自己的 ⑴（U+2474）：整字里 x 落在两端的那两条轮廓，原样搬过来，
   位置、形状、粗细都不动；
2. 尺寸取自括号里的阿拉伯数字：逐字量 ⑴–⒇ 括号内那几条轮廓，取其中最高的墨迹
   高度作为标尺；
3. 汉字取 一–十 里最高的一个（十），按「标尺 ÷ 汉字高度」得统一比例，十个字共用；
4. 每个汉字按该比例放大后，墨迹中心对到括号内侧空间的中点与数字墨迹的竖直中心，
   整字 advance 与 ⑴ 一致。

字形写成简单字形，命名以 :data:`NAME_SUFFIX` 结尾。
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

LOGGER = logging.getLogger("parenthesized_ideographs")

TEMPLATE = 0x2474
"""⑴：括号形状与整字宽度的参照。"""

PAREN_DIGITS = tuple(range(0x2474, 0x2488))
"""⑴–⒇：括号内的阿拉伯数字，用来定高度标尺。"""

HANZI_NUMBERS = (
    (0x3220, 0x4E00),  # ㈠ 一
    (0x3221, 0x4E8C),  # ㈡ 二
    (0x3222, 0x4E09),  # ㈢ 三
    (0x3223, 0x56DB),  # ㈣ 四
    (0x3224, 0x4E94),  # ㈤ 五
    (0x3225, 0x516D),  # ㈥ 六
    (0x3226, 0x4E03),  # ㈦ 七
    (0x3227, 0x516B),  # ㈧ 八
    (0x3228, 0x4E5D),  # ㈨ 九
    (0x3229, 0x5341),  # ㈩ 十
)
"""目标码位与对应汉字。"""

NAME_SUFFIX = ".ideoparen"
"""拼装字形的命名后缀。"""

BRACKET_EDGE = 0.35
"""轮廓 bbox 落在左右各 35% 的横向区间内，即视为括号。"""


def _subpaths(glyph_set, name: str) -> list[tuple[list, tuple]]:
    """把一个字形拆成独立轮廓，附带每条轮廓的 bbox。"""
    recording = RecordingPen()
    glyph_set[name].draw(recording)
    paths, current = [], []
    for operation in recording.value:
        current.append(operation)
        if operation[0] == "closePath":
            paths.append(current)
            current = []
    if current:
        paths.append(current)

    result = []
    for path in paths:
        xs, ys = [], []
        for _, args in path:
            for point in args:
                if isinstance(point, tuple) and len(point) == 2:
                    xs.append(point[0])
                    ys.append(point[1])
        if xs:
            result.append((path, (min(xs), min(ys), max(xs), max(ys))))
    return result


def _split_brackets(paths, advance: int):
    """按横向位置把轮廓分成「括号」与「括号内内容」两组。"""
    edge = advance * BRACKET_EDGE
    brackets, inner = [], []
    for path, (x_min, y_min, x_max, y_max) in paths:
        if x_max <= edge or x_min >= advance - edge:
            brackets.append((path, (x_min, y_min, x_max, y_max)))
        else:
            inner.append((path, (x_min, y_min, x_max, y_max)))
    return brackets, inner


def _draw_paths(pen: TTGlyphPen, paths) -> None:
    for path, _ in paths:
        for operation, args in path:
            getattr(pen, operation)(*args)


def _bounds(glyph_set, name: str) -> tuple[int, int, int, int]:
    pen = BoundsPen(glyph_set)
    glyph_set[name].draw(pen)
    if pen.bounds is None:
        raise RuntimeError(f"字形 {name} 没有轮廓")
    return tuple(round(value) for value in pen.bounds)


def _set_cmap_entry(font: TTFont, codepoint: int, name: str) -> None:
    for table in font["cmap"].tables:
        if table.format not in (4, 12):
            continue
        if table.format == 4 and codepoint > 0xFFFF:
            continue
        table.cmap[codepoint] = name


def _digit_band(font: TTFont, glyph_set, cmap):
    """⑴–⒇ 里数字墨迹的竖直范围与最高者。"""
    top = bottom = None
    tallest = (None, 0)
    for codepoint in PAREN_DIGITS:
        name = cmap.get(codepoint)
        if name is None:
            raise RuntimeError(f"缺参照字形 U+{codepoint:04X}（⑴–⒇）")
        _, inner = _split_brackets(_subpaths(glyph_set, name), font["hmtx"][name][0])
        if not inner:
            raise RuntimeError(f"U+{codepoint:04X} 括号里没找到数字轮廓")
        y_min = min(box[1] for _, box in inner)
        y_max = max(box[3] for _, box in inner)
        top = y_max if top is None else max(top, y_max)
        bottom = y_min if bottom is None else min(bottom, y_min)
        if y_max - y_min > tallest[1]:
            tallest = (codepoint, y_max - y_min)
    return bottom, top, tallest


def compose_parenthesized_ideographs(
    font: TTFont, logger: logging.Logger
) -> list[int]:
    """用 ⑴ 的括号与 一–十 拼出 ㈠–㈩，返回写入的码位。"""
    cmap = font.getBestCmap()
    glyph_set = font.getGlyphSet()
    hmtx = font["hmtx"]
    glyf = font["glyf"]

    template_name = cmap.get(TEMPLATE)
    if template_name is None:
        raise RuntimeError(f"缺括号参照字形 U+{TEMPLATE:04X}（⑴）")

    advance = hmtx[template_name][0]
    brackets, _ = _split_brackets(_subpaths(glyph_set, template_name), advance)
    left = [box for _, box in brackets if box[0] < advance / 2]
    right = [box for _, box in brackets if box[0] >= advance / 2]
    if len(left) != 1 or len(right) != 1:
        raise RuntimeError(
            f"U+{TEMPLATE:04X} 的括号识别成 {len(left)} 左 {len(right)} 右，与预期不符"
        )
    inner_left, inner_right = left[0][2], right[0][0]

    bottom, top, (tallest_cp, tallest_height) = _digit_band(font, glyph_set, cmap)

    missing = [f"U+{cp:04X}" for _, cp in HANZI_NUMBERS if cp not in cmap]
    if missing:
        raise RuntimeError(f"缺汉字部件：{' '.join(missing)}")

    hanzi_boxes = {
        cp: _bounds(glyph_set, cmap[cp]) for _, cp in HANZI_NUMBERS
    }
    ruler_cp = max(
        (cp for _, cp in HANZI_NUMBERS),
        key=lambda cp: hanzi_boxes[cp][3] - hanzi_boxes[cp][1],
    )
    ruler_height = hanzi_boxes[ruler_cp][3] - hanzi_boxes[ruler_cp][1]
    scale = tallest_height / ruler_height

    centre_x = (inner_left + inner_right) / 2
    centre_y = (bottom + top) / 2

    order = list(font.getGlyphOrder())
    taken = set(order)
    installed: list[int] = []
    for codepoint, hanzi in HANZI_NUMBERS:
        pen = TTGlyphPen(glyph_set)
        _draw_paths(pen, brackets)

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
        "带括号汉字数字：拼出 %d 个（U+%04X–%04X），括号取自 U+%04X；"
        "标尺取括号内最高的数字 U+%04X 墨迹高 %d，汉字取 %s 高 %d，"
        "scale %.6f，墨迹中心对 (%d, %d)，advance %d",
        len(installed),
        HANZI_NUMBERS[0][0],
        HANZI_NUMBERS[-1][0],
        TEMPLATE,
        tallest_cp,
        tallest_height,
        chr(ruler_cp),
        ruler_height,
        scale,
        round(centre_x),
        round(centre_y),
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
    made = compose_parenthesized_ideographs(font, LOGGER)
    out = args.out or args.font
    font.save(str(out))
    print(f"{out}: 新增 {len(made)} 个字形")
    return 0


if __name__ == "__main__":
    sys.exit(main())