#!/usr/bin/env python3
"""Build FulinSemiFang by merging Gowun Batang Hangul into Zhuque Fangsong.

Zhuque Fangsong is compiled from its Glyphs source with ``src/FontCompiler``
(batched, low peak memory) unless a prebuilt TTF is supplied via ``--base``.
Gowun Batang Hangul is extracted with ``FontCompiler.extract_ttf`` (streaming,
low memory) and appended via ``FontCompiler.append_ttf``.
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
import time
from pathlib import Path

from fontTools.ttLib import TTFont

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / "src"
DEFAULT_ZHUQUE = REPO_ROOT / "external" / "zhuque" / "src" / "ZhuqueFangsong.glyphspackage"
DEFAULT_GOWUN_REGULAR = (
    REPO_ROOT / "external" / "Gowun-Batang" / "fonts" / "ttf" / "GowunBatang-Regular.ttf"
)
DEFAULT_GOWUN_BOLD = (
    REPO_ROOT / "external" / "Gowun-Batang" / "fonts" / "ttf" / "GowunBatang-Bold.ttf"
)
LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"

HANGUL_RANGES = (
    (0x1100, 0x11FF),
    (0x3130, 0x318F),
    (0xA960, 0xA97F),
    (0xAC00, 0xD7A3),
    (0xD7B0, 0xD7FF),
)

DONOR_DROP_TABLES = ("GSUB", "GPOS", "GDEF", "DSIG", "vhea", "vmtx")

COPYRIGHT = (
    "Copyright 2023 JadeFoci; "
    "Copyright 2011 The Alegreya Project Authors; "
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


def set_metadata(font: TTFont, style: str, version_text: str, revision: float) -> None:
    family = "FulinSemiFang"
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
    font["head"].macStyle = (font["head"].macStyle & ~0x01) | (0x01 if style == "Bold" else 0)
    font["OS/2"].fsType = 0
    font["OS/2"].usWeightClass = 700 if style == "Bold" else 400


def _finalize_merged(
    codepoints: list[int],
    style: str,
    version_text: str,
    revision: float,
    logger: logging.Logger,
):
    """Build the transform callable passed to ``append_ttf``.

    Runs missing-codepoint verification and writes font metadata before save.
    """

    def finalize(font: TTFont) -> None:
        merged_cmap = font.getBestCmap()
        missing = [cp for cp in codepoints if cp not in merged_cmap]
        if missing:
            raise RuntimeError(
                f"missing {len(missing)} Hangul mappings after merge; "
                f"first missing: U+{missing[0]:04X}"
            )
        set_metadata(font, style, version_text, revision)
        logger.info(
            "%s 合并后校验通过：%d Hangul codepoints", style, len(codepoints)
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
        "--bold", type=Path, default=DEFAULT_GOWUN_BOLD, help="GowunBatang-Bold.ttf"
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

    for label, path in (("regular", args.regular), ("bold", args.bold)):
        if not path.is_file():
            raise FileNotFoundError(f"{label} donor not found: {path}")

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

    for style, donor_path in (("Regular", args.regular), ("Bold", args.bold)):
        donor_part, codepoints = _prepare_donor_part(
            donor_path.resolve(), base_path, work_root, args.batch_size, logger
        )
        output = output_dir / f"FulinSemiFang-{style}.ttf"
        logger.info("追加 %s donor → %s (%d codepoints)", style, output, len(codepoints))
        append_ttf(
            base_path,
            donor_part,
            output,
            drop_tables=DONOR_DROP_TABLES,
            transform=_finalize_merged(codepoints, style, version_text, revision, logger),
            logger=logger,
        )

    logger.info(
        "Done in %.1f seconds: %s", time.perf_counter() - started, output_dir
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
