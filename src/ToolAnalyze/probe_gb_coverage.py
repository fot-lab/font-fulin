#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""国标编码覆盖率专用入口：GB 2312 / GBK / GB 18030。

默认只看这三套，不打印 Unicode 区块表；需要区块或其它编码集时用
``--all-blocks`` / ``--set`` / ``--all-sets`` 放宽，语义与 probe_coverage.py 相同。

三套分母的关系（同一字体，覆盖率应当单调不增）：

- GB 2312-1980：7,445 个字符，简体中文的最小交付集。
- GBK：21,791 个字符，含 GB 2312 全集 + 繁体/生僻 + 符号。
- GB 18030：1,111,936 个字符，双字节区同 GBK，四字节区覆盖全部 Unicode
  （含大量未分配/私用区码位，故行尾覆盖率天然很低，看「缺字」拆分更有意义）。

用法（仓库根下）：

  .venv/Scripts/python.exe src/ToolAnalyze/probe_gb_coverage.py \
      dist/FulinSemiFang-Regular.ttf

  .venv/Scripts/python.exe src/ToolAnalyze/probe_gb_coverage.py \
      font.ttf --missing tmp/gb-gaps.csv --json tmp/gb-coverage.json

  .venv/Scripts/python.exe src/ToolAnalyze/probe_gb_coverage.py \
      font.ttf --set TGH,IICore --missing tmp/han-std-gaps.csv

参数（与 probe_coverage.py 共用，常用）：

  --missing PATH    导出完整缺字清单 CSV，并打印「汉字 / 非汉字」缺口拆分
  --missing-limit N 每套最多导出 N 条，0 为全部（GB 18030 全量约 108 万条）
  --sample N        缺字样例数，默认 4
  --set KEYS        改成其它编码集（如 GB2312,GBK；或 TGH,TGH-1,IICore 这类
                    码位清单型标准）
  --all-blocks      顺带打印全部 Unicode 区块表
  --all-sets        统计全部编码集
  -o, --csv PATH    导出区块/编码矩阵 CSV
  --json PATH       导出 JSON
  --list            列出编码集后退出
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from probe_coverage import run


def main(argv=None) -> int:
    return run(argv, preset="gb")


if __name__ == "__main__":
    sys.exit(main())
