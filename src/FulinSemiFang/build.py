#!/usr/bin/env python3
"""Build FulinSemiFang (Regular only) by replacing Zhuque's Latin, digits and
symbols with Gowun Batang, adding Gowun Batang Hangul, and taking the whole
mathematical-operator block from STIX Two Math.

Zhuque Fangsong is compiled from its Glyphs source with ``src/FontCompiler``
(batched, low peak memory) unless a prebuilt TTF is supplied via ``--base``.
Every non-Hangul Gowun glyph (Latin letters, digits, punctuation, symbols,
fullwidth forms, spaces) plus Gowun's Hangul is extracted with
``FontCompiler.extract_ttf`` (streaming, low memory) and either appended or
redrawn in place via ``FontCompiler.append_ttf``.

STIX Two Math is compiled from its UFO source with
``FontCompiler.compile_ufo_to_ttf`` and then supplies U+2200--22FF as a whole
block; only U+2202 (∂) stays Gowun's.

Every adopted Gowun glyph rides on one shared conversion, described by
``(scale, baseline, offset_hangul, offset_han, offset_latin, offset_comma)``:
``scale`` comes from the Hangul body-height ratio, ``baseline`` is the donor's
own measured Latin baseline, and the offsets are where that baseline lands under
each anchor -- ``offset_hangul`` puts 지's ink bottom on the Han bottom,
``offset_han`` puts the donor's median Hangul bottom there, ``offset_latin`` puts
the donor Latin baseline on zhuque's own Latin baseline, and ``offset_comma``
puts the comma bottom on the semicolon bottom. The raw glyph-space translation is
``offset - scale * baseline`` per anchor. Hangul, the commas in
``COMMA_CODEPOINTS``, the ideographic marks in ``HAN_ANCHOR_RANGES`` and
everything else each take their own anchor; letters, digits, Western punctuation
and symbols ride the Latin anchor (width follows ``advance × scale``, no
per-glyph correction). The digits then take one common advance, the widest of
the ten scaled by ``scale``, with the narrower one shifted half the difference
so the figures sit level at one width and keep their own side bearings.
``--symbol-anchor`` adds a third vertical set on top of
those four anchors: one shared dy, derived as「汉字正身中线 − ① 的墨迹中心」,
lifts arrows, geometric shapes and the whole enclosed-number family
(``symbol_anchor.SYMBOL_RANGES``) by the same amount, and the ⓵–⓾ imported from
ChillKai also take ①'s advance.

Only Regular is produced: the upstream Zhuque Fangsong has a single Regular
master and no bold (or italic) source, so a "Bold" file could only be the
Regular outlines renamed — see ``agents/design/FulinSemiFang.md``.
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
import re
import statistics
import sys
import time
from pathlib import Path
from typing import NamedTuple, Sequence

from fontTools.ttLib import TTFont
from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

# 同目录的两个构建子模块（自有文种冻结 / 拉丁附标重排）。这里把自身目录放进
# sys.path：脚本运行、`python -c` 里 importlib 直接加载、包导入三种方式都能找到它们。
_MODULE_DIR = Path(__file__).resolve().parent
if str(_MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(_MODULE_DIR))

from chillkai_zhuyin import (  # noqa: E402
    CHILLKAI_ZHUYIN_FIT,
    ZHUYIN_RANGES,
    apply_chillkai_zhuyin,
)
from circled_ideographs import compose_circled_ideographs  # noqa: E402
from composed_numbers import compose_number_punctuation  # noqa: E402
from latin_marks import LATIN_RANGES, rebase_latin_composites  # noqa: E402
from own_script_flatten import FREEZE_RANGES, freeze_own_script_composites  # noqa: E402
from parenthesized_ideographs import compose_parenthesized_ideographs  # noqa: E402
from roman_numerals import add_missing_roman_numerals  # noqa: E402
from stix_enclosed import (  # noqa: E402
    ENCLOSED_FIT,
    ENCLOSED_NUMBERS,
    apply_stix_enclosed_numbers,
)
from symbol_anchor import SYMBOL_RANGES, apply_symbol_anchor  # noqa: E402
from tone_marks import GOWUN_ACCENTS, align_spacing_advances  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / "src"
DEFAULT_ZHUQUE = REPO_ROOT / "external" / "zhuque" / "src" / "ZhuqueFangsong.glyphspackage"
# Gowun 的上游源在子模块里是 zip（内含 GowunBatang.glyphs，双 master 插值源）。
# 默认从源码编译 Regular 实例，不再取 fonts/ttf 下那份公开成品。
DEFAULT_GOWUN_SOURCE = (
    REPO_ROOT / "external" / "Gowun-Batang" / "sources" / "GowunBatang.zip"
)
DEFAULT_GOWUN_REGULAR = (
    REPO_ROOT / "external" / "Gowun-Batang" / "fonts" / "ttf" / "GowunBatang-Regular.ttf"
)
"""Upstream prebuilt TTF, kept only as the ``--regular`` offline fallback."""
GOWUN_INSTANCE = "Regular"
DEFAULT_SIMONETTA = REPO_ROOT / "external" / "simonetta" / "Simonetta-Regular.ttf.ttx"
# ChillKai：第三个来源，只补 zhuque 与 Gowun 都没有的带圈带点数字
# （⓵–⓾ U+24F5–24FE、⒈–⒛ U+2488–249B）。数学运算符区不再取它。
DEFAULT_CHILLKAI = REPO_ROOT / "external" / "Chillkai-release" / "ChillKai" / "ChillKai.ttf"
CHILLKAI_DIGIT_RANGES = ((0x2488, 0x249B), (0x24F5, 0x24FE))
# 数学运算符整区 U+2200–22FF 由 STIX Two Math 提供（UFO 源码编译），整区替换；
# ∂ U+2202 取 Gowun 的设计。
DEFAULT_STIX_MATH = REPO_ROOT / "external" / "stixfonts" / "source" / "STIXTwoMath.ufo"
STIX_MATH_RANGE = (0x2200, 0x22FF)
STIX_GOWUN_EXCEPTIONS = (0x2202,)
STIX_COPYRIGHT = (
    "Copyright 2001-2021 The STIX Fonts Project Authors "
    "(https://github.com/stipub/stixfonts)"
)
# 纵向参照：∣ ∤ ∥ ∦ 在 STIX 里是 0.90 em 的通高竖线（行高记号），与汉字字面同量级，
# 用它换算缩放；⋀⋁⋂⋃⋿ 是同位大符号，只用来核对落位够不够高。
# ∑ ∏ 一类大运算符本身就超过字面高度，不参与定值。
STIX_BAND_REFS = (0x2223, 0x2224, 0x2225, 0x2226)
STIX_OVERSHOOT_REFS = (0x22C0, 0x22C1, 0x22C2, 0x22C3, 0x22FF)
# 数学轴参照：这几个符号在 STIX 里墨迹严格居中于数学轴，也是成品里 + − = ÷ ×
# 所在的同一条轴；整块按轴落位，算式里的 − 才不会比 + 高半格。
STIX_AXIS_REFS = (0x002B, 0x2212, 0x003D, 0x00F7, 0x00D7)
# 制表符整区 U+2500–257F 从 LXGW WenKai 引入（不取 Gowun，也不取 ChillKai）：Gowun 的
# 格子 942 见方、1 em 下会断；ChillKai 的制表符是从全字库正楷体整区搬来的，其中若干字
# （如 ╴）本身画错，任何对齐/归一都救不回来。LXGW WenKai 的 128 格按 1000 见方自己画，
# 只做一次 em 对齐就能直接拼成表。构建时逐码位现取，默认开启。
SYMTAB_RANGE = (0x2500, 0x257F)
CHILLKAI_COPYRIGHT = "Copyright (c) 2018-2022 ChillType (ChillKai)."


class SymtabImport(NamedTuple):
    """制表符的来源，以及开发时定死的 em 对齐参数。

    这些数值是量完源字体、量完成品 em 框之后写下来的定值：构建时只读取并执行这一次
    变换，不重新推导。源字体换版时（upem 变了）才需要重新定值。
    """

    path: Path
    label: str
    upem: int
    """源字体 upem，构建时仅用于确认源文件没被换过。"""
    scale: float
    """单位换算系数（成品 upem / 源 upem），em 换 em，不是缩放。两边同为 1000 时为 1。"""
    dy: float
    """em 框中心对齐量（成品 em 中心 − 源 em 中心）；x 已对齐，故不设 dx。"""
    copyright: str
    """该来源的版权行，启用时前置到 name ID 0。"""


# LXGW WenKai：upem 1000、OS/2 em 框 −120…880（中心 380）；成品 −150…850（中心 350），
# 且 128 格的墨迹正好落在 0…1000 × −120…880，所以只差 dy = −30，无需单位换算。
LXGW_SYMTAB = SymtabImport(
    path=REPO_ROOT / "external" / "LxgwWenKai" / "fonts" / "TTF" / "LXGWWenKai-Regular.ttf",
    label="LXGW WenKai",
    upem=1000,
    scale=1.0,
    dy=-30.0,
    copyright=(
        "Copyright 2021-2026 LXGW; Copyright 2020 The Klee Project Authors."
    ),
)

# ChillKai：默认关闭，仅作对照。它的 em 框中心 308，故 dy = +42；但它的格子实测 998 见方
# 且与 em 框不同心，只做 em 对齐拼不成表——这正是改投 LXGW 的原因。
CHILLKAI_SYMTAB = SymtabImport(
    path=REPO_ROOT / "external" / "Chillkai-release" / "ChillKai" / "ChillKai.ttf",
    label="ChillKai（legacy，默认关闭）",
    upem=1000,
    scale=1.0,
    dy=42.0,
    copyright=CHILLKAI_COPYRIGHT,
)
STYLE = "Regular"
DIGIT_NAMES = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"

HANGUL_RANGES = (
    (0x1100, 0x11FF),
    (0x3130, 0x318F),
    (0xA960, 0xA97F),
    (0xAC00, 0xD7A3),
    (0xD7B0, 0xD7FF),
)

DONOR_DROP_TABLES = ("GSUB", "GPOS", "GDEF", "DSIG", "vhea", "vmtx")
# 走汉字锚点（供体基线落到「韩文底贴汉字底」处）的码位。
# 默认锚点是拉丁锚点（供体基线落到 zhuque 自己的拉丁基线），只有以下这些
# 「按字面满格设计、与汉字同属一格」的标点/符号改用汉字锚点：
#   * 制表符：满格方框，必须落在字面内；
#   * CJK 标点与全角括号引号：zhuque 自己画在字面中央，实测只有汉字锚点贴合；
#   * 破折号 U+2014：zhuque 画在字面中部；
#   * 带圈/带括号韩文：它们是韩文，跟着韩文走；
#   * 全角符号里供体画成满格记号的那几个（＃（）＊－／＠［＼］｛｜｝～）。
# 、和。 走拉丁锚点：供体把它们画在拉丁基线上，实测与 zhuque 的拉丁基线一致。
# 逗号（, ，）走各自的逗号锚点，见 COMMA_CODEPOINTS。
HAN_ANCHOR_RANGES = (
    (0x2014, 0x2014),  # — 破折号
    (0x2500, 0x257F),  # 制表符
    (0x3003, 0x3003),  # 〃
    (0x3008, 0x3011),  # 〈〉《》「」『』【】
    (0x3013, 0x3015),  # 〓〔〕
    (0x301C, 0x301C),  # 〜
    (0x3200, 0x321C),  # ㈀..㈜带括号韩文
    (0x3260, 0x327B),  # ㉠..㉻带圈韩文
    (0xFF03, 0xFF03),  # ＃
    (0xFF08, 0xFF0A),  # （）＊
    (0xFF0D, 0xFF0D),  # －（，U+FF0C 走逗号锚点，见 COMMA_CODEPOINTS）
    (0xFF0F, 0xFF0F),  # ／
    (0xFF20, 0xFF20),  # ＠
    (0xFF3B, 0xFF3D),  # ［＼］
    (0xFF5B, 0xFF5E),  # ｛｜｝～
)

# 基础字母套系必须同源。西里尔与希腊的复合字冻结见 ``own_script_flatten``，
# 拉丁带附标复合字的附标重排见 ``latin_marks``；两者都由命令行开关启用。

# 韩文字面高度相对汉字体高的上限：缩放后韩文体高 = 该系数 × 汉字体高，不超过 0.99。
HANGUL_BODY_RATIO = 0.99
# 韩文底边锚点：지（U+C9C0）。无收音音节在供体里墨迹底边最高，取它对齐汉字底边，
# 带收音的音节因此落在汉字底边之下。
HANGUL_ANCHOR_CODEPOINT = 0xC9C0
# 逗号锚点：半角与全角逗号按同一位移落到分号的底边高度。
COMMA_CODEPOINTS = (0x002C, 0xFF0C)
# 阿拉伯数字 0–9：字宽统一到最宽的一个，窄的那个按两端 advance 之差右移一半。
DIGIT_CODEPOINTS = tuple(range(0x0030, 0x003A))
SEMICOLON_CODEPOINTS = (0x003B, 0xFF1B)
# 全角空格必须恒为 1 em，否则全角缩进与两端对齐会错位，故不随西文一起换成 Gowun。
IDEOGRAPHIC_SPACE = 0x3000
# 供体自身基线的实测样本：只取平底（不带 overshoot）的拉丁字母。
# 圆形字母（o c e s…）的底边比基线低约 15 em，混进来会把基线估偏。
DONOR_BASELINE_GLYPHS = (
    "H", "I", "E", "T", "M", "N", "X", "Y", "L", "F", "B", "D", "P", "Z",
    "m", "n", "r", "x",
)


def is_hangul_codepoint(cp: int) -> bool:
    return any(lo <= cp <= hi for lo, hi in HANGUL_RANGES)


def uses_han_anchor(cp: int) -> bool:
    """Return True when ``cp`` rides the Han anchor instead of the Latin anchor.

    Hangul always does; so do the ideographic marks listed in
    :data:`HAN_ANCHOR_RANGES`. Everything else -- Latin letters, digits, ASCII
    punctuation, quotes, ellipsis, symbols, fullwidth Latin -- rides the Latin
    anchor so it lines up with zhuque's own Latin baseline.
    """
    if is_hangul_codepoint(cp):
        return True
    return any(lo <= cp <= hi for lo, hi in HAN_ANCHOR_RANGES)


def is_donor_glyph(cp: int) -> bool:
    """Return True when Gowun's glyph for ``cp`` replaces/joins the base.

    Scope is complete on purpose: every Gowun codepoint is adopted, i.e. Latin
    letters (ASCII and accented), digits, Western punctuation, CJK punctuation,
    symbols, fullwidth forms and the Western spaces.

    Only two things stay: Hangul (it has its own channel and its own subset) and
    U+3000 IDEOGRAPHIC SPACE, which must remain exactly 1 em for fullwidth
    indentation and justification.
    """
    if is_hangul_codepoint(cp):
        return False
    return cp != IDEOGRAPHIC_SPACE

COPYRIGHT = (
    "Copyright 2023 JadeFoci; "
    "Copyright 2011 The Alegreya Project Authors; "
    "Copyright 2021 The Gowun Batang Project Authors."
)
SIMONETTA_COPYRIGHT = (
    "Copyright 2011 BrownFox (www.brownfox.org), with Reserved Font Name \"Simonetta\";"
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


def resolve_gowun_source(source: Path, work_root: Path, logger: logging.Logger) -> Path:
    """Return a `.glyphs`/`.glyphspackage` path for Gowun, unzipping if needed.

    The submodule keeps the editable source as ``sources/GowunBatang.zip``
    (14 MB) wrapping ``GowunBatang.glyphs`` (114 MB); a raw ``.glyphs`` path is
    passed through untouched. The extraction is cached under
    ``work_root / inputs`` and refreshed when the zip changes.
    """
    if source.suffix.lower() != ".zip":
        if not source.exists():
            raise FileNotFoundError(f"Gowun source not found: {source}")
        return source

    if not source.is_file():
        raise FileNotFoundError(f"Gowun source archive not found: {source}")

    import zipfile  # noqa: PLC0415

    with zipfile.ZipFile(source) as archive:
        members = [
            info
            for info in archive.infolist()
            if info.filename.lower().endswith(".glyphs")
            and "__MACOSX" not in info.filename
        ]
        if len(members) != 1:
            names = [info.filename for info in archive.infolist()]
            raise RuntimeError(f"{source.name} 里应只有一个 .glyphs，实际：{names}")
        member = members[0]
        target = work_root / "inputs" / Path(member.filename).name
        if _is_fresh(target, (source,)):
            logger.info("复用 Gowun 源解压产物：%s", target)
            return target
        logger.info("解压 %s → %s", member.filename, target)
        target.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(member) as src, target.open("wb") as dst:
            while chunk := src.read(8 << 20):
                dst.write(chunk)
    return target


def compile_gowun_regular(
    source: Path,
    work_root: Path,
    batch_size: int,
    logger: logging.Logger,
    instance: str = GOWUN_INSTANCE,
) -> Path:
    """Compile Gowun-Batang Regular from its Glyphs source.

    The upstream source has two masters (weight 60 / 95); ``instance="Regular"``
    selects the master the Regular instance sits on, so the single-master
    pipeline applies unchanged and no interpolation is invented. The resulting
    TTF is cached under ``work_root / inputs`` and used as the donor.
    """
    glyphs_path = resolve_gowun_source(source, work_root, logger)
    target = work_root / "inputs" / f"GowunBatang-{instance}.ttf"
    if _is_fresh(target, (glyphs_path,)):
        logger.info("复用 Gowun 源编译产物：%s", target)
        return target

    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))
    from FontCompiler import compile_glyphs_to_ttf  # noqa: PLC0415

    logger.info("从源码编译 Gowun %s 实例：%s → %s", instance, glyphs_path, target)
    return compile_glyphs_to_ttf(
        glyphs_path,
        target,
        work_dir=work_root / "gowun-work",
        batch_size=batch_size,
        logger=logger,
        instance=instance,
    )


def compile_stix_math(
    source: Path, work_root: Path, batch_size: int, logger: logging.Logger
) -> Path:
    """Compile STIX Two Math from its UFO source into a TTF, cached under inputs.

    The UFO is a single master with 6,760 glyphs and no feature code. Its
    contours are already final artwork with quadratic segments, so overlap
    removal is switched off: ``booleanOperations`` rejects ``qcurve`` segments,
    and the source carries no overlapping contours to union away.

    ``_is_fresh`` compares mtimes against the UFO directory, ``fontinfo.plist``
    and ``glyphs/``; a submodule update rewrites those, so a changed source
    triggers a rebuild.
    """
    if not source.is_dir():
        raise FileNotFoundError(f"STIX Two Math UFO not found: {source}")
    target = work_root / "inputs" / "STIXTwoMath.ttf"
    sources = (source, source / "fontinfo.plist", source / "glyphs")
    if _is_fresh(target, sources):
        logger.info("复用 STIX Two Math 源编译产物：%s", target)
        return target

    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))
    from FontCompiler import compile_ufo_to_ttf  # noqa: PLC0415

    logger.info("从源码编译 STIX Two Math（UFO）：%s → %s", source, target)
    return compile_ufo_to_ttf(
        source,
        target,
        batch_size=batch_size,
        compile_options={"removeOverlaps": False},
        logger=logger,
    )


def _donor_stamp(donor_path: Path, base_path: Path) -> dict[str, object]:
    """Identity of the inputs a cached donor subset was derived from."""
    return {
        "donor": str(donor_path),
        "donor_size": donor_path.stat().st_size,
        "base": str(base_path),
        "base_size": base_path.stat().st_size,
    }


def _donor_stamp_matches(stamp: Path, donor_path: Path, base_path: Path) -> bool:
    """Return True iff ``stamp`` records exactly these donor/base inputs."""
    if not stamp.is_file():
        return False
    try:
        recorded = json.loads(stamp.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return recorded == _donor_stamp(donor_path, base_path)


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


def prune_foreign_substitutions(
    font: TTFont, adopted_names: set[str], logger: logging.Logger
) -> None:
    """Drop GSUB rules that would swap an adopted (Gowun) glyph for a base one.

    Every Latin letter, digit, Latin punctuation and fullwidth form is Gowun's
    now, but Zhuque's GSUB still knows the Alegreya alternates: ``lnum``/``onum``
    digit sets, ``liga`` ligatures, ``smcp``/``c2sc`` small caps, ``sups``/
    ``subs``/``frac``, ``aalt`` (491 codepoints), ``case``, ``fwid``, and even the
    default-on ``ccmp`` and ``calt``. Leaving those in place means the first
    shaper that touches them drags Alegreya outlines back into Gowun text, so
    any rule whose source is adopted and whose target is not is removed.

    Substitutions that stay are the ones pointing at other adopted glyphs (for
    example ``fwid`` ASCII → fullwidth, both from Gowun).

    Subtables are deep-copied before editing: a lazily decompiled OT table
    writes the original value back on compile (measured on ``Feature``).
    """
    if "GSUB" not in font:
        return
    lookups = font["GSUB"].table.LookupList.Lookup
    per_tag: dict[str, int] = {}
    tags_by_lookup: dict[int, list[str]] = {}
    total = 0
    for record in font["GSUB"].table.FeatureList.FeatureRecord:
        for idx in record.Feature.LookupListIndex:
            tags_by_lookup.setdefault(idx, []).append(record.FeatureTag)

    for index, lookup in enumerate(lookups):
        removed = 0
        new_subtables = []
        for sub in lookup.SubTable:
            kind = type(sub).__name__
            if "Extension" in kind:
                new_subtables.append(sub)
                continue
            sub_copy = copy.deepcopy(sub)
            if hasattr(sub_copy, "mapping") and isinstance(sub_copy.mapping, dict):
                multiple = kind.startswith("Multiple")
                kept = {}
                for src, dst in sub_copy.mapping.items():
                    if src not in adopted_names:
                        kept[src] = dst
                        continue
                    targets = dst if multiple else [dst]
                    if all(t in adopted_names for t in targets):
                        kept[src] = dst
                    else:
                        removed += 1
                sub_copy.mapping = kept
            elif hasattr(sub_copy, "ligatures"):
                kept = {}
                for src, ligs in sub_copy.ligatures.items():
                    if src not in adopted_names:
                        kept[src] = ligs
                        continue
                    alive = [lg for lg in ligs if lg.LigGlyph in adopted_names]
                    removed += len(ligs) - len(alive)
                    if alive:
                        kept[src] = alive
                sub_copy.ligatures = kept
            elif hasattr(sub_copy, "alternates"):
                kept = {}
                for src, alts in sub_copy.alternates.items():
                    if src not in adopted_names:
                        kept[src] = alts
                        continue
                    alive = [a for a in alts if a in adopted_names]
                    removed += len(alts) - len(alive)
                    if alive:
                        kept[src] = alive
                sub_copy.alternates = kept
            new_subtables.append(sub_copy)
        if not removed:
            continue
        lookup.SubTable = new_subtables
        total += removed
        for tag in set(tags_by_lookup.get(index, [])):
            per_tag[tag] = per_tag.get(tag, 0) + removed
    if per_tag:
        summary = "、".join(
            f"{tag} {count}" for tag, count in sorted(per_tag.items(), key=lambda kv: -kv[1])
        )
        logger.info(
            "GSUB 剪掉 %d 条指向基底设计的替换（会切回 Alegreya）：%s（按特性累计计数，"
            "同一 lookup 被多特性共用时会重复计）",
            total,
            summary,
        )


def update_latin_metrics(font: TTFont, logger: logging.Logger) -> None:
    """Write the adopted Latin cap/x height into ``OS/2``.

    ``sCapHeight``/``sxHeight`` describe the Latin letters; once those come from
    Gowun they no longer match Zhuque/Alegreya's 637/452, so they are recomputed
    from the replaced ``H`` and ``x`` instead of being inherited.
    """
    glyf = font["glyf"]
    os2 = font["OS/2"]

    def top(name: str) -> int | None:
        if name not in glyf.glyphs:
            return None
        glyph = glyf[name]
        if glyph.numberOfContours == 0 and not glyph.isComposite():
            return None
        if glyph.isComposite():
            glyph.recalcBounds(glyf)
        return int(glyph.yMax)

    cap, x_height = top("H"), top("x")
    if cap is not None:
        os2.sCapHeight = cap
    if x_height is not None:
        os2.sxHeight = x_height
    logger.info(
        "OS/2 拉丁度量更新：sCapHeight %s、sxHeight %s", os2.sCapHeight, os2.sxHeight
    )


def _flat_glyph(donor_set, name: str, transform: Transform):
    """Draw ``name`` through ``transform`` with components flattened.

    Gowun's ① ㈠ and friends are composites; ``TTGlyphPen`` alone would keep
    references to donor glyph names that do not exist in the merged font, so
    the outline is decomposed before it is rebuilt.
    """
    recorder = DecomposingRecordingPen(donor_set)
    donor_set[name].draw(TransformPen(recorder, transform))
    pen = TTGlyphPen(None)
    recorder.replay(pen)
    return pen.glyph()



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


class DonorTransform(NamedTuple):
    """Gowun → 成品：一个缩放、一个供体基线、四个锚点位移。

    ``scale``         x/y 共用（韩文体高 = ``HANGUL_BODY_RATIO`` × 汉文体高）。
    ``baseline``      供体自身基线，从平底拉丁字母实测，不是 0。
    ``offset_hangul`` 韩文锚点下供体基线落到的 y：令 지（U+C9C0）的墨迹底边与
                      汉字底边齐平，``hx_min - scale * (ji_min - baseline)``。
    ``offset_han``    表意标点锚点下供体基线落到的 y：令供体韩文底边中位数
                      落到汉字底边，``hx_min - scale * (ko_min - baseline)``。
    ``offset_latin``  拉丁锚点下供体基线落到的 y：zhuque 自己的拉丁基线
                      （当前 -12），让西文与 zhuque 原有拉丁逐字对齐。
    ``offset_comma``  逗号锚点下供体基线落到的 y：令半角/全角逗号的底边与分号
                      （; ；）底边齐平，``offset_latin + scale * (semi_min - comma_min)``。

    四个 offset 都是「供体基线最终落在哪」，字形坐标里的平移量分别是
    ``offset - scale * baseline``。``baseline`` 与 ``offset`` 只以这个复合量
    出现，单独改 ``baseline`` 而不改 ``offset`` 不会改变任何轮廓；分开写是为了
    让「基线差」显式可读。

    供体自身的韩文与拉丁共用一条基线，但两者的跨度比例与 zhuque 不同
    （Gowun「拉丁基线→韩文底」173，zhuque「拉丁基线→汉字底」95）。锚韩文底，
    拉丁就整体抬高 68 em；锚拉丁，韩文底就掉到汉字底之下 68 em，所以两者各
    按各的参照对齐。韩文内部还有一层：无收音音节（지、가）墨迹底边最高，
    带收音音节低 60~70 em，韩文锚点取下限最高的 지，带收音音节因此落在汉字
    底边之下。哪些码位走哪个锚点见 ``HAN_ANCHOR_RANGES`` 与
    ``COMMA_CODEPOINTS``。
    """

    scale: float
    baseline: float
    offset_hangul: float
    offset_han: float
    offset_latin: float
    offset_comma: float
    han_body: float
    hangul_body: float

    @property
    def dy_hangul(self) -> float:
        """Raw glyph-space translation for the Hangul anchor (지 bottom)."""
        return self.offset_hangul - self.scale * self.baseline

    @property
    def dy_han(self) -> float:
        """Raw glyph-space translation for the ideographic-punctuation anchor."""
        return self.offset_han - self.scale * self.baseline

    @property
    def dy_latin(self) -> float:
        """Raw glyph-space translation for the Latin anchor."""
        return self.offset_latin - self.scale * self.baseline

    @property
    def dy_comma(self) -> float:
        """Raw glyph-space translation for the comma anchor."""
        return self.offset_comma - self.scale * self.baseline


def _latin_baseline(font: TTFont, who: str) -> float:
    """Return ``font``'s own Latin baseline y, measured from flat-bottom letters.

    Both sources draw their outlines well away from the coordinate origin, so the
    origin cannot be used as the baseline. Only flat-bottom letters are sampled
    (round letters overshoot by ~15 em) and the median is taken so one odd design
    cannot move the estimate.
    """
    glyf = font["glyf"]
    cmap = font.getBestCmap()
    values: list[int] = []
    for char in DONOR_BASELINE_GLYPHS:
        name = cmap.get(ord(char))
        if name is None:
            continue
        glyph = glyf[name]
        if glyph.numberOfContours == 0 and not glyph.isComposite():
            continue
        values.append(int(glyph.yMin))
    if not values:
        raise RuntimeError(
            f"{who} exposes no flat-bottom Latin glyphs; cannot locate its baseline"
        )
    baseline = float(statistics.median(values))
    if not -400.0 < baseline < 400.0:
        raise RuntimeError(f"{who} Latin baseline out of plausible range: {baseline}")
    return baseline


def _glyph_bottom(font: TTFont, codepoint: int, who: str) -> float:
    """Return the ink bottom (``yMin``) of one codepoint's glyph."""
    cmap = font.getBestCmap()
    name = cmap.get(codepoint)
    if name is None:
        raise RuntimeError(
            f"{who} has no glyph for U+{codepoint:04X}; cannot anchor on it"
        )
    glyf = font["glyf"]
    glyph = glyf[name]
    if glyph.isComposite():
        glyph.recalcBounds(glyf)
    if glyph.numberOfContours == 0 and not glyph.isComposite():
        raise RuntimeError(
            f"{who} glyph U+{codepoint:04X} is empty; cannot anchor on it"
        )
    return float(glyph.yMin)


