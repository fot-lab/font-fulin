"""拉丁带附加符号的复合字：按 Gowun 自己的关系重排附标，并展平成一个简单轮廓。

背景：成品里拉丁基字母取自 Gowun，附标却可能还是 zhuque 那一套。Gowun 把预组合
字形直接画成简单轮廓（ā ē ě…），而它没有的那几个（ǎ ǐ ǒ ǔ 之类）在基底里仍是
复合字：组件名照旧、基字轮廓已被换成 Gowun、附标的位移却留着 zhuque 的数值。
两套字体对附标原点的约定差一个常量（zhuque 附标墨迹中心约 199、Gowun 约 300），
于是这些字整体右移，看上去「标不正」。

这里做两件事：

1. 从供体自己的预组合字反推每个附标与基字的关系 —— 附标墨迹中心相对基字墨迹
   中心的水平位移、以及附标与基字顶边（上标）或底边（下标）的间距，按附标取
   中位数。这样位移不是猜的，而是 Gowun 自己在同类字里用的值。
2. 用这个关系重排复合字里附标组件的位移，随后把整字展平成简单轮廓，并按基字
   的字宽写回 advance，让 ǎ 与 ā、ǐ 与 ī 在同一套尺寸里。

只处理「基字已被供体替换、且带附标组件」的拉丁复合字；其基字母与附标的来源
因此固定在同一套系统内，后续不会再被任何组件替换改写。
"""

from __future__ import annotations

import logging
import statistics
import unicodedata
from pathlib import Path
from typing import Sequence

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

try:  # build.py 以脚本方式运行时，同目录模块直接可用
    from own_script_flatten import flatten_glyph, in_ranges
except ImportError:  # pragma: no cover - 以包方式导入时
    from .own_script_flatten import flatten_glyph, in_ranges

# 拉丁字母所在的区块：基本区到拉丁扩展 B、扩展附加、扩展 C/D、拉丁连字。
LATIN_RANGES: tuple[tuple[int, int], ...] = (
    (0x0041, 0x024F),
    (0x1E00, 0x1EFF),
    (0x2C60, 0x2C7F),
    (0xA720, 0xA7FF),
    (0xFB00, 0xFB06),
)
# 组合附标区：上标与下标都在这段里。
MARK_RANGES: tuple[tuple[int, int], ...] = ((0x0300, 0x036F),)
# 判断某条轮廓属于附标还是基字时，允许的纵向重叠量（1/1000 em）。
_SPLIT_TOLERANCE = 20
# 附标名可能带 .case / .alt 之类的变体后缀，比对前统一剥掉。
_VARIANT_SUFFIXES = (".case", ".alt", ".salt", ".ss01", ".ss02")


def _contour_bounds(glyph_set, name: str) -> list[tuple[float, float, float, float]]:
    """Return one bbox per contour of ``name``, components decomposed."""
    pen = DecomposingRecordingPen(glyph_set)
    glyph_set[name].draw(pen)
    boxes: list[list[float]] = []
    cur: list[float] | None = None
    for op, args in pen.value:
        if op == "moveTo":
            if cur is not None:
                boxes.append(cur)
            x, y = args[0]
            cur = [x, y, x, y]
        elif op in ("lineTo", "qCurveTo", "curveTo"):
            for point in args:
                if point is None:  # 全曲点的闭合轮廓用 None 收尾
                    continue
                cur[0] = min(cur[0], point[0])
                cur[1] = min(cur[1], point[1])
                cur[2] = max(cur[2], point[0])
                cur[3] = max(cur[3], point[1])
        elif op == "closePath" and cur is not None:
            boxes.append(cur)
            cur = None
    if cur is not None:
        boxes.append(cur)
    return [tuple(b) for b in boxes]


def _glyph_bounds(font: TTFont, name: str) -> tuple[float, float, float, float] | None:
    glyf = font["glyf"]
    glyph = glyf[name]
    if glyph.isComposite():
        glyph.recalcBounds(glyf)
    if glyph.numberOfContours == 0 and not glyph.isComposite():
        return None
    return (glyph.xMin, glyph.yMin, glyph.xMax, glyph.yMax)


