# -*- coding: utf-8 -*-
"""Probe: stepwise memory attribution in pipeline mode (no tracemalloc)."""
import ctypes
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


def rss_mb():
    pmc = _PMC()
    pmc.cb = ctypes.sizeof(pmc)
    h = ctypes.windll.kernel32.GetCurrentProcess()
    ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.c_void_p(h), ctypes.byref(pmc), pmc.cb
    )
    return pmc.PeakWorkingSetSize / 1048576.0


def deep_size(obj, seen=None):
    seen = set() if seen is None else seen
    if id(obj) in seen:
        return 0
    seen.add(id(obj))
    total = sys.getsizeof(obj)
    if isinstance(obj, dict):
        for k, v in list(obj.items()):
            total += deep_size(k, seen) + deep_size(v, seen)
    elif isinstance(obj, (list, tuple, set, frozenset)):
        for v in obj:
            total += deep_size(v, seen)
    return total


def report(label, **objs):
    print("== %s | peak RSS %.1f MB" % (label, rss_mb()))
    for name, obj in objs.items():
        n = len(obj) if hasattr(obj, "__len__") else "-"
        print("   %s: %s items, deep %.1f MB" % (name, n, deep_size(obj) / 1048576))


from glyphsLib.parser import load_glyphspackage_pipeline

font, glyph_index, meta = load_glyphspackage_pipeline(PKG)
report(
    "loader",
    glyph_index=glyph_index,
    meta=meta,
    font=font,
)

tmp = tempfile.mkdtemp(prefix="pipeline-probe2-")
stream_root = os.path.join(tmp, ".streaming")
os.makedirs(stream_root)

from glyphsLib.builder.builders import UFOBuilder
import ufoLib2

b = UFOBuilder(
    font,
    ufoLib2,
    minimal=True,
    stream_ufo_dir=stream_root,
    stream_glyph_index=glyph_index,
    stream_glyph_meta=meta,
)
done = getattr(b, "_stream_done_anchors", {})
lazy = None
for attr in ("_stream_glyphs", "_glyphs", "_font"):
    pass
report(
    "after propagate (builder init)",
    done_anchors=done,
    meta=meta,
    font=font,
)
# lazy cache lives on the _LazyGlyphsMap instance created during propagate
lc = getattr(font, "_glyphs", None)
if lc is not None:
    report("lazy cache check", font_glyphs=lc)

ds = b.designspace
report(
    "after conversion",
    done_anchors=done,
    font=font,
    designspace=ds,
)
for master in ds.sources:
    f = master.font
    report("  master %s ufoLib2 font" % master.name, ufo_font=f)
print("font glyphs after conv:", len(font.glyphs))
