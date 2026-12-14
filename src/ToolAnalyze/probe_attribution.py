#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按合并规则统计成品 cmap 的码位来源归属（基底 vs donor）。

回答三个问题：

1. 成品里的每个码位由谁提供——基底（第一个字体）还是 donor（第二个字体）？
2. donor 的码位哪些进了成品、哪些没被采用？
3. 只看非 CJK 部分时，两边的覆盖与成品实际采用各是多少？

判定口径可以直接照抄构建脚本的规则，也可以由参数表达：

- ``--keep U+3000``：这些码位即便 donor 有也不采用（如全角空格必须恒 1 em）。
- 韩文单独算一条通道：donor 的韩文码位只要出现在成品里就算 donor 提供，没出现就
  计入未采用。因此「韩文整批关掉」的构建也会自然落到未采用清单，不需要额外开关。
- ``--hangul RANGES``：自定义韩文区间，默认与 ``src/FulinSemiFang/build.py``
  的 ``HANGUL_RANGES`` 一致（Jamo、兼容字母、音节、扩展 A/B）。

除统计外还会做自洽校验，任何一条不平衡都会明确报警：

- 成品 ⊆ 基底 ∪ donor（不允许有第三个来源）
- 规则判定的采用项都出现在成品里
- 基底保留 ⊆ 基底，且等于「基底 − 被 donor 顶掉」

输入接受 TTF/OTF/TTC、UFO、.glyphs、.glyphspackage，与 probe_coverage 一致；
但 base/donor 建议传编译好的 TTF，读 Glyphs 源会明显变慢。

用法（仓库根下）：

  .venv/Scripts/python.exe src/ToolAnalyze/probe_attribution.py \
      dist/FulinSemiFang-Regular.ttf \
      --base build/work/FulinSemiFang/inputs/ZhuqueFangsong.ttf \
      --donor external/Gowun-Batang/fonts/ttf/GowunBatang-Regular.ttf \
      --keep U+3000 --noncjk -o tmp/attribution.csv

  .venv/Scripts/python.exe src/ToolAnalyze/probe_attribution.py final.ttf \
      --base base.ttf --donor donor.ttf --dump-dir tmp/attrib --json tmp/attrib.json

参数：
  --base PATH      基底字体（成品的主要来源，如 zhuque）
  --donor PATH     donor 字体（补充来源，如 Gowun Batang）
  --keep CODES     不采用 donor 的码位：U+3000 / 0x3000 / 直接给字符，逗号分隔
  --hangul RANGES  自定义韩文区间（如 U+1100-U+11FF），逗号分隔
  --noncjk         只统计非 CJK 区（排除表意字、假名、韩文、注音、汉文训读）
  --sample N       未采用清单最多列几个，默认 0（全部列出）
  -o, --csv PATH   导出逐区块矩阵 CSV
  --json PATH      导出 JSON（汇总 + 自洽校验 + 逐区块矩阵 + 未采用清单）
  --dump-dir DIR   额外导出范围压缩后的逐码位清单
                   （base_surviving / donor_adopted / donor_unused .txt）
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

import coverage_core as core
from coverage_core import BLOCK_BY_KEY, block_of, char_repr, read_codepoints, resolve_path

DEFAULT_HANGUL_RANGES: Tuple[Tuple[int, int], ...] = (
    (0x1100, 0x11FF),
    (0x3130, 0x318F),
    (0xA960, 0xA97F),
    (0xAC00, 0xD7A3),
    (0xD7B0, 0xD7FF),
)
"""与 src/FulinSemiFang/build.py 的 HANGUL_RANGES 保持一致。"""

CJK_LIKE_KEYS = frozenset(core.CJK_IDEOGRAPH_KEYS) | frozenset(
    {
        "Hiragana",
        "Katakana",
        "KatakanaPhoneticExt",
        "HangulSyllables",
        "HangulJamo",
        "HangulJamoExtA",
        "HangulJamoExtB",
        "HangulCompatJamo",
        "Bopomofo",
        "BopomofoExtended",
        "Kanbun",
        "KanaSupplement",
        "KanaExtendedA",
        "KanaExtendedB",
        "SmallKanaExtension",
    }
)
"""--noncjk 的排除口径：CJK 表意字 + 假名 + 韩文 + 注音 + 汉文训读。

CJK 符号和标点（U+3000–U+303F）不在排除之列，与 review 文档的表一致。
"""

