"""阶段二（骨架）：构造“全字形但空轮廓”的轻量 UFO 并编译出字体骨架。

骨架负责所有与单个字形轮廓无关、但需要看到全部字形的信息：
字形顺序、hmtx、cmap、name、OS/2、post、GSUB/GPOS 特性、kerning 等。
轮廓留给后续按批注入，避免一次性处理 1.39 万字形。
"""

from __future__ import annotations

import copy

import ufo2ft
import ufoLib2
from ufoLib2.objects import Glyph

from .inventory import evict


def _make_light_glyph(src_glyph, name: str) -> ufoLib2.Glyph:
    glyph = Glyph(name)
    glyph.width = src_glyph.width
    glyph.height = src_glyph.height
    glyph.unicodes = list(src_glyph.unicodes)
    glyph.anchors = copy.deepcopy(list(src_glyph.anchors))
    return glyph


def build_light_ufo(ufo_path) -> ufoLib2.Font:
    """读取宽度/码位/锚点等轻量信息，构造空轮廓 UFO，并边读边卸载源缓存。"""
    src = ufoLib2.Font.open(ufo_path, lazy=True)
    src_layer = src.layers.defaultLayer
    names = list(src_layer.keys())

    light = ufoLib2.Font()
    light.info = copy.deepcopy(src.info)
    light.lib = copy.deepcopy(src.lib)
    light.groups = copy.deepcopy(src.groups)
    light.kerning = copy.deepcopy(src.kerning)
    light.features.text = src.features.text

    for name in names:
        glyph = src_layer[name]
        light.addGlyph(_make_light_glyph(glyph, name))
        evict(src_layer, name)

    return light


def compile_skeleton(light_ufo: ufoLib2.Font, compile_options: dict):
    """编译骨架字体（返回 TTFont，glyf 中均为空字形）。"""
    options = dict(compile_options)
    options["removeOverlaps"] = False
    options["convertCubics"] = False
    options["flattenComponents"] = False
    options["useProductionNames"] = False
    return ufo2ft.compileTTF(light_ufo, **options)


def glyph_set_of(light_ufo: ufoLib2.Font) -> dict:
    """返回 name -> Glyph 的映射，供最终 production name 重命名使用。"""
    return {name: light_ufo[name] for name in light_ufo.keys()}
