"""把本项目追踪的上游 patch 应用到 external 子模块工作树。

约定：external 下的第三方源码可以被本地修改，但**永不提交到子模块**；
改动以 patch 文件形式保存在 ``src/FontCompiler/patches/``，随本项目一起
提交和追踪。构建前调用 :func:`apply_patches` 幂等应用即可。
"""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PATCH_DIR = Path(__file__).resolve().parent / "patches"

# (子模块根目录, patch 文件)
PATCHES = (
    (
        REPO_ROOT / "external" / "glyphsLib",
        PATCH_DIR / "glyphsLib-streaming-package-load.patch",
    ),
    (
        REPO_ROOT / "external" / "glyphsLib",
        PATCH_DIR / "glyphsLib-streaming-ufo-write.patch",
    ),
    (
        REPO_ROOT / "external" / "glyphsLib",
        PATCH_DIR / "glyphsLib-streaming-pipeline.patch",
    ),
    (
        REPO_ROOT / "external" / "fontmake",
        PATCH_DIR / "fontmake-streaming-ufo-save.patch",
    ),
)


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def apply_patches(logger: logging.Logger | None = None) -> list[str]:
    """幂等地应用所有 patch，返回本次实际应用的文件名列表。

    判断依据：``git apply --reverse --check`` 成功说明工作树已包含该 patch，
    直接跳过；否则先用 ``--check`` 确认可干净应用，再真正应用。
    """
    log = logger or logging.getLogger(__name__)
    applied: list[str] = []
    for repo, patch in PATCHES:
        if not repo.is_dir() or not patch.is_file():
            log.warning("跳过 patch %s：子模块或 patch 文件缺失", patch.name)
            continue

        reverse = _git(repo, "apply", "--reverse", "--check", str(patch))
        if reverse.returncode == 0:
            continue

        check = _git(repo, "apply", "--check", str(patch))
        if check.returncode != 0:
            raise RuntimeError(
                f"patch {patch.name} 无法干净应用到 {repo.name}: "
                f"{check.stdout.strip()}"
            )

        result = _git(repo, "apply", str(patch))
        if result.returncode != 0:
            raise RuntimeError(
                f"应用 patch {patch.name} 失败: {result.stdout.strip()}"
            )

        log.info("已应用上游 patch：%s -> %s", patch.name, repo.relative_to(REPO_ROOT))
        applied.append(patch.name)
    return applied