def _shared_bottom(font: TTFont, codepoints: tuple[int, ...], who: str) -> float:
    """Return one ink bottom shared by ``codepoints``; raise if they disagree.

    The comma and semicolon anchors assume the half-width and full-width designs
    bottom out at the same height. Measuring once and asserting keeps a design
    change in the donor from silently skewing one of the two.
    """
    bottoms = {cp: _glyph_bottom(font, cp, who) for cp in codepoints}
    values = set(bottoms.values())
    if len(values) != 1:
        raise RuntimeError(
            f"{who} {', '.join(f'U+{cp:04X}' for cp in codepoints)} "
            f"bottom out at different heights: {bottoms}"
        )
    return values.pop()


def _donor_params(base: TTFont, donor: TTFont) -> DonorTransform:
    """Return ``scale``, ``baseline`` and the four anchor offsets plus body heights.

    ``scale`` comes from the Hangul/Han body-height ratio, ``baseline`` and
    ``offset_latin`` are measured from the two sources, and the remaining three
    offsets close their own anchors:

    ``scale = HANGUL_BODY_RATIO * han_body / hangul_body``
    ``offset_hangul = hx_min - scale * (ji_min - baseline)``
    ``offset_han = hx_min - scale * (ko_min - baseline)``
    ``offset_comma = offset_latin + scale * (semi_min - comma_min)``
    """
    hx_top, hx_min = _body_median(base, lambda cp: 0x4E00 <= cp <= 0x9FFF)
    ko_top, ko_min = _body_median(donor, lambda cp: 0xAC00 <= cp <= 0xD7A3)
    scale = HANGUL_BODY_RATIO * (hx_top - hx_min) / (ko_top - ko_min)
    baseline = _latin_baseline(donor, "donor")
    ji_min = _glyph_bottom(donor, HANGUL_ANCHOR_CODEPOINT, "donor")
    comma_min = _shared_bottom(donor, COMMA_CODEPOINTS, "donor")
    semi_min = _shared_bottom(donor, SEMICOLON_CODEPOINTS, "donor")
    offset_latin = _latin_baseline(base, "zhuque")
    return DonorTransform(
        scale=scale,
        baseline=baseline,
        offset_hangul=hx_min - scale * (ji_min - baseline),
        offset_han=hx_min - scale * (ko_min - baseline),
        offset_latin=offset_latin,
        offset_comma=offset_latin + scale * (semi_min - comma_min),
        han_body=hx_top - hx_min,
        hangul_body=ko_top - ko_min,
    )


