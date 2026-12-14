#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""缺口归因：给定一批缺字，在若干候选字体里查谁能补、补进来度量合不合。

缺口清单有三种来源，任选其一：

- ``--missing gaps.csv``：``probe_coverage.py --missing`` 的产物（列见
  ``coverage_core.GAP_COLUMNS``），自动去重并按编码集分组；
- ``--chars 々ㄅ㈠`` / ``--codepoints 3005 3105``：临时手挑几个字；
- ``--range 2500-257F``：按码位区间铺开（可重复）。

每个候选字体逐字报：有没有这个码位、挂的是哪个字形名、advance、包围盒。有了
这些数才能判断「补进来的字宽度对不对、会不会压线」，而不是只看覆盖率。

    .venv/Scripts/python.exe src/ToolAnalyze/probe_gap_fill.py \
        --missing tmp/gaps.csv \
        --font external/Gowun-Batang/fonts/ttf/GowunBatang-Regular.ttf \
        --font external/Chillkai-release/ChillKai/ChillKai.ttf \
        --font build/work/FulinSemiFang/inputs/ZhuqueFangsong.ttf \
        -o tmp/gap-fill.csv

输出两段：**按候选汇总**（覆盖数 / 缺口数 / 其中 advance 达标的数）与**逐字明细**
（``--detail`` 才打印全部，默认只打印第一个候选未覆盖的字）。CSV 为逐字长表，
一个（码位, 候选）一行，Excel 直接能透视。
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

from fontTools.ttLib import TTCollection, TTFont
from fontTools import unicodedata as fud


def load(path: str) -> TTFont:
    if ":" in path and not path[1:3] == ":\\":
        p, face = path.rsplit(":", 1)
        if face.isdigit():
            return TTCollection(p)[int(face)]
    return TTFont(path, lazy=True)


def label_of(path: str) -> str:
    p = Path(path.split(":")[0] if not path[1:3] == ":\\" else path)
    return p.stem if ":" not in path else f"{p.stem}#{path.rsplit(':', 1)[1]}"


def parse_cp(text: str) -> int:
    t = text.strip()
    if t.lower().startswith("u+"):
        return int(t[2:], 16)
    if len(t) == 1 and ord(t) > 0x7F:
        return ord(t)
    return int(t, 16)


def codepoints_from_missing(path: str) -> tuple[list[int], dict[int, str]]:
    """读 coverage_core 的缺字 CSV，返回去重码位与「码位→编码集」标签。"""
    cps: set[int] = set()
    enc: dict[int, str] = {}
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            raw = row.get("codepoint") or ""
            if not raw:
                continue
            cp = int(raw, 16) if not raw.isdigit() else int(raw)
            cps.add(cp)
            enc.setdefault(cp, row.get("encoding", ""))
    return sorted(cps), enc


def codepoints_from_args(chars, codepoints, ranges) -> list[int]:
    cps: set[int] = set()
    for ch in chars or []:
        cps.update(ord(c) for c in ch)
    for t in codepoints or []:
        cps.add(parse_cp(t))
    for rng in ranges or []:
        lo, _, hi = rng.partition("-")
        cps.update(range(parse_cp(lo), parse_cp(hi or lo) + 1))
    return sorted(cps)


def probe(font: TTFont, cp: int) -> dict:
    cmap = font.getBestCmap()
    name = cmap.get(cp)
    out = {"present": name is not None, "glyph": name or "", "advance": "", "xMin": "", "yMin": "", "xMax": "", "yMax": ""}
    if name is None:
        return out
    adv, _lsb = font["hmtx"].metrics.get(name, ("", ""))
    out["advance"] = adv
    if "glyf" in font and name in font["glyf"]:
        g = font["glyf"][name]
        if g.numberOfContours != 0 and hasattr(g, "xMin"):
            out.update(xMin=g.xMin, yMin=g.yMin, xMax=g.xMax, yMax=g.yMax)
    return out