MATRIX_COLUMNS: Tuple[str, ...] = (
    "block",
    "block_name",
    "start",
    "end",
    "base",
    "donor",
    "overlap",
    "donor_adopted",
    "donor_unused",
    "base_surviving",
    "extra",
    "final",
    "samples",
)


# ---------------------------------------------------------------- 参数解析


def parse_codepoints(raw: Optional[str]) -> Set[int]:
    """解析 ``U+3000,0x3001,。,U+3002-U+3003`` 这类写法。"""
    codes: Set[int] = set()
    if not raw:
        return codes
    for token in raw.split(","):
        token = token.strip()
        if not token:
            continue
        if "-" in token and token.upper().startswith("U+"):
            lo_text, hi_text = token.split("-", 1)
            lo = int(lo_text.replace("U+", "").replace("u+", ""), 16)
            hi_text = hi_text.strip()
            hi = int(hi_text.replace("U+", "").replace("u+", ""), 16) if hi_text.upper().startswith("U+") else int(hi_text, 16)
            codes.update(range(lo, hi + 1))
            continue
        if token.upper().startswith("U+"):
            codes.add(int(token[2:], 16))
        elif token.lower().startswith("0x"):
            codes.add(int(token, 16))
        elif len(token) == 1:
            codes.add(ord(token))
        else:
            codes.add(int(token, 16))
    return codes


def parse_ranges(raw: Optional[str]) -> Optional[Tuple[Tuple[int, int], ...]]:
    if not raw:
        return None
    ranges: List[Tuple[int, int]] = []
    for token in raw.split(","):
        token = token.strip()
        if not token:
            continue
        if "-" not in token:
            raise SystemExit(f"韩文区间需要写成 U+1100-U+11FF：{token}")
        lo_text, hi_text = token.split("-", 1)
        lo = int(lo_text.replace("U+", "").replace("u+", ""), 16)
        hi = int(hi_text.replace("U+", "").replace("u+", ""), 16)
        ranges.append((lo, hi))
    return tuple(ranges)


# ---------------------------------------------------------------- 归属计算


def codes_of(path: Path) -> Tuple[Set[int], Dict[int, str], str]:
    entries, _unmapped, fmt = read_codepoints(path)
    names: Dict[int, str] = {}
    for glyph_name, code in entries:
        if code is not None and code >= 0:
            names.setdefault(code, glyph_name)
    return set(names), names, fmt


def in_ranges(cp: int, ranges: Sequence[Tuple[int, int]]) -> bool:
    return any(lo <= cp <= hi for lo, hi in ranges)


def compress_ranges(codes: Iterable[int]) -> List[str]:
    """把码位集合压成 ``U+XXXX`` / ``U+XXXX-U+YYYY`` 的段列表。"""
    ordered = sorted(codes)
    out: List[str] = []
    start = prev = None
    for cp in ordered:
        if start is None:
            start = prev = cp
            continue
        if cp == prev + 1:
            prev = cp
            continue
        out.append(f"U+{start:04X}" if start == prev else f"U+{start:04X}-U+{prev:04X}")
        start = prev = cp
    if start is not None:
        out.append(f"U+{start:04X}" if start == prev else f"U+{start:04X}-U+{prev:04X}")
    return out


def block_label(cp: int) -> Tuple[str, str]:
    block = block_of(cp)
    if block is None:
        return "Outside", "区块外"
    return block.key, block.display or block.name


