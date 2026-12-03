# -*- coding: utf-8 -*-
"""Probe: is propagate's high RSS live data or allocator fragmentation?"""
import ctypes
import gc
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "external" / "glyphsLib" / "Lib"))

from FontCompiler.patch_utils import apply_patches

apply_patches()

PKG = ROOT / "external" / "zhuque" / "src" / "ZhuqueFangsong.glyphspackage"


class _PMC(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong),
        ("PageFaultCount", ctypes.c_ulong),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def ws():
    pmc = _PMC()
    pmc.cb = ctypes.sizeof(pmc)
    h = ctypes.windll.kernel32.GetCurrentProcess()
    ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.c_void_p(h), ctypes.byref(pmc), pmc.cb
    )
    return pmc.WorkingSetSize / 1048576.0, pmc.PeakWorkingSetSize / 1048576.0


from glyphsLib.parser import load_glyphspackage_pipeline
from glyphsLib.builder.builders import UFOBuilder
import ufoLib2

CACHE = int(sys.argv[1]) if len(sys.argv) > 1 else 2048

font, glyph_index, meta = load_glyphspackage_pipeline(PKG)
tmp = tempfile.mkdtemp(prefix="probe3-")
stream_root = os.path.join(tmp, ".streaming")
os.makedirs(stream_root)

b = UFOBuilder(
    font,
    ufoLib2,
    minimal=True,
    stream_ufo_dir=stream_root,
    stream_glyph_index=glyph_index,
    stream_glyph_meta=meta,
)
done = b._stream_done_anchors
cur, peak = ws()
print("after propagate (cache=%d): current %.1f MB, peak %.1f MB" % (CACHE, cur, peak))

ds = b.designspace
cur, peak = ws()
print("after conversion: current %.1f MB, peak %.1f MB" % (cur, peak))
