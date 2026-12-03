#!/usr/bin/env python3
"""Build FulinSemiFang (Regular only) by merging Gowun Batang Hangul into
Zhuque Fangsong.

Zhuque Fangsong is compiled from its Glyphs source with ``src/FontCompiler``
(batched, low peak memory) unless a prebuilt TTF is supplied via ``--base``.
Gowun Batang Hangul is extracted with ``FontCompiler.extract_ttf`` (streaming,
low memory) and appended via ``FontCompiler.append_ttf``.

Only Regular is produced: the upstream Zhuque Fangsong has a single Regular
master and no bold (or italic) source, so a "Bold" file could only be the
Regular outlines renamed — see ``agents/design/FulinSemiFang.md``.
"""

from __future__ import annotations

import argparse
import copy
import logging
import re
import statistics
import sys
import time
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.misc.transform import Transform
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / "src"
DEFAULT_ZHUQUE = REPO_ROOT / "external" / "zhuque" / "src" / "ZhuqueFangsong.glyphspackage"
DEFAULT_GOWUN_REGULAR = (
    REPO_ROOT / "external" / "Gowun-Batang" / "fonts" / "ttf" / "GowunBatang-Regular.ttf"
)
DEFAULT_SIMONETTA = REPO_ROOT / "external" / "simonetta" / "Simonetta-Regular.ttf.ttx"
STYLE = "Regular"
DIGIT_NAMES = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
# 数字默认换入 Simonetta 后，这些特性不再有第二套数字可切，统一退化为恒等。
FIGURE_FEATURES = ("lnum", "onum", "tnum", "pnum")
LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"

HANGUL_RANGES = (
    (0x1100, 0x11FF),
    (0x3130, 0x318F),
    (0xA960, 0xA97F),
    (0xAC00, 0xD7A3),
    (0xD7B0, 0xD7FF),
)

DONOR_DROP_TABLES = ("GSUB", "GPOS", "GDEF", "DSIG", "vhea", "vmtx")
# 韩文字面高度相对汉字体高的上限：缩放后韩文体高 = 该系数 × 汉字体高，不超过 0.99。
HANGUL_BODY_RATIO = 0.99

