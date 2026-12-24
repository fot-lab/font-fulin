#!/usr/bin/env python3
"""统计字形 bbox 与 advance 的分布——baseline 下方最深/上方最高/轮廓横向范围/左右 side bearing。

支持 TTC 选面；默认只统计 cmap 里有码位的字形（更贴近实际显示）。
--include-all 可把 .notdef、空格等所有 glyphOrder 里的字也算进去。

每个维度输出 count/min/max/mean/median/mode(p10/p25/p75/p90)。
两字体并排时额外输出差值对比（mean 差、中位数差、轮廓中心、轮廓净范围、advance 差）。

用法：
    python src/ToolAnalyze/probe_glyph_height.py TW-Kai.ttf
    python src/ToolAnalyze/probe_glyph_height.py ukai.ttc --face CN
    python src/ToolAnalyze/probe_glyph_height.py TW-Kai.ttf ukai.ttc --face-b CN
"""

from __future__ import annotations

import argparse
import statistics
import sys
from collections import Counter
from pathlib import Path

from fontTools.ttLib import TTCollection, TTFont

sys.path.insert(0, str(Path(__file__).resolve().parent))

import coverage_core  # noqa: E402


def _load(path: Path, face: str | int | None) -> TTFont:
    suffix = path.suffix.lower()
    if suffix in (".ttf", ".otf"):
        return TTFont(str(path), lazy=False)
    if suffix == ".ttc":
        col = TTCollection(str(path), lazy=False)
        if face is None:
            face = 0
        if isinstance(face, int):
            return col.fonts[face]
        for idx, f in enumerate(col.fonts):
            name = f["name"].getDebugName(1) or ""
            if face.lower() in name.lower():
                return col.fonts[idx]
        raise ValueError(f"TTC 中没有匹配 {face!r} 的面")
    raise ValueError(f"不支持：{suffix}")


def _glyph_bbox(font: TTFont, name: str) -> tuple[int, int, int, int] | None:
    g = font["glyf"][name]
    if g.isComposite():
        g.expand(font["glyf"])
    xMin = getattr(g, "xMin", None)
    if xMin is None:
        return None
    return (g.xMin, g.yMin, g.xMax, g.yMax)


def probe_height(
    font: TTFont,
    include_all: bool,
    label: str,
    codepoints: "list[int] | None" = None,
) -> dict:
    """收集字形的 xMin / xMax / yMin / yMax / advanceWidth / LSB / RSB，返回统计字典。

    ``codepoints`` 给了就只统计这些码位对应的字形（缺的单独计数），用于按语义集合
    （国标、区块、手挑字符）取数，而不是整库一把量。
    """
    cmap = font.getBestCmap()
    cps_missing = 0
    if codepoints is not None:
        glyph_names = sorted({cmap[cp] for cp in codepoints if cp in cmap})
        cps_missing = sum(1 for cp in codepoints if cp not in cmap)
    elif include_all:
        glyph_names = font.getGlyphOrder()
    else:
        glyph_names = sorted(set(cmap.values()))

    glyphs_with_bbox = 0
    glyphs_missing = 0
    yMin_vals: list[int] = []
    yMax_vals: list[int] = []
    xMin_vals: list[int] = []
    xMax_vals: list[int] = []
    adv_vals: list[int] = []
    lsb_vals: list[int] = []
    rsb_vals: list[int] = []
    center_vals: list[float] = []  # bbox 中心 x 相对于 origin
    height_vals: list[int] = []   # yMax - yMin
    width_vals: list[int] = []    # xMax - xMin

    for name in glyph_names:
        if name not in font["glyf"] or name not in font["hmtx"].metrics:
            glyphs_missing += 1
            continue
        bb = _glyph_bbox(font, name)
        adv, lsb = font["hmtx"].metrics[name]
        if bb is None:
            glyphs_missing += 1
            continue
        xMin, yMin, xMax, yMax = bb
        rsb = adv - xMax

        yMin_vals.append(yMin)
        yMax_vals.append(yMax)
        xMin_vals.append(xMin)
        xMax_vals.append(xMax)
        adv_vals.append(adv)
        lsb_vals.append(lsb)
        rsb_vals.append(rsb)
        center_vals.append((xMin + xMax) / 2)
        height_vals.append(yMax - yMin)
        width_vals.append(xMax - xMin)
        glyphs_with_bbox += 1

    return {
        "label": label,
        "upem": font["head"].unitsPerEm,
        "glyphs_total": len(glyph_names),
        "glyphs_with_bbox": glyphs_with_bbox,
        "glyphs_missing": glyphs_missing,
        "codepoints_missing": cps_missing,
        "yMin": _stat("yMin", yMin_vals),
        "yMax": _stat("yMax", yMax_vals),
        "xMin": _stat("xMin", xMin_vals),
        "xMax": _stat("xMax", xMax_vals),
        "height": _stat("bbox_height", height_vals),
        "width": _stat("bbox_width", width_vals),
        "advance": _stat("advanceWidth", adv_vals),
        "lsb": _stat("LSB", lsb_vals),
        "rsb": _stat("RSB", rsb_vals),
        "center": _stat("bbox_center_x", center_vals),
    }


