#!/usr/bin/env python3
"""检查变换后的 donor 字形是否溢出基底字体的外框（hhea ascender/descender）。

用法：
    python src/ToolAnalyze/check_overflow.py <pool.ttf> <baseline.ttf> [--out report.json]

逻辑：
1. 读取 baseline（TW-Kai）的 hhea.ascent / hhea.descent（这个是最终外框）
2. 读取 pool.ttf 里所有 donor 字形名（通过后缀识别，默认 .ukai，或自定义 --donor-suffix）
3. 逐个检查 donor 字形的 yMin < descent 或 yMax > ascent 即溢出
4. 统计：溢出数量、最严重的字、整体 bbox 分布
5. 输出 JSON 报告 + 控制台摘要

退出码：
    0 = 全部在框内（无溢出）
    1 = 有溢出（仅报告，不修改任何数据）
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from fontTools.ttLib import TTCollection, TTFont


def _load(path: Path, face: str | int | None) -> TTFont:
    if path.suffix.lower() == ".ttc":
        col = TTCollection(str(path), lazy=False)
        if face is None:
            face = 0
        if isinstance(face, int):
            return col.fonts[face]
        for idx, f in enumerate(col.fonts):
            if face.lower() in (f["name"].getDebugName(1) or "").lower():
                return col.fonts[idx]
        raise ValueError(f"TTC 中没有匹配 {face!r} 的面")
    return TTFont(str(path), lazy=False)


def check(pool: TTFont, baseline: TTFont, donor_suffix: str) -> dict:
    """检查 pool 里后缀为 donor_suffix 的字形是否溢出 baseline 的 hhea 外框。"""
    ascent = baseline["hhea"].ascent
    descent = baseline["hhea"].descent  # 负值
    upem = baseline["head"].unitsPerEm

    # 找 donor 字形（pool 里后缀匹配的）
    donor_names = [g for g in pool.getGlyphOrder() if g.endswith(donor_suffix)]
    if not donor_names:
        return {
            "ascent": ascent,
            "descent": descent,
            "upem": upem,
            "total": 0,
            "overflow_count": 0,
            "overflow_ratio": 0.0,
            "overflow_detail": [],
            "yMin_stat": None,
            "yMax_stat": None,
        }

    all_yMin: list[int] = []
    all_yMax: list[int] = []
    overflow_detail: list[dict] = []

    for name in donor_names:
        if name not in pool["glyf"].glyphs:
            continue
        g = pool["glyf"][name]
        xMin, yMin, xMax, yMax = g.xMin, g.yMin, g.xMax, g.yMax
        all_yMin.append(yMin)
        all_yMax.append(yMax)

        overflow_top = yMax > ascent
        overflow_bot = yMin < descent
        if overflow_top or overflow_bot:
            overflow_detail.append({
                "glyph": name,
                "yMin": yMin,
                "yMax": yMax,
                "excess_top": max(0, yMax - ascent),
                "excess_bot": max(0, descent - yMin),
                "side": ("top" if overflow_top else "bottom") if overflow_top != overflow_bot else "both",
            })

    def stat(vals: list[int]) -> dict:
        s = sorted(vals)
        return {
            "min": s[0], "max": s[-1],
            "mean": round(sum(s) / len(s), 2),
            "median": s[len(s) // 2],
        }

    return {
        "ascent": ascent,
        "descent": descent,
        "upem": upem,
        "total": len(donor_names),
        "overflow_count": len(overflow_detail),
        "overflow_ratio": round(len(overflow_detail) / len(donor_names) * 100, 2),
        "overflow_detail": sorted(overflow_detail, key=lambda d: d["excess_top"] + d["excess_bot"], reverse=True),
        "yMin_stat": stat(all_yMin),
        "yMax_stat": stat(all_yMax),
        "frame_height": ascent - descent,
        "donor_bbox_height": max(all_yMax) - min(all_yMin),
    }


def format_console(r: dict, donor_suffix: str, donor_label: str, baseline_label: str) -> str:
    lines = [
        f"=== 溢出检查（baseline={baseline_label} hhea, donor={donor_label} 后缀={donor_suffix!r}）===",
        f"外框: ascent={r['ascent']}  descent={r['descent']}  (高 {r['ascent'] - r['descent']} units, {r['upem']} upem)",
        f"donor 字形数: {r['total']}",
        f"溢出数:       {r['overflow_count']} / {r['total']}  ({r['overflow_ratio']}%)",
        f"donor yMin 分布: min={r['yMin_stat']['min']}  median={r['yMin_stat']['median']}  max={r['yMin_stat']['max']}  mean={r['yMin_stat']['mean']}",
        f"donor yMax 分布: min={r['yMax_stat']['min']}  median={r['yMax_stat']['median']}  max={r['yMax_stat']['max']}  mean={r['yMax_stat']['mean']}",
    ]
    if r["overflow_detail"]:
        lines.append("\n溢出最严重 top 10:")
        for d in r["overflow_detail"][:10]:
            parts = []
            if d["excess_top"]:
                parts.append(f"上方溢出 {d['excess_top']} units")
            if d["excess_bot"]:
                parts.append(f"下方溢出 {d['excess_bot']} units")
            lines.append(f"  {d['glyph']}: yMin={d['yMin']:+d} yMax={d['yMax']:+d} — {', '.join(parts)}")
    else:
        lines.append("\n✓ 全部在框内，无溢出")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pool", type=Path, help="pool.ttf 或 pool.ttc")
    p.add_argument("baseline", type=Path, help="baseline.ttf（TW-Kai）")
    p.add_argument("--pool-face", default=None)
    p.add_argument("--baseline-face", default=None)
    p.add_argument("--donor-suffix", default=".ukai")
    p.add_argument("--out", type=Path, default=None, help="JSON 报告输出路径")
    args = p.parse_args(argv)

    pool_face: str | int | None = None
    if args.pool_face is not None:
        try: pool_face = int(args.pool_face)
        except ValueError: pool_face = args.pool_face
    bs_face: str | int | None = None
    if args.baseline_face is not None:
        try: bs_face = int(args.baseline_face)
        except ValueError: bs_face = args.baseline_face

    pool = _load(args.pool, pool_face)
    baseline = _load(args.baseline, bs_face)

    donor_label = args.pool.name + (f" [face {pool_face}]" if pool_face is not None else "")
    baseline_label = args.baseline.name + (f" [face {bs_face}]" if bs_face is not None else "")

    r = check(pool, baseline, args.donor_suffix)
    print(format_console(r, args.donor_suffix, donor_label, baseline_label))

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nJSON 报告: {args.out}")

    return 0 if r["overflow_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