def _norm_name(name: str) -> str:
    for suffix in _VARIANT_SUFFIXES:
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return name


class MarkRelation:
    """一个附标相对基字的位置关系（供体自己的值，单位是供体 em）。

    ``above`` 记录它是写在基字上方还是下方；上标的 ``gap`` 是附标底边到基字顶边
    的距离，下标的 ``gap`` 是基字底边到附标顶边的距离，两者都取正值。
    """

    def __init__(self, dx: float, gap: float, above: bool, samples: int) -> None:
        self.dx = dx
        self.gap = gap
        self.above = above
        self.samples = samples

    def __repr__(self) -> str:  # pragma: no cover - 只为日志可读
        side = "上" if self.above else "下"
        return (
            f"MarkRelation({side} dx={self.dx:+.1f}, gap={self.gap:+.1f}, "
            f"n={self.samples})"
        )


class DonorMetrics:
    """供体自己的排布习惯，分两个维度。

    ``marks``  每个附标的关系：上下侧与间距（间距几乎只由附标决定）。
    ``bases``  每个基字的水平位移：附标墨迹中心相对基字墨迹中心偏多少。这一项
               与基字强相关、与附标几乎无关（同一基字上换附标，位移不变），
               所以按基字取中位数，才能在 Gowun 没给预组合字的那些字母上复用。

    两者都是「取供体自己的值」，不是常量假设。
    """

    def __init__(
        self,
        marks: dict[int, MarkRelation],
        bases: dict[str, float],
    ) -> None:
        self.marks = marks
        self.bases = bases

    def __repr__(self) -> str:  # pragma: no cover - 只为日志可读
        return f"DonorMetrics(marks={len(self.marks)}, bases={len(self.bases)})"


def measure_donor_relations(
    donor: TTFont, logger: logging.Logger | None = None
) -> DonorMetrics:
    """Measure how the donor itself places marks on base letters.

    For every precomposed Latin glyph in the donor, the contours are split into
    base and mark by their vertical relation to the standalone base letter.
    ``dx`` is the mark's ink centre minus the base's ink centre; ``gap`` is the
    vertical distance between the mark and the base's top (upper marks) or
    bottom (lower marks).

    ``gap`` is aggregated per mark (it is a property of the mark), ``dx`` per
    base letter (it is a property of the base), both as medians.
    """
    donor_set = donor.getGlyphSet()
    cmap = donor.getBestCmap()
    samples: dict[int, list[tuple[float, float, bool]]] = {}
    base_samples: dict[str, list[float]] = {}

    for cp, name in cmap.items():
        if not in_ranges(cp, LATIN_RANGES):
            continue
        decomposition = unicodedata.normalize("NFD", chr(cp))
        if len(decomposition) != 2:
            continue
        base_char, mark_char = decomposition
        mark_cp = ord(mark_char)
        if not in_ranges(mark_cp, MARK_RANGES):
            continue
        base_name = cmap.get(ord(base_char))
        if base_name is None or base_name == name:
            continue
        base_box = _glyph_bounds(donor, base_name)
        if base_box is None:
            continue
        boxes = _contour_bounds(donor_set, name)
        if not boxes:
            continue
        # 上限/下标不看码位，直接看它落在基字的上方还是下方：位置是唯一可靠的判据。
        above = [b for b in boxes if b[1] >= base_box[3] - _SPLIT_TOLERANCE]
        below = [b for b in boxes if b[3] <= base_box[1] + _SPLIT_TOLERANCE]
        if len(above) < len(below):
            chosen, upper = below, False
        elif len(above) > len(below):
            chosen, upper = above, True
        else:
            continue  # 分不开，这张样本不用
        if not chosen:
            continue
        box = (
            min(b[0] for b in chosen),
            min(b[1] for b in chosen),
            max(b[2] for b in chosen),
            max(b[3] for b in chosen),
        )
        dx = (box[0] + box[2]) / 2 - (base_box[0] + base_box[2]) / 2
        gap = box[1] - base_box[3] if upper else base_box[1] - box[3]
        samples.setdefault(mark_cp, []).append((dx, gap, upper))
        base_samples.setdefault(base_char, []).append(dx)

    relations: dict[int, MarkRelation] = {}
    for mark_cp, values in samples.items():
        dx = statistics.median(v[0] for v in values)
        gap = statistics.median(v[1] for v in values)
        above = sum(1 for v in values if v[2]) * 2 >= len(values)
        relations[mark_cp] = MarkRelation(dx, gap, above, len(values))
    bases = {
        char: statistics.median(values) for char, values in base_samples.items()
    }
    if logger is not None:
        logger.debug(
            "供体附标间距：%s",
            "，".join(
                f"U+{cp:04X} gap{rel.gap:+.0f}(n{rel.samples})"
                for cp, rel in sorted(relations.items())
            ),
        )
        logger.debug(
            "供体基字位移：%s",
            "，".join(f"{char} {dx:+.0f}" for char, dx in sorted(bases.items())),
        )
    return DonorMetrics(relations, bases)


