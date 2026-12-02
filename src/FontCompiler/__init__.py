"""FontCompiler：分批/流式字体编译，用时间换空间降低峰值内存。"""

from __future__ import annotations

from .extract import extract_ttf
from .merge import append_ttf
from .pipeline import DEFAULT_COMPILE_OPTIONS, compile_glyphs_to_ttf

__all__ = [
    "DEFAULT_COMPILE_OPTIONS",
    "append_ttf",
    "compile_glyphs_to_ttf",
    "extract_ttf",
]