class Attribution:
    """按规则把成品的码位拆成「donor 采用」「基底保留」两堆，并给出未采用清单。

    韩文不参与 --keep 判定，它走独立通道：donor 的韩文码位只要出现在成品里就算
    donor 提供，没有出现就计入未采用（构建时把韩文关掉的情形自然成立）。
    """

    def __init__(
        self,
        final: Set[int],
        base: Set[int],
        donor: Set[int],
        *,
        keep: Set[int],
        hangul_ranges: Sequence[Tuple[int, int]],
        extra: Optional[Set[int]] = None,
    ) -> None:
        self.final = final
        self.base = base
        self.donor = donor
        self.keep = keep
        self.hangul_ranges = hangul_ranges
        # 第三来源（如 ChillKai 补字）：只认「基底与 donor 都没有」的那部分码位，
        # 它既参与「成品 ⊆ 基底 ∪ donor ∪ extra」校验，也不算进基底保留。
        self.extra = extra or set()
        self.extra_only = self.extra - base - donor
        self.extra_used = self.extra_only & final
        self.donor_hangul = {cp for cp in donor if in_ranges(cp, hangul_ranges)}
        self.donor_other = donor - self.donor_hangul
        # 规则判定的非韩文采用（受 --keep 约束），以及实际进了成品的韩文
        self.adopted_other = self.donor_other - keep
        self.hangul_channel = self.donor_hangul & final
        self.adopted = self.adopted_other | self.hangul_channel
        self.unused = donor - self.adopted
        self.base_surviving = final - self.adopted - self.extra_used
        self.overlap = base & self.adopted
        self.orphan = final - base - donor - self.extra_only
        self.missing = self.adopted_other - final

    # ---- 自洽校验 -------------------------------------------------

    def checks(self) -> List[Tuple[str, bool, str]]:
        source_label = "基底 ∪ donor ∪ extra" if self.extra else "基底 ∪ donor"
        return [
            (
                f"成品 ⊆ {source_label}",
                not self.orphan,
                f"既不属基底也不属 donor：{len(self.orphan):,}",
            ),
            (
                "规则判定的采用项都在成品里",
                not self.missing,
                f"采用但成品没有：{len(self.missing):,}",
            ),
            (
                "基底保留 ⊆ 基底",
                self.base_surviving <= self.base,
                f"基底没有却算成基底保留：{len(self.base_surviving - self.base):,}",
            ),
            (
                "基底保留 = 基底 − 被替换",
                len(self.base_surviving) == len(self.base - self.overlap),
                f"{len(self.base_surviving):,} vs {len(self.base - self.overlap):,}",
            ),
        ]

    # ---- 区块矩阵 -------------------------------------------------

    def block_rows(self, *, noncjk: bool) -> List[dict]:
        def count(code_set: Iterable[int]) -> Counter:
            bucket: Counter = Counter()
            for cp in code_set:
                block = block_of(cp)
                bucket[block.key if block is not None else "Outside"] += 1
            return bucket

        base_c, donor_c = count(self.base), count(self.donor)
        adopted_c, surviving_c = count(self.adopted), count(self.base_surviving)
        unused_c, overlap_c = count(self.unused), count(self.overlap)
        extra_c = count(self.extra_used)

        keys = (
            set(base_c)
            | set(donor_c)
            | set(adopted_c)
            | set(surviving_c)
            | set(unused_c)
            | set(extra_c)
        )
        rows: List[dict] = []
        for key in keys:
            if noncjk and key in CJK_LIKE_KEYS:
                continue
            block = BLOCK_BY_KEY.get(key)
            rows.append(
                {
                    "block": key,
                    "block_name": (block.display or block.name) if block is not None else "区块外",
                    "start": f"U+{block.start:04X}" if block is not None else "",
                    "end": f"U+{block.end:04X}" if block is not None else "",
                    "base": base_c[key],
                    "donor": donor_c[key],
                    "overlap": overlap_c[key],
                    "donor_adopted": adopted_c[key],
                    "donor_unused": unused_c[key],
                    "base_surviving": surviving_c[key],
                    "extra": extra_c[key],
                    "final": adopted_c[key] + surviving_c[key] + extra_c[key],
                }
            )
        rows.sort(key=lambda row: BLOCK_BY_KEY[row["block"]].start if row["block"] in BLOCK_BY_KEY else 1 << 30)
        return rows

    # ---- 汇总 -----------------------------------------------------

    def summary(self) -> dict:
        return {
            "final": len(self.final),
            "base": len(self.base),
            "donor": len(self.donor),
            "donor_adopted": len(self.adopted),
            "donor_adopted_non_hangul": len(self.adopted_other),
            "donor_adopted_hangul": len(self.hangul_channel),
            "donor_unused": len(self.unused),
            "donor_unused_codepoints": [f"U+{cp:04X}" for cp in sorted(self.unused)],
            "overlap": len(self.overlap),
            "base_surviving": len(self.base_surviving),
            "orphan": len(self.orphan),
            "missing_in_final": len(self.missing),
            "extra": len(self.extra),
            "extra_only": len(self.extra_only),
            "extra_used": len(self.extra_used),
            "extra_used_codepoints": [f"U+{cp:04X}" for cp in sorted(self.extra_used)],
            "keep": [f"U+{cp:04X}" for cp in sorted(self.keep)],
        }


