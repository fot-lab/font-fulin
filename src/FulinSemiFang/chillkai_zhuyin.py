"""从 ChillKai 引入注音符号与汉字迭号。

zhuque 基底与 Gowun 都没有 U+3105–3129（注音符号）与 U+3005（々），所以这批字
在 FulinSemiFang 里一直是缺口。这里把它们从 ChillKai 搬过来。

落地参数按墨迹来定，不用 em 框：ChillKai 的 em 框与成品的字身框并不重合，照 em
换算会让一批本来大小不一的字母整体错位。定值的办法是拿一个字重、满框、两边都有的
参照字（常 U+5E38），让它的墨迹在两边对齐——高度决定 scale，左右中心决定 dx，
竖直中心决定 dy。三个数一次拟合好写进 :data:`CHILLKAI_ZHUYIN_FIT`，构建时只读取。

实际量到（两套都是 1000 upem）：

    成品   常 bbox=(65, -122, 925.8, 806)  h=928.0  xc=495.4  yc=342.0
    ChillKai 常 bbox=(123, -130, 877, 795)  h=925.0  xc=500.0  yc=332.5

    scale = 928.0 / 925.0 = 1.003243
    dx    = 495.4 − 500.0 × scale = −6.2216
    dy    = 342.0 − 332.5 × scale = +8.4216

整套注音符号套同一个变换，因此它们彼此的相对大小与相对位置保持 ChillKai 的设计，
只做「整批搬到成品的常上」这一次换算。
"""

from __future__ import annotations

import logging
from typing import NamedTuple

from fontTools.misc.transform import Transform
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

ZHUYIN_RANGES = ((0x3005, 0x3005), (0x3105, 0x3129))
"""々 与 ㄅ–ㄩ。U+3105–3129 是 37 个声母韵母，U+3005 是汉字迭号。"""

REFERENCE_CODEPOINT = 0x5E38
"""拟合用的参照字：常。"""


class ZhuyinFit(NamedTuple):
    """一批码位的落地参数：一个缩放加一个平移。"""

    scale: float
    dx: float
    dy: float
    note: str = "常字墨迹对齐：高度定 scale，左右中心定 dx，竖直中心定 dy"


CHILLKAI_ZHUYIN_FIT = ZhuyinFit(scale=1.003243, dx=-6.2216, dy=8.4216)


def fit_from_reference(font: TTFont, donor: TTFont, cp: int = REFERENCE_CODEPOINT) -> ZhuyinFit:
    """量一遍参照字在两边墨迹框，算出 :data:`CHILLKAI_ZHUYIN_FIT` 的三个数。

    构建时不调用；需要重新拟合时单独跑它，把结果写回常量。
    """
    from fontTools.pens.boundsPen import BoundsPen  # noqa: PLC0415

    def ink(ttf: TTFont, codepoint: int, side: str) -> tuple[float, float, float, float]:
        cmap = ttf.getBestCmap()
        name = cmap.get(codepoint)
        if name is None:
            raise RuntimeError(f"{side}缺参照码位 U+{codepoint:04X}，无法定标")
        glyph_set = ttf.getGlyphSet()
        pen = BoundsPen(glyph_set)
        glyph_set[name].draw(pen)
        if pen.bounds is None:
            raise RuntimeError(f"{side} U+{codepoint:04X} 是空字形，不能当参照")
        return pen.bounds

    target = ink(font, cp, "成品")
    source = ink(donor, cp, "ChillKai ")
    scale = (target[3] - target[1]) / (source[3] - source[1])
    dx = (target[0] + target[2]) / 2 - (source[0] + source[2]) / 2 * scale
    dy = (target[1] + target[3]) / 2 - (source[1] + source[3]) / 2 * scale
    return ZhuyinFit(scale=scale, dx=dx, dy=dy)


