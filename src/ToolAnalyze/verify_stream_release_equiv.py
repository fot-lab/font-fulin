# -*- coding: utf-8 -*-
"""验证流式(含逐字形 GS 释放)与非流式 UFO 产物逐文件字节一致。

用法（仓库根下）：
  .venv/Scripts/python.exe src/ToolAnalyze/verify_stream_release_equiv.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "external/glyphsLib/Lib"))
sys.path.insert(0, str(ROOT / "src"))

import shutil

import ufoLib2
from glyphsLib import to_designspace

PKG = ROOT / "tmp/semifang-real/mini-package"
OUT_A = ROOT / "tmp/semifang-real/equiv-nostream"
OUT_B = ROOT / "tmp/semifang-real/equiv-stream"
STREAM = ROOT / "tmp/semifang-real/equiv-stream-stage"

for d in (OUT_A, OUT_B, STREAM):
    shutil.rmtree(d, ignore_errors=True)

import glyphsLib
font = glyphsLib.load(str(PKG))
print("glyphs:", len(font.glyphs))

ds_a = to_designspace(
    font, ufo_module=ufoLib2, minimal=True, generate_GDEF=True,
    store_editor_state=False,
)
src_a = ds_a.sources[0]
src_a.font.save(OUT_A)

ds_b = to_designspace(
    font, ufo_module=ufoLib2, minimal=True, generate_GDEF=True,
    store_editor_state=False, stream_ufo_dir=str(STREAM),
)
src_b = ds_b.sources[0]
staged = getattr(ds_b, "_glyphsLib_streamed_dirs", {}).get(id(src_b.font))
print("staged glyphs dir:", staged)

# 流式产物直接来自 staged 目录；非流式来自保存的 UFO
import os
dir_a = Path(OUT_A) / "glyphs"
dir_b = Path(staged)
files_a = {p.name: p for p in dir_a.glob("*.glif")}
files_b = {p.name: p for p in dir_b.glob("*.glif")}
print("glif count:", len(files_a), len(files_b))
assert set(files_a) == set(files_b), (
    f"missing: {set(files_a) ^ set(files_b)}"
)
mismatch = []
for name in sorted(files_a):
    if files_a[name].read_bytes() != files_b[name].read_bytes():
        mismatch.append(name)
print("byte-identical:", not mismatch, "mismatches:", mismatch[:5])

# contents.plist 字形集合一致
from fontTools.ufoLib.glifLib import GlyphSet
names_a = set(GlyphSet(str(dir_a)).contents.keys())
names_b = set(GlyphSet(str(dir_b)).contents.keys())
print("contents equal:", names_a == names_b)
ok = not mismatch and names_a == names_b
print("RESULT:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
