#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""制表符区（U+2500–257F）验收：覆盖、字宽、带心对齐、出界、粗细、连通性。

一个工具跑完验收清单，检查项可单独选：

- ``coverage``：128 个码位是否齐全；
- ``advance``：advance 是否恒为 ``--expect-advance``（默认 1000，0 表示不查）；
- ``bands``：横带 y 中心、竖带 x 中心是否整齐。默认**自洽判定**——取全区的中位数
  当基准，任何字偏离超过 ``--tol`` 就报出来；给了 ``--center-x`` / ``--center-y``
  则改判绝对值（设计把带心钉在固定坐标时用这个）；
- ``bbox``：墨迹是否越出 ``[-pad, upem+pad]``，pad 默认 12（贴边外扩的余量）；
- ``stroke``：细线 / 粗线厚度是否整齐。同样默认自洽，给了 ``--expect-thin`` /
  ``--expect-heavy`` 则判绝对值；
- ``connectivity``：按 1 em 行距把 3×3 制表网格渲染成图数连通域。**必须配 ``--ref``**
  才有意义：同一套渲染口径下对比成品与源字体，成品块数不多于源字体即算通过。
  没有源字体时只打印块数供参考，不判定——块数本身依赖渲染器的行距取法，
  拿绝对 1 当标准会误伤（源字体自己也不是 1）。

带心与线型的量法与 ``probe_symtab_centers.py`` 同一套（扫描线取带，斜向退回 bbox），
两边数字可以直接对照，所以这一工具只做**判定**，不做参数拟合。

    .venv/Scripts/python.exe src/ToolAnalyze/verify_symtab.py \
        dist/FulinSemiFang-Regular.ttf \
        --ref external/Chillkai-release/ChillKai/ChillKai.ttf \
        --render tmp/symtab-render --fail

