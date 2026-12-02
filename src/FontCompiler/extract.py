"""成品 TTF 的通用抽取：按码位/字形名生成独立子集 TTF。

内存策略：
- 源字体以 ``lazy=True`` 打开，``glyf`` 每个字形只在需要时展开。
- 每处理完一批字形，就把源表中该字形恢复为原始字节，释放解析后的坐标数组。
- 目标字体只保留抽取所需表，峰值与 ``batch_size`` 相关，不随源字体规模线性增长。

只做“抽取”，不做轮廓编译；需要源码编译的场景仍走 ``pipeline.compile_glyphs_to_ttf``。
"""

from __future__ import annotations

import copy
import gc
import logging
import os
from collections.abc import Iterable
from pathlib import Path

from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables._g_l_y_f import Glyph as _RawGlyph
from fontTools.ttLib.scaleUpem import scale_upem

DEFAULT_COPY_TABLES = ("head", "hhea", "maxp", "OS/2", "name", "post", "cmap", "hmtx")
ALWAYS_REBUILT_TABLES = ("glyf", "loca", "GlyphOrder")
ALWAYS_DROPPED_TABLES = ("DSIG",)


def _chunked(items: list[str], size: int) -> Iterable[list[str]]:
    if size <= 0:
        raise ValueError("batch_size 必须大于 0")
    for start in range(0, len(items), size):
        yield items[start : start + size]


def _restore_raw(glyf_table, name: str, raw: bytes | None) -> None:
    if raw is None:
        return
    glyf_table.glyphs[name] = _RawGlyph(raw)


def _read_components(glyf_table, name: str) -> list[str]:
    """读取一个字形的组件名；读完后把源字形恢复为原始字节。"""
    raw = getattr(glyf_table.glyphs[name], "data", None)
    glyph = glyf_table[name]
    components = [item.glyphName for item in glyph.components] if glyph.isComposite() else []
    _restore_raw(glyf_table, name, raw)
    return components


def _component_closure(glyf_table, names: Iterable[str]) -> list[str]:
    selected: list[str] = []
    seen: set[str] = set()
    pending = list(names)
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        selected.append(name)
        pending.extend(_read_components(glyf_table, name))
    return selected


def _filter_cmap(source_cmap, wanted: dict[int, str]):
    table = copy.deepcopy(source_cmap)
    kept = []
    for subtable in table.tables:
        mapping = getattr(subtable, "cmap", None)
        if mapping is None:
            kept.append(subtable)
            continue
        subtable.cmap = {
            cp: name for cp, name in mapping.items() if wanted.get(cp) == name
        }
        if subtable.cmap:
            kept.append(subtable)
    if not kept:
        raise ValueError("抽取后 cmap 为空")
    table.tables = kept
    return table


def _build_post(source_post):
    """保留 post 头部信息，重建 2.0 名称索引，避免残留源字体的 stringData。"""
    post = copy.deepcopy(source_post)
    post.formatType = 2.0
    post.mapping = {}
    post.extraNames = []
    return post


def _build_hmtx(source, order: list[str]):
    hmtx = newTable("hmtx")
    hmtx.metrics = {name: source["hmtx"][name] for name in order}
    return hmtx


def _build_vmtx(source, order: list[str], vertical_advance: int | None):
    advance = vertical_advance
    if source is not None and "vmtx" in source:
        metrics = {name: source["vmtx"][name] for name in order}
    else:
        if advance is None:
            return None
        metrics = {name: (advance, 0) for name in order}
    vmtx = newTable("vmtx")
    vmtx.metrics = metrics
    return vmtx


def _resolve_selection(
    source,
    unicodes: Iterable[int] | None,
    glyph_names: Iterable[str] | None,
    exclude_unicodes: Iterable[int] | None,
    keep_all_glyphs: bool,
    logger: logging.Logger,
) -> tuple[list[str], dict[int, str]]:
    cmap = dict(source.getBestCmap() or {})
    excluded = set(exclude_unicodes or ())
    source_order = list(source.getGlyphOrder())

    if unicodes is None:
        wanted_codes = {cp for cp in cmap if cp not in excluded}
    else:
        wanted_codes = {int(cp) for cp in unicodes if int(cp) not in excluded}

    wanted = {cp: cmap[cp] for cp in wanted_codes if cp in cmap}
    if keep_all_glyphs:
        names = source_order
    else:
        roots = set(wanted.values())
        roots.update(glyph_names or ())
        if not roots:
            raise ValueError("没有选中任何字形")
        names = _component_closure(source["glyf"], roots)
        ordered = [name for name in source_order if name in set(names)]
        missing = sorted(set(names) - set(ordered))
        if missing:
            raise ValueError(f"抽取闭包包含源字体中不存在的字形：{missing[:5]}")
        names = ordered

    if ".notdef" in source_order and ".notdef" not in names:
        names.insert(0, ".notdef")
    logger.info(
        "选中 %d 个码位、%d 个字形（源字体 %d 个字形）",
        len(wanted),
        len(names),
        len(source_order),
    )
    return names, wanted