def _flat_glyph(donor_set, name: str, transform: Transform):
    """把一个字形按 ``transform`` 画出来，组件一起展平。

    ChillKai 的注音符号是简单轮廓，但同一批里的汉字迭号未必；``TTGlyphPen``
    单独用会留下成品里不存在的组件名，所以先分解再重建。
    """
    recorder = DecomposingRecordingPen(donor_set)
    donor_set[name].draw(TransformPen(recorder, transform))
    pen = TTGlyphPen(None)
    recorder.replay(pen)
    return pen.glyph()


def _append_outline(
    font: TTFont,
    glyph,
    cp: int,
    advance: int,
    order: list[str],
    taken: set[str],
) -> str:
    """把一个画好的 TTGlyph 挂进成品，并把 ``cp`` 指过去。"""
    glyf = font["glyf"]
    hmtx = font["hmtx"]
    glyph.recalcBounds(glyf)
    name = f"uni{cp:04X}.chillkai"
    suffix = 1
    while name in taken:
        suffix += 1
        name = f"uni{cp:04X}.chillkai{suffix}"
    taken.add(name)
    order.append(name)
    glyf.glyphs[name] = glyph
    hmtx.metrics[name] = (advance, glyph.xMin)
    for table in font["cmap"].tables:
        table.cmap[cp] = name
    return name


def apply_chillkai_zhuyin(
    font: TTFont,
    donor_path,
    logger: logging.Logger,
    fit: ZhuyinFit = CHILLKAI_ZHUYIN_FIT,
) -> list[int]:
    """把 ChillKai 的注音符号与 々 搬进成品，套同一个缩放加平移。

    只补成品还空着的码位；已有映射的保持不动。字宽跟着字形一起缩放的规则是
    「按比例缩，占满 em 的仍是 em」：ChillKai 这批字都是 1 em 宽的全角字，缩放后
    仍是成品的一个全角，横向排下去不会累积偏移。返回补入的码位。
    """
    donor = TTFont(str(donor_path), lazy=True)
    try:
        upem_source = donor["head"].unitsPerEm
        upem_target = font["head"].unitsPerEm
        if upem_source != upem_target:
            raise RuntimeError(
                f"ChillKai upem {upem_source} 与成品 {upem_target} 不同，追加前需先换算坐标"
            )
        donor_set = donor.getGlyphSet()
        donor_cmap = donor.getBestCmap()
        merged_cmap = font.getBestCmap()
        order = font.getGlyphOrder()
        taken = set(order)
        transform = Transform(fit.scale, 0, 0, fit.scale, fit.dx, fit.dy)

        added: list[int] = []
        skipped: list[int] = []
        missing: list[int] = []
        for lo, hi in ZHUYIN_RANGES:
            for cp in range(lo, hi + 1):
                if cp in merged_cmap:
                    skipped.append(cp)
                    continue
                donor_name = donor_cmap.get(cp)
                if donor_name is None:
                    missing.append(cp)
                    continue
                glyph = _flat_glyph(donor_set, donor_name, transform)
                advance, _lsb = donor["hmtx"][donor_name]
                scaled = round(advance * fit.scale)
                if advance == upem_source:
                    scaled = upem_target
                name = _append_outline(font, glyph, cp, scaled, order, taken)
                merged_cmap[cp] = name
                added.append(cp)

        font.setGlyphOrder(order)
        logger.info(
            "ChillKai：补入注音符号与 々 %d 个（s=%.6f dx=%.4f dy=%.4f，参照 U+%04X 墨迹对齐）",
            len(added),
            fit.scale,
            fit.dx,
            fit.dy,
            REFERENCE_CODEPOINT,
        )
        if skipped:
            logger.info("ChillKai 注音符号：成品已有 %d 个，保持原样", len(skipped))
        if missing:
            logger.warning(
                "ChillKai 缺 %d 个注音符号：%s",
                len(missing),
                " ".join(f"U+{cp:04X}" for cp in missing[:12]),
            )
        return added
    finally:
        donor.close()