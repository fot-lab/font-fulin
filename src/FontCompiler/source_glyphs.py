"""阶段一：Glyphs 源 -> UFO + designspace。

复用 external/fontmake 的 FontProject.build_master_ufos。Glyphs package 的
流式解析由本项目追踪的 glyphsLib patch 提供（patches/ 目录），由 paths.py
在导入上游源码前幂等应用到 external 子模块工作树，不在本项目重复实现。

默认在独立进程执行：glyphsLib 解析与 UFO 物化会同时持有 GSFont 和全部 UFO
对象，是进程峰值的主要来源；放进子进程后该峰值与后续轮廓编译进程隔离，
并单独记录。
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import sys
from pathlib import Path

from .paths import import_font_project

_SRC_DIR = Path(__file__).resolve().parents[1]
_PATHS_SENTINEL = "__FONTC_COMPILER_UFO_PATHS__="
_PEAK_SENTINEL = "__FONTC_COMPILER_PEAK__="


def build_master_ufos(
    glyphs_path: Path,
    designspace_path: Path,
    master_dir: Path,
    instance: str | None = None,
) -> list[Path]:
    """把 Glyphs 源拆成 UFO master 并写出 designspace，返回 UFO 绝对路径列表。

    ``instance`` given a Glyphs instance name (e.g. ``"Regular"``), only the
    master that instance resolves to is returned, so a two-master interpolated
    source can be compiled by the single-master pipeline. The instance must sit
    exactly on a master (all interpolation weights 0/1);真正的插值不在这里做。
    """
    glyphs_path = Path(glyphs_path).resolve()
    designspace_path = Path(designspace_path).resolve()
    master_dir = Path(master_dir).resolve()

    designspace_path.parent.mkdir(parents=True, exist_ok=True)
    master_dir.mkdir(parents=True, exist_ok=True)

    FontProject = import_font_project()
    project = FontProject()
    log = logging.getLogger(__name__)
    # 流式物化对两种源都适用：包逐 `.glyph` 文件、单文件 `.glyphs` 逐字节区间。
    # 遇到不支持的图层结构（brace/bracket/color/smart）由下面的回退处理。
    stream_dir = str(master_dir)
    log.info(
        "流式加载 %s（%s）",
        glyphs_path.name,
        "包结构，逐 .glyph" if glyphs_path.is_dir() else "单文件，逐字节区间",
    )
    try:
        designspace = project.build_master_ufos(
            str(glyphs_path),
            designspace_path=str(designspace_path),
            master_dir=str(master_dir),
            ufo_structure="package",
            generate_GDEF=True,
            save_ufos=True,
            stream_ufo_dir=stream_dir,
        )
    except NotImplementedError as exc:
        # 流式物化不支持 brace/bracket/color 图层与 smart 组件；
        # 遇到这类结构自动回退到全量路径（子进程峰值会更高，但正确）。
        log.warning("流式 UFO 物化不支持该字体（%s），回退到全量路径", exc)
        shutil.rmtree(master_dir / ".streaming", ignore_errors=True)
        designspace = project.build_master_ufos(
            str(glyphs_path),
            designspace_path=str(designspace_path),
            master_dir=str(master_dir),
            ufo_structure="package",
            generate_GDEF=True,
            save_ufos=True,
        )

    resolved: list[tuple[object, Path]] = []
    for source in designspace.sources:
        path = Path(source.path)
        if not path.is_absolute():
            path = (designspace_path.parent / path).resolve()
        if path.suffix != ".ufo":
            path = path.with_suffix(".ufo")
        resolved.append((source, path))

    if instance is not None:
        resolved = _select_instance_master(designspace, resolved, instance, log)
    return [path for _source, path in resolved]


def _select_instance_master(
    designspace, resolved: list[tuple[object, Path]], instance: str, log: logging.Logger
) -> list[tuple[object, Path]]:
    """Pick the master an instance sits on; refuse to fake interpolation."""
    instances = list(getattr(designspace, "instances", []) or [])
    wanted = instance.strip().lower()

    def keys(item) -> tuple[str, ...]:
        # designspace 里 instance.name 带家族前缀（"Gowun Batang Regular"），
        # styleName 才是纯样式名（"Regular"）。
        return tuple(
            str(value).strip().lower()
            for value in (getattr(item, "styleName", None), getattr(item, "name", None))
            if value
        )

    match = next((i for i in instances if wanted in keys(i)), None)
    if match is None:
        names = [i.styleName or i.name for i in instances] or "（designspace 未写出 instances）"
        raise RuntimeError(f"Glyphs 源里没有名为 {instance!r} 的实例，现有：{names}")

    target = dict(match.location or {})
    for source, path in resolved:
        location = {axis: source.location.get(axis) for axis in target}
        if location == target:
            log.info("实例 %s 与 master %s 位置一致，直接采用该 master", instance, path.name)
            return [(source, path)]
    raise RuntimeError(
        f"实例 {instance!r} 位于 {target}，不与任何 master 重合；"
        "插值导出未实现，请在源里直接给出与 master 同位置的实例"
    )


def build_master_ufos_isolated(
    glyphs_path: Path,
    designspace_path: Path,
    master_dir: Path,
    logger: logging.Logger | None = None,
    instance: str | None = None,
) -> tuple[list[Path], float | None]:
    """在独立进程生成 UFO；返回 UFO 路径和该子进程记录的峰值内存（MB）。

    子进程退出后 GSFont 与 UFO 对象全部释放，编译进程的峰值工作集不再
    包含 glyphsLib 解析阶段的临时对象。子进程的日志原样转发到 logger。
    """
    log = logger or logging.getLogger(__name__)
    glyphs_path = Path(glyphs_path).resolve()
    designspace_path = Path(designspace_path).resolve()
    master_dir = Path(master_dir).resolve()

    script = "\n".join(
        [
            "import json, logging, sys",
            "from pathlib import Path",
            f"sys.path.insert(0, {str(_SRC_DIR)!r})",
            "logging.basicConfig(level=logging.INFO, "
            "format='%(asctime)s %(levelname)s %(message)s')",
            "from FontCompiler.source_glyphs import build_master_ufos",
            "from FontCompiler.memory import peak_working_set_mb",
            "paths = build_master_ufos(",
            f"    Path({str(glyphs_path)!r}),",
            f"    Path({str(designspace_path)!r}),",
            f"    Path({str(master_dir)!r}),",
            f"    instance={instance!r},",
            ")",
            f"print({_PATHS_SENTINEL!r} + json.dumps([str(p) for p in paths]))",
            f"print({_PEAK_SENTINEL!r} + str(peak_working_set_mb()))",
        ]
    )

    log.info("Glyphs→UFO 启动独立进程：%s", glyphs_path)
    completed = subprocess.run(
        [sys.executable, "-c", script],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )

    paths: list[Path] | None = None
    child_peak: float | None = None
    for line in (completed.stdout or "").splitlines():
        if line.startswith(_PATHS_SENTINEL):
            paths = [Path(item) for item in json.loads(line[len(_PATHS_SENTINEL) :])]
        elif line.startswith(_PEAK_SENTINEL):
            raw = line[len(_PEAK_SENTINEL) :]
            child_peak = float(raw) if raw != "None" else None
        else:
            log.info("[Glyphs→UFO] %s", line)

    if completed.returncode != 0:
        raise RuntimeError(
            f"Glyphs→UFO 子进程失败（exit {completed.returncode}），见上方日志"
        )
    if paths is None:
        raise RuntimeError("Glyphs→UFO 子进程未返回 UFO 路径")
    return paths, child_peak
