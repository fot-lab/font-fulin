#!/usr/bin/env python3
"""流式加载 Glyphs 3 package 的原型：验证等价性并测量峰值内存。

产物与日志只写 tmp/ 与 log/。
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import gc
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from FontCompiler.paths import ensure_external_on_path  # noqa: E402

ensure_external_on_path()

import glyphsLib  # noqa: E402
import openstep_plist  # noqa: E402
import ufoLib2  # noqa: E402
from glyphsLib.classes import GSFont, GSGlyph  # noqa: E402
from glyphsLib.parser import Parser  # noqa: E402


_GLYPHNAME_RE = re.compile(r'(?m)^\s*glyphname\s*=\s*(?:"([^"]*)"|([^\s;]+))\s*;')


def load_glyphspackage_streaming(package_dir):
    """边读边转成 GSGlyph，避免把 13,922 个中间 dict 全部驻留。"""
    package = Path(package_dir)
    infofile = package / "fontinfo.plist"
    orderfile = package / "order.plist"
    uistatefile = package / "UIState.plist"

    glyphorder = []
    if orderfile.exists():
        with open(orderfile, "r", encoding="utf-8") as fh:
            glyphorder = openstep_plist.load(fh)

    with open(infofile, "r", encoding="utf-8") as fh:
        data = openstep_plist.load(fh, use_numbers=True)

    if uistatefile.exists():
        with open(uistatefile, "r", encoding="utf-8") as fh:
            uistate = openstep_plist.load(fh, use_numbers=True)
            if "displayStrings" in uistate and "DisplayStrings" not in uistate:
                uistate["DisplayStrings"] = uistate.pop("displayStrings")
            data.update(uistate)

    glyphs_data = data.pop("glyphs", [])
    del glyphs_data

    font = GSFont()
    parser = Parser(current_type=font.__class__)
    parser.parse_into_object(font, data)
    del data

    order_index = {name: i for i, name in enumerate(glyphorder)}
    glyph_files = sorted(
        (package / "glyphs").glob("*.glyph"),
        key=lambda p: (
            order_index.get(_read_glyphname(p), len(order_index)),
            _read_glyphname(p),
        ),
    )

    for path in glyph_files:
        with open(path, "r", encoding="utf-8") as fh:
            glyph_dict = openstep_plist.load(fh, use_numbers=True)
        glyph = parser._parse(glyph_dict, GSGlyph)
        font.glyphs.append(glyph)
        del glyph_dict

    return font


def _read_glyphname(path: Path) -> str:
    with open(path, "r", encoding="utf-8") as fh:
        head = fh.read(1024)
    match = _GLYPHNAME_RE.search(head)
    if match is None:
        with open(path, "r", encoding="utf-8") as fh:
            match = _GLYPHNAME_RE.search(fh.read())
    if match is None:
        return path.stem
    return match.group(1) if match.group(1) is not None else match.group(2)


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


def mem() -> tuple[float, float]:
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
    psapi.GetProcessMemoryInfo(
        kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb
    )
    mb = 1024 * 1024
    return counters.WorkingSetSize / mb, counters.PeakWorkingSetSize / mb


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "small"
    if mode == "small":
        source = ROOT / "external" / "zhuque" / "src" / "ZhuqueFangsong.glyphspackage"
        mini = ROOT / "tmp" / "semifang-real" / "mini-package"
        (mini / "glyphs").mkdir(parents=True, exist_ok=True)
        (mini / "fontinfo.plist").write_bytes((source / "fontinfo.plist").read_bytes())
        (mini / "order.plist").write_bytes((source / "order.plist").read_bytes())
        for name in ("A_.glyph", "A_acute.glyph", "A_breve.glyph"):
            (mini / "glyphs" / name).write_bytes(
                (source / "glyphs" / name).read_bytes()
            )

        a = glyphsLib.load(str(mini))
        b = load_glyphspackage_streaming(mini)
        da, db = glyphsLib.dumps(a), glyphsLib.dumps(b)
        print("small dump equal:", da == db, "len", len(da), len(db))
        if da != db:
            for i, (x, y) in enumerate(zip(da, db)):
                if x != y:
                    print("first diff at", i, repr(da[i - 40 : i + 80]), repr(db[i - 40 : i + 80]))
                    break
        print("glyphs:", len(a.glyphs), len(b.glyphs))
        return

    source = ROOT / "external" / "zhuque" / "src" / "ZhuqueFangsong.glyphspackage"
    started = time.perf_counter()
    print("baseline WS/peak:", mem(), flush=True)
    font = load_glyphspackage_streaming(source)
    print(
        f"streaming load: {time.perf_counter() - started:.1f}s "
        f"WS/peak={mem()} glyphs={len(font.glyphs)}",
        flush=True,
    )
    if mode == "full_ds":
        designspace = glyphsLib.to_designspace(
            font,
            ufo_module=ufoLib2,
            minimal=True,
            generate_GDEF=True,
            store_editor_state=False,
        )
        print(
            f"after to_designspace: {time.perf_counter() - started:.1f}s "
            f"WS/peak={mem()}",
            flush=True,
        )
        del font
        gc.collect()
        print(f"after del font+gc WS/peak={mem()}", flush=True)
        del designspace
        gc.collect()
        print(f"after del ds+gc WS/peak={mem()}", flush=True)
        return
    del font
    gc.collect()
    print("after gc WS/peak:", mem(), flush=True)


if __name__ == "__main__":
    main()
