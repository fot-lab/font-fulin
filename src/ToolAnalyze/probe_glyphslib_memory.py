#!/usr/bin/env python3
"""分阶段测量 glyphsLib 解析 / UFO 物化的当前工作集与峰值。

产物与日志只写 tmp/ 与 log/。用法（仓库根下）：
  .venv/Scripts/python.exe src/ToolAnalyze/probe_glyphslib_memory.py
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import gc
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from FontCompiler.paths import ensure_external_on_path  # noqa: E402

ensure_external_on_path()

import glyphsLib  # noqa: E402
import ufoLib2  # noqa: E402


class ProcessMemoryCounters(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def mem() -> tuple[float, float, float, float]:
    counters = ProcessMemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    psapi = ctypes.windll.psapi
    kernel32 = ctypes.windll.kernel32
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ProcessMemoryCounters),
        wintypes.DWORD,
    ]
    if not psapi.GetProcessMemoryInfo(
        kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb
    ):
        raise OSError("GetProcessMemoryInfo failed")
    mb = 1024 * 1024
    return (
        counters.WorkingSetSize / mb,
        counters.PeakWorkingSetSize / mb,
        counters.PagefileUsage / mb,
        counters.PeakPagefileUsage / mb,
    )


_started = time.perf_counter()
_last = _started


def stage(name: str) -> None:
    global _last
    now = time.perf_counter()
    cur, peak, pf, peak_pf = mem()
    print(
        f"{name:<30} step={now - _last:7.1f}s total={now - _started:7.1f}s "
        f"WS={cur:7.0f}MB peakWS={peak:7.0f}MB "
        f"PF={pf:7.0f}MB peakPF={peak_pf:7.0f}MB",
        flush=True,
    )
    _last = now


source = ROOT / "external" / "zhuque" / "src" / "ZhuqueFangsong.glyphspackage"
work = ROOT / "tmp" / "semifang-real" / "probe-work"
stage("baseline")

font = glyphsLib.load(str(source))
stage("after glyphsLib.load")

designspace = glyphsLib.to_designspace(
    font,
    ufo_module=ufoLib2,
    minimal=True,
    generate_GDEF=True,
    store_editor_state=False,
)
stage("after to_designspace")

del font
gc.collect()
stage("after del font + gc")

for index, ds_source in enumerate(designspace.sources):
    ufo = ds_source.font
    if ufo is None:
        continue
    target = work / f"master-{index}.ufo"
    target.mkdir(parents=True, exist_ok=True)
    ufo.save(str(target), overwrite=True, structure="package")
    stage(f"after save master {index}")

del designspace
gc.collect()
stage("after del designspace + gc")
