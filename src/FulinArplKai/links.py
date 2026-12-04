"""解析 fonts-cns11643-links.txt，拼接 GitHub releases 完整 URL。

语义：每行相对路径 `../releases/download/<tag>/<asset>`，相对仓库首页 URL。
仅在 CI 中使用 —— 通过环境变量 GITHUB_REPOSITORY 推断仓库基址。
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path


LINK_RE = re.compile(r"^(?:\.\./)+releases/download/[A-Za-z0-9._-]+/[^/]+$")


@dataclass(frozen=True)
class AssetLink:
    """一条 link 的解析结果。"""

    raw: str            # 原始行（去空白后）
    tag: str            # release tag，如 cns11643-20261204T043850Z
    filename: str       # 文件名，如 Fonts_Kai.zip
    full_url: str        # 完整下载 URL


def _strip_leading_dotdots(path: str) -> str:
    """剥掉所有前导 '../'，返回剩余路径。"""
    parts = path.split("/")
    skip = 0
    for p in parts:
        if p == "..":
            skip += 1
        else:
            break
    return "/".join(parts[skip:])


def _resolve_repo_base() -> str:
    """从 CI 环境变量推断仓库基址。"""
    gh_repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if gh_repo:
        return f"https://github.com/{gh_repo}"
    raise RuntimeError("GITHUB_REPOSITORY 未设置，仅在 CI 环境中可用")


def parse_links_file(path: str | Path) -> list[AssetLink]:
    """逐行读取 links 文件，返回所有合法的 AssetLink。

    校验 `../releases/download/<tag>/<asset>` 格式，不匹配即报错。
    """
    text = Path(path).read_text(encoding="utf-8")
    base = _resolve_repo_base()
    results: list[AssetLink] = []

    for lineno, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        if not LINK_RE.match(line):
            raise ValueError(
                f"{path} 第 {lineno} 行格式异常：{line!r}\n"
                f"  期望 ^(?:\\.\\./)+releases/download/<tag>/<asset>$"
            )

        stripped = _strip_leading_dotdots(line)
        # stripped = "releases/download/<tag>/<asset>"
        parts = stripped.split("/")
        tag = parts[2]
        filename = parts[3]
        full_url = f"{base}/{stripped}"

        results.append(AssetLink(raw=line, tag=tag, filename=filename, full_url=full_url))

    return results
