#!/usr/bin/env python3
"""Build FulinScriptKai: ChillKai Chinese with Cooper western glyphs.

构建分三步：
1. 从 ChillKai 成品中流式抽取中文字形（保留全部字形与布局表，只剔除西文码位）。
2. 从 Cooper 成品中流式抽取西文字形及组件闭包，统一 UPEM 并补垂直度量。
3. 合并两部分，写入元数据后原子落盘。

依赖 FontCompiler 提供的 extract_ttf / append_ttf，分批流式处理以降低峰值内存。
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / "src"
DEFAULT_CHILLKAI = REPO_ROOT / "external" / "Chillkai-release" / "ChillKai" / "ChillKai.ttf"
DEFAULT_COOPER = REPO_ROOT / "external" / "Cooper" / "fonts" / "ttf" / "Cooper-Regular.ttf"

LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"

if __package__ in (None, ""):
    sys.path.insert(0, str(SRC_DIR))

from fontTools.ttLib import TTFont

from FontCompiler.extract import extract_ttf
from FontCompiler.merge import append_ttf

# Cooper replaces the Latin glyphs bundled in ChillKai (Gentium), not the
# Chinese, Kana, Greek or Cyrillic glyphs.
WESTERN_RANGES = (
    (0x0020, 0x007E),  # Basic Latin
    (0x00A0, 0x024F),  # Latin-1 Supplement + Latin Extended-A/B
    (0x02B0, 0x036F),  # Spacing Modifier Letters + Combining Diacriticals
    (0x2000, 0x206F),  # General Punctuation
    (0x20A0, 0x20CF),  # Currency Symbols
)

DONOR_DROP_TABLES = ("GSUB", "GPOS", "GDEF", "DSIG", "BASE", "MATH", "JSTF")

COPYRIGHT = (
    "Copyright 2023 The ChillKai Project Authors; "
    "Copyright (c) 2018-2022 ChillType; "
    "Copyright (c) 2003-2022 SIL International (Gentium); "
    "Copyright 2024 The Cooper* Project Authors."
)
LICENSE_TEXT = (
    "This Font Software is licensed under the SIL Open Font License, "
    "Version 1.1. This license is available with a FAQ at: "
    "https://scripts.sil.org/OFL"
)
LICENSE_URL = "https://scripts.sil.org/OFL"
NAME_PLATFORMS = ((3, 1, 0x409), (1, 0, 0))


def parse_version(version: str) -> tuple[str, float]:
    match = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?", version)
    if match is None:
        raise ValueError(f"invalid version: {version!r}")
    major, minor, patch = match.group(1), match.group(2), match.group(3) or "0"
    return f"Version {major}.{minor}.{patch}", int(major) + int(minor) / 1000


def is_western(codepoint: int) -> bool:
    return any(lo <= codepoint <= hi for lo, hi in WESTERN_RANGES)


def western_codepoints(cooper_path: Path) -> list[int]:
    cooper = TTFont(str(cooper_path), lazy=True, fontNumber=0)
    try:
        return sorted(cp for cp in cooper.getBestCmap() if is_western(cp))
    finally:
        cooper.close()


def head_units_per_em(path: Path) -> int:
    font = TTFont(str(path), lazy=True, fontNumber=0)
    try:
        return font["head"].unitsPerEm
    finally:
        font.close()


def sanitize_layout(font: TTFont) -> None:
    """Drop dangling lookup references that break fontTools' layout merger.

    ChillKai's GPOS contains a chained-context rule pointing at lookup 65535.
    Such a record has no effect, but fontTools raises a KeyError while remapping
    lookup indices, so remove it before merging.
    """
    for tag in ("GSUB", "GPOS"):
        table = font.get(tag)
        if table is None:
            continue
        layout = table.table
        lookup_count = len(layout.LookupList.Lookup) if layout.LookupList else 0
        if not lookup_count:
            continue

        visited: set[int] = set()

        def clean(obj: object) -> None:
            if id(obj) in visited or not hasattr(obj, "__dict__"):
                return
            visited.add(id(obj))
            for name, value in vars(obj).items():
                if isinstance(value, list):
                    value[:] = [
                        item
                        for item in value
                        if not (
                            hasattr(item, "LookupListIndex")
                            and item.LookupListIndex >= lookup_count
                        )
                    ]
                    for item in value:
                        clean(item)
                else:
                    clean(value)

        clean(layout)
        if layout.FeatureList:
            for record in layout.FeatureList.FeatureRecord:
                feature = record.Feature
                if feature:
                    feature.LookupListIndex = [
                        index
                        for index in feature.LookupListIndex
                        if index < lookup_count
                    ]


def set_metadata(font: TTFont, version_text: str, revision: float) -> None:
    family, style = "FulinScriptKai", "Regular"
    names = {
        0: COPYRIGHT,
        1: family,
        2: style,
        3: f"{family} {style} {version_text}",
        4: f"{family} {style}",
        5: version_text,
        6: f"{family}-{style}",
        13: LICENSE_TEXT,
        14: LICENSE_URL,
        16: family,
        17: style,
    }
    name_table = font["name"]
    for name_id in names:
        name_table.removeNames(nameID=name_id)
    for name_id, value in names.items():
        for platform_id, plat_enc_id, lang_id in NAME_PLATFORMS:
            name_table.setName(value, name_id, platform_id, plat_enc_id, lang_id)

    font["head"].fontRevision = revision
    font["head"].macStyle &= ~0x01
    font["OS/2"].fsType = 0
    font["OS/2"].usWeightClass = 400
    font["OS/2"].fsSelection = (font["OS/2"].fsSelection & ~0x20) | 0x40


def _is_fresh(path: Path, sources: tuple[Path, ...]) -> bool:
    if not path.is_file():
        return False
    fresh_at = path.stat().st_mtime
    return all(fresh_at >= source.stat().st_mtime for source in sources)


def prepare_parts(
    base_path: Path,
    cooper_path: Path,
    work_dir: Path,
    units_per_em: int,
    western: list[int],
    batch_size: int,
    logger: logging.Logger,
) -> tuple[Path, Path]:
    """抽取中文基底与西文捐赠者；源未变化时复用已有产物。"""
    base_part = work_dir / "ChillKai-Chinese.ttf"
    cooper_part = work_dir / "Cooper-Western.ttf"

    if _is_fresh(base_part, (base_path, cooper_path)):
        logger.info("复用中文抽取产物：%s", base_part)
    else:
        logger.info("抽取中文基底（保留全部字形与布局表）")
        extract_ttf(
            base_path,
            base_part,
            exclude_unicodes=western,
            keep_all_glyphs=True,
            copy_tables=("GSUB", "GPOS", "GDEF"),
            batch_size=batch_size,
            logger=logger,
        )

    if _is_fresh(cooper_part, (cooper_path, base_path)):
        logger.info("复用西文抽取产物：%s", cooper_part)
    else:
        logger.info("抽取 Cooper 西文（%d 个码位）", len(western))
        extract_ttf(
            cooper_path,
            cooper_part,
            unicodes=western,
            drop_tables=DONOR_DROP_TABLES,
            upem=units_per_em,
            vertical_template=base_path,
            batch_size=batch_size,
            logger=logger,
        )
    return base_part, cooper_part


def _load_glyph_names(path: Path) -> set[str]:
    """惰性打开 TTF，只取字形名后立即关闭。"""
    font = TTFont(str(path), lazy=True, fontNumber=0)
    try:
        return set(font.getGlyphOrder())
    finally:
        font.close()


def build(
    base_path: Path,
    cooper_path: Path,
    output: Path,
    version_text: str,
    revision: float,
    work_dir: Path | None = None,
    batch_size: int = 500,
    logger: logging.Logger | None = None,
) -> Path:
    """执行完整构建流程，返回输出 TTF 路径。"""
    log = logger or logging.getLogger(__name__)
    work = Path(work_dir) if work_dir else Path(output).parent / "work"
    work.mkdir(parents=True, exist_ok=True)

    log.info("读取元数据：UPEM 与西文码位")
    units_per_em = head_units_per_em(base_path)
    western = western_codepoints(cooper_path)
    if not western:
        raise RuntimeError("Cooper font has no usable Western codepoints")

    base_part, cooper_part = prepare_parts(
        base_path, cooper_path, work, units_per_em, western, batch_size, log
    )

    # 获取合并前 base 的字形名集合，用于校验 donor 是否正确覆盖了重名
    base_glyph_names = _load_glyph_names(base_part)

    def finalize(font: TTFont) -> None:
        sanitize_layout(font)
        merged_cmap = font.getBestCmap()

        # 校验 1：所有 donor 码位都已写入 cmap
        missing = [cp for cp in western if cp not in merged_cmap]
        if missing:
            raise RuntimeError(
                f"missing {len(missing)} donor mappings after merge; "
                f"first missing: U+{missing[0]:04X}"
            )

        # 校验 2：donor 码位必须映射到重命名后的字形（带 .1/.2… 后缀），
        # 即不在 base 原始字形名集合中，确保 Cooper 正确覆盖了 ChillKai 的 Gentium
        not_overridden = [
            cp for cp in western if merged_cmap[cp] in base_glyph_names
        ]
        if not_overridden:
            raise RuntimeError(
                f"Cooper glyphs did not override ChillKai for {len(not_overridden)} "
                f"codepoints; first: U+{not_overridden[0]:04X}"
            )

        set_metadata(font, version_text, revision)

    append_ttf(base_part, cooper_part, output, transform=finalize, logger=log)

    log.info(
        "写入 %s（%d 个西文码位来自 Cooper）", output, len(western)
    )
    return output


def configure_logging(verbose: bool, log_file: Path | None) -> logging.Logger:
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format=LOG_FORMAT,
        handlers=handlers,
        force=True,
    )
    return logging.getLogger("FulinScriptKai")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--chillkai",
        type=Path,
        default=DEFAULT_CHILLKAI,
        help="ChillKai.ttf（默认指向 external/Chillkai-release/）",
    )
    parser.add_argument(
        "--cooper",
        type=Path,
        default=DEFAULT_COOPER,
        help="Cooper-Regular.ttf（默认指向 external/Cooper/fonts/ttf/）",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=Path("dist"), help="输出 TTF 目录"
    )
    parser.add_argument(
        "--work-dir",
        type=Path,
        default=None,
        help="抽取中间产物目录（默认 <output-dir>/work）",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=500,
        help="每批抽取字形数，默认 500",
    )
    parser.add_argument(
        "--version", default="0.1.0", help="font version, e.g. 0.1.0 or v0.1.0"
    )
    parser.add_argument("--log-file", type=Path, help="可选日志文件路径")
    parser.add_argument("-v", "--verbose", action="store_true", help="启用 debug 日志")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logger = configure_logging(args.verbose, args.log_file)

    # 输入存在性检查
    for label, path in (("ChillKai", args.chillkai), ("Cooper", args.cooper)):
        if not path.is_file():
            raise FileNotFoundError(f"{label} not found: {path}")

    started = time.perf_counter()
    version_text, revision = parse_version(args.version)
    output = args.output_dir.resolve() / "FulinScriptKai-Regular.ttf"
    output.parent.mkdir(parents=True, exist_ok=True)

    build(
        args.chillkai.resolve(),
        args.cooper.resolve(),
        output,
        version_text,
        revision,
        work_dir=args.work_dir,
        batch_size=args.batch_size,
        logger=logger,
    )

    logger.info("完成（%.1f 秒）：%s", time.perf_counter() - started, output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
