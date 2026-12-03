# -*- coding: utf-8 -*-
"""验证 pipeline(无全树)与非流式 UFO 产物逐文件字节一致。

用法（仓库根下）：
  .venv/Scripts/python.exe src/ToolAnalyze/verify_pipeline_equiv.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "external/glyphsLib/Lib"))
sys.path.insert(0, str(ROOT / "src"))

import shutil

import ufoLib2
from glyphsLib import to_designspace
from glyphsLib.parser import load_glyphspackage_pipeline

PKG = ROOT / "tmp/semifang-real/mini-package"
OUT_A = ROOT / "tmp/semifang-real/equiv-nostream"
STREAM = ROOT / "tmp/semifang-real/equiv-pipeline-stage"

for d in (OUT_A, STREAM):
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

del font

shell, glyph_index, meta = load_glyphspackage_pipeline(str(PKG))
print("shell glyphs:", len(shell.glyphs), "index:", len(glyph_index))
print("meta keys:", {k: (len(v) if hasattr(v, '__len__') else v) for k, v in meta.items()})

ds_b = to_designspace(
    shell, ufo_module=ufoLib2, minimal=True, generate_GDEF=True,
    store_editor_state=False, stream_ufo_dir=str(STREAM),
    stream_glyph_index=glyph_index, stream_glyph_meta=meta,
)
src_b = ds_b.sources[0]
staged = getattr(ds_b, "_glyphsLib_streamed_dirs", {}).get(id(src_b.font))
print("staged glyphs dir:", staged)

dir_a = Path(OUT_A) / "glyphs"
dir_b = Path(staged)
files_a = {p.name: p for p in dir_a.glob("*.glif")}
files_b = {p.name: p for p in dir_b.glob("*.glif")}
print("glif count:", len(files_a), len(files_b))
assert set(files_a) == set(files_b), f"missing: {set(files_a) ^ set(files_b)}"
mismatch = [n for n in sorted(files_a) if files_a[n].read_bytes() != files_b[n].read_bytes()]
print("byte-identical:", not mismatch, "mismatches:", mismatch[:5])

from fontTools.ufoLib.glifLib import GlyphSet
names_a = set(GlyphSet(str(dir_a)).contents.keys())
names_b = set(GlyphSet(str(dir_b)).contents.keys())
print("contents equal:", names_a == names_b)
ok = not mismatch and names_a == names_b
print("RESULT:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
