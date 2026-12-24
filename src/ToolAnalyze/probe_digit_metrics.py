#!/usr/bin/env python3
"""量数字的 advance、墨迹框与「墨迹相对字宽中心」的偏移，可并排供体核对换算。

FulinSemiFang 的 0–9 来自 Gowun，字宽先按 ``advance × scale`` 落地，再统一到最宽的
那一个；统一只按两端 advance 之差平移一半，所以判断对不对必须同时看
三样东西：advance、墨迹框、墨迹中心相对 ``advance/2`` 的偏移。这个脚本把三样并排
列出来，给了供体时再按 ``× scale`` 换算供体那一份偏移，逐字给差值。

``--figures`` 另查数字特性：GSUB 里 ``lnum/onum/tnum/pnum/subs/sups/numr/dnom/frac``
是否还把默认数字换成变体，以及 ``.tf`` / ``.osf`` 这些变体字形各自的 advance。
这一块此前只能靠 ``ttx -t GSUB`` 手工翻，翻完还得自己判断「默认排版会不会切过去」。

用法：
    python src/ToolAnalyze/probe_digit_metrics.py FulinSemiFang-Regular.ttf
    python src/ToolAnalyze/probe_digit_metrics.py 成品.ttf --donor GowunBatang-Regular.ttf \
        --base ZhuqueFangsong.ttf --figures
    python src/ToolAnalyze/probe_digit_metrics.py 成品.ttf --codepoints 24F5-24FE
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

# 数字特性：这些 tag 会把默认数字换成另一套设计（比例 / 等宽 / 上下标 / 分数）
FIGURE_TAGS = (
    "lnum", "onum", "tnum", "pnum",
    "subs", "sups", "numr", "dnom", "frac",
)
# 变体字形的名字后缀，按同一族一起看 advance
VARIANT_SUFFIXES = (".tf", ".osf", ".lf", ".pnum", ".tnum")
DIGIT_CODEPOINTS = tuple(range(0x0030, 0x003A))


def _parse_cp(text: str) -> int:
    t = text.strip()
    if t.lower().startswith("u+"):
        return int(t[2:], 16)
    if len(t) == 1 and ord(t) > 0x7F:
        return ord(t)
    return int(t, 16)


def _parse_range(text: str) -> list[int]:
    lo, _, hi = text.partition("-")
    start = _parse_cp(lo)
    end = _parse_cp(hi) if hi else start
    return list(range(start, end + 1))


def _ink(glyph_set, name: str) -> tuple[float, float, float, float] | None:
    pen = BoundsPen(glyph_set)
    glyph_set[name].draw(pen)
    return pen.bounds


def _scale_from_base(base_path: Path, donor_path: Path) -> float:
    """用 FulinSemiFang 构建脚本自己那套参数反算 scale，避免手抄定值。"""
    import importlib.util

    build_py = Path(__file__).resolve().parents[1] / "FulinSemiFang" / "build.py"
    spec = importlib.util.spec_from_file_location("sf_build", build_py)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    base = TTFont(str(base_path), lazy=True)
    donor = TTFont(str(donor_path), lazy=True)
    try:
        return module._donor_params(base, donor).scale
    finally:
        base.close()
        donor.close()


def measure(font: TTFont, codepoints: list[int]) -> list[dict]:
    cmap = font.getBestCmap()
    glyph_set = font.getGlyphSet()
    rows: list[dict] = []
    for cp in codepoints:
        name = cmap.get(cp)
        if name is None:
            rows.append({"codepoint": cp, "glyph": None})
            continue
        advance, lsb = font["hmtx"].metrics[name]
        box = _ink(glyph_set, name)
        if box is None:
            rows.append(
                {"codepoint": cp, "glyph": name, "advance": advance, "lsb": lsb,
                 "box": None, "ink_width": None, "offset": None}
            )
            continue
        box = tuple(round(v) for v in box)
        offset = (box[0] + box[2]) / 2 - advance / 2
        rows.append(
            {
                "codepoint": cp,
                "glyph": name,
                "advance": advance,
                "lsb": lsb,
                "box": box,
                "ink_width": box[2] - box[0],
                "offset": round(offset, 1),
            }
        )
    return rows


def donor_rows(donor: TTFont, codepoints: list[int], scale: float | None) -> dict[int, dict]:
    cmap = donor.getBestCmap()
    glyph_set = donor.getGlyphSet()
    out: dict[int, dict] = {}
    for cp in codepoints:
        name = cmap.get(cp)
        if name is None:
            continue
        advance = donor["hmtx"].metrics[name][0]
        box = _ink(glyph_set, name)
        if box is None:
            out[cp] = {"glyph": name, "advance": advance, "box": None}
            continue
        box = tuple(round(v) for v in box)
        offset = (box[0] + box[2]) / 2 - advance / 2
        out[cp] = {
            "glyph": name,
            "advance": advance,
            "box": box,
            "offset": offset,
            "offset_scaled": round(offset * scale, 1) if scale else None,
        }
    return out


def figure_features(font: TTFont) -> list[dict]:
    """列出数字特性里仍指向数字的替换，以及变体字形各自的 advance。"""
    if "GSUB" not in font:
        return []
    cmap = font.getBestCmap()
    digits = {cmap[cp] for cp in DIGIT_CODEPOINTS if cp in cmap}
    gsub = font["GSUB"].table
    rows: list[dict] = []
    for record in gsub.FeatureList.FeatureRecord:
        if record.FeatureTag not in FIGURE_TAGS:
            continue
        for index in record.Feature.LookupListIndex:
            lookup = gsub.LookupList.Lookup[index]
            pairs: list[tuple[str, str]] = []
            for sub in lookup.SubTable:
                mapping = getattr(sub, "mapping", None)
                if not mapping:
                    continue
                for source, target in mapping.items():
                    if source in digits or target in digits:
                        pairs.append((source, target))
            rows.append(
                {
                    "feature": record.FeatureTag,
                    "lookup": index,
                    "kinds": sorted({type(sub).__name__ for sub in lookup.SubTable}),
                    "digit_pairs": pairs,
                }
            )
    variants: list[dict] = []
    order = font.getGlyphOrder()
    hmtx = font["hmtx"]
    for suffix in VARIANT_SUFFIXES:
        names = [n for n in order if n.endswith(suffix) and n in hmtx.metrics]
        if names:
            variants.append(
                {
                    "suffix": suffix,
                    "count": len(names),
                    "advances": sorted({hmtx.metrics[n][0] for n in names}),
                    "sample": names[:6],
                }
            )
    return rows + [{"variants": variants}]


def _report(
    label: str,
    upem: int,
    rows: list[dict],
    donor: dict[int, dict] | None,
    scale: float | None,
    figures: list[dict] | None,
    donor_label: str | None = None,
) -> str:
    lines = [f"## {label}", f"  upem={upem}"]
    if donor_label:
        lines.append(
            f"  供体 {donor_label}"
            + (f"，scale={scale:.6f}" if scale else "，未给 scale（只列供体原值）")
        )
    lines.append("")
    header = f"  {'码位':<8}{'字形':<10}{'advance':>8}{'lsb':>6}  {'墨迹框':<24}{'墨宽':>6}{'偏移':>8}"
    if donor is not None:
        header += f"{'供体adv':>9}{'供体偏移':>10}{'换算偏移':>10}{'差':>7}"
    lines.append(header)
    missing = [f"U+{r['codepoint']:04X}" for r in rows if r["glyph"] is None]
    for row in rows:
        cp = row["codepoint"]
        if row["glyph"] is None:
            continue
        box = row["box"]
        box_text = "无墨迹" if box is None else f"{box[0]},{box[1]},{box[2]},{box[3]}"
        line = (
            f"  U+{cp:04X} {row['glyph']:<10}{row['advance']:>8}{row['lsb']:>6}  "
            f"{box_text:<24}{(row['ink_width'] or 0):>6}"
            f"{(row['offset'] if row['offset'] is not None else 0):>8.1f}"
        )
        if donor is not None:
            d = donor.get(cp)
            if d is None or d.get("box") is None:
                line += f"{'—':>9}{'—':>10}{'—':>10}{'—':>7}"
            else:
                scaled = d["offset_scaled"] if scale else None
                diff = (
                    row["offset"] - scaled
                    if scaled is not None and row["offset"] is not None
                    else None
                )
                line += (
                    f"{d['advance']:>9}{d['offset']:>10.1f}"
                    f"{(scaled if scaled is not None else 0):>10.1f}"
                    f"{(diff if diff is not None else 0):>7.1f}"
                )
        lines.append(line)

    advances = [r["advance"] for r in rows if r["glyph"] is not None]
    if advances:
        buckets = sorted({a for a in advances})
        lines += [
            "",
            f"  advance 档位 {buckets}，合计 {sum(advances)}，均值 {sum(advances)/len(advances):.1f}",
        ]
        if len(buckets) > 1:
            lines.append("  advance 不统一：窄的那几个要么是供体比例宽度，要么没做统一")
        # 统一预案：最宽的字宽为准，窄的按两端 advance 之差平移一半
        widest = max(advances)
        movers = [
            f"{r['glyph']}{(widest - r['advance'])/2:+.1f}"
            for r in rows
            if r["glyph"] is not None and r["advance"] != widest
        ]
        lines.append(
            f"  统一预案：最宽 {widest}"
            + (f"，需右移 {'、'.join(movers)}" if movers else "，各字已同宽")
        )

    if figures:
        lines += ["", "  === 数字特性（GSUB）==="]
        for item in figures:
            if "variants" in item:
                variants = item["variants"]
                if not variants:
                    lines.append("  变体字形：无")
                for variant in variants:
                    lines.append(
                        f"  变体 {variant['suffix']}：{variant['count']} 个，"
                        f"advance {variant['advances']}，样例 {variant['sample']}"
                    )
                continue
            pairs = item["digit_pairs"]
            note = "无数字映射" if not pairs else f"{len(pairs)} 条：" + "、".join(
                f"{a}→{b}" for a, b in pairs[:6]
            )
            lines.append(
                f"  {item['feature']} (lookup {item['lookup']}, {item['kinds']}) {note}"
            )

    if missing:
        lines += ["", f"  字体里没有的码位：{missing}"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font", type=Path, help="要量的字体")
    parser.add_argument("--donor", type=Path, default=None,
                        help="供体字体：给了就并排量它的 advance 与墨迹偏移")
    parser.add_argument("--base", type=Path, default=None,
                        help="基底字体：与 --donor 一起用，按构建脚本的 _donor_params() 反算 scale")
    parser.add_argument("--scale", type=float, default=None,
                        help="直接给缩放系数，省掉 --base")
    parser.add_argument("--codepoints", nargs="+", default=None,
                        help="要量的码位或区间，默认 0030-0039；例：--codepoints 24F5-24FE")
    parser.add_argument("--figures", action="store_true",
                        help="另查 GSUB 数字特性与 .tf/.osf 变体字形")
    parser.add_argument("--json", action="store_true", help="JSON 输出")
    args = parser.parse_args(argv)

    if not args.font.is_file():
        print(f"文件不存在：{args.font}", file=sys.stderr)
        return 1

    codepoints = list(DIGIT_CODEPOINTS)
    if args.codepoints:
        codepoints = sorted({cp for spec in args.codepoints for cp in _parse_range(spec)})

    font = TTFont(str(args.font))
    label = f"{args.font.name} ({font['name'].getDebugName(1) or '—'})"
    rows = measure(font, codepoints)

    scale = args.scale
    donor_map: dict[int, dict] | None = None
    donor_label = None
    if args.donor:
        if scale is None and args.base:
            scale = _scale_from_base(args.base, args.donor)
        donor = TTFont(str(args.donor))
        donor_label = f"{args.donor.name} ({donor['name'].getDebugName(1) or '—'})"
        donor_map = donor_rows(donor, codepoints, scale)
    figures = figure_features(font) if args.figures else None

    if args.json:
        payload = {
            "font": str(args.font),
            "upem": font["head"].unitsPerEm,
            "scale": scale,
            "rows": rows,
            "donor": {str(cp): v for cp, v in (donor_map or {}).items()},
            "figures": figures,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    print(_report(label, font["head"].unitsPerEm, rows, donor_map, scale, figures, donor_label))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