# ---------------------------------------------------------------- 输出


def render_summary(attr: Attribution, paths: Tuple[Path, Path, Path], fmts: Tuple[str, str, str]) -> None:
    final_path, base_path, donor_path = paths
    print("=" * 78)
    print("成品 cmap 来源归属")
    print("=" * 78)
    print(f"成品：{final_path}  [{fmts[0]}]")
    print(f"基底：{base_path}  [{fmts[1]}]")
    print(f"donor：{donor_path}  [{fmts[2]}]")
    if attr.keep:
        print(f"不采用码位（--keep）：{', '.join(f'U+{cp:04X}' for cp in sorted(attr.keep))}")
    print()
    print(f"成品码位            {len(attr.final):>9,}")
    print(f"基底码位            {len(attr.base):>9,}")
    print(f"donor 码位          {len(attr.donor):>9,}")
    print()
    print(
        f"donor 采用          {len(attr.adopted):>9,}"
        f"  = 非韩文 {len(attr.adopted_other):,} + 韩文 {len(attr.hangul_channel):,}"
    )
    print(f"  ├ 原地替换基底    {len(attr.overlap):>9,}")
    print(f"  └ 纯新增          {len(attr.adopted - attr.base):>9,}")
    print(f"donor 未采用        {len(attr.unused):>9,}")
    print(f"基底保留            {len(attr.base_surviving):>9,}")
    if attr.extra:
        print(
            f"第三来源提供        {len(attr.extra_used):>9,}"
            f"（声明 {len(attr.extra):,} 个码位）"
        )
    print()
    print("自洽校验：")
    for label, ok, detail in attr.checks():
        print(f"  [{'通过' if ok else '不符'}] {label}（{detail}）")


def render_unused(attr: Attribution, sample: int) -> None:
    print()
    print(f"donor 有、成品未采用的码位（{len(attr.unused)} 个）")
    if not attr.unused:
        print("  （无）")
        return
    shown = sorted(attr.unused) if sample <= 0 else sorted(attr.unused)[: max(sample, 1)]
    for cp in shown:
        key, name = block_label(cp)
        print(f"  U+{cp:04X}  {char_repr(cp)!r:<4} {name}")
    if sample > 0 and len(attr.unused) > len(shown):
        print(f"  …… 其余 {len(attr.unused) - len(shown):,} 个详见 --json / --dump-dir")