def _component_translate(component) -> tuple[float, float]:
    if hasattr(component, "transform"):
        return component.transform[4], component.transform[5]
    return component.x, component.y


def _is_scaled(component) -> bool:
    """True when the component carries a scale/2×2 matrix instead of a pure shift."""
    return bool(getattr(component, "flags", 0) & (0x0008 | 0x0040 | 0x0080))


def _set_component_translate(component, dx: float, dy: float) -> None:
    if _is_scaled(component):
        xx, xy, yx, yy = component.transform[:4]
        component.transform = (xx, xy, yx, yy, round(dx), round(dy))
    else:
        component.x = round(dx)
        component.y = round(dy)


def _synthetic_relation(
    mark_cp: int, relations: dict[int, "MarkRelation"]
) -> "MarkRelation | None":
    """Fallback for a mark the donor never composes: borrow its class's geometry.

    ``dx`` and ``gap`` become the median of the marks on the same side, which
    keeps a mark the donor lacks (e.g. U+0331 macron below) inside the same
    rhythm instead of leaving the base's stale offset behind.
    """
    above = not in_ranges(mark_cp, ((0x0316, 0x0333),))
    peers = [r for r in relations.values() if r.above == above]
    if not peers:
        return None
    return MarkRelation(
        statistics.median(r.dx for r in peers),
        statistics.median(r.gap for r in peers),
        above,
        0,
    )


