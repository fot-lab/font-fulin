#!/usr/bin/env python3
"""逐字对比多个字体来源的 bbox / 度量，并可应用仿射变换验证理论值。

适用场景：已知变换参数（scale + shift）时，核对 pool 里的目标字形是否与
理论变换结果吻合，或跨源对比字形的几何偏差。

用法：
    python src/ToolAnalyze/compare_bbox.py \\
        --tw TW-Kai.ttf \\
        --uk ukai.ttc:0 \\
        --pool FulinArplKai-pool.ttf \\
        --scale 0.914434 0.914434 \\
        --shift +51.51 -65.78 \\
        --codepoints 53CA 5145 5173

码位也可直接用字符：--codepoints 及 充 关
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from fontTools.ttLib import TTFont, TTCollection


@dataclass
class GlyphMetrics:
    name: str
    xMin: int; yMin: int; xMax: int; yMax: int
    advanceWidth: int; lsb: int

    @property
    def width(self) -> int: return self.xMax - self.xMin
    @property
    def height(self) -> int: return self.yMax - self.yMin
    @property
    def cx(self) -> float: return (self.xMin + self.xMax) / 2
    @property
    def cy(self) -> float: return (self.yMin + self.yMax) / 2
    @property
    def rsb(self) -> int: return self.advanceWidth - self.xMax


def load_font(path: str) -> TTFont:
    """路径可带 :N 后缀指定 TTC 面号。"""
    if ":" in path:
        p, face = path.rsplit(":", 1)
        return TTCollection(p)[int(face)]
    return TTFont(path)


def glyph_metrics(font: TTFont, name: str) -> GlyphMetrics | None:
    try:
        g = font["glyf"][name]
    except KeyError:
        return None
    if not hasattr(g, "xMin"):
        return None
    adv, lsb = font["hmtx"].metrics.get(name, (0, 0))
    return GlyphMetrics(name, g.xMin, g.yMin, g.xMax, g.yMax, adv, lsb)


def transform(m: GlyphMetrics, sx: float, sy: float, dx: float, dy: float) -> GlyphMetrics:
    """对 bbox 和 LSB 应用仿射变换。advanceWidth 不变。"""
    return GlyphMetrics(
        name=f"{m.name}(×{sx:g},{sy:g}+{dx:+g},{dy:+g})",
        xMin=round(m.xMin * sx + dx),
        yMin=round(m.yMin * sy + dy),
        xMax=round(m.xMax * sx + dx),
        yMax=round(m.yMax * sy + dy),
        advanceWidth=m.advanceWidth,
        lsb=round(m.lsb * sx + dx),
    )


def parse_codepoints(raw: Iterable[str]) -> list[int]:
    out: list[int] = []
    for token in raw:
        if token.upper().startswith("U+"):
            out.append(int(token[2:], 16))
        elif all(c in "0123456789ABCDEFabcdef" for c in token):
            out.append(int(token, 16))
        elif len(token) == 1:
            out.append(ord(token))
        else:
            # 多字符串逐字展开
            for c in token:
                out.append(ord(c))
    return out


def print_row(tag: str, m: GlyphMetrics | None, file=sys.stdout) -> None:
    if m is None:
        print(f"  {tag:12s} (字形不存在)", file=file)
        return
    print(
        f"  {tag:12s} xMin={m.xMin:+6d} yMin={m.yMin:+6d} "
        f"xMax={m.xMax:+6d} yMax={m.yMax:+6d} "
        f"w={m.width:4d} h={m.height:4d} "
        f"cx={m.cx:+7.1f} cy={m.cy:+7.1f} "
        f"adv={m.advanceWidth:4d} lsb={m.lsb:4d} rsb={m.rsb:4d}",
        file=file,
    )


def print_delta(tag_t: str, m_t: GlyphMetrics, tag_u: str, m_u: GlyphMetrics, file=sys.stdout) -> None:
    print(
        f"  Δ {tag_u} − {tag_t}: "
        f"xMin {m_u.xMin - m_t.xMin:+d}  yMin {m_u.yMin - m_t.yMin:+d}  "
        f"w {m_u.width - m_t.width:+d}  h {m_u.height - m_t.height:+d}  "
        f"cx {m_u.cx - m_t.cx:+.1f}  cy {m_u.cy - m_t.cy:+.1f}  "
        f"adv {m_u.advanceWidth - m_t.advanceWidth:+d}  lsb {m_u.lsb - m_t.lsb:+d}",
        file=file,
    )


def run(tw_path: str | None, uk_path: str | None, pool_path: str | None,
        codepoints: list[int], scale: tuple[float, float], shift: tuple[float, float],
        tw_suffix: str = ".twkai", uk_suffix: str = ".ukai",
        ) -> int:
    sx, sy = scale
    dx, dy = shift

    tw = load_font(tw_path) if tw_path else None
    uk = load_font(uk_path) if uk_path else None
    pool = load_font(pool_path) if pool_path else None

    tw_cmap = tw.getBestCmap() if tw else None
    uk_cmap = uk.getBestCmap() if uk else None
    pool_cmap = pool.getBestCmap() if pool else None

    for cp in codepoints:
        print(f"\nU+{cp:04X}")
        if tw and tw_cmap:
            name = tw_cmap.get(cp)
            print_row("TW 原始", glyph_metrics(tw, name) if name else None)
        if uk and uk_cmap:
            name = uk_cmap.get(cp)
            print_row("UK 原始", glyph_metrics(uk, name) if name else None)
            if sx != 1 or sy != 1 or dx != 0 or dy != 0:
                m = glyph_metrics(uk, name) if name else None
                if m:
                    print_row("UK 理论变换", transform(m, sx, sy, dx, dy))
        if pool:
            # pool 里的字形名可能是 uniXXXX<suffix>，直接按后缀拼，不走 cmap
            gnames = set(pool["glyf"].glyphOrder)
            name_tw = f"uni{cp:04X}{tw_suffix}" if f"uni{cp:04X}{tw_suffix}" in gnames \
                else (pool_cmap or {}).get(cp)
            name_uk = f"uni{cp:04X}{uk_suffix}" if f"uni{cp:04X}{uk_suffix}" in gnames \
                else (pool_cmap or {}).get(cp)
            print_row(f"pool {tw_suffix}", glyph_metrics(pool, name_tw))
            print_row(f"pool {uk_suffix}", glyph_metrics(pool, name_uk))
            mt = glyph_metrics(pool, name_tw)
            mu = glyph_metrics(pool, name_uk)
            if mt and mu:
                print_delta(name_tw, mt, name_uk, mu)

    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tw", type=str, default=None,
                   help="TW-Kai 等基底字体路径")
    p.add_argument("--uk", type=str, default=None,
                   help="UKai 等 donor 字体路径，TTC 可加 :N 指定面号（如 file.ttc:0）")
    p.add_argument("--pool", type=str, default=None,
                   help="pool / 混合字体路径（可选）")
    p.add_argument("--codepoints", nargs="+", required=True,
                   help="码位，支持 U+XXXX / XXXX / 直接字符")
    p.add_argument("--scale", nargs=2, type=float, default=[1.0, 1.0], metavar=("SX", "SY"),
                   help="仿射变换缩放 (默认 1 1)")
    p.add_argument("--shift", nargs=2, type=float, default=[0.0, 0.0], metavar=("DX", "DY"),
                   help="仿射变换平移 (默认 0 0)")
    p.add_argument("--tw-suffix", default=".twkai",
                   help="pool 内基底字形后缀 (默认 .twkai)")
    p.add_argument("--uk-suffix", default=".ukai",
                   help="pool 内 donor 字形后缀 (默认 .ukai)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    codepoints = parse_codepoints(args.codepoints)
    return run(args.tw, args.uk, args.pool, codepoints,
               tuple(args.scale), tuple(args.shift),
               args.tw_suffix, args.uk_suffix)


if __name__ == "__main__":
    raise SystemExit(main())
