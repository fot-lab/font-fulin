"""命令行入口：python -m src.FontCompiler <glyphs> -o <output.ttf>"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from FontCompiler.pipeline import compile_glyphs_to_ttf  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="分批编译 Glyphs 字体，降低峰值内存")
    parser.add_argument("glyphs", type=Path, help="Glyphs 源文件或 .glyphspackage")
    parser.add_argument("-o", "--output", type=Path, required=True, help="输出 TTF 路径")
    parser.add_argument("--work-dir", type=Path, default=None, help="中间产物目录")
    parser.add_argument("--batch-size", type=int, default=500, help="每批字形数，默认 500")
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="输出调试日志"
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    compile_glyphs_to_ttf(
        args.glyphs,
        args.output,
        work_dir=args.work_dir,
        batch_size=args.batch_size,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
