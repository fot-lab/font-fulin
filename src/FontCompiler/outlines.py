"""阶段二（轮廓）：按批编译 glyf 并注入骨架。

每批都新开惰性 UFO、只加载“本批 + 组件闭包”，用 ufo2ft 的
TTFPreProcessor 处理轮廓后交给 OutlineTTFCompiler 编译，最后把本批
glyf 写回骨架，然后丢弃整批对象。峰值内存只与 batch_size 相关。
"""

from __future__ import annotations

import gc
import logging

import ufoLib2
from ufo2ft.outlineCompiler import OutlineTTFCompiler
from ufo2ft.preProcessor import TTFPreProcessor

from .inventory import build_batch_ufo, chunked, collect_glyphs

_PREPROCESS_KEYS = (
    ("removeOverlaps", "removeOverlaps"),
    ("overlapsBackend", "overlapsBackend"),
    ("flattenComponents", "flattenComponents"),
    ("convertCubics", "convertCubics"),
    ("cubicConversionError", "conversionError"),
    ("allQuadratic", "allQuadratic"),
    ("reverseDirection", "reverseDirection"),
    ("rememberCurveType", "rememberCurveType"),
)


def _preprocess_options(compile_options: dict) -> dict:
    return {
        target: compile_options[source]
        for source, target in _PREPROCESS_KEYS
        if source in compile_options
    }


def _batch_ttf(batch_ufo, compile_options: dict, skip_export_glyphs):
    pre = TTFPreProcessor(
        batch_ufo,
        inplace=False,
        skipExportGlyphs=skip_export_glyphs,
        **_preprocess_options(compile_options),
    )
    glyph_set = pre.process()
    compiler = OutlineTTFCompiler(
        batch_ufo,
        glyphSet=glyph_set,
        glyphOrder=list(batch_ufo.keys()),
        notdefGlyph=compile_options.get("notdefGlyph"),
        autoUseMyMetrics=compile_options.get("autoUseMyMetrics", True),
        dropImpliedOnCurves=compile_options.get("dropImpliedOnCurves", False),
    )
    return compiler.compile()


def compile_outlines_in_batches(
    ufo_path,
    light_ufo,
    glyph_names: list[str],
    skeleton,
    batch_size: int,
    compile_options: dict,
    logger: logging.Logger | None = None,
) -> None:
    """分批把真实 glyf 写回 skeleton（就地修改）。"""
    log = logger or logging.getLogger(__name__)
    glyph_table = skeleton["glyf"]
    glyph_table.ensureDecompiled()
    allowed_names = set(skeleton.getGlyphOrder())
    skip_export_glyphs = compile_options.get("skipExportGlyphs")
    if not skip_export_glyphs:
        skip_export_glyphs = light_ufo.lib.get("public.skipExportGlyphs")

    for index, batch in enumerate(chunked(glyph_names, batch_size), start=1):
        source = ufoLib2.Font.open(ufo_path, lazy=True)
        layer = source.layers.defaultLayer
        glyphs = collect_glyphs(layer, batch)
        batch_ufo = build_batch_ufo(light_ufo, glyphs)
        glyphs.clear()
        del source

        batch_font = _batch_ttf(batch_ufo, compile_options, skip_export_glyphs)
        batch_glyf = batch_font["glyf"]
        batch_glyf.ensureDecompiled()
        filled = 0
        for name in batch:
            if name in allowed_names and name in batch_glyf.glyphs:
                glyph_table.glyphs[name] = batch_glyf.glyphs[name]
                filled += 1

        log.info(
            "batch %d/%d: 注入 %d 个字形",
            index,
            (len(glyph_names) + batch_size - 1) // batch_size,
            filled,
        )

        del batch_font, batch_ufo
        gc.collect()
