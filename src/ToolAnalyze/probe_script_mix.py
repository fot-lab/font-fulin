#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 Unicode 文种分组，检查成品字体的基础字母是否被外来来源「混入」。

问题背景：多来源合并时，基底的自有文字（西里尔、希腊……）常用复合字形
把拉丁基字母当组件复用（``uni0410`` 由 ``A`` 拼出、``Ӕ`` 由 ``AE`` 拼出）。
一旦 donor 把 ``A``/``AE`` 这类名字顶掉，这些字**不会出现在 donor 的 cmap 里**，
却被动继承了 donor 的笔画——cmap 上看不出问题，只有追到组件根才能发现。

判定链（逐码位）：

1. 用 ``fontTools.unicodedata.script()`` 取码位所属文种；
2. 递归展开 ``glyf`` 组件到简单轮廓根（复合字按名字引用，名字即身份）；
3. 根名若属于「donor cmap ∩ 基底 cmap」的集合，即为**被顶掉的名字**；
4. 把根的 Unicode 类别分成 letter / mark / other，只有 letter 计入「借基字母」，
   mark（accent、combining）单独计数，按「基础字母须同源、附标可混搭」的规则放行。

根名到类别的解析顺序：名字本身有码位 → 剥掉 ``.sc`` / ``.case`` / ``.dnom``
这类后缀再查 → 解析 ``uniXXXX`` → 希腊字母名表 → 附标名表 → 单/双字符 ASCII
字母名。仍判不出的根会在 ``--verbose`` 下列出，不静默当成"没事"。

用法：

    .venv/Scripts/python.exe src/ToolAnalyze/probe_script_mix.py \
        dist/FulinSemiFang-Regular.ttf \
        --base build/work/FulinSemiFang/inputs/ZhuqueFangsong.ttf \
        --donor external/Gowun-Batang/fonts/ttf/GowunBatang-Regular.ttf \
        --baseline baseline/FulinSemiFang-Regular.ttf \
        --fail-on-mixed

    # 严格模式：各文种（含拉丁）只用本族被顶掉的基础字母
    ... --allow none

    # 只出非拉丁文种的表
    ... --exclude Latn

退出码：0 正常；1 有违规（配合 ``--fail-on-mixed``）；2 参数或输入错误。
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import unicodedata as ud
from collections import defaultdict
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools import unicodedata as fud

# 输出矩阵列，与 coverage_core.MATRIX_COLUMNS 的思路一致：定长、可直接落 CSV。
MATRIX_COLUMNS = (
    "script",
    "codepoints",
    "composites",
    "aliased",
    "reuse_letters",
    "reuse_marks",
    "self_drawn",
    "reuse_ratio",
    "borrowed_roots",
)

GREEK_NAMES = {
    "alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta",
    "iota", "kappa", "lambda", "mu", "nu", "xi", "omicron", "pi", "rho",
    "sigma", "tau", "upsilon", "phi", "chi", "psi", "omega",
}

# 无码位、也不是希腊名的拉丁系字母名
LATIN_NAMES = {
    "AE", "ae", "OE", "oe", "Oslash", "oslash", "Lslash", "lslash",
    "Dcroat", "dcroat", "Hbar", "hbar", "Eth", "eth", "Thorn", "thorn",
    "dotlessi", "dotlessj", "germandbls", "IJ", "ij", "Ng", "ng",
    "Ohorn", "ohorn", "Uhorn", "uhorn", "Aogonek", "aogonek",
    "Eogonek", "eogonek", "Iogonek", "iogonek", "Uogonek", "uogonek",
}

MARK_NAMES = {
    "grave", "acute", "circumflex", "tilde", "dieresis", "ring", "cedilla",
    "caron", "breve", "macron", "ogonek", "dotaccent", "hungarumlaut",
    "commaaccent", "candrabindu", "horn", "slashcomb", "uni0338",
}

