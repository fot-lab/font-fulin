# -*- coding: utf-8 -*-
"""抽样量化:为什么 GSFont/UFO 对象树比原始数据大那么多

产物与日志只写 tmp/ 与 log/。用法（仓库根下）：
  .venv/Scripts/python.exe src/ToolAnalyze/analyze_objtree.py
"""
import sys, os, glob
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "external/glyphsLib/Lib"))
sys.path.insert(0, str(ROOT / "src"))

from glyphsLib import parser, classes
from glyphsLib.classes import GSGlyph

pkg = ROOT / "external/zhuque/src/ZhuqueFangsong.glyphspackage"
gdir = os.path.join(str(pkg), "glyphs")
files = sorted(glob.glob(os.path.join(gdir, "*.glyph")))
print("total .glyph files:", len(files))

sample = files[:200]

def deep_size(obj, seen=None):
    if seen is None:
        seen = set()
    oid = id(obj)
    if oid in seen:
        return 0
    seen.add(oid)
    total = sys.getsizeof(obj)
    if isinstance(obj, dict):
        for k, v in obj.items():
            total += deep_size(k, seen) + deep_size(v, seen)
    elif isinstance(obj, (list, tuple, set, frozenset)):
        for v in obj:
            total += deep_size(v, seen)
    elif hasattr(obj, "__dict__"):
        total += deep_size(vars(obj), seen)
    return total

def count_nodes(obj, seen=None, counter=None):
    if counter is None:
        counter = {}
    if seen is None:
        seen = set()
    oid = id(obj)
    if oid in seen:
        return counter
    seen.add(oid)
    name = type(obj).__name__
    if name.startswith("GS"):
        counter[name] = counter.get(name, 0) + 1
    if isinstance(obj, dict):
        for k, v in obj.items():
            count_nodes(k, seen, counter)
            count_nodes(v, seen, counter)
    elif isinstance(obj, (list, tuple, set)):
        for v in obj:
            count_nodes(v, seen, counter)
    elif hasattr(obj, "__dict__"):
        count_nodes(vars(obj), seen, counter)
    return counter

p = parser.Parser(current_type=classes.GSFont)
p.format_version = 3
raw_bytes = 0
raw_dict_size = 0
gs_size = 0
counters = {}
n = len(sample)
for f in sample:
    raw_bytes += os.path.getsize(f)
    with open(f, "r", encoding="utf-8") as fh:
        text = fh.read()
    data = parser.openstep_plist.loads(text, use_numbers=True)
    raw_dict_size += deep_size(data)
    g = p._parse(data, GSGlyph)
    gs_size += deep_size(g)
    c = count_nodes(g)
    for k, v in c.items():
        counters[k] = counters.get(k, 0) + v

print(f"raw file bytes/glyph avg: {raw_bytes/n:.0f}")
print(f"per-glyph avg: raw dict={raw_dict_size/n:.0f} B, GS tree={gs_size/n:.0f} B  (x{gs_size/max(raw_dict_size,1):.1f})")
top = sorted(counters.items(), key=lambda kv: -kv[1])[:10]
print("object counts per glyph avg:", {k: round(v/n, 1) for k, v in top})
print(f"extrapolate 13,922 glyphs GS tree: {gs_size/n*13922/1e6:.0f} MB")

# 对比:同批字形的 GSNode 坐标如果是 (x,y) 对象对,量化开销
with open(sample[0], "r", encoding="utf-8") as fh:
    data0 = parser.openstep_plist.loads(fh.read(), use_numbers=True)
g0 = p._parse(data0, GSGlyph)
done = False
for layer in g0.layers:
    for shape in getattr(layer, "shapes", []):
        if hasattr(shape, "nodes") and shape.nodes:
            node = shape.nodes[0]
            print("sample node:", type(node).__name__, repr(node.position),
                  "sizeof(node)=", sys.getsizeof(node),
                  "sizeof(pos)=", sys.getsizeof(node.position))
            done = True
            break
    if done:
        break
