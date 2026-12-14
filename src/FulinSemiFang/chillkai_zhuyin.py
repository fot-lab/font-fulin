"""从 ChillKai 引入注音符号与汉字迭号。

zhuque 基底与 Gowun 都没有 U+3105–3129（注音符号）与 U+3005（々），所以这批字
在 FulinSemiFang 里一直是缺口。这里把它们从 ChillKai 搬过来。

落地参数按墨迹来定，不用 em 框：ChillKai 的 em 框与成品的字身框并不重合，照 em
换算会让一批本来大小不一的字母整体错位。定值的办法是拿一个字重、满框、两边都有的
参照字（常 U+5E38）当尺子，量它的墨迹高度，再把成品的 H（U+0048，大写字母的高度）
当目标：注音符号排在成品的拉丁高度上，而不是汉字高度上。三个数一次拟合好写进
:data:`CHILLKAI_ZHUYIN_FIT`，构建时只读取。

实际量到（两套都是 1000 upem）：

    成品 H bbox=(33, -12, 636, 643)      h=655.0  y 中心 315.5
    ChillKai 常 bbox=(123, -130, 877, 795)  h=925.0  x 中心 500.0  y 中心 332.5

    scale = 655.0 / 925.0 = 0.708108
    dx    = 500 − 500 × scale = +145.946      （把常摆回 em 中心）
    dy    = 315.5 − 332.5 × scale = +80.054   （竖直中心对齐 H）

这套尺子下注音符号比汉字小一圈：ㄅ 的墨迹从 851 缩到 602，顶边落在 635，与 H 的
643 齐；作为注音（字旁标注）用，这个尺寸正好收进拉丁的字母高度带里，声调符号也就
贴着字母顶边排。

字宽跟着同一比例收：ChillKai 这批字都是 1 em 全角，直接照 1 em 摆进成品会让墨迹
（286–584 单位）两侧各空出 200 单位以上，声调符号跟在后面像隔了一格。改按缩放比收
到 :data:`ZHUYIN_ADVANCE`＝708（＝upem × scale，取整），墨迹左右边距回到 62–62，
与 ChillKai 自己的疏密比例一致（源字体墨迹 702 / em 1000，边距 149，乘 0.708 得 105）。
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
"""拟合用的参照字：常。它是尺子，量高度用。"""

TARGET_CODEPOINT = 0x0048
"""缩放目标：成品的 H。注音符号按大写字母的高度落位。"""


class ZhuyinFit(NamedTuple):
    """一批码位的落地参数：一个缩放加一个平移。"""

    scale: float
    dx: float
    dy: float
    note: str = "ChillKai 常的墨迹高度对成品的 H，左右归 em 中心，竖直中心对 H"


CHILLKAI_ZHUYIN_FIT = ZhuyinFit(scale=0.708108, dx=145.946, dy=80.054)

ZHUYIN_ADVANCE = round(1000 * CHILLKAI_ZHUYIN_FIT.scale)
"""注音符号的字宽：upem × scale 取整（1,000 × 0.708108 → 708）。

供体是 1 em 全角，照 1 em 摆进成品会让墨迹两侧各空出 200 单位以上，声调符号跟在后
面像隔了一格。按同一比例收，疏密与 ChillKai 自己的排法一致。
"""


def fit_from_reference(
    font: TTFont,
    donor: TTFont,
    ref_cp: int = REFERENCE_CODEPOINT,
    target_cp: int = TARGET_CODEPOINT,
) -> ZhuyinFit:
    """量一遍参照字与成品的 H，算出 :data:`CHILLKAI_ZHUYIN_FIT` 的三个数。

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

    ruler = ink(donor, ref_cp, "ChillKai ")
    target = ink(font, target_cp, "成品")
    scale = (target[3] - target[1]) / (ruler[3] - ruler[1])
    upem = font["head"].unitsPerEm
    dx = upem / 2 - (ruler[0] + ruler[2]) / 2 * scale
    dy = (target[1] + target[3]) / 2 - (ruler[1] + ruler[3]) / 2 * scale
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

    只补成品还空着的码位；已有映射的保持不动。字宽跟着同一比例收：供体是 1 em 全角
    的，落到 :data:`ZHUYIN_ADVANCE`，墨迹随批次一起左移，使 em 中心落到新字宽的
    中心；供体不是全角的，按缩放比算并同样居中。返回补入的码位。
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
                advance, _lsb = donor["hmtx"][donor_name]
                if advance == upem_source:
                    scaled = ZHUYIN_ADVANCE
                else:
                    scaled = round(advance * fit.scale)
                # 拟合把 em 中心摆到成品 upem/2，再挪到新字宽的中心
                shift = upem_target / 2 - scaled / 2
                transform = Transform(fit.scale, 0, 0, fit.scale, fit.dx - shift, fit.dy)
                glyph = _flat_glyph(donor_set, donor_name, transform)
                name = _append_outline(font, glyph, cp, scaled, order, taken)
                merged_cmap[cp] = name
                added.append(cp)

        font.setGlyphOrder(order)
        logger.info(
            "ChillKai：补入注音符号与 々 %d 个（s=%.6f dx=%.4f dy=%.4f，尺子 U+%04X 对 H）",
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