# 无码位的标点名，判为 other（既非基字母也非附标）
PUNCT_NAMES = {
    "semicolon", "colon", "comma", "period", "exclam", "question", "hyphen",
    "parenleft", "parenright", "bracketleft", "bracketright", "braceleft",
    "braceright", "quotesingle", "quotedbl", "quoteright", "quoteleft",
    "periodcentered", "slash", "backslash", "bar", "underscore", "asterisk",
    "plus", "equal", "less", "greater", "numbersign", "dollar", "percent",
    "ampersand", "at", "asciitilde", "asciicircum", "section", "paragraph",
    "dagger", "daggerdbl", "bullet", "ellipsis", "endash", "emdash",
}

SUFFIXES = (
    ".sc", ".case", ".dnom", ".numr", ".sinf", ".lower", ".cy", ".sups",
    ".subs", ".alt", ".tf", ".lf", ".osf", ".salt", ".ss01", ".ss02",
)


def strip_suffix(name: str) -> tuple[str, str]:
    """返回 (基名, 已剥掉的后缀串)。后缀可叠加，如 ``acutecomb.case``。"""
    stem, dropped = name, ""
    while True:
        for suf in SUFFIXES:
            if stem.endswith(suf):
                stem = stem[: -len(suf)]
                dropped += suf
                break
        else:
            return stem, dropped


def parse_uni_name(name: str) -> int | None:
    """``uniXXXX`` / ``uXXXXX`` → 码位。"""
    if name.startswith("uni") and len(name) >= 7:
        try:
            return int(name[3:7], 16)
        except ValueError:
            return None
    if name.startswith("u") and 5 <= len(name) <= 6:
        try:
            return int(name[1:], 16)
        except ValueError:
            return None
    return None


class CategoryResolver:
    """根名 → letter / mark / other；判不出时返回 None 并记账。"""

    def __init__(self, name_maps: list[dict[str, int]]):
        self.name_to_cp: dict[str, int] = {}
        for m in name_maps:
            for name, cp in m.items():
                self.name_to_cp.setdefault(name, cp)
        self.unresolved: dict[str, int] = defaultdict(int)

    def _cp_of(self, name: str) -> int | None:
        if name in self.name_to_cp:
            return self.name_to_cp[name]
        stem, _ = strip_suffix(name)
        if stem in self.name_to_cp:
            return self.name_to_cp[stem]
        return parse_uni_name(name) or parse_uni_name(stem)

    def classify(self, name: str) -> str | None:
        cp = self._cp_of(name)
        if cp is not None:
            cat = ud.category(chr(cp))
            if cat.startswith("M"):
                return "mark"
            if cat.startswith("L"):
                return "letter"
            return "other"

        stem, _ = strip_suffix(name)
        low = stem.lower()
        if "comb" in low or low in MARK_NAMES:
            return "mark"
        if low in PUNCT_NAMES:
            return "other"
        if low in GREEK_NAMES or stem in GREEK_NAMES:
            return "letter"
        if stem in LATIN_NAMES or stem.capitalize() in LATIN_NAMES:
            return "letter"
        if stem.isascii() and stem.isalpha() and 1 <= len(stem) <= 2:
            return "letter"
        self.unresolved[name] += 1
        return None


def glyph_roots(glyf, name: str, memo: dict[str, frozenset[str]]) -> frozenset[str]:
    """递归求一个字形到底落在哪些简单轮廓上。"""
    if name in memo:
        return memo[name]
    glyph = glyf[name]
    if not glyph.isComposite():
        memo[name] = frozenset((name,))
        return memo[name]
    out: set[str] = set()
    stack = [c.glyphName for c in glyph.components]
    seen = set()
    while stack:
        child = stack.pop()
        if child in seen:
            continue
        seen.add(child)
        if child in memo:
            out |= memo[child]
            continue
        cg = glyf[child]
        if cg.isComposite():
            stack.extend(c.glyphName for c in cg.components)
        else:
            out.add(child)
    memo[name] = frozenset(out)
    return memo[name]