def _donor_scale(base: TTFont, donor: TTFont) -> tuple[float, float, float, float]:
    """Return ``(scale, dy, han_body, hangul_body)``.

    Kept for the CI gate (``.github/workflows/fulin-semifang.yml``), which
    recomputes the numbers from source and unpacks four values; ``dy`` is the
    ideographic-punctuation anchor. New code should use :func:`_donor_params`.
    """
    params = _donor_params(base, donor)
    return params.scale, params.dy_han, params.han_body, params.hangul_body


def _verify_anchor(
    font: TTFont, params: DonorTransform, logger: logging.Logger
) -> None:
    """Assert every anchor landed where it should in the merged font."""
    han_top, han_min = _body_median(font, lambda cp: 0x4E00 <= cp <= 0x9FFF)
    ko_top, ko_min = _body_median(font, lambda cp: 0xAC00 <= cp <= 0xD7A3)
    ji_min = _glyph_bottom(font, HANGUL_ANCHOR_CODEPOINT, "merged")
    ji_dev = ji_min - han_min
    if abs(ji_dev) > 1:
        raise RuntimeError(
            "Hangul anchor (지) bottom drifted %.1f em from the Han bottom "
            "(%.1f vs %.1f)" % (ji_dev, ji_min, han_min)
        )
    latin_landing = _latin_baseline(font, "merged")
    if abs(latin_landing - params.offset_latin) > 1:
        raise RuntimeError(
            "Latin baseline landed at %.1f, expected %.1f"
            % (latin_landing, params.offset_latin)
        )
    comma_bottom = _shared_bottom(font, COMMA_CODEPOINTS, "merged")
    semi_bottom = _shared_bottom(font, SEMICOLON_CODEPOINTS, "merged")
    comma_dev = comma_bottom - semi_bottom
    if abs(comma_dev) > 1:
        raise RuntimeError(
            "Comma bottom drifted %.1f em from the semicolon bottom (%.1f vs %.1f)"
            % (comma_dev, comma_bottom, semi_bottom)
        )
    logger.info(
        "锚点校验：지 底 %.1f = 汉字底 %.1f（偏差 %.1f）；逗号底 %.1f = 分号底 %.1f"
        "（偏差 %.1f）；拉丁基线 %.1f（zhuque 原值 %.1f）",
        ji_min,
        han_min,
        ji_dev,
        comma_bottom,
        semi_bottom,
        comma_dev,
        latin_landing,
        params.offset_latin,
    )
    logger.info(
        "韩文底中位数 %.1f（比汉字底低 %.1f）；韩文顶 %.1f / 汉字顶 %.1f",
        ko_min,
        han_min - ko_min,
        ko_top,
        han_top,
    )