def rebase_latin_composites(
    font: TTFont,
    donor_path: Path,
    scale: float,
    logger: logging.Logger,
    ranges: Sequence[tuple[int, int]] = LATIN_RANGES,
) -> int:
    """Re-place the marks of Latin composites onto the donor's own relation.

    判据是「附标组件已被供体替换」而不是「基字已被替换」：附标轮廓一旦换成供体那
    一套，它的原点约定也一并换了，无论底下压的是供体的基字还是基底自绘的基字
    （如 Ǯ = ʒ + 附标），位移都必须按供体关系重算，否则墨迹中心会整体偏右。
    基字没被替换的，advance 保持原样。

    重排后整字展平成简单轮廓，结果不再依赖任何一侧的复合位移。

    Returns the number of glyphs rewritten.
    """
    donor = TTFont(str(donor_path), lazy=True)
    try:
        metrics = measure_donor_relations(donor, logger)
        donor_cmap = donor.getBestCmap()
        replaced = {font.getBestCmap()[cp] for cp in donor_cmap if cp in font.getBestCmap()}
    finally:
        donor.close()

    merged_cmap = font.getBestCmap()
    mark_names = {
        merged_cmap[cp] for cp in merged_cmap if in_ranges(cp, MARK_RANGES)
    }
    # 名称 → 码位，供组件反查（附标名可能带 .case 后缀）。
    name_to_cp = {merged_cmap[cp]: cp for cp in merged_cmap if in_ranges(cp, MARK_RANGES)}
    glyf = font["glyf"]
    hmtx = font["hmtx"]

    def is_mark(name: str) -> bool:
        return name in mark_names or _norm_name(name) in mark_names

    rewritten = 0
    skipped: list[int] = []
    corrections: list[tuple[int, str, float]] = []
    for cp, name in sorted(merged_cmap.items()):
        if not in_ranges(cp, ranges):
            continue
        glyph = glyf[name]
        if not glyph.isComposite():
            continue
        components = list(glyph.components)
        marks = [c for c in components if is_mark(c.glyphName)]
        # 附标本身还是基底的那一套时，位移是对的，不用碰。
        if not marks or not any(
            _norm_name(c.glyphName) in replaced for c in marks
        ):
            continue
        bases = [c for c in components if not is_mark(c.glyphName)]
        if not bases:
            continue
        base = bases[0]
        base_box = _glyph_bounds(font, base.glyphName)
        if base_box is None:
            continue
        bdx, bdy = _component_translate(base)
        base_box = (
            base_box[0] + bdx,
            base_box[1] + bdy,
            base_box[2] + bdx,
            base_box[3] + bdy,
        )
        base_centre = (base_box[0] + base_box[2]) / 2
        # 位移是基字的属性：供体在同一基字上换附标时位移不变，所以按基字取。
        base_char = unicodedata.normalize("NFD", chr(cp))[:1]
        mark_dx = metrics.bases.get(base_char)
        base_replaced = _norm_name(base.glyphName) in replaced

        prev_top: float | None = None
        moved = 0
        for component in marks:
            mark_cp = name_to_cp.get(_norm_name(component.glyphName))
            if mark_cp is None:
                continue
            relation = metrics.marks.get(mark_cp) or _synthetic_relation(
                mark_cp, metrics.marks
            )
            if relation is None:
                continue
            box = _glyph_bounds(font, component.glyphName)
            if box is None:
                continue
            centre = (box[0] + box[2]) / 2
            dx_source = mark_dx if mark_dx is not None else relation.dx
            target_centre = base_centre + dx_source * scale
            dx = target_centre - centre
            if relation.above:
                target_bottom = base_box[3] + relation.gap * scale
                if prev_top is not None:
                    target_bottom = prev_top + relation.gap * scale
                dy = target_bottom - box[1]
                prev_top = box[3] + dy
            else:
                target_top = base_box[1] - relation.gap * scale
                if prev_top is not None:
                    target_top = prev_top - relation.gap * scale
                dy = target_top - box[3]
                prev_top = box[1] + dy
            _set_component_translate(component, dx, dy)
            corrections.append((cp, "上" if relation.above else "下", dx))
            moved += 1

        if not moved:
            skipped.append(cp)
            continue
        flatten_glyph(font, name)
        if base_replaced:
            advance = hmtx.metrics.get(base.glyphName, (None, 0))[0]
            if advance is not None:
                hmtx.metrics[name] = (advance, glyf[name].xMin)
        rewritten += 1

    if skipped:
        logger.info(
            "拉丁附标重排：%d 个复合字缺供体关系，保持原样（%s）",
            len(skipped),
            " ".join(f"U+{cp:04X}" for cp in skipped[:12]),
        )
    if rewritten:
        biggest = sorted(corrections, key=lambda item: -abs(item[2]))[:6]
        logger.info(
            "拉丁附标重排：%d 个复合字按供体关系重排并展平（附标关系 %d 个、基字位移 %d 个）；"
            "最大水平修正 %s",
            rewritten,
            len(metrics.marks),
            len(metrics.bases),
            "、".join(f"U+{cp:04X}{side}{dx:+.0f}" for cp, side, dx in biggest),
        )
    return rewritten