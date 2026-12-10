r"""量制表符（U+2500–257F）的中心、线宽、格子，并给出落到 1 em 的对齐参数。

**中心怎么算**（两条路，逐字取用）

1. 扫描线法（主）：在 em 的 10% 与 90% 位置各取一条线——
   - 竖线 ``x = 10%/90% em`` 与墨迹的交点，取 ``(max+min)/2``，得「横带」的 y 中心；
   - 横线 ``y = 10%/90% em`` 同理，得「竖带」的 x 中心。
   两条线都有交点取平均；只有一条有交点（转角、半臂）就用那一条；
2. 整范围包围盒法（兜底）：某轴两条线都没交点，就用该轴墨迹 bbox 的中心。

**格子按线型分套**

细线格子 998×998（量自 ``┼``）、粗线与双线 1000×1000（量自 ``╋`` / ``╬``）。
每套各自缩放 ``1000 / 格子``，再把量到的带心移到格子的 500。

**裁剪挡位**

对齐后墨迹可能压出格子，于是按 1000（不裁）/ 998 / 996 / 994 / 992 / 990
各算一遍：裁掉挡位以外的墨迹，再把剩下的等比例放大回 1000。
挡位要全字号统一，所以取「所有字形都不溢出」的最小一档。

用法：
  .\.venv\Scripts\python.exe src\ToolAnalyze\probe_symtab_centers.py `
    --font external\Chillkai-release\ChillKai\ChillKai.ttf [--csv out.csv] [--report]
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

CROPS = (1000, 998, 996, 994, 992, 990)
LIGHT_MAX_THICKNESS = 60  # 细线约 30–43，粗线 118
CELL_REFERENCE = {0x253C: "light", 0x254B: "heavy", 0x256C: "double"}


@dataclass
class Band:
    """一条带（横带给 y 中心，竖带给 x 中心）。"""

    center: float | None = None
    thick: float = 0.0
    kind: str = "none"  # light / heavy / double
    source: str = "none"  # scan / bbox


@dataclass
class GlyphInfo:
    codepoint: int
    char: str
    bbox: tuple[float, float, float, float]
    hband: Band  # 横带，量 y
    vband: Band  # 竖带，量 x
    style: str = ""
    cell_place: tuple[float, float, float, float] = (1.0, 1.0, 0.0, 0.0)
    placements: dict[int, tuple[float, float, float, float, float, float]] = field(default_factory=dict)
    overflows: dict[int, tuple[float, float, float, float]] = field(default_factory=dict)


def flatten(glyph_set, name: str, steps: int = 12) -> list[list[tuple[float, float]]]:
    rec = DecomposingRecordingPen(glyph_set)
    glyph_set[name].draw(rec)
    contours: list[list[tuple[float, float]]] = []
    cur: list[tuple[float, float]] = []

    def quad(p0, p1, p2, n=steps):
        return [
            (
                (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1],
            )
            for t in (i / n for i in range(1, n + 1))
        ]

    def cubic(p0, p1, p2, p3, n=steps):
        return [
            (
                (1 - t) ** 3 * p0[0]
                + 3 * (1 - t) ** 2 * t * p1[0]
                + 3 * (1 - t) * t * t * p2[0]
                + t**3 * p3[0],
                (1 - t) ** 3 * p0[1]
                + 3 * (1 - t) ** 2 * t * p1[1]
                + 3 * (1 - t) * t * t * p2[1]
                + t**3 * p3[1],
            )
            for t in (i / n for i in range(1, n + 1))
        ]

    for op, args in rec.value:
        if op == "moveTo":
            if cur:
                contours.append(cur)
            cur = [args[0]]
        elif op == "lineTo":
            cur.append(args[0])
        elif op == "qCurveTo":
            pts = [p for p in args if p is not None]
            while len(pts) >= 3:
                cur.extend(quad(cur[-1], pts[0], pts[1]))
                pts = pts[2:]
            if len(pts) == 1:
                cur.append(pts[0])
        elif op == "curveTo":
            pts = list(args)
            while len(pts) >= 3:
                cur.extend(cubic(cur[-1], pts[0], pts[1], pts[2]))
                pts = pts[3:]
        elif op == "closePath":
            if cur:
                contours.append(cur)
            cur = []
    if cur:
        contours.append(cur)
    return contours


def scan(contours, axis: str, coord: float) -> list[tuple[float, float]]:
    hits: list[float] = []
    for poly in contours:
        n = len(poly)
        for i in range(n):
            ax, ay = poly[i]
            bx, by = poly[(i + 1) % n]
            if axis == "x":  # 竖线
                if ax == bx:
                    continue
                if (ax - coord) * (bx - coord) > 0:
                    continue
                t = (coord - ax) / (bx - ax)
                hits.append(ay + t * (by - ay))
            else:  # 横线
                if ay == by:
                    continue
                if (ay - coord) * (by - coord) > 0:
                    continue
                t = (coord - ay) / (by - ay)
                hits.append(ax + t * (bx - ax))
    hits.sort()
    return [(hits[i], hits[i + 1]) for i in range(0, len(hits) - 1, 2)]


def kind_of(runs: list[tuple[float, float]]) -> tuple[float, str]:
    """返回 (最大单段厚度, 线型)。多于一段视为双线。"""
    if not runs:
        return 0.0, "none"
    thick = max(b - a for a, b in runs)
    if len(runs) >= 2:
        return thick, "double"
    return thick, ("light" if thick <= LIGHT_MAX_THICKNESS else "heavy")


def measure_bands(glyph_set, bbox, contours, em, x_probe, y_probe) -> tuple[Band, Band]:
    """返回 (横带, 竖带)。横带的 center 是 y 坐标，竖带的 center 是 x 坐标。"""

    def band(axis: str, coords: list[float]) -> Band:
        centers: list[float] = []
        thick = 0.0
        double = False
        for c in coords:
            runs = scan(contours, axis, c)
            if not runs:
                continue
            t, k = kind_of(runs)
            thick = max(thick, t)
            double = double or k == "double"
            centers.append((min(r[0] for r in runs) + max(r[1] for r in runs)) / 2)
        if centers:
            # 两条扫描线的带心离得远 ⇒ 这不是横平竖直的带（对角线），退回 bbox
            if len(centers) == 2 and abs(centers[0] - centers[1]) > 8:
                centers = []
            else:
                kind = "double" if double else ("heavy" if thick > LIGHT_MAX_THICKNESS else "light")
                return Band(sum(centers) / len(centers), thick, kind, "scan")
        # 兜底：整范围 bbox
        if axis == "x":
            return Band((bbox[1] + bbox[3]) / 2, bbox[3] - bbox[1], "none", "bbox")
        return Band((bbox[0] + bbox[2]) / 2, bbox[2] - bbox[0], "none", "bbox")

    hband = band("x", x_probe)  # 竖线 → 横带（y）
    vband = band("y", y_probe)  # 横线 → 竖带（x）
    return hband, vband


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--font", required=True)
    ap.add_argument("--start", default="2500")
    ap.add_argument("--end", default="257F")
    ap.add_argument("--csv")
    ap.add_argument("--json")
    ap.add_argument("--report", action="store_true", help="打印逐字带心")
    ap.add_argument("--emit", help="把落位表按格子坐标（0…1000，y 自下）写成 Python 字面量")
    ap.add_argument("--crop", type=int, default=996, help="emit 时采用的裁剪挡位")
    ap.add_argument(
        "--scale",
        type=float,
        help="emit 时全部字形共用一个缩放系数（如 1.0）；不给则按线型分套",
    )
    args = ap.parse_args()

    lo, hi = int(args.start, 16), int(args.end, 16)
    uniform_scale = args.scale
    font = TTFont(args.font, lazy=True)
    upem = font["head"].unitsPerEm
    hhea = font["hhea"]
    cmap = font.getBestCmap()
    glyph_set = font.getGlyphSet()

    em_x = (0.0, float(upem))
    em_y = (float(hhea.descent), float(hhea.ascent))
    x_probe = [em_x[0] + (em_x[1] - em_x[0]) * f for f in (0.10, 0.90)]
    y_probe = [em_y[0] + (em_y[1] - em_y[0]) * f for f in (0.10, 0.90)]

    def bounds(name):
        pen = BoundsPen(glyph_set)
        glyph_set[name].draw(pen)
        return pen.bounds

    # 三套格子
    cells: dict[str, tuple[float, float, float, float]] = {}
    for cp, style in CELL_REFERENCE.items():
        name = cmap.get(cp)
        if name is None:
            continue
        b = bounds(name)
        cells[style] = (b[0], b[1], b[2], b[3])
    for style, b in cells.items():
        print(f"格子 {style:6s} x {b[0]:.0f}…{b[2]:.0f}（{b[2] - b[0]:.0f}）  y {b[1]:.0f}…{b[3]:.0f}（{b[3] - b[1]:.0f}）")

    infos: list[GlyphInfo] = []
    for cp in range(lo, hi + 1):
        name = cmap.get(cp)
        if name is None:
            continue
        bbox = bounds(name)
        contours = flatten(glyph_set, name)
        hband, vband = measure_bands(glyph_set, bbox, contours, (em_x, em_y), x_probe, y_probe)
        info = GlyphInfo(cp, chr(cp), bbox, hband, vband)
        # 该字形的两轴线型：缺的一轴跟随另一轴
        kx = vband.kind if vband.kind != "none" else (hband.kind if hband.kind != "none" else "light")
        ky = hband.kind if hband.kind != "none" else kx
        info.style = f"{kx}|{ky}"
        cx, cy = cells.get(kx, (0, 0, upem, upem)), cells.get(ky, (0, 0, upem, upem))
        if uniform_scale is not None:
            # 统一缩放：细线 998 与粗线/双线 1000 的格子差由裁剪吃掉，不再分套放大，
            # 这样 ─/━ 这类粗细搭接的两半缩放完全一致，接缝处不会出现亚像素台阶。
            sx = sy = uniform_scale
        else:
            sx = upem / (cx[2] - cx[0])
            sy = upem / (cy[3] - cy[1])
        # 有带就对带心；没有带（整格贯穿、半臂的长度轴）就把格子对到 0…1000
        if vband.center is not None and vband.source == "scan":
            xc = vband.center
        else:
            xc = (cx[0] + cx[2]) / 2
        if hband.center is not None and hband.source == "scan":
            yc = hband.center
        else:
            yc = (cy[1] + cy[3]) / 2
        dx, dy = 500 - sx * xc, 350 - sy * yc
        info.cell_place = (sx, sy, 500 - sx * xc, 500 - sy * yc)
        for crop in CROPS:
            k = upem / crop
            info.placements[crop] = (sx * k, sy * k, k * (dx - 500) + 500, k * (dy - 350) + 350)
            # 对齐后的墨迹范围（格子局部 0…1000）
            x0, y0, x1, y1 = bbox
            a0, a1 = sx * x0 + dx, sx * x1 + dx
            b0, b1 = sy * y0 + dy + 150, sy * y1 + dy + 150
            ov = (max(0.0, -a0), max(0.0, -b0), max(0.0, a1 - upem), max(0.0, b1 - upem))
            info.overflows[crop] = ov
        infos.append(info)

    if args.report:
        print(f"\n{'码位':9s}{'字':3s}{'线型':13s}{'横带心':>8s}{'竖带心':>8s}{'横厚':>6s}{'竖厚':>6s}  {'来源':12s}{'溢出(不裁)':>12s}")
        for g in infos:
            ov = g.overflows[1000]
            print(
                f"U+{g.codepoint:04X} {g.char}  {g.style:12s}"
                f"{(g.hband.center or 0):8.1f}{(g.vband.center or 0):8.1f}"
                f"{g.hband.thick:6.0f}{g.vband.thick:6.0f}  {g.hband.source}/{g.vband.source:6s}"
                f"{max(ov):12.2f}"
            )

    print("\n裁剪挡位扫描（看哪一档能全不出格）：")
    for crop in CROPS:
        worst = max((max(g.overflows[crop]) for g in infos), default=0.0)
        bad = sum(1 for g in infos if max(g.overflows[crop]) > 0)
        print(f"  {crop}: 溢出字形 {bad:3d}/128  最大溢出 {worst:6.2f}")

    if args.emit:
        lines = ["# codepoint: (scale_x, scale_y, dx, dy)  —— 源坐标 → 0…1000 格子坐标", "PLACEMENTS = {"]
        for g in infos:
            sx, sy, dx, dy = g.cell_place
            lines.append(
                f"    0x{g.codepoint:04X}: ({sx:8.5f}, {sy:8.5f}, {dx:9.3f}, {dy:9.3f}),  # {g.char} {g.style}"
            )
        lines.append("}")
        text = "\n".join(lines) + "\n"
        Path(args.emit).write_text(text, encoding="utf-8")
        print(f"\n落位表 → {args.emit}（挡位 {args.crop}）")

    if args.csv:
        rows = ["cp,char,style,hband_y,vband_x,hthick,vthick,ov1000,ov996"]
        for g in infos:
            rows.append(
                f"U+{g.codepoint:04X},{g.char},{g.style},"
                f"{(g.hband.center or 0):.1f},{(g.vband.center or 0):.1f},"
                f"{g.hband.thick:.0f},{g.vband.thick:.0f},"
                f"{max(g.overflows[1000]):.2f},{max(g.overflows[996]):.2f}"
            )
        Path(args.csv).write_text("\n".join(rows) + "\n", encoding="utf-8")
        print(f"\nCSV → {args.csv}")

    if args.json:
        Path(args.json).write_text(
            json.dumps([asdict(g) for g in infos], ensure_ascii=False, indent=1), encoding="utf-8"
        )
        print(f"\nJSON → {args.json}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