def render_rows(rows: Sequence[dict], title: str) -> None:
    header = (
        f"{title:<30}{'范围':<20}{'基底':>8}{'donor':>8}{'重叠':>7}"
        f"{'采用':>8}{'未采用':>8}{'基底留':>8}{'第三源':>7}{'成品':>8}"
    )
    print()
    print(header)
    print("-" * len(header))
    totals: Counter = Counter()
    for row in rows:
        totals.update({key: row[key] for key in ("base", "donor", "overlap", "donor_adopted", "donor_unused", "base_surviving", "extra", "final")})
        rng = f"{row['start']}–{row['end']}" if row["start"] else ""
        print(
            f"{row['block_name'][:29]:<30}{rng:<20}{row['base']:>8,}{row['donor']:>8,}{row['overlap']:>7,}"
            f"{row['donor_adopted']:>8,}{row['donor_unused']:>8,}{row['base_surviving']:>8,}"
            f"{row['extra']:>7,}{row['final']:>8,}"
        )
    print("-" * len(header))
    print(
        f"{'合计':<30}{'':<20}{totals['base']:>8,}{totals['donor']:>8,}{totals['overlap']:>7,}"
        f"{totals['donor_adopted']:>8,}{totals['donor_unused']:>8,}{totals['base_surviving']:>8,}"
        f"{totals['extra']:>7,}{totals['final']:>8,}"
    )


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="按合并规则统计成品码位来源归属（基底 vs donor）")
    parser.add_argument("final", nargs="?", type=Path, help="成品字体")
    parser.add_argument("--base", type=Path, required=False, help="基底字体")
    parser.add_argument("--donor", type=Path, required=False, help="donor 字体")
    parser.add_argument(
        "--extra",
        type=Path,
        action="append",
        help=(
            "第三来源字体（可重复），如 ChillKai 补字用到的 ChillKai.ttf；"
            "只放宽「成品 ⊆ 基底 ∪ donor」校验，不改 donor 口径"
        ),
    )
    parser.add_argument("--keep", help="不采用 donor 的码位（U+3000 / 0x3000 / 单字符，逗号分隔）")
    parser.add_argument("--hangul", help="自定义韩文区间，如 U+1100-U+11FF,U+AC00-U+D7A3")
    parser.add_argument("--noncjk", action="store_true", help="只统计非 CJK 区")
    parser.add_argument("--sample", type=int, default=0, help="未采用清单最多列几个，0 为全部")
    parser.add_argument("-o", "--csv", type=Path, help="导出逐区块矩阵 CSV")
    parser.add_argument("--json", type=Path, help="导出 JSON")
    parser.add_argument("--dump-dir", type=Path, help="导出范围压缩的逐码位清单")
    args = parser.parse_args(argv)

    if not args.base or not args.donor:
        raise SystemExit("需要 --base 与 --donor（成品路径作为位置参数）")
    final_path = resolve_path(str(args.final)) if args.final else None
    if final_path is None:
        raise SystemExit("缺少成品路径")
    base_path = resolve_path(str(args.base))
    donor_path = resolve_path(str(args.donor))

    final, _final_names, final_fmt = codes_of(final_path)
    base, _base_names, base_fmt = codes_of(base_path)
    donor, _donor_names, donor_fmt = codes_of(donor_path)
    extra_paths = [resolve_path(str(p)) for p in (args.extra or [])]
    extra: Set[int] = set()
    for path in extra_paths:
        codes, _names, _fmt = codes_of(path)
        extra |= codes
        print(f"第三来源：{path}（{len(codes):,} 个码位）")

    attr = Attribution(
        final,
        base,
        donor,
        keep=parse_codepoints(args.keep),
        hangul_ranges=parse_ranges(args.hangul) or DEFAULT_HANGUL_RANGES,
        extra=extra,
    )

    render_summary(attr, (final_path, base_path, donor_path), (final_fmt, base_fmt, donor_fmt))
    render_unused(attr, args.sample)

    rows = attr.block_rows(noncjk=args.noncjk)
    scope = "非 CJK 区块" if args.noncjk else "全部区块"
    render_rows(rows, f"{scope}")

    if args.noncjk:
        noncjk_final = sum(1 for cp in attr.final if (block_of(cp) is None or block_of(cp).key not in CJK_LIKE_KEYS))
        noncjk_adopted = sum(1 for cp in attr.adopted if (block_of(cp) is None or block_of(cp).key not in CJK_LIKE_KEYS))
        print(
            f"\n非 CJK 小结：成品 {noncjk_final:,} = donor 采用 {noncjk_adopted:,}"
            f" + 基底保留 {noncjk_final - noncjk_adopted:,}"
        )

    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=MATRIX_COLUMNS)
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
        print(f"\nCSV 已写入: {args.csv}")

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "final": str(final_path),
            "base": str(base_path),
            "donor": str(donor_path),
            "extra": [str(path) for path in extra_paths],
            "noncjk_scope": args.noncjk,
            "summary": attr.summary(),
            "checks": [{"label": label, "ok": ok, "detail": detail} for label, ok, detail in attr.checks()],
            "columns": list(MATRIX_COLUMNS),
            "rows": rows,
        }
        args.json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"JSON 已写入: {args.json}")

    if args.dump_dir:
        args.dump_dir.mkdir(parents=True, exist_ok=True)
        for name, codes in (
            ("base_surviving", attr.base_surviving),
            ("donor_adopted", attr.adopted),
            ("donor_unused", attr.unused),
        ):
            target = args.dump_dir / f"{name}.txt"
            target.write_text("\n".join(compress_ranges(codes)) + "\n", encoding="utf-8")
            print(f"清单已写入: {target}（{len(codes):,} 个码位，{len(compress_ranges(codes))} 段）")

    failures = [label for label, ok, _ in attr.checks() if not ok]
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
