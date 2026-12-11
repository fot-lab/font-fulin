"""FontCompiler：分批/流式字体编译，用时间换空间降低峰值内存。

导出采用惰性加载：只导入 ``FontCompiler.extract`` 的使用方（如
FulinScriptKai）不会触发 ``pipeline`` 的 ufo2ft 依赖。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from .extract import extract_ttf
    from .merge import append_ttf
    from .pipeline import DEFAULT_COMPILE_OPTIONS, compile_glyphs_to_ttf, compile_ufo_to_ttf

__all__ = [
    "DEFAULT_COMPILE_OPTIONS",
    "append_ttf",
    "compile_glyphs_to_ttf",
    "compile_ufo_to_ttf",
    "extract_ttf",
]


def __getattr__(name: str):
    if name in ("DEFAULT_COMPILE_OPTIONS", "compile_glyphs_to_ttf", "compile_ufo_to_ttf"):
        from . import pipeline

        return getattr(pipeline, name)
    if name == "extract_ttf":
        from .extract import extract_ttf

        return extract_ttf
    if name == "append_ttf":
        from .merge import append_ttf

        return append_ttf
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
