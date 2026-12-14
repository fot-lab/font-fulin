"""从 STIX Two Math 引入带点序号 ⒈–⒛（U+2488–249B），与成品数字统一对齐。

这 20 个码位在 GB 2312 里占位，zhuque 与 Gowun 都没有，STIX Two Math 全都有。
字形本身就是「数字 + 句点」，宽度从 ⒈ 的 651 到 ⒛ 的 1251，天然不等宽，所以
字宽按源 advance 等比换算，不做统一槽位。

对齐只用一套参数：放大比取「成品数字 1 的墨迹高 ÷ STIX 数字 1 的墨迹高」，平移把
STIX 数字 1 的顶边落到成品数字 1 的顶边上。两套数字同高之后，这 20 个序号在正文里
的高度就与 1234567890 一致，跟任何数字混排都不会跳。

参数在本地量好写成 :data:`ENCLOSED_FIT`，构建只读取；:func:`fit_from_digits` 是同一套
测量的实现，需要重新定值时单独跑它。

这是一条可选来源。默认的 GB 2312 序号仍由 ``--chillkai-digits`` 从 ChillKai 补入
（那批是 1 em 全角的间格数字），本模块只在显式打开 ``--stix-enclosed-numbers``
时接管这 20 个码位，两条开关同时给出时以本模块为准。
"""

from __future__ import annotations

import logging
from typing import NamedTuple

from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

ENCLOSED_NUMBERS = tuple(range(0x2488, 0x249C))
"""⒈ ⒉ ⒊ … ⒛，共 20 个带点序号。"""

DIGIT_REFERENCE = 0x0031
"""定标的尺子：数字 1。两边都用它量墨迹高。"""

NAME_SUFFIX = ".stixenum"


class EnclosedFit(NamedTuple):
    """序号的落地参数，以及推导时量到的两个数字高度。"""

    scale: float
    dy: float
    digit_height_merged: float
    digit_height_source: float


ENCLOSED_FIT = EnclosedFit(scale=1.032864, dy=-12.0, digit_height_merged=660.0, digit_height_source=639.0)
"""成品数字 1 墨迹高 660 对 STIX 639：scale 1.032864，顶边对齐得 dy −12。"""


def _ink(glyph_set, name: str):
    pen = BoundsPen(glyph_set)
    glyph_set[name].draw(pen)
    return pen.bounds


def fit_from_digits(font: TTFont, source: TTFont) -> EnclosedFit:
    """量两边的数字 1，算出把 STIX 序号对到成品数字高度的参数。"""
    merged_box = _ink(font.getGlyphSet(), font.getBestCmap()[DIGIT_REFERENCE])
    source_box = _ink(source.getGlyphSet(), source.getBestCmap()[DIGIT_REFERENCE])
    if merged_box is None or source_box is None:
        raise RuntimeError("数字 1 没有墨迹，无法给序号定标")
    merged_height = merged_box[3] - merged_box[1]
    source_height = source_box[3] - source_box[1]
    scale = merged_height / source_height
    dy = merged_box[3] - source_box[3] * scale
    return EnclosedFit(scale, dy, merged_height, source_height)


def _flat_glyph(glyph_set, name: str, transform: Transform):
    """把源字形按变换画成新轮廓，复合字先拆开。"""
    recorder = DecomposingRecordingPen(glyph_set)
    glyph_set[name].draw(TransformPen(recorder, transform))
    pen = TTGlyphPen(None)
    recorder.replay(pen)
    return pen.glyph()


def apply_stix_enclosed_numbers(
    font: TTFont,
    source_path,
    logger: logging.Logger,
    fit: EnclosedFit = ENCLOSED_FIT,
) -> list[int]:
    """把 ⒈–⒛ 从 STIX Two Math 搬进成品，套同一套缩放与平移。

    返回补入的码位；源里缺的码位跳过并记日志。
    """
    source = TTFont(str(source_path), lazy=True)
    try:
        if source["head"].unitsPerEm != font["head"].unitsPerEm:
            raise RuntimeError(
                f"STIX Two Math upem {source['head'].unitsPerEm} 与成品 "
                f"{font['head'].unitsPerEm} 不同，搬字前需先换算坐标"
            )
        transform = Transform(fit.scale, 0, 0, fit.scale, 0, fit.dy)
        source_set = source.getGlyphSet()
        source_cmap = source.getBestCmap()
        glyf, hmtx = font["glyf"], font["hmtx"]
        order = font.getGlyphOrder()
        taken = set(order)
        installed: list[int] = []
        missing: list[int] = []
        replaced: list[int] = []
        merged_cmap = font.getBestCmap()

        for cp in ENCLOSED_NUMBERS:
            donor_name = source_cmap.get(cp)
            if donor_name is None:
                missing.append(cp)
                continue
            if cp in merged_cmap:
                replaced.append(cp)
            glyph = _flat_glyph(source_set, donor_name, transform)
            glyph.recalcBounds(glyf)
            name = f"uni{cp:04X}{NAME_SUFFIX}"
            suffix = 1
            while name in taken:
                suffix += 1
                name = f"uni{cp:04X}{NAME_SUFFIX}{suffix}"
            taken.add(name)
            order.append(name)
            glyf.glyphs[name] = glyph
            advance = round(source["hmtx"][donor_name][0] * fit.scale)
            hmtx.metrics[name] = (advance, glyph.xMin)
            for table in font["cmap"].tables:
                table.cmap[cp] = name
            installed.append(cp)

        font.setGlyphOrder(order)
        logger.info(
            "带点序号：STIX Two Math 引入 %d 个（U+%04X–%04X）；定标对齐数字 1："
            "STIX 墨迹高 %.0f → 成品 %.0f，scale=%.6f，dy=%.3f；字宽按源 advance 等比",
            len(installed),
            ENCLOSED_NUMBERS[0],
            ENCLOSED_NUMBERS[-1],
            fit.digit_height_source,
            fit.digit_height_merged,
            fit.scale,
            fit.dy,
        )
        if missing:
            logger.warning(
                "STIX Two Math 缺 %d 个带点序号：%s",
                len(missing),
                " ".join(f"U+{cp:04X}" for cp in missing),
            )
        if replaced:
            logger.warning(
                "带点序号覆盖了成品里已有的 %d 个映射：%s",
                len(replaced),
                " ".join(f"U+{cp:04X}" for cp in replaced[:8]),
            )
        return installed
    finally:
        source.close()