def _clone_glyph_for_codepoint(
    font: TTFont,
    codepoint: int,
    shared_name: str,
    donor_name: str,
) -> str:
    """Give ``codepoint`` its own glyph name so a shared slot can hold two designs.

    Zhuque maps both U+2026 (… on the baseline) and U+22EF (⋯ at mid height) to
    the single glyph ``ellipsis``, while Gowun keeps them apart. Appending a new
    name and repointing every cmap subtable for this codepoint lets both designs
    coexist; substituted-by-name references elsewhere keep pointing at the
    original glyph.
    """
    suffix = donor_name if donor_name != shared_name else f"u{codepoint:04X}"
    unique = f"{shared_name}.{suffix}"
    order = font.getGlyphOrder()
    while unique in order:
        unique += ".1"
    order.append(unique)
    font.setGlyphOrder(order)
    font["glyf"].glyphs[unique] = font["glyf"].glyphs[shared_name]
    font["hmtx"].metrics[unique] = font["hmtx"].metrics[shared_name]
    for table in font["cmap"].tables:
        if codepoint in table.cmap:
            table.cmap[codepoint] = unique
    return unique


def unify_digit_advances(
    font: TTFont,
    donor: TTFont,
    donor_cmap: dict[int, str],
    scale: float,
    logger: logging.Logger,
) -> None:
    """Give the adopted digits one common advance, each keeping its own ink offset.

    Gowun draws ``one`` narrower (450 against 540), so ``advance × scale`` alone
    would leave that glyph at 424 while the other nine sit at 509 -- a set whose
    figure widths vary, while FulinSemiFang wants level figures. Every digit
    takes the widest digit's advance, ``round(max advance × scale)``, and a
    digit whose own advance is narrower moves right by half the difference,
    ``(unified - advance) / 2``. The shift is derived from the two advances, so
    the original side bearings keep their asymmetry.
    """
    merged_cmap = font.getBestCmap()
    digit_advances: dict[int, int] = {}
    for cp in DIGIT_CODEPOINTS:
        donor_name = donor_cmap.get(cp)
        if donor_name is None or cp not in merged_cmap:
            continue
        digit_advances[cp] = donor["hmtx"][donor_name][0]
    if len(digit_advances) < 2:
        logger.info("阿拉伯数字：供体带 %d 个，跳过字宽统一", len(digit_advances))
        return

    uniform = round(max(digit_advances.values()) * scale)
    glyf, hmtx = font["glyf"], font["hmtx"]
    moved: list[str] = []
    for cp, advance in digit_advances.items():
        name = merged_cmap[cp]
        current, _lsb = hmtx.metrics[name]
        glyph = glyf[name]
        if current != uniform:
            dx = (uniform - current) / 2
            if glyph.numberOfContours == 0:
                raise ValueError(f"{name} 是空字形，字宽统一需要轮廓")
            glyph.coordinates.translate((dx, 0))
            glyph.coordinates.toInt()
            moved.append(f"{name}{dx:+.1f}")
        glyph.recalcBounds(glyf)
        hmtx.metrics[name] = (uniform, glyph.xMin)

    logger.info(
        "阿拉伯数字字宽统一 %d（%s）", uniform, "、".join(moved) or "各字原本同宽"
    )


def apply_donor_transform(
    font: TTFont,
    donor_path: Path,
    base_path: Path,
    adopted_codepoints: list[int],
    logger: logging.Logger,
    own_script_flatten: bool = True,
    latin_marks: str = "donor",
) -> None:
    """Redraw every adopted Gowun glyph, one anchor per character class.

    Four transforms, all sharing ``scale`` and ``baseline`` and differing only in
    where the donor baseline is placed:

    ``transform_hangul`` Hangul syllables; 지's ink bottom lands on the Han
                        ideograph bottom.
    ``transform_han``    the ideographic marks in :data:`HAN_ANCHOR_RANGES`;
                        their median bottom lands on the Han ideograph bottom,
                        i.e. level with where the Hangul anchor used to sit.
    ``transform_comma``  the commas in :data:`COMMA_CODEPOINTS`; their ink bottom
                        lands on the semicolon bottom.
    ``transform_latin``  everything else; the donor's Latin baseline lands on
                        zhuque's own Latin baseline, so letters, digits and
                        Western punctuation keep zhuque's vertical position.

    The parameters are the ones described by :class:`DonorTransform`; the raw
    glyph-space translation is ``offset - scale * baseline`` per anchor.

    The x and y axes share one factor so Gowun's own aspect ratio survives;
    advance widths (and left side bearings, set to ``xMin``) follow the same
    factor. Scale and all four offsets are recomputed from the source fonts at
    build time instead of hardcoded.
    """
    base = TTFont(str(base_path), lazy=True)
    donor = TTFont(str(donor_path), lazy=True)
    try:
        params = _donor_params(base, donor)
        scale = params.scale
        transform_hangul = Transform(scale, 0, 0, scale, 0, params.dy_hangul)
        transform_han = Transform(scale, 0, 0, scale, 0, params.dy_han)
        transform_comma = Transform(scale, 0, 0, scale, 0, params.dy_comma)
        transform_latin = Transform(scale, 0, 0, scale, 0, params.dy_latin)
        donor_set = donor.getGlyphSet()
        donor_cmap = donor.getBestCmap()
        glyf = font["glyf"]
        hmtx = font["hmtx"]
        merged_cmap = font.getBestCmap()

        # 供体将要顶掉的字形名：西里尔/希腊的基础字母引用了它们，必须先冻结。
        replaced = {merged_cmap[cp] for cp in donor_cmap if cp in merged_cmap}
        replaced |= {merged_cmap[cp] for cp in adopted_codepoints if cp in merged_cmap}
        if own_script_flatten:
            freeze_own_script_composites(font, replaced, logger)

        def redraw(codepoints: list[int], transform: Transform) -> int:
            drawn = 0
            claimed: dict[str, str] = {}
            for cp in codepoints:
                donor_name = donor_cmap.get(cp)
                final_name = merged_cmap.get(cp)
                if donor_name is None or final_name is None:
                    continue
                # One merged glyph name can serve several codepoints (Zhuque
                # shares ``ellipsis`` between U+2026 and U+22EF) while Gowun
                # keeps distinct designs for them. Cloning the glyph and
                # repointing this codepoint keeps both.
                if claimed.setdefault(final_name, donor_name) != donor_name:
                    final_name = _clone_glyph_for_codepoint(
                        font, cp, final_name, donor_name
                    )
                glyph = _flat_glyph(donor_set, donor_name, transform)
                glyph.recalcBounds(glyf)
                glyf.glyphs[final_name] = glyph
                advance, _lsb = donor["hmtx"][donor_name]
                hmtx.metrics[final_name] = (round(advance * scale), glyph.xMin)
                drawn += 1
            return drawn

        hangul_done = redraw(
            [cp for cp in donor_cmap if is_hangul_codepoint(cp)], transform_hangul
        )
        comma_set = set(COMMA_CODEPOINTS)
        adopted_comma = [cp for cp in adopted_codepoints if cp in comma_set]
        adopted_han = [
            cp
            for cp in adopted_codepoints
            if uses_han_anchor(cp) and cp not in comma_set
        ]
        adopted_latin = [
            cp
            for cp in adopted_codepoints
            if not uses_han_anchor(cp) and cp not in comma_set
        ]
        adopted_comma_done = redraw(adopted_comma, transform_comma)
        adopted_han_done = redraw(adopted_han, transform_han)
        adopted_latin_done = redraw(adopted_latin, transform_latin)

        # 数字在 redraw 之后统一字宽：最宽的那个（Gowun 的 540）作准，窄的那个右移一半差值。
        unify_digit_advances(font, donor, donor_cmap, scale, logger)

        # 拉丁带附标复合字：基字已换成供体，附标位移还是基底那一套，按供体自己的
        # 关系重排并展平。必须在全部 redraw 之后，否则重排的是旧轮廓。
        if latin_marks == "donor":
            rebase_latin_composites(font, donor_path, scale, logger)
        else:
            logger.warning("--latin-marks keep：拉丁附标保留基底位移，仅供对照")

        # Gowun 带来的西文附标（五个声调符号与同族的间格附标）：轮廓与字高跟随供体，
        # 字宽原本各自为政（398 / 565 / 600），按墨迹宽度分档收紧并居中。必须在 latin redraw 之后。
        align_spacing_advances(font, logger)

        logger.info(
            "供体参数 s=%.6f  b=%.1f；韩文锚点（지）d_ko=%.3f（dy=%.3f，体高比 %.2f）；"
            "表意标点锚点 d_han=%.3f（dy=%.3f）；逗号锚点 d_com=%.3f（dy=%.3f）；"
            "拉丁锚点 d_lat=%.3f（dy=%.3f）",
            params.scale,
            params.baseline,
            params.offset_hangul,
            params.dy_hangul,
            HANGUL_BODY_RATIO,
            params.offset_han,
            params.dy_han,
            params.offset_comma,
            params.dy_comma,
            params.offset_latin,
            params.dy_latin,
        )
        logger.info(
            "汉字体高 %.0f / 韩文体高 %.0f；重绘：韩文 %d、逗号 %d、表意标点 %d、"
            "拉丁锚点西文数字标点符号 %d（字宽 = Gowun advance × %.4f）",
            params.han_body,
            params.hangul_body,
            hangul_done,
            adopted_comma_done,
            adopted_han_done,
            adopted_latin_done,
            scale,
        )
        _verify_anchor(font, params, logger)
    finally:
        base.close()
        donor.close()