def fmt(cp: int) -> str:
    ch = chr(cp)
    return f"U+{cp:04X} {ch if ch.isprintable() and not ch.isspace() else '·'}"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="缺口归因：缺字在候选字体里的覆盖与度量")
    src = p.add_argument_group("缺口来源（任选其一）")
    src.add_argument("--missing", help="probe_coverage.py --missing 产出的 CSV")
    src.add_argument("--chars", nargs="+", help="直接给字符，如 々 ㄅ ㈠")
    src.add_argument("--codepoints", nargs="+", help="十六进制码位，如 3005 3105")
    src.add_argument("--range", nargs="+", dest="ranges", help="码位区间，如 2500-257F")
    p.add_argument(
        "--font",
        action="append",
        required=True,
        help="候选字体，可重复；path:N 选 TTC 面",
    )
    p.add_argument("--expect-advance", type=int, default=None, help="把 advance 等于该值的记为达标（如全角 1000）")
    p.add_argument("--advance-tolerance", type=int, default=0, help="达标判定的容差，默认 0")
    p.add_argument("--exclude-covered-by", help="以某字体为基准，只列它没有的码位（先算缺口再归因）")
    p.add_argument("--detail", action="store_true", help="逐字打印每个候选的结果")
    p.add_argument("--limit", type=int, default=12, help="默认模式下最多打印多少个字，0 为不限")
    p.add_argument("-o", "--csv", help="逐字长表落 CSV")
    args = p.parse_args(argv)

    if args.missing:
        cps, enc_of = codepoints_from_missing(args.missing)
    else:
        cps = codepoints_from_args(args.chars, args.codepoints, args.ranges)
        enc_of = {}
    if not cps:
        print("没有任何码位：给 --missing / --chars / --codepoints / --range 之一", file=sys.stderr)
        return 2

    fonts = []
    for path in args.font:
        try:
            fonts.append((label_of(path), load(path)))
        except Exception as exc:  # noqa: BLE001
            print(f"读取失败 {path}：{exc}", file=sys.stderr)
            return 2

    if args.exclude_covered_by:
        ref = load(args.exclude_covered_by).getBestCmap()
        before = len(cps)
        cps = [cp for cp in cps if cp not in ref]
        print(f"以 {label_of(args.exclude_covered_by)} 为基准剔除已覆盖：{before} → {len(cps)}")

    rows = []
    per_font = defaultdict(lambda: {"covered": 0, "adv_ok": 0})
    for cp in cps:
        row = {
            "codepoint": f"{cp:04X}",
            "char": chr(cp),
            "block": fud.block(chr(cp)),
            "encoding": enc_of.get(cp, ""),
        }
        for label, font in fonts:
            r = probe(font, cp)
            row[f"{label}:present"] = int(r["present"])
            row[f"{label}:glyph"] = r["glyph"]
            row[f"{label}:advance"] = r["advance"]
            row[f"{label}:xMin"] = r["xMin"]
            row[f"{label}:yMin"] = r["yMin"]
            row[f"{label}:xMax"] = r["xMax"]
            row[f"{label}:yMax"] = r["yMax"]
            if r["present"]:
                per_font[label]["covered"] += 1
                if args.expect_advance is not None and r["advance"] != "":
                    if abs(r["advance"] - args.expect_advance) <= args.advance_tolerance:
                        per_font[label]["adv_ok"] += 1
        rows.append(row)

    by_block = defaultdict(int)
    for cp in cps:
        by_block[fud.block(chr(cp))] += 1

    print(f"缺口 {len(cps)} 个码位，跨 {len(by_block)} 个区块，候选 {len(fonts)} 个\n")
    head = f"{'候选':28s} {'覆盖':>6s} {'占比':>7s}"
    if args.expect_advance is not None:
        head += f" {'advance='+str(args.expect_advance):>12s}"
    print(head)
    for label, _font in fonts:
        s = per_font[label]
        ratio = s["covered"] / len(cps) * 100
        line = f"{label:28s} {s['covered']:6d} {ratio:6.1f}%"
        if args.expect_advance is not None:
            line += f" {s['adv_ok']:12d}"
        print(line)

    print("\n按区块：")
    for block, cnt in sorted(by_block.items(), key=lambda kv: -kv[1]):
        print(f"  {cnt:5d}  {block}")

    shown = rows if args.detail or args.limit == 0 else rows[: args.limit]
    if shown:
        print(f"\n逐字明细（{len(shown)}/{len(rows)}）：")
        for row in shown:
            bits = []
            for label, _font in fonts:
                if row[f"{label}:present"]:
                    adv = row[f"{label}:advance"]
                    bits.append(f"{label}:adv={adv}")
                else:
                    bits.append(f"{label}:-")
            extra = f" [{row['encoding']}]" if row["encoding"] else ""
            print(f"  U+{row['codepoint']} {row['char']}  " + "  ".join(bits) + extra)
        if len(shown) < len(rows):
            print(f"  …余 {len(rows) - len(shown)} 个，用 --detail 或调整 --limit")

    if args.csv:
        Path(args.csv).parent.mkdir(parents=True, exist_ok=True)
        with open(args.csv, "w", newline="", encoding="utf-8-sig") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nCSV: {args.csv}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
