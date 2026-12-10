#!/usr/bin/env python3
"""Build FulinSemiFang (Regular only) by replacing Zhuque's Latin, digits and
symbols with Gowun Batang, and adding Gowun Batang Hangul.

Zhuque Fangsong is compiled from its Glyphs source with ``src/FontCompiler``
(batched, low peak memory) unless a prebuilt TTF is supplied via ``--base``.
Every non-Hangul Gowun glyph (Latin letters, digits, punctuation, symbols,
fullwidth forms, spaces) plus Gowun's Hangul is extracted with
``FontCompiler.extract_ttf`` (streaming, low memory) and either appended or
redrawn in place via ``FontCompiler.append_ttf``.

Every adopted Gowun glyph rides on one shared conversion: the Hangul
body-height ratio sets ``scale`` and ``dy``, and all other glyphs reuse exactly
that transform (width follows ``advance × scale``, no per-glyph correction).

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

from fontTools.ttLib import TTFont
from fontTools.misc.transform import Transform
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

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
# 韩文字面高度相对汉字体高的上限：缩放后韩文体高 = 该系数 × 汉字体高，不超过 0.99。
HANGUL_BODY_RATIO = 0.99
# 全角空格必须恒为 1 em，否则全角缩进与两端对齐会错位，故不随西文一起换成 Gowun。
IDEOGRAPHIC_SPACE = 0x3000


def is_hangul_codepoint(cp: int) -> bool:
    return any(lo <= cp <= hi for lo, hi in HANGUL_RANGES)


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


def _donor_scale(base: TTFont, donor: TTFont) -> tuple[float, float, float, float]:
    """Return ``(scale, dy, han_body, hangul_body)`` computed from the sources."""
    hx_top, hx_min = _body_median(base, lambda cp: 0x4E00 <= cp <= 0x9FFF)
    ko_top, ko_min = _body_median(donor, lambda cp: 0xAC00 <= cp <= 0xD7A3)
    scale = HANGUL_BODY_RATIO * (hx_top - hx_min) / (ko_top - ko_min)
    # 底边中位对齐汉字底部：缩放后韩文底部 = ko_min * scale，平移到 hx_min。
    dy = hx_min - ko_min * scale
    return scale, dy, hx_top - hx_min, ko_top - ko_min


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


def apply_donor_transform(
    font: TTFont,
    donor_path: Path,
    base_path: Path,
    adopted_codepoints: list[int],
    logger: logging.Logger,
) -> None:
    """Redraw every adopted Gowun glyph with one shared transform.

    Hangul is scaled to ``HANGUL_BODY_RATIO`` of the Han body height and the
    whole group is shifted down so its median bottom lines up with the Han
    ideograph bottom. Latin letters, digits, punctuation and symbols ride on
    exactly the same ``scale``/``dy``: the conversion method is not modified,
    only extended to every Gowun glyph.

    The x and y axes share one factor so Gowun's own aspect ratio survives;
    advance widths (and left side bearings, set to ``xMin``) follow the same
    factor. Scale and shift are recomputed from the source fonts at build time
    instead of hardcoded.
    """
    base = TTFont(str(base_path), lazy=True)
    donor = TTFont(str(donor_path), lazy=True)
    try:
        scale, dy, han_body, hangul_body = _donor_scale(base, donor)
        donor_set = donor.getGlyphSet()
        donor_cmap = donor.getBestCmap()
        glyf = font["glyf"]
        hmtx = font["hmtx"]
        merged_cmap = font.getBestCmap()

        def redraw(codepoints: list[int]) -> int:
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
                glyph = _flat_glyph(
                    donor_set, donor_name, Transform(scale, 0, 0, scale, 0, dy)
                )
                glyph.recalcBounds(glyf)
                glyf.glyphs[final_name] = glyph
                advance, _lsb = donor["hmtx"][donor_name]
                hmtx.metrics[final_name] = (round(advance * scale), glyph.xMin)
                drawn += 1
            return drawn

        hangul_done = redraw(
            [cp for cp in donor_cmap if is_hangul_codepoint(cp)]
        )
        adopted_done = redraw(adopted_codepoints)

        logger.info(
            "供体缩放 %.4f、整组下移 %.1f（韩文体高比 %.2f，底边对齐；汉字体高 %.0f / 韩文体高 %.0f）",
            scale,
            dy,
            HANGUL_BODY_RATIO,
            han_body,
            hangul_body,
        )
        logger.info(
            "按同一变换重绘：韩文 %d、西文/数字/标点/符号 %d（字宽 = Gowun advance × %.4f）",
            hangul_done,
            adopted_done,
            scale,
        )
    finally:
        base.close()
        donor.close()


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
    font: TTFont, version_text: str, revision: float, include_simonetta: bool = False
) -> None:
    family = "FulinSemiFang"
    style = STYLE
    copyright_text = COPYRIGHT
    if include_simonetta:
        copyright_text = COPYRIGHT.replace(
            "Copyright 2021 The Gowun Batang Project Authors.",
            f"{SIMONETTA_COPYRIGHT} Copyright 2021 The Gowun Batang Project Authors.",
        )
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
):
    """Build the transform callable passed to ``append_ttf``.

    Runs the shared Gowun scale for every adopted glyph, optional Simonetta
    digits, feature neutralisation, Latin OS/2 metrics, missing-codepoint
    verification and writes font metadata before save.

    ``outline_donor`` is the *full* Gowun Batang file: codepoints the base
    already carries are never extracted into the donor subset, so their
    outlines must be read from the source, not from the subset.
    """
    adopted = adopted_codepoints or []

    def finalize(font: TTFont) -> None:
        if outline_donor is not None and base_path is not None:
            apply_donor_transform(font, outline_donor, base_path, adopted, logger)
        if digit_source is not None:
            # 可选旧方案：显式给出 --simonetta 时，Simonetta 数字覆盖 Gowun 数字。
            replace_simonetta_digits(font, digit_source, logger)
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
        set_metadata(font, version_text, revision, digit_source is not None)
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
        help="prebuilt Zhuque TTF; when given, FontCompiler is skipped",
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
            "prebuilt GowunBatang-Regular.ttf; when given, source compilation is "
            "skipped (fallback for offline comparison only)"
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
            simonetta_ttf,
            base_path,
            adopted,
            donor_ttf,
        ),
        logger=logger,
    )

    logger.info(
        "Done in %.1f seconds: %s", time.perf_counter() - started, output_dir
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