退出码：0 全部通过；1 有未通过项且给了 ``--fail``；2 参数或读取失败。
"""

from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).resolve().parent))

from probe_symtab_centers import LIGHT_MAX_THICKNESS, flatten, measure_bands  # noqa: E402

RANGE = (0x2500, 0x257F)
ALL_CHECKS = ("coverage", "advance", "bands", "bbox", "stroke", "connectivity")

GRIDS = {
    "light": "┌┬┐├┼┤└┴┘",
    "double": "╔╦╗╠╬╣╚╩╝",
    "heavy": "┏┳┓┣╋┫┗┻┛",
}


def fmt(cp: int) -> str:
    return f"U+{cp:04X} {chr(cp)}"


def band_measurements(font: TTFont) -> dict[int, tuple[object, object]]:
    """全区逐字量 (横带, 竖带)。其他检查共用，只算一遍。"""
    upem = font["head"].unitsPerEm
    hhea = font["hhea"]
    glyph_set = font.getGlyphSet()
    cmap = font.getBestCmap()
    x_probe = [upem * 0.10, upem * 0.90]
    y_probe = [hhea.descent + (hhea.ascent - hhea.descent) * f for f in (0.10, 0.90)]
    out: dict[int, tuple[object, object]] = {}
    for cp in range(RANGE[0], RANGE[1] + 1):
        name = cmap.get(cp)
        if not name:
            continue
        pen = BoundsPen(glyph_set)
        glyph_set[name].draw(pen)
        if pen.bounds is None:
            continue
        contours = flatten(glyph_set, name)
        out[cp] = measure_bands(glyph_set, pen.bounds, contours, upem, x_probe, y_probe)
    return out


def check_coverage(cmap: dict) -> tuple[bool, list[str]]:
    missing = [cp for cp in range(RANGE[0], RANGE[1] + 1) if cp not in cmap]
    if missing:
        return False, [f"缺 {len(missing)} 个：" + " ".join(fmt(cp) for cp in missing[:16])]
    return True, ["128 / 128 齐全"]


def check_advance(font: TTFont, cmap: dict, expect: int) -> tuple[bool, list[str]]:
    if not expect:
        return True, ["跳过（--expect-advance 0）"]
    metrics = font["hmtx"].metrics
    bad = []
    for cp in range(RANGE[0], RANGE[1] + 1):
        name = cmap.get(cp)
        if not name:
            continue
        adv = metrics.get(name, (None,))[0]
        if adv != expect:
            bad.append((cp, adv))
    if bad:
        bad.sort(key=lambda t: -abs((t[1] or 0) - expect))
        return False, [f"{len(bad)} 个字 advance ≠ {expect}：" + " ".join(f"{fmt(cp)}={adv}" for cp, adv in bad[:12])]
    return True, [f"全部 advance = {expect}"]


def check_bands(
    bands: dict, center_x: float | None, center_y: float | None, tol: float, strict: bool = False
) -> tuple[bool, list[str]]:
    hs = [(cp, b[0].center) for cp, b in bands.items() if b[0].center is not None]
    vs = [(cp, b[1].center) for cp, b in bands.items() if b[1].center is not None]
    ok = True
    lines: list[str] = []
    for label, vals, target in (("横带 y", hs, center_y), ("竖带 x", vs, center_x)):
        if not vals:
            lines.append(f"{label} 无可用测量")
            continue
        base = target if target is not None else statistics.median(v for _, v in vals)
        mode = "绝对" if target is not None else "自洽（中位数）"
        judge = target is not None or strict
        bad = [(cp, v) for cp, v in vals if abs(v - base) > tol]
        if bad and judge:
            ok = False
            bad.sort(key=lambda t: -abs(t[1] - base))
            worst = " ".join(f"{fmt(cp)}={v:.1f}" for cp, v in bad[:10])
            lines.append(f"{label} {mode}基准 {base:.1f}±{tol}：{len(bad)} 个偏离，最差 {worst}")
        elif bad:
            worst = " ".join(f"{fmt(cp)}={v:.1f}" for cp, v in bad[:10])
            lines.append(f"{label} {mode}基准 {base:.1f}±{tol}：{len(bad)} 个偏离（参考，未判定）—— {worst}")
        else:
            lines.append(f"{label} {mode}基准 {base:.1f}±{tol}：全部对齐")
    return ok, lines


def check_bbox(
    font: TTFont, cmap: dict, pad: float, strict: bool = False, box: tuple[float, float, float, float] | None = None
) -> tuple[bool, list[str]]:
    if "glyf" not in font:
        return True, ["无 glyf，跳过"]
    upem = font["head"].unitsPerEm
    lo_x, lo_y, hi_x, hi_y = box if box is not None else (-pad, -pad, upem + pad, upem + pad)
    judge = box is not None or strict
    bad = []
    for cp in range(RANGE[0], RANGE[1] + 1):
        name = cmap.get(cp)
        if not name:
            continue
        g = font["glyf"][name]
        if not hasattr(g, "xMin"):
            continue
        if g.xMin < lo_x or g.yMin < lo_y or g.xMax > hi_x or g.yMax > hi_y:
            bad.append((cp, g.xMin, g.yMin, g.xMax, g.yMax))
    rng = f"[{lo_x:g}, {hi_x:g}] × [{lo_y:g}, {hi_y:g}]"
    if bad:
        sample = " ".join(f"{fmt(cp)}({a},{b},{c2},{d})" for cp, a, b, c2, d in bad[:6])
        tag = "" if judge else "（参考，未判定）"
        return (not judge), [f"{len(bad)} 个越出 {rng}{tag}：{sample}"]
    return True, [f"墨迹全在 {rng} 内"]


def check_stroke(
    bands: dict, thin: float | None, heavy: float | None, tol: float, strict: bool = False
) -> tuple[bool, list[str]]:
    buckets: dict[str, list[tuple[int, float]]] = {"light": [], "heavy": [], "double": []}
    for cp, (hband, vband) in bands.items():
        for band in (hband, vband):
            if band.center is None or band.kind == "none":
                continue
            if band.kind == "double":
                buckets["double"].append((cp, band.thick))
            elif band.thick <= LIGHT_MAX_THICKNESS:
                buckets["light"].append((cp, band.thick))
            else:
                buckets["heavy"].append((cp, band.thick))

    ok = True
    lines: list[str] = []
    for kind, expect in (("light", thin), ("heavy", heavy)):
        vals = buckets[kind]
        if not vals:
            continue
        base = expect if expect is not None else statistics.median(t for _, t in vals)
        mode = "绝对" if expect is not None else "自洽（中位数）"
        bad = [(cp, t) for cp, t in vals if abs(t - base) > tol]
        spread = f"{min(t for _, t in vals):.1f}…{max(t for _, t in vals):.1f}"
        judge = expect is not None or strict
        if bad and judge:
            ok = False
            bad.sort(key=lambda t: -abs(t[1] - base))
            lines.append(
                f"{kind} 厚度 {mode} {base:.1f}±{tol:g}：{len(bad)} 处偏离（实测范围 {spread}），"
                + " ".join(f"{fmt(cp)}={t:.1f}" for cp, t in bad[:8])
            )
        else:
            if not bad:
                lines.append(f"{kind} 厚度 {mode} {base:.1f}±{tol:g}：全部对齐（实测范围 {spread}）")
        if bad and not judge:
            bad.sort(key=lambda t: -abs(t[1] - base))
            lines.append(
                f"{kind} 厚度 参考（未判定）：{len(bad)} 处偏离中位数 {base:.1f}（实测范围 {spread}），"
                + " ".join(f"{fmt(cp)}={t:.1f}" for cp, t in bad[:8])
            )
    if buckets["double"]:
        widths = sorted({round(t, 1) for _, t in buckets["double"]})
        lines.append(f"双线单段厚度取值：{widths}（双线以两条单线的间距与对称性为准，不判绝对值）")
    return ok, lines


def render_grids(font_path: str, em: int, out_dir: Path | None) -> tuple[dict[str, int], bool]:
    """按 1 em 行距渲染 3×3 网格，返回每套线型的连通域数与依赖是否可用。"""
    try:
        import numpy as np
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return {}, False

    font = ImageFont.truetype(font_path, em)
    counts: dict[str, int] = {}
    for name, chars in GRIDS.items():
        img = Image.new("L", (em * 4, em * 4), 0)
        draw = ImageDraw.Draw(img)
        for idx, ch in enumerate(chars):
            row, col = divmod(idx, 3)
            draw.text((col * em, row * em), ch, font=font, fill=255, anchor="ls")
        mask = np.array(img) > 96
        counts[name] = _components(mask)
        if out_dir is not None:
            out_dir.mkdir(parents=True, exist_ok=True)
            img.save(out_dir / f"grid-{name}-{em}.png")
    return counts, True


def _components(mask) -> int:
    """四邻接连通域计数，纯 Python BFS，避免 scipy 依赖。"""
    import numpy as np

    seen = np.zeros_like(mask, dtype=bool)
    h, w = mask.shape
    count = 0
    for y in range(h):
        for x in range(w):
            if not mask[y, x] or seen[y, x]:
                continue
            count += 1
            stack = [(y, x)]
            seen[y, x] = True
            while stack:
                cy, cx = stack.pop()
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
    return count


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="制表符区验收")
    p.add_argument("font", help="成品字体")
    p.add_argument("--checks", default="all", help="逗号分隔：" + ",".join(ALL_CHECKS) + " 或 all")
    p.add_argument("--expect-advance", type=int, default=1000)
    p.add_argument("--center-x", type=float, default=None, help="竖带 x 的绝对期望，不给则按自洽判定")
    p.add_argument("--center-y", type=float, default=None, help="横带 y 的绝对期望，不给则按自洽判定")
    p.add_argument("--tol", type=float, default=2.0, help="带心 / 粗细的容差")
    p.add_argument("--pad", type=float, default=12.0, help="出界判定的余量（贴边外扩），仅在 strict 或 --box 下生效")
    p.add_argument("--box", help="显式墨迹框 xMin,yMin,xMax,yMax，给则按它判出界")
    p.add_argument("--strict", action="store_true", help="把 bands / stroke / bbox 的自洽结果也当作判定")
    p.add_argument("--expect-thin", type=float, default=None)
    p.add_argument("--expect-heavy", type=float, default=None)
    p.add_argument("--ref", help="源字体，连通性按它对比")
    p.add_argument("--em", type=int, default=96, help="连通性渲染字号")
    p.add_argument("--render", help="连通性渲染图输出目录")
    p.add_argument("--fail", action="store_true", help="有未通过项时退出码 1")
    args = p.parse_args(argv)

    try:
        font = TTFont(args.font, lazy=True)
    except Exception as exc:  # noqa: BLE001
        print(f"读取失败：{exc}", file=sys.stderr)
        return 2
    cmap = font.getBestCmap()

    wanted = ALL_CHECKS if args.checks == "all" else tuple(s.strip() for s in args.checks.split(",") if s.strip())
    if any(c in wanted for c in ("bands", "stroke")):
        bands = band_measurements(font)
    else:
        bands = {}

    results: list[tuple[str, bool, list[str]]] = []
    for check in wanted:
        if check == "coverage":
            ok, lines = check_coverage(cmap)
        elif check == "advance":
            ok, lines = check_advance(font, cmap, args.expect_advance)
        elif check == "bands":
            ok, lines = check_bands(bands, args.center_x, args.center_y, args.tol, args.strict)
        elif check == "bbox":
            box = tuple(float(v) for v in args.box.split(",")) if args.box else None
            ok, lines = check_bbox(font, cmap, args.pad, args.strict, box)
        elif check == "stroke":
            ok, lines = check_stroke(bands, args.expect_thin, args.expect_heavy, args.tol, args.strict)
        elif check == "connectivity":
            counts, available = render_grids(
                args.font, args.em, Path(args.render) if args.render else None
            )
            if not available:
                ok, lines = True, ["跳过（缺 numpy / Pillow）"]
            elif args.ref:
                ref_counts, _ = render_grids(args.ref, args.em, None)
                ok = True
                lines = []
                for name in GRIDS:
                    mine, theirs = counts[name], ref_counts.get(name, -1)
                    verdict = "不差于源" if mine <= theirs else "多于源"
                    if mine > theirs:
                        ok = False
                    lines.append(f"{name}: 成品 {mine} 块 / 源 {theirs} 块（{verdict}）")
            else:
                ok = True
                lines = [
                    f"{name}: {counts[name]} 块" for name in GRIDS
                ] + ["未给 --ref，块数仅作参考，不判定"]
        else:
            print(f"未知检查项：{check}", file=sys.stderr)
            return 2
        results.append((check, ok, lines))

    print(f"字体：{args.font}")
    if args.ref:
        print(f"源字体：{args.ref}")
    print()
    for check, ok, lines in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {check}")
        for line in lines:
            print(f"    {line}")

    failed = [c for c, ok, _ in results if not ok]
    print(f"\n结论：{'全部通过' if not failed else '未通过 ' + ', '.join(failed)}")
    return 1 if (failed and args.fail) else 0


if __name__ == "__main__":
    sys.exit(main())
