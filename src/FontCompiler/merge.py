"""把抽取后的成品 TTF 原地追加到另一个 TTF。

与 ``fontTools.merge.Merger`` 不同，这里不复制基底字体：
- 基底以惰性方式打开，原有字形保持原始字节；
- 捐赠者逐个字形追加，重名字形沿用 ``.1``、``.2`` 规则；
- 只更新 ``glyf``、``hmtx``、``vmtx``、``cmap``、``post``、``maxp`` 与 ``head``。

适用于“基底已包含全部中文与布局表、捐赠者只提供少量西文”的场景。
"""

from __future__ import annotations

import copy
import gc
import logging
import os
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import Glyph as _RawGlyph

MAXP_FIELDS = (
    "maxPoints",
    "maxContours",
    "maxCompositePoints",
    "maxCompositeContours",
    "maxComponentElements",
    "maxComponentDepth",
)


def unique_name(name: str, taken: set[str]) -> str:
    """返回不与 ``taken`` 冲突的名字；冲突时追加 ``.1``、``.2``……"""
    if name not in taken:
        return name
    index = 1
    while f"{name}.{index}" in taken:
        index += 1
    return f"{name}.{index}"


def _supports_format(fmt: int, codepoint: int) -> bool:
    if fmt == 0:
        return codepoint <= 0xFF
    if fmt == 4:
        return codepoint <= 0xFFFF
    if fmt == 6:
        return codepoint <= 0xFFFF
    if fmt in (12, 13):
        return True
    return False


def _add_cmap_mapping(font: TTFont, codepoint: int, glyph_name: str) -> bool:
    added = False
    for subtable in font["cmap"].tables:
        mapping = getattr(subtable, "cmap", None)
        if mapping is None or not _supports_format(subtable.format, codepoint):
            continue
        mapping[codepoint] = glyph_name
        added = True
    return added


def _append_glyf(base: TTFont, donor: TTFont, mapping: dict[str, str], logger) -> None:
    base_glyf = base["glyf"]
    donor_glyf = donor["glyf"]
    for index, (old_name, new_name) in enumerate(mapping.items(), start=1):
        raw = getattr(donor_glyf.glyphs[old_name], "data", None)
        glyph = donor_glyf[old_name]
        if glyph.isComposite():
            glyph = copy.deepcopy(glyph)
            for component in glyph.components:
                component.glyphName = mapping[component.glyphName]
            base_glyf.glyphs[new_name] = glyph
        else:
            base_glyf.glyphs[new_name] = _RawGlyph(raw or b"")
        if index % 100 == 0:
            gc.collect()
    logger.info("追加 %d 个字形", len(mapping))


def append_ttf(
    base_path,
    donor_path,
    output_path,
    *,
    drop_tables: tuple[str, ...] = (),
    transform=None,
    logger: logging.Logger | None = None,
) -> Path:
    """把 ``donor_path`` 追加进 ``base_path``，返回输出路径。

    ``transform`` 在全部表更新完成、落盘之前调用，可用于清理布局表、
    写入元数据或做最终校验；抛错则不会写出文件。
    """
    log = logger or logging.getLogger(__name__)
    base_path = Path(base_path).resolve()
    donor_path = Path(donor_path).resolve()
    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    base = TTFont(str(base_path), lazy=True, fontNumber=0)
    donor = TTFont(str(donor_path), lazy=True, fontNumber=0)
    try:
        for tag in drop_tables:
            if tag in donor:
                del donor[tag]

        base_order = list(base.getGlyphOrder())
        taken = set(base_order)
        donor_order = list(donor.getGlyphOrder())
        mapping = {}
        for name in donor_order:
            new_name = unique_name(name, taken)
            taken.add(new_name)
            mapping[name] = new_name

        base.setGlyphOrder([*base_order, *(mapping[name] for name in donor_order)])
        _append_glyf(base, donor, mapping, log)

        base_hmtx = base["hmtx"].metrics
        donor_hmtx = donor["hmtx"].metrics
        for name in donor_order:
            base_hmtx[mapping[name]] = donor_hmtx[name]

        if "vmtx" in base:
            base_vmtx = base["vmtx"].metrics
            if "vmtx" in donor:
                donor_vmtx = donor["vmtx"].metrics
                for name in donor_order:
                    base_vmtx[mapping[name]] = donor_vmtx[name]
            else:
                advance = base["vhea"].advanceHeightMax
                for name in donor_order:
                    base_vmtx[mapping[name]] = (advance, 0)

        donor_cmap = donor.getBestCmap()
        unmapped = [
            cp for cp, name in donor_cmap.items()
            if not _add_cmap_mapping(base, cp, mapping[name])
        ]
        if unmapped:
            raise RuntimeError(
                f"{len(unmapped)} 个码位没有可写入的 cmap 子表；"
                f"首个：U+{unmapped[0]:04X}"
            )

        base_post = base["post"]
        base_post.formatType = 2.0
        base_post.mapping = {}
        base_post.extraNames = []

        if hasattr(base["OS/2"], "recalcUnicodeRanges"):
            base["OS/2"].recalcUnicodeRanges(base)

        base_maxp = base["maxp"]
        donor_maxp = donor["maxp"]
        for field in MAXP_FIELDS:
            if hasattr(donor_maxp, field) and hasattr(base_maxp, field):
                setattr(base_maxp, field, max(getattr(base_maxp, field), getattr(donor_maxp, field)))

        base_head = base["head"]
        donor_head = donor["head"]
        base_head.xMin = min(base_head.xMin, donor_head.xMin)
        base_head.yMin = min(base_head.yMin, donor_head.yMin)
        base_head.xMax = max(base_head.xMax, donor_head.xMax)
        base_head.yMax = max(base_head.yMax, donor_head.yMax)

        base.recalcBBoxes = False
        if transform is not None:
            transform(base)
        tmp_path = output_path.with_name(output_path.name + ".tmp")
        base.save(str(tmp_path), reorderTables=True)
        os.replace(tmp_path, output_path)
        log.info("追加完成：%s（%d 个字形）", output_path, len(base.getGlyphOrder()))
        return output_path
    finally:
        base.close()
        donor.close()
