"""把 Gowun 带来的西文附标（间格声调符号与同类附标）的字宽按墨迹宽度分档收紧，并把墨迹居中。

这一族的来龙去脉：ˉ ˊ ˇ ˋ ˙ 是拼音与注音共用的声调符号，¨ ¯ ´ ¸ ˆ ˘ ˚ ˛ ˜ ˝ 是同族的
间格附标。轮廓全部来自 Gowun（ˊ ˋ 在 Gowun 里没有独立的间格字形，由 acutecomb /
gravecomb 复合而成），字宽却各自为政：Gowun 给 600（ˉ 是 350），基底又留下 398 / 600，
同一族落在成品里有 398 / 565 / 600 好几种宽度，而墨迹只有 103–293。

字宽按墨迹宽度分四档：墨迹 + :data:`ADVANCE_PADDING` 之后向上取到 10 的整倍数，
十位是奇数再向上取一层（等价于向上取到 20 的整倍数），最后落到
:data:`ACCENT_TIERS` 里第一个不小于它的档位。四档对应实测墨迹：

* 340 —— ˝ ˜ ¨ ˘（墨迹 264–293）
* 300 —— ˆ ˇ ˉ ¯（墨迹 217–255）
* 240 —— ˚ ´ ˊ ˋ（墨迹 184–189）
* 200 —— ¸ ˛ ˙（墨迹 103–163）

只动字宽与横向位置，不动轮廓、不动纵向位置；字高与笔画完全跟随 Gowun 的缩放。
"""

from __future__ import annotations

import logging

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

GOWUN_ACCENTS = (
    0x00A8,  # ¨
    0x00AF,  # ¯
    0x00B4,  # ´
    0x00B8,  # ¸
    0x02C6,  # ˆ
    0x02C7,  # ˇ
    0x02C9,  # ˉ
    0x02CA,  # ˊ
    0x02CB,  # ˋ
    0x02D8,  # ˘
    0x02D9,  # ˙
    0x02DA,  # ˚
    0x02DB,  # ˛
    0x02DC,  # ˜
    0x02DD,  # ˝
)
"""Gowun 带来的西文附标：五个声调符号与同族的间格附标。"""

ADVANCE_PADDING = 37
"""墨迹左右两侧留出的总空隙（各约 18.5），是分档的起点。"""

ACCENT_TIERS = (200, 240, 300, 340)
"""附标字宽的四档，均是 20 的整倍数。"""

TONE_MARKS = (0x02C9, 0x02CA, 0x02C7, 0x02CB, 0x02D9)
"""ˉ ˊ ˇ ˋ ˙：拼音与注音共用的五个声调符号，是上面那一族的子集。"""


def _ink_bounds(glyph_set, name: str):
    pen = BoundsPen(glyph_set)
    glyph_set[name].draw(pen)
    return pen.bounds


def _round_up_to_even_tens(value: int) -> int:
    """向上取到 10 的整倍数，十位为奇数时再向上取一层。"""
    rounded = -(-value // 10) * 10
    if (rounded // 10) % 2:
        rounded += 10
    return rounded


def accent_advance_for(ink_width: int) -> int:
    """由墨迹宽度算出这一族附标的字宽：加空隙、取整，再落到四档之一。"""
    wanted = _round_up_to_even_tens(ink_width + ADVANCE_PADDING)
    for tier in ACCENT_TIERS:
        if tier >= wanted:
            return tier
    return wanted


def align_spacing_advances(font: TTFont, logger: logging.Logger) -> list[tuple[int, int, int]]:
    """按墨迹宽度给这一族附标定字宽，并把墨迹居中。

    返回 ``(码位, 原字宽, 新字宽)`` 的列表，供日志与门禁核对。
    """
    cmap = font.getBestCmap()
    glyf, hmtx = font["glyf"], font["hmtx"]
    glyph_set = font.getGlyphSet()

    changed: list[tuple[int, int, int]] = []
    for cp in GOWUN_ACCENTS:
        if cp not in cmap:
            continue
        name = cmap[cp]
        current = hmtx[name][0]
        outline = _ink_bounds(glyph_set, name)
        if outline is None:
            hmtx.metrics[name] = (ACCENT_TIERS[0], 0)
            changed.append((cp, current, ACCENT_TIERS[0]))
            continue
        ink = round(outline[2] - outline[0])
        target = accent_advance_for(ink)
        shift = round(target / 2 - (outline[0] + outline[2]) / 2)
        glyph = glyf[name]
        if glyph.isComposite():
            for component in glyph.components:
                component.x = component.x + shift
        else:
            glyph.coordinates.translate((shift, 0))
        glyph.recalcBounds(glyf)
        hmtx.metrics[name] = (target, glyph.xMin)
        if current != target or shift != 0:
            changed.append((cp, current, target))

    if changed:
        logger.info(
            "西文附标字宽按墨迹分档：%s",
            "，".join(f"U+{cp:04X} {old}→{new}" for cp, old, new in changed),
        )
    return changed