"""自有文种基础字母的冻结：换供体之前把西里尔、希腊的复合字就地展平。

基底（Zhuque）的西里尔与希腊基础字母里，有一部分是拿拉丁字形拼出来的复合字：
А←A、Р←P、Α←A、Β←B……供体（Gowun）一旦顶掉这些拉丁字形，它们就被动变成
Gowun 的笔画，与同族里自绘的字母（Б Д Ж、Γ Δ Λ Σ）撕裂成两种字。

所以在换供体之前，把落在 :data:`FREEZE_RANGES` 内、且引用了「即将被替换的字形」
的复合字按画笔真正展开成简单轮廓，锁住 zhuque 自己的形状；之后组件替换就够不到它。

附标不在此列：拉丁的基字母本来就归 Gowun，附标用哪一套都不破坏「基础字母同源」，
那部分由 :mod:`latin_marks` 处理。
"""

from __future__ import annotations

import logging
from typing import Iterable, Sequence

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

# 需要冻结的文种：希腊、西里尔，以及希腊扩展（多调）。
FREEZE_RANGES: tuple[tuple[int, int], ...] = (
    (0x0370, 0x03FF),  # 希腊字母与 tonos 形式
    (0x0400, 0x052F),  # 西里尔字母与补充
    (0x1F00, 0x1FFF),  # 希腊扩展（多调）
)


def component_roots(glyph, glyf, seen: set[str] | None = None) -> set[str]:
    """Return the simple-outline names ``glyph`` eventually draws from."""
    if not glyph.isComposite():
        return set()
    seen = seen if seen is not None else set()
    out: set[str] = set()
    for component in glyph.components:
        name = component.glyphName
        if name in seen:
            continue
        seen.add(name)
        child = glyf[name]
        out |= {name} if not child.isComposite() else component_roots(child, glyf, seen)
    return out


def in_ranges(cp: int, ranges: Sequence[tuple[int, int]]) -> bool:
    return any(lo <= cp <= hi for lo, hi in ranges)


def flatten_glyph(font: TTFont, name: str) -> None:
    """Replace ``name`` with its decomposed simple outline, in place.

    ``Glyph.expand`` only decodes the lazy composite data, it does not flatten
    components; drawing through a pen is what actually bakes them.
    """
    glyf = font["glyf"]
    glyph_set = font.getGlyphSet()
    recorder = DecomposingRecordingPen(glyph_set)
    glyph_set[name].draw(recorder)
    pen = TTGlyphPen(None)
    recorder.replay(pen)
    flattened = pen.glyph()
    flattened.recalcBounds(glyf)
    glyf.glyphs[name] = flattened


def freeze_own_script_composites(
    font: TTFont,
    replaced: Iterable[str],
    logger: logging.Logger,
    ranges: Sequence[tuple[int, int]] = FREEZE_RANGES,
) -> int:
    """Flatten own-script base letters before the donor replaces their parts.

    ``replaced`` are the glyph names the donor is about to take over. Every
    composite inside ``ranges`` drawing on one of them is flattened in place;
    a codepoint the donor itself claims is left alone (it is being replaced
    wholesale, so there is nothing to freeze).

    Returns the number of flattened glyphs.
    """
    replaced = set(replaced)
    glyf = font["glyf"]
    frozen = 0
    for cp, name in font.getBestCmap().items():
        if not in_ranges(cp, ranges):
            continue
        if name in replaced:
            continue
        glyph = glyf[name]
        if not glyph.isComposite():
            continue
        if not component_roots(glyph, glyf) & replaced:
            continue
        flatten_glyph(font, name)
        frozen += 1
    if frozen:
        logger.info(
            "自有文种基础字母冻结：展平 %d 个复合字（锁住 zhuque 轮廓）", frozen
        )
    return frozen