COPYRIGHT = (
    "Copyright 2023 JadeFoci; "
    "Copyright 2011 The Alegreya Project Authors; "
    "Copyright 2011 BrownFox (www.brownfox.org), with Reserved Font Name \"Simonetta\"; "
    "Copyright 2021 The Gowun Batang Project Authors."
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


def _is_fresh(path: Path, sources: tuple[Path, ...]) -> bool:
    """Return True iff ``path`` exists and is no older than any source."""
    if not path.is_file():
        return False
    fresh_at = path.stat().st_mtime
    return all(fresh_at >= source.stat().st_mtime for source in sources)


def assemble_simonetta_ttf(source: Path, work_root: Path, logger: logging.Logger) -> Path:
    """Return a binary Simonetta Regular TTF, assembling the split ttx if needed.

    ``external/simonetta`` ships per-table ``.ttx`` dumps only: the master
    ``Simonetta-Regular.ttf.ttx`` pulls the other tables in through ``src=``.
    ``TTFont.importXML`` resolves those references, so the binary is cached
    under ``work_root / inputs`` without touching the submodule.
    """
    if source.suffix.lower() != ".ttx":
        if not source.is_file():
            raise FileNotFoundError(f"Simonetta source not found: {source}")
        return source

    target = work_root / "inputs" / source.stem  # "Simonetta-Regular.ttf"
    ttx_sources = tuple(sorted(source.parent.glob("*.ttx")))
    if _is_fresh(target, ttx_sources):
        logger.info("复用 Simonetta 组装产物：%s", target)
        return target

    logger.info("组装 Simonetta ttx → %s", target)
    font = TTFont()
    try:
        font.importXML(str(source))
        target.parent.mkdir(parents=True, exist_ok=True)
        font.save(str(target))
    finally:
        font.close()
    return target


def replace_simonetta_digits(font: TTFont, donor_path: Path, logger: logging.Logger) -> None:
    """Replace U+0030–U+0039 outlines with Simonetta's, keeping its proportions.

    The digits are scaled by ``base cap height / Simonetta cap height`` on both
    axes: width follows the same factor, so Simonetta's width/height ratio
    survives; no per-glyph or tracking correction is applied. Advance widths
    come from Simonetta's ``hmtx`` times the same factor, and hinting is dropped
    because the Zhuque base carries no hinting.
    """
    donor = TTFont(str(donor_path), lazy=True)
    try:
        base_glyf = font["glyf"]
        base_glyf.ensureDecompiled()
        cap_glyph = base_glyf.glyphs.get("H")
        target_cap = int(getattr(cap_glyph, "yMax", 0) or 0) or int(font["OS/2"].sCapHeight)
        donor_cap = int(donor["OS/2"].sCapHeight) or 1
        scale = target_cap / donor_cap

        donor_set = donor.getGlyphSet()
        hmtx = font["hmtx"]
        for name in DIGIT_NAMES:
            pen = TTGlyphPen(None)
            donor_set[name].draw(TransformPen(pen, Transform(scale, 0, 0, scale, 0, 0)))
            glyph = pen.glyph()
            glyph.recalcBounds(base_glyf)
            base_glyf.glyphs[name] = glyph
            hmtx.metrics[name] = (round(donor["hmtx"][name][0] * scale), glyph.xMin)

        logger.info(
            "数字换入 Simonetta：缩放 %.4f（大写 %d / Simonetta %d）",
            scale,
            target_cap,
            donor_cap,
        )
    finally:
        donor.close()

    if "GSUB" in font:
        for record in font["GSUB"].table.FeatureList.FeatureRecord:
            if record.FeatureTag in FIGURE_FEATURES:
                # 没有第二套数字可切：保留特性标签但清空 lookup，避免切到 Alegreya 的旧数字。
                # 注意不能原地改 LookupListIndex：lazy 载入的 OT 表在 compile 时会用
                # 原始数据回填该字段（实测），必须换成一份新的 Feature 对象。
                feature = copy.deepcopy(record.Feature)
                feature.LookupListIndex = []
                record.Feature = feature


def _body_median(font: TTFont, predicate) -> tuple[float, float]:
    """Return the median (yMax, yMin) of non-empty glyphs matching ``predicate``."""
    glyf = font["glyf"]
    tops: list[int] = []
    bottoms: list[int] = []
    for cp, name in font.getBestCmap().items():
        if not predicate(cp):
            continue
        glyph = glyf[name]
        if glyph.numberOfContours == 0 and not glyph.isComposite():
            continue
        if glyph.isComposite():
            glyph.recalcBounds(glyf)
        tops.append(int(glyph.yMax))
        bottoms.append(int(glyph.yMin))
    return statistics.median(tops), statistics.median(bottoms)


def scale_hangul_glyphs(
    font: TTFont, donor_path: Path, base_path: Path, logger: logging.Logger
) -> None:
    """Scale donor Hangul outlines to ``HANGUL_BODY_RATIO`` of the Han body
    height, then shift the whole group down so the median bottom lines up with
    the Han ideograph bottom.

    The x and y axes share one factor so Gowun's own aspect ratio survives;
    advance widths follow the same factor. One uniform scale and one uniform
    vertical shift are applied to every Gowun Batang glyph together. Scale and
    shift are recomputed from the source fonts at build time instead of
    hardcoded.
    """
    base = TTFont(str(base_path), lazy=True)
    donor = TTFont(str(donor_path), lazy=True)
    try:
        hx_top, hx_min = _body_median(
            base, lambda cp: 0x4E00 <= cp <= 0x9FFF
        )
        ko_top, ko_min = _body_median(
            donor, lambda cp: 0xAC00 <= cp <= 0xD7A3
        )
        scale = HANGUL_BODY_RATIO * (hx_top - hx_min) / (ko_top - ko_min)
        # 底边中位对齐汉字底部：缩放后韩文底部 = ko_min * scale，平移到 hx_min。
        dy = hx_min - ko_min * scale

        donor_set = donor.getGlyphSet()
        glyf = font["glyf"]
        hmtx = font["hmtx"]
        base_cmap = font.getBestCmap()
        donor_cmap = donor.getBestCmap()
        for cp in donor_cmap:
            if cp not in base_cmap:
                continue
            donor_name = donor_cmap[cp]
            final_name = base_cmap[cp]
            pen = TTGlyphPen(None)
            donor_set[donor_name].draw(
                TransformPen(pen, Transform(scale, 0, 0, scale, 0, dy))
            )
            glyph = pen.glyph()
            glyph.recalcBounds(glyf)
            glyf.glyphs[final_name] = glyph
            advance, _lsb = donor["hmtx"][donor_name]
            hmtx.metrics[final_name] = (round(advance * scale), glyph.xMin)

        logger.info(
            "韩文缩放 %.4f、整组下移 %.1f（体高比 %.2f，底边对齐；汉字体高 %.0f / 韩文体高 %.0f）",
            scale,
            dy,
            HANGUL_BODY_RATIO,
            hx_top - hx_min,
            ko_top - ko_min,
        )
    finally:
        base.close()
        donor.close()


def _collect_hangul_codepoints(
    base_path: Path, donor_path: Path
) -> tuple[list[int], int, int]:
    """Return the Hangul codepoints in ``donor`` but missing from ``base``,
    plus both fonts' unitsPerEm for alignment checks.

    Both fonts are opened lazily — only cmap and head are touched.
    """
    base = TTFont(str(base_path), lazy=True, fontNumber=0)
    donor = TTFont(str(donor_path), lazy=True, fontNumber=0)
    try:
        if base["head"].unitsPerEm != donor["head"].unitsPerEm:
            raise RuntimeError(
                f"unitsPerEm mismatch: base={base['head'].unitsPerEm}, "
                f"donor={donor['head'].unitsPerEm}"
            )
        base_cmap = base.getBestCmap()
        donor_cmap = donor.getBestCmap()
        units_per_em = base["head"].unitsPerEm
    finally:
        base.close()
        donor.close()

    codepoints = sorted(
        cp
        for cp in donor_cmap
        if cp not in base_cmap and any(lo <= cp <= hi for lo, hi in HANGUL_RANGES)
    )
    if not codepoints:
        raise RuntimeError("Gowun Batang has no Hangul codepoints missing from the base font")
    return codepoints, units_per_em, units_per_em


def _prepare_donor_part(
    donor_path: Path,
    base_path: Path,
    work_dir: Path,
    batch_size: int,
    logger: logging.Logger,
) -> tuple[Path, list[int]]:
    """Stream-extract the Hangul subset from ``donor_path``.

    The result is cached at ``work_dir / donors / <donor_stem>-hangul.ttf``
    and reused unchanged source files.
    """
    donor_part = work_dir / "donors" / f"{donor_path.stem}-hangul.ttf"
    if _is_fresh(donor_part, (donor_path, base_path)):
        logger.info("复用 donor 抽取产物：%s", donor_part)
        # 仍要算出 codepoints，用于后面的合并校验
        codepoints, _, _ = _collect_hangul_codepoints(base_path, donor_path)
        return donor_part, codepoints

    codepoints, _, _ = _collect_hangul_codepoints(base_path, donor_path)
    logger.info(
        "从 %s 抽取 %d 个 Hangul 码位 → %s", donor_path.name, len(codepoints), donor_part
    )

    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))
    from FontCompiler.extract import extract_ttf  # noqa: PLC0415

    extract_ttf(
        donor_path,
        donor_part,
        unicodes=codepoints,
        drop_tables=DONOR_DROP_TABLES,
        batch_size=batch_size,
        logger=logger,
    )
    return donor_part, codepoints


