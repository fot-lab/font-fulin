"""把五个间格声调符号的字宽对齐回基底（zhuque）的原值。

这五个码位既是拼音声调，也是注音声调，成品里由两套设计各给一部分：Gowun 给
ˉ ˇ ˙，基底给 ˊ ˋ（Gowun 没有这两个）。两套的字宽不一个量级：

    Gowun 原值 350 / 600 / 600，按 0.9422 缩放后成为 330 / 565 / 565
    基底原值 398 / 398 / 398 / 600 / 398

混在一起排出来，行内节奏是散的：ˇ ˙ 比基底宽 167，ˉ 比基底窄 68。

这里只动字宽，不动轮廓：每个符号的墨迹重新居中到新字宽，笔画仍是原来那套设计。
字宽回到基底的值之后，整套声调符号按同一节奏排下去，ˋ 保持基底的 600。
"""

from __future__ import annotations

import logging

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

TONE_MARKS = (0x02C9, 0x02CA, 0x02C7, 0x02CB, 0x02D9)
"""ˉ ˊ ˇ ˋ ˙：拼音与注音共用的五个间格声调符号。"""


def _ink_bounds(glyph_set, name: str):
    pen = BoundsPen(glyph_set)
    glyph_set[name].draw(pen)
    return pen.bounds


def align_spacing_advances(font: TTFont, base_path, logger: logging.Logger) -> list[tuple[int, int, int]]:
    """把五个声调符号的字宽改成基底的值，并把墨迹重新居中。

    返回 ``(码位, 原字宽, 新字宽)`` 的列表，供日志与门禁核对。
    """
    base = TTFont(str(base_path), lazy=True)
    try:
        base_cmap = base.getBestCmap()
        cmap = font.getBestCmap()
        glyf, hmtx = font["glyf"], font["hmtx"]
        glyph_set = font.getGlyphSet()
        changed: list[tuple[int, int, int]] = []

        for cp in TONE_MARKS:
            if cp not in cmap or cp not in base_cmap:
                continue
            name = cmap[cp]
            target = base["hmtx"][base_cmap[cp]][0]
            current = hmtx[name][0]
            if target == current:
                continue
            outline = _ink_bounds(glyph_set, name)
            if outline is None:
                hmtx.metrics[name] = (target, 0)
                changed.append((cp, current, target))
                continue
            shift = target / 2 - (outline[0] + outline[2]) / 2
            glyph = glyf[name]
            if glyph.isComposite():
                for component in glyph.components:
                    component.x = component.x + round(shift)
                glyph.recalcBounds(glyf)
            else:
                glyph.coordinates.translate((round(shift), 0))
                glyph.recalcBounds(glyf)
            hmtx.metrics[name] = (target, glyph.xMin)
            changed.append((cp, current, target))

        if changed:
            logger.info(
                "声调符号字宽对齐基底：%s",
                "，".join(f"U+{cp:04X} {old}→{new}" for cp, old, new in changed),
            )

        # ˊ ˋ 是复合字，基底那侧的 lsb 没有跟着组件位移走（129/71 而墨迹实际起于
        # 188/179）。lsb 与 xMin 是同一件事，这里按墨迹重算，五个符号一律对齐。
        for cp in TONE_MARKS:
            if cp not in cmap:
                continue
            name = cmap[cp]
            glyph = glyf[name]
            glyph.recalcBounds(glyf)
            advance = hmtx[name][0]
            if hmtx[name][1] != glyph.xMin:
                hmtx.metrics[name] = (advance, glyph.xMin)
        return changed
    finally:
        base.close()