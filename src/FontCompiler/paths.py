"""路径与外部依赖定位。

定位仓库根目录与 external 子模块源码路径；应用本项目追踪的上游 patch
到子模块工作树（不提交到子模块），并把 external 的 Lib 目录**优先于**
.venv/site-packages 注入 sys.path，确保运行时用的是打了 patch 的源码。
"""

from __future__ import annotations

import sys
from pathlib import Path

from .patch_utils import apply_patches

# src/FontCompiler/paths.py -> 仓库根
REPO_ROOT = Path(__file__).resolve().parents[2]

EXTERNAL_DIR = REPO_ROOT / "external"
FONTMAKE_LIB = EXTERNAL_DIR / "fontmake" / "Lib"
GLYPHSLIB_LIB = EXTERNAL_DIR / "glyphsLib" / "Lib"


def ensure_external_on_path() -> None:
    """应用 patch 并把 external 源码目录置于 sys.path 最前（幂等）。

    之前用 ``append`` 会让 .venv 的 pip 包优先，patch 不生效；这里改为
    ``insert(0)``，使 external 子模块（已应用本项目 patch）成为实际导入源。
    """
    apply_patches()
    for path in (FONTMAKE_LIB, GLYPHSLIB_LIB):
        if not path.is_dir():
            continue
        if str(path) in sys.path:
            sys.path.remove(str(path))
        sys.path.insert(0, str(path))


def import_font_project():
    """返回 external/fontmake 的 FontProject 类。"""
    ensure_external_on_path()
    from fontmake.font_project import FontProject  # noqa: PLC0415

    return FontProject
