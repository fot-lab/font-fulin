"""编译流水线：源（Glyphs / UFO）-> 骨架 -> 分批轮廓 -> 合并输出。

约束：原子性（写临时文件后 os.replace）、幂等（阶段产物已存在则复用）、
状态记录集中在该模块。
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

from ufo2ft.postProcessor import PostProcessor

from .memory import peak_working_set_mb
from .outlines import compile_outlines_in_batches
from .skeleton import build_light_ufo, compile_skeleton, glyph_set_of
from .source_glyphs import build_master_ufos_isolated

DEFAULT_COMPILE_OPTIONS = {
    "removeOverlaps": True,
    "overlapsBackend": None,
    "convertCubics": True,
    "allQuadratic": True,
    "cubicConversionError": None,
    "reverseDirection": True,
    "flattenComponents": False,
    "autoUseMyMetrics": True,
    "dropImpliedOnCurves": False,
    "useProductionNames": None,
    "notdefGlyph": None,
}


def _read_manifest(path: Path, source: Path, instance: str | None = None) -> list[Path] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if data.get("source") != str(source):
        return None
    if data.get("instance") != instance:
        return None
    try:
        mtime = float(data["source_mtime"])
    except (KeyError, TypeError, ValueError):
        return None
    if abs(mtime - source.stat().st_mtime) > 1:
        return None
    paths = [Path(item) for item in data.get("ufos", [])]
    if not paths or not all(p.is_dir() for p in paths):
        return None
    return paths


def _write_manifest(
    path: Path, ufo_paths: list[Path], source: Path, instance: str | None = None
) -> None:
    payload = {
        "source": str(source),
        "source_mtime": source.stat().st_mtime,
        "instance": instance,
        "ufos": [str(p) for p in ufo_paths],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _prepare_masters(
    glyphs_path: Path, work_dir: Path, logger: logging.Logger, instance: str | None = None
) -> list[Path]:
    manifest = work_dir / "masters.json"
    cached = _read_manifest(manifest, glyphs_path, instance)
    if cached is not None:
        logger.info("复用已生成的 UFO：%s", ", ".join(p.name for p in cached))
        return cached

    designspace_path = work_dir / f"{glyphs_path.stem}.designspace"
    ufo_paths, child_peak_mb = build_master_ufos_isolated(
        glyphs_path,
        designspace_path=designspace_path,
        master_dir=work_dir / "masters",
        logger=logger,
        instance=instance,
    )
    if child_peak_mb is not None:
        logger.info(
            "Glyphs→UFO 独立进程峰值内存约 %.0f MB（不进入编译进程峰值）",
            child_peak_mb,
        )
    _write_manifest(manifest, ufo_paths, glyphs_path, instance)
    return ufo_paths


def _log_stage_peak(log: logging.Logger, stage: str, started: float) -> None:
    """记录到当前阶段为止的进程峰值工作集（峰值是累计高水位，跳变处即内存来源）。"""
    elapsed = time.perf_counter() - started
    peak_mb = peak_working_set_mb()
    if peak_mb is None:
        log.info("%s 完成（%.1f 秒）", stage, elapsed)
    else:
        log.info(
            "%s 完成（%.1f 秒，进程峰值内存约 %.0f MB）", stage, elapsed, peak_mb
        )


def _sync_horizontal_metrics(skeleton) -> None:
    """按最终轮廓重算 hmtx 左侧边距与 hhea 侧边距统计。

    骨架阶段用空轮廓生成 hmtx/hhea，之后只把 glyf 回填进骨架，
    侧边距（lsb/minLeftSideBearing/minRightSideBearing/xMaxExtent）
    仍停留在空字形的值。这里按 ufo2ft OutlineTTFCompiler 的公式重算。
    """
    glyf = skeleton["glyf"]
    hmtx = skeleton["hmtx"]
    hhea = skeleton["hhea"]
    first_side_bearings: list[int] = []
    second_side_bearings: list[int] = []
    extents: list[int] = []
    for name in skeleton.getGlyphOrder():
        advance, _ = hmtx[name]
        glyph = glyf[name]
        if glyph.numberOfContours == 0:
            lsb = 0
        else:
            if glyph.xMin is None:
                glyph.recalcBounds(glyf)
            lsb = glyph.xMin
            bounds_advance = glyph.xMax - glyph.xMin
            first_side_bearings.append(lsb)
            second_side_bearings.append(advance - lsb - bounds_advance)
            extents.append(lsb + bounds_advance)
        hmtx[name] = (advance, lsb)

    if first_side_bearings:
        hhea.minLeftSideBearing = min(first_side_bearings)
        hhea.minRightSideBearing = min(second_side_bearings)
        hhea.xMaxExtent = max(extents)
    else:
        hhea.minLeftSideBearing = hhea.minRightSideBearing = hhea.xMaxExtent = 0


def compile_glyphs_to_ttf(
    glyphs_path,
    output_path,
    work_dir=None,
    batch_size: int = 500,
    compile_options: dict | None = None,
    logger: logging.Logger | None = None,
    instance: str | None = None,
) -> Path:
    """把 Glyphs 源编译为单 master TTF，返回输出路径。

    ``instance`` 指定 Glyphs 实例名（如 ``"Regular"``）：多 master 源里取该实例
    所在的那个 master 编译；实例不落在 master 上（需要插值）直接报错。
    """
    log = logger or logging.getLogger(__name__)
    glyphs_path = Path(glyphs_path).resolve()
    output_path = Path(output_path).resolve()
    work_dir = Path(work_dir).resolve() if work_dir else output_path.parent / "work"

    started = time.perf_counter()
    work_dir.mkdir(parents=True, exist_ok=True)

    stage_started = time.perf_counter()
    ufo_paths = _prepare_masters(glyphs_path, work_dir, log, instance=instance)
    _log_stage_peak(log, "Glyphs→UFO 阶段", stage_started)
    if len(ufo_paths) != 1:
        raise ValueError(
            f"本工具当前只处理单 master，实际 {len(ufo_paths)} 个：{ufo_paths}"
            "（多 master 源请用 instance= 指定实例）"
        )

    return _compile_ufo_to_ttf(
        ufo_paths[0],
        output_path,
        batch_size,
        dict(compile_options or {}),
        log,
        started,
    )


def compile_ufo_to_ttf(
    ufo_path,
    output_path,
    work_dir=None,
    batch_size: int = 500,
    compile_options: dict | None = None,
    logger: logging.Logger | None = None,
) -> Path:
    """把 UFO 源直接编译为 TTF，返回输出路径（跳过 Glyphs→UFO 阶段）。

    UFO 没有实例概念，一个 UFO 就是一个 master；多 master 源请先用
    designspace + 实例化工具落成单 master UFO。``work_dir`` 仅用于统一签名，
    UFO 源不再产生中间 UFO，因此不会写入任何文件。
    """
    log = logger or logging.getLogger(__name__)
    ufo_path = Path(ufo_path).resolve()
    if not ufo_path.exists():
        raise FileNotFoundError(f"UFO source not found: {ufo_path}")
    return _compile_ufo_to_ttf(
        ufo_path,
        Path(output_path).resolve(),
        batch_size,
        dict(compile_options or {}),
        log,
        time.perf_counter(),
    )


def _compile_ufo_to_ttf(
    ufo_path: Path,
    output_path: Path,
    batch_size: int,
    compile_options: dict,
    log: logging.Logger,
    started: float,
) -> Path:
    """单 master UFO -> 骨架 -> 分批轮廓 -> PostProcessor，落盘输出 TTF。"""
    options = dict(DEFAULT_COMPILE_OPTIONS)
    options.update(compile_options or {})

    log.info("构造轻量 UFO（空轮廓）")
    stage_started = time.perf_counter()
    light_ufo = build_light_ufo(ufo_path)
    _log_stage_peak(log, "构造轻量 UFO", stage_started)

    log.info("编译字体骨架（%d 个字形）", len(light_ufo))
    stage_started = time.perf_counter()
    skeleton = compile_skeleton(light_ufo, options)
    _log_stage_peak(log, "编译字体骨架", stage_started)
    skeleton_order = set(skeleton.getGlyphOrder())
    glyph_names = [name for name in light_ufo.keys() if name in skeleton_order]
    log.info("骨架完成，开始分批编译轮廓，batch_size=%d", batch_size)

    stage_started = time.perf_counter()
    compile_outlines_in_batches(
        ufo_path,
        light_ufo,
        glyph_names,
        skeleton,
        batch_size,
        options,
        logger=log,
    )
    _log_stage_peak(log, "分批轮廓编译", stage_started)

    stage_started = time.perf_counter()
    skeleton["maxp"].recalc(skeleton)
    log.info("同步水平度量（按最终轮廓重算 lsb）")
    _sync_horizontal_metrics(skeleton)
    final = PostProcessor(
        skeleton, light_ufo, glyphSet=glyph_set_of(light_ufo)
    ).process(useProductionNames=options.get("useProductionNames"))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = output_path.with_name(output_path.name + ".tmp")
    final.save(str(tmp_path), reorderTables=True)
    os.replace(tmp_path, output_path)
    _log_stage_peak(log, "收尾保存", stage_started)

    elapsed = time.perf_counter() - started
    peak_mb = peak_working_set_mb()
    if peak_mb is None:
        log.info("完成：%s（%.1f 秒）", output_path, elapsed)
    else:
        log.info("完成：%s（%.1f 秒，峰值内存约 %.0f MB）", output_path, elapsed, peak_mb)
    return output_path