def _outline_bounds(glyph_set, name: str) -> tuple[int, int, int, int] | None:
    """Return the rounded ``(xMin, yMin, xMax, yMax)`` of one outline."""
    pen = BoundsPen(glyph_set)
    glyph_set[name].draw(pen)
    if pen.bounds is None:
        return None
    return tuple(int(round(value)) for value in pen.bounds)


class ChillKaiAnchor(NamedTuple):
    """ChillKai 一组码位的落地参数：一个缩放、一个竖向位移、是否水平居中。"""

    scale: float
    dy: float
    center: bool
    note: str


def _chillkai_anchors(
    font: TTFont, source: TTFont
) -> tuple[ChillKaiAnchor, ChillKaiAnchor]:
    """Derive both digit anchors from references the merged font already has.

    ``⒈–⒛`` are lining "数字 + 句点" pairs, so they are matched to the merged
    digits (same height, same bottom). ``⓵–⓾`` are digits inside a circle, so
    they are matched to the merged ① (same outer diameter, same centre height).
    Nothing is hardcoded: every factor is measured at build time.
    """
    merged_cmap = font.getBestCmap()
    merged_set = font.getGlyphSet()
    chill_cmap = source.getBestCmap()
    chill_set = source.getGlyphSet()

    def bounds(cmap, glyph_set, cp: int, side: str) -> tuple[int, int, int, int]:
        name = cmap.get(cp)
        if name is None:
            raise RuntimeError(f"{side}缺参照码位 U+{cp:04X}，无法确定 ChillKai 落地参数")
        found = _outline_bounds(glyph_set, name)
        if found is None:
            raise RuntimeError(f"{side} U+{cp:04X} 是空字形，不能当参照")
        return found

    period = bounds(chill_cmap, chill_set, 0x2488, "ChillKai ")  # ⒈
    digit = bounds(merged_cmap, merged_set, 0x0031, "成品")  # 1
    scale_period = (digit[3] - digit[1]) / (period[3] - period[1])
    dy_period = digit[1] - period[1] * scale_period

    circle = bounds(chill_cmap, chill_set, 0x24F5, "ChillKai ")  # ⓵
    ring = bounds(merged_cmap, merged_set, 0x2460, "成品")  # ①
    scale_circle = (ring[3] - ring[1]) / (circle[3] - circle[1])
    dy_circle = (ring[1] + ring[3]) / 2 - (circle[1] + circle[3]) / 2 * scale_circle

    return (
        ChillKaiAnchor(scale_period, dy_period, True, "⒈–⒛：对齐成品数字的体高与底边"),
        ChillKaiAnchor(scale_circle, dy_circle, True, "⓵–⓾：对齐成品 ① 的外径与圆心"),
    )


def apply_chillkai_digits(
    font: TTFont, source_path: Path, logger: logging.Logger
) -> list[int]:
    """Fill the circled and dated digits both zhuque and Gowun lack from ChillKai.

    ``⓵–⓾`` / ``⒈–⒛`` only, and only where the merged font is still empty. Each
    group rides its own anchor (see :func:`_chillkai_anchors`) so it lines up
    with the ① and the digits the merged font already carries; the advance stays
    at ChillKai's 1 em and the outline is centred in it.

    Returns the codepoints that were appended.
    """
    source = TTFont(str(source_path), lazy=True)
    try:
        upem_source = source["head"].unitsPerEm
        upem_merged = font["head"].unitsPerEm
        if upem_source != upem_merged:
            raise RuntimeError(
                f"ChillKai upem {upem_source} 与成品 {upem_merged} 不同，追加前需先换算坐标"
            )
        chill_set = source.getGlyphSet()
        chill_cmap = source.getBestCmap()
        merged_cmap = font.getBestCmap()
        order = font.getGlyphOrder()
        taken = set(order)

        period_anchor, circle_anchor = _chillkai_anchors(font, source)
        jobs: list[tuple[int, ChillKaiAnchor]] = []
        for lo, hi in CHILLKAI_DIGIT_RANGES:
            anchor = period_anchor if (lo, hi) == CHILLKAI_DIGIT_RANGES[0] else circle_anchor
            jobs.extend((cp, anchor) for cp in range(lo, hi + 1))

        added: list[int] = []
        for cp, anchor in jobs:
            donor_name = chill_cmap.get(cp)
            if donor_name is None or cp in merged_cmap:
                continue
            outline = _outline_bounds(chill_set, donor_name)
            if outline is None:
                continue
            advance, _lsb = source["hmtx"][donor_name]
            dx = (
                advance / 2 - (outline[0] + outline[2]) / 2 * anchor.scale
                if anchor.center
                else 0.0
            )
            name = _append_chillkai_glyph(
                font,
                chill_set,
                donor_name,
                cp,
                Transform(anchor.scale, 0, 0, anchor.scale, dx, anchor.dy),
                advance,
                order,
                taken,
            )
            merged_cmap[cp] = name
            added.append(cp)

        font.setGlyphOrder(order)
        period_added = sum(1 for cp in added if CHILLKAI_DIGIT_RANGES[0][0] <= cp <= CHILLKAI_DIGIT_RANGES[0][1])
        circle_added = len(added) - period_added
        logger.info(
            "ChillKai：补入带圈带点数字 %d 个（⒈–⒛ %d 个，s=%.4f dy=%.2f；"
            "⓵–⓾ %d 个，s=%.4f dy=%.2f）",
            len(added),
            period_added,
            period_anchor.scale,
            period_anchor.dy,
            circle_added,
            circle_anchor.scale,
            circle_anchor.dy,
        )
        return added
    finally:
        source.close()


class StixMathAnchor(NamedTuple):
    """STIX Two Math 整块的落地参数，以及推导它们时量到的那几个数。"""

    scale: float
    dy: float
    band_height: float
    """参照组 ∣ ∤ ∥ ∦ 的墨迹高度中位（STIX 里为 0.90 em）。"""
    han_body: float
    cap_height: float
    axis: float
    """成品数学轴（+ − = ÷ × 墨迹中心的中位）。"""
    source_axis: float
    """STIX 自己的数学轴（同样的参照组）。"""
    target: str
    """这一版按哪一个高度定标：``han`` 或 ``cap``。"""


def _stix_math_anchor(
    font: TTFont, source: TTFont, logger: logging.Logger
) -> StixMathAnchor:
    """Derive the scale and vertical offset for the whole U+2200–22FF block.

    高度：拿 ∣ ∤ ∥ ∦ 的墨迹高度当中位参照（STIX 把它们画成 0.90 em 的通高竖线，
    是「行高」记号，不是大写字母那种字高记号；⋀⋁⋂⋃ 与 ⋿ 只作旁证，∑ ∏ 本身超过
    字面高度、不参与定值）。参照高度离汉字体高近就对汉字对齐，离成品 H 高近就按
    大写高对齐——两者差 252 单位，选错会整块缩掉近三成。

    竖向：参照组在 STIX 里正好以数学轴为中心（∣ 的墨迹中心 256 ≈ 轴 259），成品
    的 + − = ÷ × 也压在一条轴上。整块按这条轴落位，算式里换用 STIX 的 − 才不会
    比 Gowun 的 + 高出半格；若改按汉字字面（−107…800）对齐，− 要抬 88 单位，中心
    比 + 高 65 单位，算式里直接错位（实测）。
    """
    merged_set = font.getGlyphSet()
    source_set = source.getGlyphSet()
    merged_cmap = font.getBestCmap()
    source_cmap = source.getBestCmap()

    def bounds(cmap, glyph_set, cp: int, side: str) -> tuple[int, int, int, int]:
        name = cmap.get(cp)
        if name is None:
            raise RuntimeError(f"{side}缺参照码位 U+{cp:04X}，无法确定 STIX 落地参数")
        found = _outline_bounds(glyph_set, name)
        if found is None:
            raise RuntimeError(f"{side} U+{cp:04X} 是空字形，不能当参照")
        return found

    def center(cmap, glyph_set, cp: int, side: str) -> float:
        box = bounds(cmap, glyph_set, cp, side)
        return (box[1] + box[3]) / 2

    band = statistics.median(
        bounds(source_cmap, source_set, cp, "STIX ")[3]
        - bounds(source_cmap, source_set, cp, "STIX ")[1]
        for cp in STIX_BAND_REFS
    )
    han_top, han_min = _body_median(font, lambda cp: 0x4E00 <= cp <= 0x9FFF)
    han_body = han_top - han_min
    cap_height = float(
        bounds(merged_cmap, merged_set, 0x0048, "成品")[3]
        - bounds(merged_cmap, merged_set, 0x0048, "成品")[1]
    )

    use_han = abs(band - han_body) < abs(band - cap_height)
    target_height = han_body if use_han else cap_height
    scale = target_height / band
    logger.info(
        "STIX 定标实测：参照组 ∣∤∥∦ 体高 %.0f；成品汉字体高 %.0f（→ scale %.4f）、"
        "H 高 %.0f（→ scale %.4f）；取%s",
        band,
        han_body,
        han_body / band,
        cap_height,
        cap_height / band,
        "汉字高度" if use_han else "大写 H 高度",
    )

    axis = statistics.median(
        center(merged_cmap, merged_set, cp, "成品")
        for cp in STIX_AXIS_REFS
        if cp in merged_cmap
    )
    source_axis = statistics.median(
        center(source_cmap, source_set, cp, "STIX ")
        for cp in STIX_AXIS_REFS
        if cp in source_cmap
    )
    dy = axis - scale * source_axis

    return StixMathAnchor(
        scale=scale,
        dy=dy,
        band_height=band,
        han_body=han_body,
        cap_height=cap_height,
        axis=axis,
        source_axis=source_axis,
        target="han" if use_han else "cap",
    )


