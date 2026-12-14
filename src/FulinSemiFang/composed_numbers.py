"""用成品既有的数字与标点拼出「数字 + 句点/逗点」类序号。

涵盖两族字符，本来都是「一个数字 + 一个标点」，和正文里的 `1.` `2,` 是同一套笔画：

    ⒈ ⒕⒛   U+2488–249B   ←  1 + . / 1 + 4 + . / 2 + 0 + .
    🄀 🄊    U+1F100–1F10A  ←  0 + . / 9 + ,（U+1F101–1F10A 是 0,–9,）

与其从外部字体搬一套尺寸不同的序号，不如直接取本字体自己的数字与标点，在同一个字形里
按各自的字宽排下去，再合成一个新字形。每个部件的横向位置就是前面部件 advance 的累加，
整字 advance 等于这些 advance 之和，所以「⒈」与「1.」逐格对得上，墨迹高度、笔画、字重
全部继承本字体的数字，不需要另外定标。字形的命名以 :data:`NAME_SUFFIX` 结尾，便于门禁
辨认来源。

打开 :data:`DOTTED_NUMBERS` 覆盖的这 20 个码位由本模块负责之后，ChillKai 那条来源只
剩带圈数字 ⓵–⓾（U+24F5–24FE）需要补。
"""

from __future__ import annotations

import logging

from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.misc.transform import Identity
from fontTools.ttLib import TTFont

DOTTED_NUMBERS = tuple(range(0x2488, 0x249C))
"""⒈ ⒉ ⒊ … ⒛，共 20 个带点序号。"""

DIGIT_PUNCTUATION = tuple(range(0x1F100, 0x1F10B))
"""🄀 🄁 🄂 … 🄊，共 11 个「数字 + 句点／逗点」。"""

PERIOD = 0x002E
"""拼在数字后面的句点，取成品自己的「.」。"""

COMMA = 0x002C
"""拼在数字后面的逗点，取成品自己的「,」。"""

DIGITS = tuple(0x0030 + i for i in range(10))
"""组合时用到的数字 0–9，同样取成品自己的字形。"""

NAME_SUFFIX = ".composed"
"""合成字形的命名后缀。"""


def _digit_sequence(number: int) -> list[int]:
    """把 1–20 拆成码位序列，例如 14 → [0x0031, 0x0034]。"""
    return [ord(ch) for ch in str(number)]


def _compositions() -> list[tuple[int, tuple[int, ...]]]:
    """逐码位列出要拼的部件序列，两族字符共用一套拼装逻辑。"""
    specs: list[tuple[int, tuple[int, ...]]] = []
    for number, cp in enumerate(DOTTED_NUMBERS, start=1):
        specs.append((cp, (*_digit_sequence(number), PERIOD)))
    # U+1F100 是「0 + 句点」，U+1F101–1F10A 是「0–9 + 逗点」（DIGIT ZERO COMMA … NINE COMMA）。
    specs.append((DIGIT_PUNCTUATION[0], (DIGITS[0], PERIOD)))
    for offset, cp in enumerate(DIGIT_PUNCTUATION[1:]):
        specs.append((cp, (DIGITS[offset], COMMA)))
    return specs


def _set_cmap_entry(font: TTFont, codepoint: int, name: str) -> None:
    """写入码位映射；格式 4 的子表装不下 BMP 之外的码位，跳过它。"""
    for table in font["cmap"].tables:
        if table.format not in (4, 12):
            continue
        if table.format == 4 and codepoint > 0xFFFF:
            continue
        table.cmap[codepoint] = name


def compose_number_punctuation(font: TTFont, logger: logging.Logger) -> list[int]:
    """用成品内的数字与标点拼出上述两族序号，返回补入（或改写）的码位。

    部件原样取用，不做缩放与位移以外的处理；advance 为各部件 advance 之和。
    """
    cmap = font.getBestCmap()
    glyph_set = font.getGlyphSet()
    glyf, hmtx = font["glyf"], font["hmtx"]
    missing_parts = [
        cp for cp in (*DIGITS, PERIOD, COMMA) if cp not in cmap
    ]
    if missing_parts:
        raise RuntimeError(
            "拼序号需要的部件不在成品里："
            + " ".join(f"U+{cp:04X}" for cp in missing_parts)
        )

    order = font.getGlyphOrder()
    taken = set(order)
    installed: list[int] = []
    advances: dict[int, int] = {}

    for cp, parts in _compositions():
        pen = TTGlyphPen(None)
        x = 0
        for part in parts:
            name = cmap[part]
            glyph_set[name].draw(TransformPen(pen, Identity.translate(x, 0)))
            x += hmtx[name][0]

        glyph = pen.glyph()
        glyph.recalcBounds(glyf)
        name = f"uni{cp:04X}{NAME_SUFFIX}"
        suffix = 1
        while name in taken:
            suffix += 1
            name = f"uni{cp:04X}{NAME_SUFFIX}{suffix}"
        taken.add(name)
        order.append(name)
        glyf.glyphs[name] = glyph
        hmtx.metrics[name] = (x, glyph.xMin)
        _set_cmap_entry(font, cp, name)
        installed.append(cp)
        advances[cp] = x

    font.setGlyphOrder(order)
    logger.info(
        "合成序号：用成品数字与标点拼出 %d 个（⒈–⒛ %d 个，🄀–🄊 %d 个，U+%04X–%04X），"
        "advance 为部件之和（⒈ %d、⒛ %d、🄀 %d），墨迹高继承数字",
        len(installed),
        len(DOTTED_NUMBERS),
        len(DIGIT_PUNCTUATION),
        DIGIT_PUNCTUATION[0],
        DIGIT_PUNCTUATION[-1],
        advances[DOTTED_NUMBERS[0]],
        advances[DOTTED_NUMBERS[-1]],
        advances[DIGIT_PUNCTUATION[0]],
    )
    return installed