def _stat(name: str, values: list[int]) -> dict:
    if not values:
        return {"count": 0}
    sorted_vals = sorted(values)
    n = len(values)
    c = Counter(values)
    mode_vals = [v for v, cnt in c.most_common() if cnt == c.most_common(1)[0][1]]
    p10 = sorted_vals[int(n * 0.10)]
    p25 = sorted_vals[int(n * 0.25)]
    p75 = sorted_vals[int(n * 0.75)]
    p90 = sorted_vals[int(n * 0.90)]
    return {
        "count": n,
        "min": sorted_vals[0],
        "max": sorted_vals[-1],
        "mean": round(statistics.mean(values), 2),
        "median": sorted_vals[n // 2],
        "mode": mode_vals[:5],  # 最多列 5 个并列众数
        "mode_count": c.most_common(1)[0][1],
        "p10": p10,
        "p25": p25,
        "p75": p75,
        "p90": p90,
    }


def _format_stat(label: str, stat: dict, upem: int) -> list[str]:
    if stat.get("count", 0) == 0:
        return [f"  {label}:  (无数据)"]
    scale = 100.0 / upem
    mean_pct = stat["mean"] * scale
    pct_range = stat["max"] - stat["min"]
    lines = [
        f"  {label}: count={stat['count']}",
        f"    范围:     {stat['min']} ~ {stat['max']}  (跨度 {pct_range}, {pct_range*scale:.1f}% upem)",
        f"    中心:     mean={stat['mean']}  median={stat['median']}  mode={stat['mode']} (出现 {stat['mode_count']} 次)",
        f"    分布:     p10={stat['p10']}  p25={stat['p25']}  p75={stat['p75']}  p90={stat['p90']}",
    ]
    return lines


def _format_report(results: list[dict]) -> str:
    sections: list[str] = []
    for r in results:
        lines = [
            f"## {r['label']}",
            f"  upem={r['upem']}",
            f"  统计字形: {r['glyphs_with_bbox']} / {r['glyphs_total']}（缺失 {r['glyphs_missing']}）",
        ]
        if r.get("codepoints_missing"):
            lines.append(f"  指定码位里字体没有的: {r['codepoints_missing']}")
        lines += [
            "",
            "  === 垂直 (y) ===",
        ]
        lines += _format_stat("yMin (baseline 以下最深)", r["yMin"], r["upem"])
        lines += _format_stat("yMax (baseline 以上最高)", r["yMax"], r["upem"])
        lines += _format_stat("bbox 高度 yMax - yMin", r["height"], r["upem"])
        lines += ["", "  === 水平 (x) ==="]
        lines += _format_stat("xMin (左边界)", r["xMin"], r["upem"])
        lines += _format_stat("xMax (右边界)", r["xMax"], r["upem"])
        lines += _format_stat("bbox 宽度 xMax - xMin", r["width"], r["upem"])
        lines += _format_stat("bbox 中心 x (轮廓水平重心)", r["center"], r["upem"])
        lines += ["", "  === advance & bearing ==="]
        lines += _format_stat("advanceWidth", r["advance"], r["upem"])
        lines += _format_stat("LSB (leftSideBearing)", r["lsb"], r["upem"])
        lines += _format_stat("RSB (rightSideBearing)", r["rsb"], r["upem"])
        sections.append("\n".join(lines))

    # 对比部分（两个字体）
    if len(results) == 2:
        a, b = results
        diff_lines = [
            "## 差值统计（B - A，正值=B 比 A 高/深/宽/靠右；advance 差是字面宽度变化）",
            "",
        ]

        # 垂直
        def _d(key: str, field: str = "mean") -> str:
            v = a[key][field] - b[key][field]
            return f"{v:+.2f}" if isinstance(v, float) else f"{v:+d}"

        diff_lines += [
            "  --- 垂直 ---",
            f"  yMin mean 差:     {_d('yMin')}    (正=B baseline 以上更深)",
            f"  yMax mean 差:     {_d('yMax')}    (正=B 轮廓更靠上)",
            f"  yMin median 差:   {_d('yMin','median')}",
            f"  yMax median 差:   {_d('yMax','median')}",
            f"  bbox 高度 mean 差: {_d('height')}",
            "",
            f"  轮廓中心 y ((mean yMin + mean yMax)/2): A={(a['yMin']['mean']+a['yMax']['mean'])/2:+.2f}  B={(b['yMin']['mean']+b['yMax']['mean'])/2:+.2f}  差={((a['yMin']['mean']+a['yMax']['mean'])-(b['yMin']['mean']+b['yMax']['mean']))/2:+.2f}",
            "",
            "  --- 水平 ---",
            f"  xMin mean 差:     {_d('xMin')}    (正=B 左边界更靠左)",
            f"  xMax mean 差:     {_d('xMax')}    (正=B 右边界更靠右)",
            f"  bbox 宽度 mean 差: {_d('width')}",
            f"  bbox 中心 x mean 差: {_d('center')}    (正=B 轮廓水平重心更靠右)",
            "",
            "  --- advance & bearing ---",
            f"  advanceWidth mean 差: {_d('advance')}",
            f"  advanceWidth median 差: {_d('advance','median')}",
            f"  LSB mean 差:     {_d('lsb')}",
            f"  RSB mean 差:     {_d('rsb')}",
        ]
        sections.append("\n".join(diff_lines))

    return "\n\n".join(sections)


def _parse_cp(text: str) -> int:
    t = text.strip()
    if t.lower().startswith("u+"):
        return int(t[2:], 16)
    if len(t) == 1 and ord(t) > 0x7F:
        return ord(t)
    return int(t, 16)


def _collect_codepoints(args) -> list[int] | None:
    """把 --chars / --codepoints / --range / --set 合并成一个码位集合。"""
    cps: set[int] = set()
    for ch in args.chars or []:
        cps.update(ord(c) for c in ch)
    for t in args.codepoints or []:
        cps.add(_parse_cp(t))
    for rng in args.ranges or []:
        lo, _, hi = rng.partition("-")
        cps.update(range(_parse_cp(lo), _parse_cp(hi or lo) + 1))
    if args.set:
        keys = coverage_core.resolve_encoding_keys(args.set)
        wanted = set(keys or [])
        for spec in coverage_core.STANDARD_SETS:
            if spec.key in wanted:
                cps.update(coverage_core.charset_for(spec))
    if not cps:
        return None
    return sorted(cps)


def _group_by_block(cps: list[int]) -> list[tuple[str, list[int]]]:
    """按 Unicode 区块分组，按码位多少降序。"""
    groups: dict[str, list[int]] = {}
    for cp in cps:
        block = coverage_core.block_of(cp)
        name = block.name if block else "Unassigned"
        groups.setdefault(name, []).append(cp)
    return sorted(groups.items(), key=lambda kv: -len(kv[1]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font_a", type=Path)
    parser.add_argument("font_b", type=Path, nargs="?", default=None,
                        help="第二个字体：给了就输出差值对比")
    parser.add_argument("--face-a", default=None)
    parser.add_argument("--face-b", default=None)
    parser.add_argument("--include-all", action="store_true",
                        help="统计所有 glyphOrder 里的字（含 .notdef、空格等）；默认只统计 cmap 有码位的")
    parser.add_argument("--chars", nargs="+", default=None,
                        help="只统计这些字符，如 --chars 及充关")
    parser.add_argument("--codepoints", nargs="+", default=None,
                        help="只统计这些码位（十六进制），如 3005 3105")
    parser.add_argument("--range", nargs="+", dest="ranges", default=None,
                        help="码位区间，如 2500-257F，可重复")
    parser.add_argument("--set", nargs="+", default=None,
                        help="按编码集取字，如 GB2312 GBK TGH IICore；名字见 coverage_core.STANDARD_SETS")
    parser.add_argument("--by-block", action="store_true",
                        help="按 Unicode 区块分组，各出一张统计表")
    parser.add_argument("--json", action="store_true", help="JSON 输出")
    args = parser.parse_args(argv)

    targets: list[tuple[Path, str | int | None, str]] = [(args.font_a, args.face_a, "A")]
    if args.font_b:
        targets.append((args.font_b, args.face_b, "B"))

    subset = _collect_codepoints(args)

    results: list[dict] = []
    for path, face, tag in targets:
        if not path.is_file():
            print(f"文件不存在：{path}", file=sys.stderr)
            return 1
        font = _load(path, face)
        name = font["name"].getDebugName(1) or path.name
        label = f"{path.name} ({name})"
        if subset is not None and args.by_block:
            for block_name, cps in _group_by_block(subset):
                stats = probe_height(font, args.include_all, f"{label} · {block_name}", cps)
                results.append(stats)
        else:
            stats = probe_height(font, args.include_all, label, subset)
            results.append(stats)

    if args.json:
        import json as _json
        print(_json.dumps(results, indent=2, ensure_ascii=False))
    else:
        print(_format_report(results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