def apply_stix_math(
    font: TTFont, source_path: Path, logger: logging.Logger
) -> list[int]:
    """Replace the whole U+2200–22FF block with STIX Two Math.

    Unlike the ChillKai fill it used to get, this is a *replacement*: the block
    is one design from one source, so the 46 operators Gowun carried (∂ aside)
    and the ones zhuque drew are all overwritten. The single exception is
    U+2202 (∂), which stays Gowun's per the design brief.

    Advance widths follow ``round(advance × scale)`` like every other adopted
    glyph; no per-glyph tracking or narrowing is applied.
    """
    source = TTFont(str(source_path), lazy=True)
    try:
        upem_source = source["head"].unitsPerEm
        upem_merged = font["head"].unitsPerEm
        if upem_source != upem_merged:
            raise RuntimeError(
                f"STIX Two Math upem {upem_source} 与成品 {upem_merged} 不同，"
                "替换前需先换算坐标"
            )
        anchor = _stix_math_anchor(font, source, logger)
        transform = Transform(anchor.scale, 0, 0, anchor.scale, 0, anchor.dy)
        src_set = source.getGlyphSet()
        src_cmap = source.getBestCmap()
        merged_cmap = font.getBestCmap()
        order = font.getGlyphOrder()
        taken = set(order)

        installed: list[int] = []
        missing: list[int] = []
        for cp in range(STIX_MATH_RANGE[0], STIX_MATH_RANGE[1] + 1):
            if cp in STIX_GOWUN_EXCEPTIONS:
                continue
            donor_name = src_cmap.get(cp)
            if donor_name is None:
                missing.append(cp)
                continue
            glyph = _flat_glyph(src_set, donor_name, transform)
            advance, _lsb = source["hmtx"][donor_name]
            name = _append_outline(
                font, glyph, cp, round(advance * anchor.scale), order, taken, ".stix"
            )
            merged_cmap[cp] = name
            installed.append(cp)

        font.setGlyphOrder(order)
        keep = " ".join(f"U+{cp:04X}" for cp in STIX_GOWUN_EXCEPTIONS)
        logger.info(
            "数学符号：U+%04X–%04X 整区换 STIX Two Math %d 个（保留 Gowun：%s）；"
            "定标 %s：参照组 ∣∤∥∦ 体高 %.0f → 目标 %.0f，scale=%.6f；"
            "数学轴 %.1f（STIX 轴 %.1f），dy=%.3f",
            STIX_MATH_RANGE[0],
            STIX_MATH_RANGE[1],
            len(installed),
            keep,
            "汉字体高" if anchor.target == "han" else "大写 H 高",
            anchor.band_height,
            anchor.han_body if anchor.target == "han" else anchor.cap_height,
            anchor.scale,
            anchor.axis,
            anchor.source_axis,
            anchor.dy,
        )
        if missing:
            logger.warning(
                "STIX Two Math 缺 %d 个数学符号：%s",
                len(missing),
                " ".join(f"U+{cp:04X}" for cp in missing[:12]),
            )
        return installed
    finally:
        source.close()


def _append_outline(
    font: TTFont,
    glyph,
    cp: int,
    advance: int,
    order: list[str],
    taken: set[str],
    suffix_tag: str = ".chillkai",
) -> str:
    """Install a finished TTGlyph as a new glyph and point ``cp`` at it."""
    glyf = font["glyf"]
    hmtx = font["hmtx"]
    glyph.recalcBounds(glyf)
    name = f"uni{cp:04X}{suffix_tag}"
    suffix = 1
    while name in taken:
        suffix += 1
        name = f"uni{cp:04X}{suffix_tag}{suffix}"
    taken.add(name)
    order.append(name)
    glyf.glyphs[name] = glyph
    hmtx.metrics[name] = (advance, glyph.xMin)
    for table in font["cmap"].tables:
        table.cmap[cp] = name
    return name


def _append_chillkai_glyph(
    font: TTFont,
    chill_set,
    donor_name: str,
    cp: int,
    transform: Transform,
    advance: int,
    order: list[str],
    taken: set[str],
) -> str:
    """Draw one ChillKai outline into the merged font and point ``cp`` at it.

    A fresh glyph name is used every time, so codepoints that shared a Gowun
    glyph keep their own outline after the repoint.
    """
    glyph = _flat_glyph(chill_set, donor_name, transform)
    return _append_outline(font, glyph, cp, advance, order, taken)


def apply_symtab(
    font: TTFont, source: "SymtabImport", logger: logging.Logger
) -> list[int]:
    """Take the whole box-drawing block (U+2500–257F) from ``source``, em-aligned.

    LXGW WenKai draws these 128 cells on a 1000-unit grid with a 1000-tall cell,
    so the block only needs its em frame moved onto the font's own em frame.

    对齐量（``scale`` / ``dy``）是开发时量好写进 :data:`LXGW_SYMTAB` 的定值：**构建时
    只读取参数、执行一次平移换算**，不再从两个字体的 OS/2 现推。在这里重算一遍只会把
    「一次定值」变成「每次构建重新解释一遍」，反而多出漂移的机会。

    Each cell is transplanted exactly as drawn, moved only by that em-frame
    offset; every other property comes from the source design. If a cell looks
    wrong, the fix belongs in the source, not here.

    Unlike :func:`apply_chillkai_numath`, this *replaces* whatever is there: box
    drawing must come from one design or the lines will not join.

    Returns the codepoints installed.
    """
    upem = font["head"].unitsPerEm
    os2 = font["OS/2"]

    src = TTFont(str(source.path), lazy=True)
    try:
        src_upem = src["head"].unitsPerEm
        if src_upem != source.upem:
            raise RuntimeError(
                f"{source.label} upem {src_upem} 与预置 {source.upem} 不符；"
                "源字体可能换过版本，scale/dy 需重新定值"
            )

        src_set = src.getGlyphSet()
        src_cmap = src.getBestCmap()
        merged_cmap = font.getBestCmap()
        order = font.getGlyphOrder()
        taken = set(order)

        installed: list[int] = []
        missing: list[int] = []
        replaced = 0
        for cp in range(SYMTAB_RANGE[0], SYMTAB_RANGE[1] + 1):
            donor_name = src_cmap.get(cp)
            if donor_name is None:
                missing.append(cp)
                continue
            if cp in merged_cmap:
                replaced += 1
            glyph = _flat_glyph(
                src_set,
                donor_name,
                Transform(source.scale, 0, 0, source.scale, 0, source.dy),
            )
            name = _append_outline(
                font, glyph, cp, upem, order, taken, suffix_tag=".symtab"
            )
            merged_cmap[cp] = name
            installed.append(cp)

        font.setGlyphOrder(order)
        logger.info(
            "制表符：从 %s 引入 %d 个（其中顶掉 Gowun %d 个）；"
            "按预置 em 对齐参数平移（换算 ×%.4f、dy %+.0f），"
            "advance 强制 %d，格子 %d…%d 共 1 em",
            source.label,
            len(installed),
            replaced,
            source.scale,
            source.dy,
            upem,
            os2.sTypoDescender,
            os2.sTypoAscender,
        )
        if missing:
            logger.warning(
                "%s 缺 %d 个制表符：%s",
                source.label,
                len(missing),
                " ".join(f"U+{cp:04X}" for cp in missing[:12]),
            )
        return installed
    finally:
        src.close()