def extract_ttf(
    source_path,
    output_path,
    *,
    unicodes: Iterable[int] | None = None,
    glyph_names: Iterable[str] | None = None,
    exclude_unicodes: Iterable[int] | None = None,
    keep_all_glyphs: bool = False,
    copy_tables: Iterable[str] = (),
    drop_tables: Iterable[str] = (),
    upem: int | None = None,
    vertical_template=None,
    vertical_advance: int | None = None,
    batch_size: int = 500,
    logger: logging.Logger | None = None,
) -> Path:
    """从成品 TTF 抽取子集，返回输出路径。

    ``unicodes`` 为空且 ``keep_all_glyphs`` 为真时抽取整字体（只过滤 cmap）。
    ``copy_tables`` 用于额外保留布局表等；``drop_tables`` 优先生效。
    """
    log = logger or logging.getLogger(__name__)
    source_path = Path(source_path).resolve()
    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    source = TTFont(str(source_path), lazy=True, fontNumber=0)
    template = None
    try:
        names, wanted = _resolve_selection(
            source, unicodes, glyph_names, exclude_unicodes, keep_all_glyphs, log
        )
        dropped = set(drop_tables) | set(ALWAYS_DROPPED_TABLES)
        copied = [tag for tag in (*DEFAULT_COPY_TABLES, *copy_tables)
                  if tag in source and tag not in dropped and tag not in ALWAYS_REBUILT_TABLES]

        out = TTFont()
        out.setGlyphOrder(names)
        out.recalcBBoxes = False
        for tag in copied:
            if tag == "cmap":
                out[tag] = _filter_cmap(source[tag], wanted)
            elif tag == "post":
                out[tag] = _build_post(source[tag])
            else:
                out[tag] = copy.deepcopy(source[tag])

        out["hmtx"] = _build_hmtx(source, names)

        if "vhea" in source and "vhea" not in dropped:
            out["vhea"] = copy.deepcopy(source["vhea"])
            vmtx = _build_vmtx(source, names, vertical_advance)
            if vmtx is not None:
                out["vmtx"] = vmtx
        elif vertical_template is not None:
            template = TTFont(str(Path(vertical_template).resolve()), lazy=True)
            out["vhea"] = copy.deepcopy(template["vhea"])
            advance = vertical_advance or template["vhea"].advanceHeightMax
            vmtx = _build_vmtx(None, names, advance)
            if vmtx is not None:
                out["vmtx"] = vmtx

        out["loca"] = newTable("loca")
        out["glyf"] = newTable("glyf")
        out["glyf"].glyphOrder = names
        out["glyf"].glyphs = {}

        source_glyf = source["glyf"]
        for index, batch in enumerate(_chunked(names, batch_size), start=1):
            for name in batch:
                raw = getattr(source_glyf.glyphs[name], "data", None)
                glyph = source_glyf[name]
                if glyph.isComposite():
                    out["glyf"].glyphs[name] = copy.deepcopy(glyph)
                else:
                    out["glyf"].glyphs[name] = _RawGlyph(raw or b"")
                _restore_raw(source_glyf, name, raw)
            log.debug("抽取批次 %d：%d 个字形", index, len(batch))
            gc.collect()

        scaled = upem is not None and upem != out["head"].unitsPerEm
        if scaled:
            scale_upem(out, upem)

        if not keep_all_glyphs or scaled:
            out.recalcBBoxes = True
            out["maxp"].recalc(out)
        tmp_path = output_path.with_name(output_path.name + ".tmp")
        out.save(str(tmp_path), reorderTables=True)
        out.close()
        os.replace(tmp_path, output_path)
        log.info("抽取完成：%s（%d 个字形）", output_path, len(names))
        return output_path
    finally:
        source.close()
        if template is not None:
            template.close()