def set_metadata(font: TTFont, version_text: str, revision: float) -> None:
    family = "FulinSemiFang"
    style = STYLE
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
    font["head"].macStyle &= ~0x01  # Regular：确保不残留 bold 位
    font["OS/2"].fsType = 0
    font["OS/2"].usWeightClass = 400


def _finalize_merged(
    codepoints: list[int],
    version_text: str,
    revision: float,
    logger: logging.Logger,
    digit_source: Path | None = None,
    donor_path: Path | None = None,
    base_path: Path | None = None,
):
    """Build the transform callable passed to ``append_ttf``.

    Runs digit replacement, Hangul body-height scaling, missing-codepoint
    verification and writes font metadata before save.
    """

    def finalize(font: TTFont) -> None:
        if digit_source is not None:
            replace_simonetta_digits(font, digit_source, logger)
        if donor_path is not None and base_path is not None:
            scale_hangul_glyphs(font, donor_path, base_path, logger)
        merged_cmap = font.getBestCmap()
        missing = [cp for cp in codepoints if cp not in merged_cmap]
        if missing:
            raise RuntimeError(
                f"missing {len(missing)} Hangul mappings after merge; "
                f"first missing: U+{missing[0]:04X}"
            )
        set_metadata(font, version_text, revision)
        logger.info(
            "%s 合并后校验通过：%d Hangul codepoints", STYLE, len(codepoints)
        )

    return finalize