def replaced_names(base: TTFont, donors: list[TTFont]) -> set[str]:
    """基底里会被 donor 顶掉的名字：名字相同且 donor 也有该码位。"""
    base_cmap = base.getBestCmap()
    names = set()
    for donor in donors:
        for cp, name in donor.getBestCmap().items():
            if base_cmap.get(cp) == name:
                names.add(name)
    return names


def audit(font: TTFont, replaced: set[str], resolver: CategoryResolver) -> dict:
    cmap = font.getBestCmap()
    glyf = font["glyf"]
    memo: dict[str, frozenset[str]] = {}

    cps_per_name: dict[str, list[int]] = defaultdict(list)
    for cp, name in cmap.items():
        cps_per_name[name].append(cp)

    rows: dict[str, dict] = {}
    violations: list[dict] = []
    for cp, name in sorted(cmap.items()):
        script = fud.script(chr(cp)) or "Zyyy"
        if script in ("Zyyy", "Zinh", "Zzzz"):
            script = "Zyyy"
        row = rows.setdefault(
            script,
            {
                "script": script,
                "cps": 0,
                "composites": 0,
                "aliased": 0,
                "reuse_letters": 0,
                "reuse_marks": 0,
                "roots_letters": defaultdict(set),
            },
        )
        row["cps"] += 1
        if len(cps_per_name[name]) > 1:
            row["aliased"] += 1

        if not glyf[name].isComposite():
            continue
        row["composites"] += 1
        hit = glyph_roots(glyf, name, memo) & replaced
        if not hit:
            continue
        letters = set()
        marks = set()
        for root in hit:
            kind = resolver.classify(root)
            if kind == "letter":
                letters.add(root)
            elif kind == "mark":
                marks.add(root)
        if letters:
            row["reuse_letters"] += 1
            for root in letters:
                row["roots_letters"][root].add(cp)
            violations.append(
                {
                    "script": script,
                    "codepoint": cp,
                    "char": chr(cp),
                    "name": name,
                    "roots": sorted(letters),
                }
            )
        elif marks:
            row["reuse_marks"] += 1
            violations_roots = None  # 附标按规则允许
    return {"rows": rows, "violations": violations}


def matrix(rows: dict[str, dict], order: list[str] | None) -> list[dict]:
    out = []
    for script in sorted(rows, key=lambda s: (-rows[s]["cps"], s)):
        r = rows[script]
        self_drawn = r["cps"] - r["composites"]
        out.append(
            {
                "script": script,
                "codepoints": r["cps"],
                "composites": r["composites"],
                "aliased": r["aliased"],
                "reuse_letters": r["reuse_letters"],
                "reuse_marks": r["reuse_marks"],
                "self_drawn": self_drawn,
                "reuse_ratio": round(r["composites"] / r["cps"], 6) if r["cps"] else 0.0,
                "borrowed_roots": ";".join(
                    f"{k}({len(v)})"
                    for k, v in sorted(r["roots_letters"].items(), key=lambda kv: (-len(kv[1]), kv[0]))
                ),
            }
        )
    return out


