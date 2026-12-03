# -*- coding: utf-8 -*-
"""Probe: where does the remaining pipeline-mode memory go?

Runs the real Zhuque package through the pipeline loader + builder and
reports RSS and object sizes at each stage.
"""
import ctypes
import os
import sys
import tempfile
from pathlib import Path


class _MemCounters:
    """Minimal stand-in for resource.getrusage on Windows."""

    class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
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

    class _Struct:
        ru_maxrss = 0

    def getrusage(self, _who):
        counters = self._PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(counters)
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        if ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.c_void_p(handle), ctypes.byref(counters), counters.cb
        ):
            self._Struct.ru_maxrss = counters.PeakWorkingSetSize / 1048576.0
        return self._Struct


resource = _MemCounters()
resource.RUSAGE_SELF = 0

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "external" / "glyphsLib" / "Lib"))

from FontCompiler.patch_utils import apply_patches

apply_patches()

PKG = ROOT / "external" / "zhuque" / "src" / "ZhuqueFangsong.glyphspackage"


def rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def deep_size(obj, seen=None):
    """Approximate deep size via sys.getsizeof traversal."""
    import sys as _sys

    seen = set() if seen is None else seen
    if id(obj) in seen:
        return 0
    seen.add(id(obj))
    total = _sys.getsizeof(obj)
    if isinstance(obj, dict):
        for k, v in obj.items():
            total += deep_size(k, seen)
            total += deep_size(v, seen)
    elif isinstance(obj, (list, tuple, set, frozenset)):
        for v in obj:
            total += deep_size(v, seen)
    elif isinstance(obj, str):
        pass
    return total


print("== stage 0: imports", flush=True)
print("peak RSS: %.1f MB" % rss_mb(), flush=True)

from glyphsLib.parser import load_glyphspackage_pipeline

font, glyph_index, meta = load_glyphspackage_pipeline(PKG)
print("== stage 1: pipeline loader done", flush=True)
print("peak RSS: %.1f MB" % rss_mb(), flush=True)
print("glyph_index: %d entries, deep %.1f MB" % (
    len(glyph_index), deep_size(glyph_index) / 1048576), flush=True)
for key, val in meta.items():
    print("  meta[%s]: deep %.2f MB" % (key, deep_size(val) / 1048576), flush=True)
print("GSFont shell: deep %.1f MB, glyphs=%d" % (
    deep_size(font) / 1048576, len(font.glyphs)), flush=True)

import glyphsLib

tmpdir = tempfile.mkdtemp(prefix="pipeline-probe-")
stream_root = os.path.join(tmpdir, ".streaming")
os.makedirs(stream_root, exist_ok=True)

ds = glyphsLib.to_designspace(
    font,
    ufo_module=__import__("ufoLib2"),
    store_editor_state=False,
    minimal=True,
    stream_ufo_dir=stream_root,
    stream_glyph_index=glyph_index,
    stream_glyph_meta=meta,
)
print("== stage 2: to_designspace (full conversion) done", flush=True)
print("peak RSS: %.1f MB" % rss_mb(), flush=True)

done_anchors = getattr(ds, "_glyphsLib_stream_done_anchors", None)
if done_anchors is not None:
    print("done_anchors: %d glyphs, deep %.1f MB" % (
        len(done_anchors), deep_size(done_anchors) / 1048576), flush=True)
else:
    # try to find it on the builder via a fresh builder inspection
    print("done_anchors not attached to designspace", flush=True)
print("font after conversion: glyphs=%d" % len(font.glyphs), flush=True)
print("font deep size now: %.1f MB" % (deep_size(font) / 1048576), flush=True)