def compile_zhuque_base(
    glyphs_path: Path,
    output: Path,
    work_root: Path,
    batch_size: int,
    logger: logging.Logger,
) -> Path:
    """Compile the Zhuque Glyphs source into a TTF with FontCompiler."""
    if not glyphs_path.exists():
        raise FileNotFoundError(f"Zhuque Glyphs source not found: {glyphs_path}")
    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))

    from FontCompiler import compile_glyphs_to_ttf  # noqa: PLC0415

    output.parent.mkdir(parents=True, exist_ok=True)
    logger.info(
        "Compiling Zhuque base with FontCompiler: %s -> %s (batch_size=%d)",
        glyphs_path,
        output,
        batch_size,
    )
    return compile_glyphs_to_ttf(
        glyphs_path,
        output,
        work_dir=work_root / "zhuque-work",
        batch_size=batch_size,
        logger=logger,
    )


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
    return logging.getLogger("FulinSemiFang")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--zhuque",
        type=Path,
        default=DEFAULT_ZHUQUE,
        help="Zhuque Glyphs source (.glyphspackage), compiled with FontCompiler",
    )
    parser.add_argument(
        "--base",
        type=Path,
        help="prebuilt Zhuque TTF; when given, FontCompiler is skipped",
    )
    parser.add_argument(
        "--regular", type=Path, default=DEFAULT_GOWUN_REGULAR, help="GowunBatang-Regular.ttf"
    )
    parser.add_argument(
        "--simonetta",
        type=Path,
        default=DEFAULT_SIMONETTA,
        help="Simonetta Regular source (.ttf or split .ttx); digits are taken from it",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=Path("dist"), help="output directory for TTFs"
    )
    parser.add_argument(
        "--work-root",
        type=Path,
        default=Path("build"),
        help="intermediate directory for base TTF, donor extracts and FontCompiler work files",
    )
    parser.add_argument(
        "--batch-size", type=int, default=500, help="glyphs per FontCompiler batch (default 500)"
    )
    parser.add_argument("--version", default="0.1.0", help="font version, e.g. 0.1.0 or v0.1.0")
    parser.add_argument("--log-file", type=Path, help="optional log file (created if needed)")
    parser.add_argument("-v", "--verbose", action="store_true", help="enable debug logging")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logger = configure_logging(args.verbose, args.log_file)

    started = time.perf_counter()
    output_dir = args.output_dir.resolve()
    work_root = args.work_root.resolve()

    if not args.regular.is_file():
        raise FileNotFoundError(f"regular donor not found: {args.regular}")

    if args.base is not None:
        base_path = args.base.resolve()
        if not base_path.is_file():
            raise FileNotFoundError(f"base TTF not found: {base_path}")
        logger.info("Using prebuilt base, skipping FontCompiler: %s", base_path)
    else:
        base_path = (work_root / "inputs" / "ZhuqueFangsong.ttf").resolve()
        compile_zhuque_base(
            args.zhuque.resolve(),
            base_path,
            work_root,
            args.batch_size,
            logger,
        )

    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))
    from FontCompiler.merge import append_ttf  # noqa: PLC0415

    version_text, revision = parse_version(args.version)
    simonetta_ttf = assemble_simonetta_ttf(args.simonetta.resolve(), work_root, logger)

    donor_part, codepoints = _prepare_donor_part(
        args.regular.resolve(), base_path, work_root, args.batch_size, logger
    )
    output = output_dir / f"FulinSemiFang-{STYLE}.ttf"
    logger.info("追加 %s donor → %s (%d codepoints)", STYLE, output, len(codepoints))
    append_ttf(
        base_path,
        donor_part,
        output,
        drop_tables=DONOR_DROP_TABLES,
        transform=_finalize_merged(
            codepoints,
            version_text,
            revision,
            logger,
            simonetta_ttf,
            donor_part,
            base_path,
        ),
        logger=logger,
    )

    logger.info(
        "Done in %.1f seconds: %s", time.perf_counter() - started, output_dir
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