def load(path: str) -> TTFont:
    return TTFont(path, lazy=True)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        description="按时段文种排查成品字体里「基础字母被外来来源混入」的码位"
    )
    p.add_argument("font", help="待检查的成品字体")
    p.add_argument("--base", required=True, help="基底字体（自有文字的来源）")
    p.add_argument(
        "--donor",
        action="append",
        default=[],
        help="会顶掉基底名字的 donor，可重复；不给则只做文种盘点（reuse 全 0）",
    )
    p.add_argument(
        "--extra",
        action="append",
        default=[],
        help="第三来源（如 ChillKai），仅用于解析根名类别，不参与「被顶掉」判定",
    )
    p.add_argument(
        "--allow",
        action="append",
        default=None,
        help="允许借外来基础字母的文种，可重复，默认 Latn；all=全部放行，none=一个不放",
    )
    p.add_argument("--exclude", action="append", default=[], help="不打印的文种")
    p.add_argument("--baseline", help="对照用的旧版成品，额外打印 borrow 前后差值")
    p.add_argument("--fail-on-mixed", action="store_true", help="出现违规时以退出码 1 结束")
    p.add_argument("--verbose", action="store_true", help="打印判不出类别的根名与逐字违规清单")
    p.add_argument("-o", "--csv", help="落 CSV")
    p.add_argument("--json", help="落 JSON")
    args = p.parse_args(argv)

    if args.allow is None:
        allow = {"Latn"}
    elif "all" in args.allow:
        allow = None
    elif "none" in args.allow:
        allow = set()
    else:
        allow = set(args.allow)

    try:
        font = load(args.font)
        base = load(args.base)
        donors = [load(d) for d in args.donor]
        extras = [load(e) for e in args.extra]
        baseline = load(args.baseline) if args.baseline else None
    except (OSError, KeyError) as exc:
        print(f"读取字体失败：{exc}", file=sys.stderr)
        return 2

    name_maps = [f.getBestCmap() for f in [base, font, *donors, *extras]]
    resolver = CategoryResolver(name_maps)
    replaced = replaced_names(base, donors) if donors else set()

    result = audit(font, replaced, resolver)
    rows = result["rows"]
    table = matrix(rows, None)
    table = [r for r in table if r["script"] not in args.exclude]

    base_table: dict[str, dict] = {}
    if baseline is not None:
        base_rows = audit(baseline, replaced, resolver)["rows"]
        base_table = {r["script"]: r for r in matrix(base_rows, None)}

    header = f"{'script':8s} {'码位':>6s} {'复合':>5s} {'双挂':>4s} {'借基字母':>7s} {'借附标':>6s}"
    if baseline is not None:
        header += f" {'基线':>6s} {'差':>5s}"
    print(f"字体：{args.font}")
    print(f"被顶掉的名字：{len(replaced)} 个；判不出类别的根名：{len(resolver.unresolved)} 个")
    print(header)
    for r in table:
        line = (
            f"{r['script']:8s} {r['codepoints']:6d} {r['composites']:5d} "
            f"{r['aliased']:4d} {r['reuse_letters']:7d} {r['reuse_marks']:6d}"
        )
        if baseline is not None:
            before = base_table.get(r["script"], {}).get("reuse_letters", 0)
            line += f" {before:6d} {r['reuse_letters'] - before:+5d}"
        print(line)

    bad = [v for v in result["violations"] if allow is None or v["script"] not in allow]
    if bad:
        print(f"\n违规 {len(bad)} 个码位（文种不在 --allow 里却借了外来基字母）：")
        shown = bad if args.verbose else bad[:20]
        for v in shown:
            print(f"  {v['script']:5s} U+{v['codepoint']:04X} {v['char']}  ← {'+'.join(v['roots'])}")
        if not args.verbose and len(bad) > 20:
            print(f"  …共 {len(bad)} 个，用 --verbose 看全量")
    else:
        print("\n无违规：除允许的文种外，各文种基础字母均源自基底。")

    if args.verbose and resolver.unresolved:
        print("\n判不出类别的根名（未计入借基字母，需人工确认）：")
        for name, cnt in sorted(resolver.unresolved.items(), key=lambda kv: -kv[1]):
            print(f"  {name:24s} {cnt}")

    if args.csv:
        Path(args.csv).parent.mkdir(parents=True, exist_ok=True)
        with open(args.csv, "w", newline="", encoding="utf-8-sig") as fh:
            writer = csv.DictWriter(fh, fieldnames=MATRIX_COLUMNS, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(table)

    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "font": str(args.font),
            "base": str(args.base),
            "donors": list(args.donor),
            "replaced_names": len(replaced),
            "allow": "all" if allow is None else sorted(allow),
            "rows": table,
            "violations": result["violations"],
            "unresolved_roots": sorted(resolver.unresolved),
        }
        Path(args.json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return 1 if (bad and args.fail_on_mixed) else 0


if __name__ == "__main__":
    sys.exit(main())