def _collect_donor_codepoints(
    base_path: Path, donor_path: Path
) -> tuple[list[int], list[int], int]:
    """Return ``(extraction codepoints, adopted codepoints, unitsPerEm)``.

    ``extraction codepoints`` are what the donor subset must carry: Hangul
    missing from the base plus every adopted Gowun codepoint the base lacks.
    ``adopted codepoints`` lists every Gowun codepoint that is replaced (or
    appended when new); see :func:`is_donor_glyph` for the scope.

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

    hangul = sorted(
        cp for cp in donor_cmap if cp not in base_cmap and is_hangul_codepoint(cp)
    )
    if not hangul:
        raise RuntimeError("Gowun Batang has no Hangul codepoints missing from the base font")

    adopted = sorted(cp for cp in donor_cmap if is_donor_glyph(cp))
    if not adopted:
        raise RuntimeError("Gowun Batang has no non-Hangul codepoints to adopt")
    new_adopted = [cp for cp in adopted if cp not in base_cmap]

    return sorted(hangul + new_adopted), adopted, units_per_em


def _prepare_donor_part(
    donor_path: Path,
    base_path: Path,
    work_dir: Path,
    batch_size: int,
    logger: logging.Logger,
) -> tuple[Path, list[int], list[int]]:
    """Stream-extract the Hangul + adopted-glyph subset from ``donor_path``.

    The result is cached at ``work_dir / donors / <donor_stem>-adopted.ttf``
    next to a ``.stamp.json`` holding the donor's path/size, so switching the
    donor between the compiled source and a prebuilt TTF invalidates the cache
    even when mtimes look older.
    """
    donor_part = work_dir / "donors" / f"{donor_path.stem}-adopted.ttf"
    stamp = donor_part.with_suffix(".stamp.json")
    codepoints, adopted, _ = _collect_donor_codepoints(base_path, donor_path)
    if _is_fresh(donor_part, (donor_path, base_path)) and _donor_stamp_matches(
        stamp, donor_path, base_path
    ):
        logger.info("复用 donor 抽取产物：%s", donor_part)
        return donor_part, codepoints, adopted

    logger.info(
        "从 %s 抽取 %d 个码位（韩文 + 西文/数字/标点/符号）→ %s",
        donor_path.name,
        len(codepoints),
        donor_part,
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
    stamp.write_text(
        json.dumps(
            _donor_stamp(donor_path, base_path), ensure_ascii=False, indent=2
        ),
        encoding="utf-8",
    )
    return donor_part, codepoints, adopted


def set_metadata(
    font: TTFont,
    version_text: str,
    revision: float,
    include_simonetta: bool = False,
    include_chillkai: bool = False,
    include_stix: bool = False,
    extra_copyrights: Sequence[str] = (),
) -> None:
    family = "FulinSemiFang"
    style = STYLE
    prefixes: list[str] = []
    if include_simonetta:
        prefixes.append(SIMONETTA_COPYRIGHT)
    if include_chillkai:
        prefixes.append(CHILLKAI_COPYRIGHT)
    if include_stix:
        prefixes.append(STIX_COPYRIGHT)
    prefixes.extend(extra_copyrights)
    copyright_text = " ".join([*prefixes, COPYRIGHT])
    names = {
        0: copyright_text,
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
    base_path: Path | None = None,
    adopted_codepoints: list[int] | None = None,
    outline_donor: Path | None = None,
    chillkai_source: Path | None = None,
    compose_numbers: bool = False,
    paren_ideographs: bool = False,
    circled_ideographs: bool = False,
    symbol_anchor: bool = False,
    zhuyin_source: Path | None = None,
    stix_source: Path | None = None,
    stix_enclosed_source: Path | None = None,
    symtab_source: SymtabImport | None = None,
    own_script_flatten: bool = True,
    latin_marks: str = "donor",
    roman_xi: bool = False,
):
    """Build the transform callable passed to ``append_ttf``.

    Runs the shared Gowun scale for every adopted glyph, optional Simonetta
    digits, the optional ChillKai digit fill, the STIX Two Math operator block,
    the box-drawing redraw, feature neutralisation, Latin OS/2 metrics,
    missing-codepoint verification and writes font metadata before save.

    ``outline_donor`` is the *full* Gowun Batang file: codepoints the base
    already carries are never extracted into the donor subset, so their
    outlines must be read from the source, not from the subset.
    """
    adopted = adopted_codepoints or []

    def finalize(font: TTFont) -> None:
        if outline_donor is not None and base_path is not None:
            apply_donor_transform(
                font,
                outline_donor,
                base_path,
                adopted,
                logger,
                own_script_flatten=own_script_flatten,
                latin_marks=latin_marks,
            )
        if digit_source is not None:
            # 可选旧方案：显式给出 --simonetta 时，Simonetta 数字覆盖 Gowun 数字。
            replace_simonetta_digits(font, digit_source, logger)
        if compose_numbers:
            # ⒈–⒛ 与 🄀–🄊：用成品自己的数字与句点／逗点拼出，排在 ChillKai 补字之前，
            # 让 ChillKai 那一步只剩带圈数字 ⓵–⓾。
            compose_number_punctuation(font, logger)
        if paren_ideographs:
            # ㈠–㈩：括号取自 ⑴，汉字取 一–十，按括号内最高数字定标后居中放入。
            compose_parenthesized_ideographs(font, logger)
        if circled_ideographs:
            # ㊀–㊉：圆圈取自 ①，汉字取 一–十，按内圆直径定标后居中放入。
            compose_circled_ideographs(font, logger)
        if chillkai_source is not None:
            # 第三来源：只补 zhuque / Gowun 都缺的带圈带点数字。
            apply_chillkai_digits(font, chillkai_source, logger)
        if symbol_anchor:
            # 第三套 dy：箭头、方块图形与带圈数字整族（含刚引入的 ⓵–⓾）整组同移，
            # 必须排在 ChillKai 补字之后，否则那十个字形还没进来。
            apply_symbol_anchor(font, logger)
        if zhuyin_source is not None:
            # 注音符号与 々：zhuque 与 Gowun 都没有，按大写字母高度从 ChillKai 引入。
            apply_chillkai_zhuyin(font, zhuyin_source, logger, CHILLKAI_ZHUYIN_FIT)
        if stix_source is not None:
            # 数学运算符整区换成 STIX Two Math（∂ 除外），必须排在 Gowun 之后。
            apply_stix_math(font, stix_source, logger)
        if stix_enclosed_source is not None:
            # 带点序号 ⒈–⒛：zhuque 与 Gowun 都没有，按数字 1 的高度从 STIX 引入。
            apply_stix_enclosed_numbers(font, stix_enclosed_source, logger, ENCLOSED_FIT)
        if symtab_source is not None:
            # 制表符整区从 LXGW WenKai 引入，只做 em 对齐，不与 Gowun / ChillKai 混用。
            apply_symtab(font, symtab_source, logger)
        if roman_xi:
            # 罗马数字 Ⅺ Ⅻ 与 ⅺ ⅻ：以 Ⅵ / ⅵ 里 Ⅰ / ⅰ 的位置为基准，用 Ⅹ / ⅹ 替换前导字母拼装，
            # 排在所有换字之后。
            add_missing_roman_numerals(font, logger, lowercase=True)
        merged_cmap = font.getBestCmap()
        adopted_names = {merged_cmap[cp] for cp in adopted if cp in merged_cmap}
        prune_foreign_substitutions(font, adopted_names, logger)
        update_latin_metrics(font, logger)
        missing = [cp for cp in codepoints if cp not in merged_cmap]
        if missing:
            raise RuntimeError(
                f"missing {len(missing)} mappings after merge; "
                f"first missing: U+{missing[0]:04X}"
            )
        missing_adopted = [cp for cp in adopted if cp not in merged_cmap]
        if missing_adopted:
            raise RuntimeError(
                f"missing {len(missing_adopted)} adopted mappings after merge; "
                f"first missing: U+{missing_adopted[0]:04X}"
            )
        set_metadata(
            font,
            version_text,
            revision,
            digit_source is not None,
            chillkai_source is not None or zhuyin_source is not None,
            include_stix=stix_source is not None or stix_enclosed_source is not None,
            extra_copyrights=(symtab_source.copyright,)
            if symtab_source is not None
            else (),
        )
        logger.info(
            "%s 合并后校验通过：%d 个抽取码位、%d 个采纳码位",
            STYLE,
            len(codepoints),
            len(adopted),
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
        help=(
            "prebuilt Zhuque TTF（直接给成品字形，跳过 FontCompiler 源码编译）；"
            "与 --regular 一起给即可整条链路走 TTF 直抽，用于快速试参数"
        ),
    )
    parser.add_argument(
        "--gowun-source",
        type=Path,
        default=DEFAULT_GOWUN_SOURCE,
        help=(
            "Gowun Glyphs source (.glyphs, .glyphspackage or the upstream .zip); "
            "compiled to a Regular-instance TTF, which becomes the donor"
        ),
    )
    parser.add_argument(
        "--gowun-instance",
        default=GOWUN_INSTANCE,
        help="Glyphs instance to export from the Gowun source (default: Regular)",
    )
    parser.add_argument(
        "--regular",
        type=Path,
        help=(
            "prebuilt GowunBatang-Regular.ttf（直接当 donor，跳过源码编译）；"
            "与 --base 一起给即可整条链路走 TTF 直抽"
        ),
    )
    parser.add_argument(
        "--simonetta",
        type=Path,
        nargs="?",
        const=DEFAULT_SIMONETTA,
        help=(
            "optional Simonetta Regular source (.ttf or split .ttx); bare flag uses the "
            "bundled ttx. When given, its digits override Gowun's U+0030–U+0039 "
            "(legacy scheme, off by default)"
        ),
    )
    parser.add_argument(
        "--chillkai-digits",
        dest="chillkai_digits",
        type=Path,
        nargs="?",
        const=DEFAULT_CHILLKAI,
        help=(
            "从 ChillKai 补 zhuque 与 Gowun 都缺的带圈带点数字："
            "⓵–⓾（U+24F5–24FE）、⒈–⒛（U+2488–249B）。裸开关用仓库内"
            " ChillKai.ttf，也可显式给路径"
        ),
    )
    parser.add_argument(
        "--compose-numbers",
        dest="compose_numbers",
        action=argparse.BooleanOptionalAction,
        default=False,
        help=(
            "⒈–⒛（U+2488–249B）与 🄀–🄊（U+1F100–1F10A）改用成品自己的数字与"
            "句点／逗点拼出（默认关闭）：⒈ = 1 + .、⒛ = 2 + 0 + .、🄊 = 9 + ,，"
            "位置按各部件 advance 累加，整字 advance 为部件之和，墨迹高度与笔画继承"
            "本字体数字。打开后 ⒈–⒛ 不再取 ChillKai，--chillkai-digits 只剩带圈"
            "数字 ⓵–⓾"
        ),
    )
    parser.add_argument(
        "--paren-ideographs",
        dest="paren_ideographs",
        action=argparse.BooleanOptionalAction,
        default=False,
        help=(
            "㈠–㈩（U+3220–3229）用 ⑴ 的括号与成品自己的 一–十 拼出（默认关闭）："
            "括号原样搬用、位置不动；统一放大比取「⑴–⒇ 括号内最高数字的墨迹高 ÷ "
            "一–十 里最高者的墨迹高」，再按墨迹中心放进括号内侧空间，整字 advance "
            "与 ⑴ 相同"
        ),
    )
    parser.add_argument(
        "--circled-ideographs",
        dest="circled_ideographs",
        action=argparse.BooleanOptionalAction,
        default=False,
        help=(
            "㊀–㊉（U+3280–3289）用 ① 的圆圈与成品自己的 一–十 拼出（默认关闭）："
            "圆环原样搬用、位置不动；统一放大比取「内圆直径 × 0.92 ÷ 一–十 里墨迹"
            "对角最长者的对角线」，再按墨迹中心放进圆圈，整字 advance 与 ① 相同"
        ),
    )
    parser.add_argument(
        "--symbol-anchor",
        dest="symbol_anchor",
        action=argparse.BooleanOptionalAction,
        default=False,
        help=(
            "第三套 dy（默认关闭）：箭头 ←→↑↓、方块图形 ■□▲▼◆◇ 与带圈数字整族"
            "（①–⑳、⓪、⑴–⒇、❶–❿、⓵–⓾、㈠–㊉）整组平移同一个 dy，"
            "该 dy 由「汉字正身中线 − ① 的墨迹中心」推出；⓵–⓾ 的 advance 同时"
            "统一到 ① 的 advance"
        ),
    )
    parser.add_argument(
        "--chillkai-zhuyin",
        dest="chillkai_zhuyin",
        type=Path,
        nargs="?",
        const=DEFAULT_CHILLKAI,
        help=(
            "从 ChillKai 引入注音符号 ㄅ–ㄩ（U+3105–3129）与汉字迭号 々"
            "（U+3005）：zhuque 与 Gowun 都没有这批字。落地参数按 ChillKai 常的"
            "墨迹高度对成品的 H 定标，左右归 em 中心、竖直中心对 H，一次拟合后"
            "构建只读取。裸开关用仓库内"
            " ChillKai.ttf，也可显式给路径（默认关闭）"
        ),
    )
    parser.add_argument(
        "--stix-math",
        dest="stix_math",
        type=Path,
        nargs="?",
        const=DEFAULT_STIX_MATH,
        default=DEFAULT_STIX_MATH,
        help=(
            "数学运算符整区 U+2200–22FF 从 STIX Two Math 引入（默认开启，∂ U+2202 "
            "仍取 Gowun）：由 UFO 源码编译成 TTF，整区替换。裸开关用仓库内"
            " STIXTwoMath.ufo，也可显式给路径"
        ),
    )
    parser.add_argument(
        "--no-stix-math",
        dest="stix_math",
        action="store_const",
        const=None,
        help="数学运算符保留 Gowun 的（本区 Gowun 实有 47 个，其余仍空，仅供对照）",
    )
    parser.add_argument(
        "--stix-enclosed-numbers",
        dest="stix_enclosed_numbers",
        type=Path,
        nargs="?",
        const=DEFAULT_STIX_MATH,
        default=None,
        help=(
            "从 STIX Two Math 引入带点序号 ⒈–⒛（U+2488–249B）作为可选来源：20 个字共用"
            "一套参数——按数字 1 的墨迹高对齐成品数字（scale 与 dy 一次拟合，构建只"
            "读取），字宽按源 advance 等比。默认的这批仍由 --chillkai-digits 从"
            " ChillKai 补入，两个开关同时给出时以这里为准（默认关闭）"
        ),
    )
    parser.add_argument(
        "--lxgw-symtab",
        dest="lxgw_symtab",
        type=Path,
        nargs="?",
        const=LXGW_SYMTAB.path,
        default=LXGW_SYMTAB.path,
        help=(
            "制表符区 U+2500–257F 从 LXGW WenKai 引入（默认开启）：只做单位换算与"
            " em 框中心对齐（现为 dy=-30），字形照源设计。裸开关用仓库内"
            " LXGWWenKai-Regular.ttf，也可显式给路径"
        ),
    )
    parser.add_argument(
        "--no-lxgw-symtab",
        dest="lxgw_symtab",
        action="store_const",
        const=None,
        help="不引入制表符（保留 Gowun 的 942 格旧件，1 em 下会断线，仅供对照）",
    )
    parser.add_argument(
        "--chillkai-symtab",
        dest="chillkai_symtab",
        type=Path,
        nargs="?",
        const=CHILLKAI_SYMTAB.path,
        default=None,
        help=(
            "legacy：制表符改从 ChillKai 引入（默认关闭，仅作对照）。它的制表符是从"
            "全字库正楷体整区搬来的，其中若干字本身画错，只做 em 对齐拼不成表"
        ),
    )
    parser.add_argument(
        "--own-script-flatten",
        dest="own_script_flatten",
        action=argparse.BooleanOptionalAction,
        default=True,
        help=(
            "换供体前把西里尔、希腊的基础字母复合字就地展平（默认开启），"
            "锁住基底自身的轮廓；关掉时这些字母会跟着供体变成另一种字"
        ),
    )
    parser.add_argument(
        "--latin-marks",
        choices=("donor", "keep"),
        default="donor",
        help=(
            "拉丁带附标复合字的附标位置：donor 按供体自己的基字—附标关系重排并展平"
            "（默认），keep 保留基底原位移仅供对照"
        ),
    )
    parser.add_argument(
        "--roman-xi",
        action=argparse.BooleanOptionalAction,
        default=False,
        help=(
            "补罗马数字 Ⅺ Ⅻ 与 ⅺ ⅻ（U+216A/B、U+217A/B）：以 Ⅵ / ⅵ 里 Ⅰ / ⅰ 的位置为基准，"
            "用 Ⅹ / ⅹ 替换前导字母拼装（默认关闭）"
        ),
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

    if args.regular is not None:
        donor_ttf = args.regular.resolve()
        if not donor_ttf.is_file():
            raise FileNotFoundError(f"prebuilt Gowun TTF not found: {donor_ttf}")
        logger.warning("使用既有 Gowun 成品、跳过源码编译：%s", donor_ttf)
    else:
        donor_ttf = compile_gowun_regular(
            args.gowun_source.resolve(),
            work_root,
            args.batch_size,
            logger,
            instance=args.gowun_instance,
        )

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

    logger.info(
        "模式：%s（基底 %s / 供体 %s）",
        "TTF 直抽、不走源码编译"
        if args.base is not None and args.regular is not None
        else "源码编译"
        if args.base is None and args.regular is None
        else "混合：一侧用既有 TTF、一侧编译源码",
        base_path.name,
        donor_ttf.name,
    )

    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))
    from FontCompiler.merge import append_ttf  # noqa: PLC0415

    version_text, revision = parse_version(args.version)
    simonetta_ttf = (
        assemble_simonetta_ttf(args.simonetta.resolve(), work_root, logger)
        if args.simonetta is not None
        else None
    )
    if simonetta_ttf is None:
        logger.info("数字取 Gowun（未指定 --simonetta，Simonetta 旧方案不启用）")
    chillkai_ttf = None
    if args.chillkai_digits is not None:
        chillkai_ttf = args.chillkai_digits.resolve()
        if not chillkai_ttf.is_file():
            raise FileNotFoundError(f"ChillKai TTF not found: {chillkai_ttf}")
        logger.info("启用 ChillKai 补字（带圈带点数字）：%s", chillkai_ttf)
    zhuyin_ttf = None
    if args.chillkai_zhuyin is not None:
        zhuyin_ttf = args.chillkai_zhuyin.resolve()
        if not zhuyin_ttf.is_file():
            raise FileNotFoundError(f"ChillKai TTF not found: {zhuyin_ttf}")
        logger.info(
            "启用 ChillKai 补字（注音符号与 々，%d 段码位；对 H 高度定标 s=%.6f）",
            len(ZHUYIN_RANGES),
            CHILLKAI_ZHUYIN_FIT.scale,
        )
    stix_ttf = None
    if args.stix_math is not None:
        stix_path = args.stix_math.resolve()
        stix_ttf = compile_stix_math(stix_path, work_root, args.batch_size, logger)
        logger.info(
            "启用 STIX Two Math：U+%04X–%04X 整区替换（保留 Gowun：%s）",
            STIX_MATH_RANGE[0],
            STIX_MATH_RANGE[1],
            " ".join(f"U+{cp:04X}" for cp in STIX_GOWUN_EXCEPTIONS),
        )
    else:
        logger.warning("--no-stix-math：数学运算符保留 Gowun 的，仅供对照")
    stix_enclosed_ttf = None
    if args.stix_enclosed_numbers is not None:
        enclosed_path = args.stix_enclosed_numbers.resolve()
        stix_enclosed_ttf = compile_stix_math(
            enclosed_path, work_root, args.batch_size, logger
        )
        logger.info(
            "启用 STIX Two Math 带点序号：U+%04X–%04X 共 %d 个，对齐数字 1 "
            "（scale %.6f、dy %+.1f）",
            ENCLOSED_NUMBERS[0],
            ENCLOSED_NUMBERS[-1],
            len(ENCLOSED_NUMBERS),
            ENCLOSED_FIT.scale,
            ENCLOSED_FIT.dy,
        )
    symtab_source = None
    if args.lxgw_symtab is not None:
        path = args.lxgw_symtab.resolve()
        if not path.is_file():
            raise FileNotFoundError(f"LXGW WenKai TTF not found: {path}")
        symtab_source = LXGW_SYMTAB._replace(path=path)
        logger.info(
            "启用制表符：从 %s 引入 U+2500–257F，只做 em 对齐（dy %+.0f）",
            path,
            LXGW_SYMTAB.dy,
        )
    elif args.chillkai_symtab is not None:
        path = args.chillkai_symtab.resolve()
        if not path.is_file():
            raise FileNotFoundError(f"ChillKai TTF not found: {path}")
        symtab_source = CHILLKAI_SYMTAB._replace(path=path)
        logger.warning(
            "启用 legacy 制表符来源 %s（其字形有错，仅作对照）", path
        )
    else:
        logger.warning("--no-lxgw-symtab：制表符保留 Gowun 的（1 em 下会断线，仅供对照）")

    logger.info(
        "基础字母同源：自有文种冻结 %s（%d 段码位）；拉丁附标 %s",
        "开" if args.own_script_flatten else "关",
        len(FREEZE_RANGES),
        "按供体关系重排并展平" if args.latin_marks == "donor" else "保留基底位移",
    )

    donor_part, codepoints, adopted = _prepare_donor_part(
        donor_ttf, base_path, work_root, args.batch_size, logger
    )
    output = output_dir / f"FulinSemiFang-{STYLE}.ttf"
    logger.info(
        "追加 %s donor → %s（%d 个抽取码位，采纳范围 %d 个）",
        STYLE,
        output,
        len(codepoints),
        len(adopted),
    )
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
            digit_source=simonetta_ttf,
            base_path=base_path,
            adopted_codepoints=adopted,
            outline_donor=donor_ttf,
            chillkai_source=chillkai_ttf,
            compose_numbers=args.compose_numbers,
            paren_ideographs=args.paren_ideographs,
            circled_ideographs=args.circled_ideographs,
            symbol_anchor=args.symbol_anchor,
            zhuyin_source=zhuyin_ttf,
            stix_source=stix_ttf,
            stix_enclosed_source=stix_enclosed_ttf,
            symtab_source=symtab_source,
            own_script_flatten=args.own_script_flatten,
            latin_marks=args.latin_marks,
            roman_xi=args.roman_xi,
        ),
        logger=logger,
    )

    logger.info(
        "Done in %.1f seconds: %s", time.perf_counter() - started, output_dir
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
