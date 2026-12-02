"""字形清单与分批数据构建。

核心：每次只按名字读取需要的那一批字形（含组件闭包），读完立刻把
ufoLib2 的惰性缓存置回未加载状态，保证内存只与“批大小”相关，而不与
整层字形数量相关。
"""

from __future__ import annotations

import copy
from collections.abc import Iterable, Iterator

import ufoLib2
from ufoLib2.objects.layer import _GLYPH_NOT_LOADED


def list_glyph_names(ufo_path) -> list[str]:
    """按 UFO 中的字形顺序返回全部字形名（不触发字形加载）。"""
    font = ufoLib2.Font.open(ufo_path, lazy=True)
    names = list(font.layers.defaultLayer.keys())
    del font
    return names


def evict(layer, name: str) -> None:
    """把某个字形从惰性缓存中卸载，键保留以便后续按名重读。"""
    layer._glyphs[name] = _GLYPH_NOT_LOADED


def read_glyph(layer, name: str, consume: bool = True):
    """按名读取一个字形；consume=True 时读完立即卸载缓存。"""
    glyph = layer[name]
    if consume:
        evict(layer, name)
    return glyph


def collect_glyphs(layer, names: Iterable[str]) -> dict:
    """读取给定字形及其组件闭包，返回 name -> Glyph（已脱离源 UFO）。

    读取过程中的源字形会被立即卸载，峰值只与“闭包大小”相关。
    """
    result: dict = {}
    pending = list(names)
    while pending:
        name = pending.pop()
        if name in result:
            continue
        glyph = layer[name]
        result[name] = glyph.copy()
        for component in glyph.components:
            base = component.baseGlyph
            if base and base not in result:
                pending.append(base)
        evict(layer, name)
    return result


def chunked(items: list, size: int) -> Iterator[list]:
    """把列表按固定大小切块。"""
    if size <= 0:
        raise ValueError("batch_size 必须大于 0")
    for start in range(0, len(items), size):
        yield items[start : start + size]


def build_batch_ufo(light_ufo, glyphs: dict) -> ufoLib2.Font:
    """用一批字形构造一个自包含的小 UFO（仅含轮廓编译所需信息）。"""
    batch = ufoLib2.Font()
    batch.info = copy.deepcopy(light_ufo.info)
    batch.lib = dict(light_ufo.lib)
    for glyph in glyphs.values():
        batch.addGlyph(glyph)
    return batch
