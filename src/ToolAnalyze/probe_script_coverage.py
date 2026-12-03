#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 Unicode 区块统计字体源码或成品的字符集覆盖（兼容旧入口）。

本脚本保留旧命令行，内部统一走 ``probe_coverage.py``：区块表换成 Unicode
16.0.0 全量区块（含 CJK 扩展 A–I、Emoji、古文字、私用区等），并新增 ``-o``
导出 CSV。详细参数见 ``probe_coverage.py``。

  .venv/Scripts/python.exe src/ToolAnalyze/probe_script_coverage.py \
      external/zhuque/src/ZhuqueFangsong.glyphspackage --skip-empty

  .venv/Scripts/python.exe src/ToolAnalyze/probe_script_coverage.py \
      external/Gowun-Batang/fonts/ttf/GowunBatang-Regular.ttf \
      -o tmp/cov.csv --json tmp/cov.json
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from coverage_core import read_codepoints  # noqa: F401  兼容旧导入
from probe_coverage import run


def main(argv=None) -> int:
    return run(argv, preset="all")


if __name__ == "__main__":
    sys.exit(main())
