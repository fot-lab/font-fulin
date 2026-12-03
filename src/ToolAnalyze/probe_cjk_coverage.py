#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 CJK 区块与中文编码集统计字体覆盖（兼容旧入口）。

与 probe_script_coverage.py 的分工不变：那个工具看全部 Unicode 区块的粗粒度
体检；本工具聚焦 CJK，额外给出扩展 A–I 的覆盖、全部 CJK 表意字总量，以及
GB2312 / GBK / GB18030 / Big5 / Big5-HKSCS / Shift_JIS / EUC-JP / EUC-KR /
CP949 等实际交付字符集的缺口数与缺字示例。

输入格式与旧版一致：Glyphs 包、.glyphs 源码、UFO 目录、TTF/OTF/TTC 均可。

用法（仓库根下）：

  .venv/Scripts/python.exe src/ToolAnalyze/probe_cjk_coverage.py \
      external/Chillkai-release/ChillKai/ChillKai.ttf

  .venv/Scripts/python.exe src/ToolAnalyze/probe_cjk_coverage.py \
      src/FulinScriptKai/build/out/FulinScriptKai-Regular.ttf \
      --json tmp/cjk-coverage.json --sample 8

  .venv/Scripts/python.exe src/ToolAnalyze/probe_cjk_coverage.py \
      font.ttf --only CJKUnified,CJKExtA,Extension-B --set GB2312,GBK \
      -o tmp/cjk-coverage.csv

参数：
  --json PATH      额外写一份 JSON
  --sample N       每项样例字符数，默认 4
  --only PATTERNS  只看指定区块（key / 区块名 / 子串，逗号分隔，见 --list）
  --set KEYS       只看指定编码集（逗号分隔，见 --list；默认中文相关集合）
  --all-blocks     跳过 CJK 预设，统计全部 Unicode 区块
  --all-sets       统计全部编码集（含较慢的 GB18030 四字节全量）
  -o, --csv PATH   导出 CSV
  --skip-empty     表格隐藏实有字符为 0 的区块
  --sort MODE      key / gaps / covered
  --list           列出 CJK 区块表与编码集后退出
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from probe_coverage import run


def main(argv=None) -> int:
    return run(argv, preset="cjk")


if __name__ == "__main__":
    sys.exit(main())
