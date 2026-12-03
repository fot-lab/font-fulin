# -*- coding: utf-8 -*-
"""比对两次构建产物：字形顺序、cmap、glyf 坐标/端点/flags、hhea 五项、upem。"""
import sys
from pathlib import Path
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / "tmp/semifang-real/dist-stream3"
B = ROOT / "tmp/semifang-real/dist-stream6"

def cmp_glyphs(fa, fb):
    ga, gb = fa.getGlyphSet(), fb.getGlyphSet()
    order_a, order_b = fa.getGlyphOrder(), fb.getGlyphOrder()
    if order_a != order_b:
        return ["glyph order differs"]
    problems = []

    def glyph_repr(g):
        if g.isComposite():
            return (
                True,
                [(c.glyphName, c.x, c.y, c.flags) for c in g.components],
            )
        prog = g.program.getBytecode() if getattr(g, "program", None) else b""
        return (
            False,
            list(getattr(g, "flags", ()) or ()),
            list(getattr(g, "coordinates", ()) or ()),
            list(getattr(g, "endPtsOfContours", ()) or ()),
            prog,
            getattr(g,"xMin",None), getattr(g,"xMax",None), getattr(g,"yMin",None), getattr(g,"yMax",None),
        )

    ga, gb = fa["glyf"], fb["glyf"]
    for name in order_a:
        if glyph_repr(ga[name]) != glyph_repr(gb[name]):
            problems.append(f"glyph data differs: {name}")
    return problems

def cmp_font(path_a, path_b):
    fa, fb = TTFont(path_a), TTFont(path_b)
    problems = []
    if fa["head"].unitsPerEm != fb["head"].unitsPerEm:
        problems.append("upem differs")
    ha, hb = fa["hhea"], fb["hhea"]
    for k in ("advanceWidthMax", "minLeftSideBearing", "minRightSideBearing", "xMaxExtent", "numberOfHMetrics"):
        if getattr(ha, k) != getattr(hb, k):
            problems.append(f"hhea.{k}: {getattr(ha,k)} vs {getattr(hb,k)}")
    cmap_a = fa.getBestCmap()
    cmap_b = fb.getBestCmap()
    if cmap_a != cmap_b:
        diff = {k for k in set(cmap_a) ^ set(cmap_b)}
        problems.append(f"cmap differs ({len(diff)} cps) e.g. {sorted(diff)[:5]}")
    problems += cmp_glyphs(fa, fb)
    return problems

ok = True
for ttf in sorted(A.glob("*.ttf")):
    other = B / ttf.name
    if not other.exists():
        print(f"{ttf.name}: MISSING in stream4")
        ok = False
        continue
    probs = cmp_font(ttf, other)
    print(f"{ttf.name}: {'PASS' if not probs else probs[:8]}")
    ok = ok and not probs
print("RESULT:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
