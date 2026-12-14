#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用两字体差异比对：UPM、字形集、cmap、轮廓、度量、布局表、name。

用法意图：任何「这次改动是否等价」「新旧两版到底差在哪」的问题，都用同一条命令
回答，不必每次现写脚本。按节（section）比对，可只跑关心的那几节。

    .venv/Scripts/python.exe src/ToolAnalyze/compare_fonts.py A.ttf B.ttf
    .venv/Scripts/python.exe src/ToolAnalyze/compare_fonts.py A.ttc:2 B.ttf --sections cmap,glyf,hmtx
    .venv/Scripts/python.exe src/ToolAnalyze/compare_fonts.py A.ttf B.ttf --chars 及充关 --json out.json

比对口径：

- ``upm``：``head.unitsPerEm`` 是否一致。
- ``glyphs``：``glyphOrder`` 是否逐名一致；不一致时给出仅一侧存在的名字。
- ``cmap``：仅 A 有 / 仅 B 有 / 同码位不同字形名，按数量与示例列出。
- ``outlines``：同名同形的字形逐点比对——简单字比 ``(坐标, 端点数, flags)``，
  复合字比 ``(组件名, 位移, flags)`` 序列。只比**共有名字**，所以先看 ``glyphs``。
- ``hmtx``：``(advanceWidth, lsb)`` 差异，按差值排序取示例。
- ``layout``：``GSUB`` / ``GPOS`` 的版本、Feature 标签序列、Lookup 数；另比
  ``GDEF`` 存在性。不做 XML 级比对（输出噪音大于价值），需要时另加 ``--layout-xml``。
- ``names``：name 表里 family / subfamily / version / copyright 四条。

退出码：0 一致；1 有差异且给了 ``--fail-on-diff``；2 参数或读取失败。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from fontTools.ttLib import TTCollection, TTFont

NAME_FIELDS = {
    1: "family",
    2: "subfamily",
    5: "version",
    0: "copyright",
    4: "full name",
}


def load(path: str) -> TTFont:
    """路径可带 ``:N`` 后缀指定 TTC/OTC 面号。"""
    if ":" in path and not path[1:3] == ":\\":
        p, face = path.rsplit(":", 1)
        if face.isdigit():
            return TTCollection(p)[int(face)]
    return TTFont(path)


def upm(font: TTFont) -> int:
    return font["head"].unitsPerEm


def glyph_order_diff(a: TTFont, b: TTFont) -> dict:
    oa, ob = a.getGlyphOrder(), b.getGlyphOrder()
    sa, sb = set(oa), set(ob)
    return {
        "identical": oa == ob,
        "count_a": len(oa),
        "count_b": len(ob),
        "only_a": [n for n in oa if n not in sb],
        "only_b": [n for n in ob if n not in sa],
        "order_only": oa != ob and sa == sb,
    }


def cmap_diff(a: TTFont, b: TTFont) -> dict:
    ca, cb = a.getBestCmap(), b.getBestCmap()
    only_a = sorted(set(ca) - set(cb))
    only_b = sorted(set(cb) - set(ca))
    remapped = sorted(cp for cp in set(ca) & set(cb) if ca[cp] != cb[cp])
    return {
        "count_a": len(ca),
        "count_b": len(cb),
        "only_a": only_a,
        "only_b": only_b,
        "remapped": [(cp, ca[cp], cb[cp]) for cp in remapped],
    }


def _outline_key(font: TTFont, name: str):
    glyf = font["glyf"]
    g = glyf[name]
    if g.isComposite():
        return ("composite", tuple((c.glyphName, c.x, c.y, c.flags) for c in g.components))
    coords, ends, flags = g.getCoordinates(glyf)
    return ("simple", tuple(map(tuple, coords)), tuple(ends), bytes(flags))


def outline_diff(a: TTFont, b: TTFont) -> dict:
    if "glyf" not in a or "glyf" not in b:
        return {"supported": False}
    common = [n for n in a.getGlyphOrder() if n in set(b.getGlyphOrder())]
    diffs = []
    for name in common:
        if _outline_key(a, name) != _outline_key(b, name):
            diffs.append(name)
    return {
        "supported": True,
        "compared": len(common),
        "diff_count": len(diffs),
        "diff_names": diffs,
    }


def hmtx_diff(a: TTFont, b: TTFont) -> dict:
    ma, mb = a["hmtx"].metrics, b["hmtx"].metrics
    diffs = []
    for name in ma:
        if name not in mb:
            continue
        if ma[name] != mb[name]:
            diffs.append((name, ma[name], mb[name], mb[name][0] - ma[name][0]))
    diffs.sort(key=lambda t: -abs(t[3]))
    return {"diff_count": len(diffs), "diff_items": diffs}


def layout_diff(a: TTFont, b: TTFont, xml: bool = False) -> dict:
    out = {}
    for tag in ("GSUB", "GPOS"):
        ta, tb = a.get(tag), b.get(tag)
        if ta is None or tb is None:
            out[tag] = {"present_a": ta is not None, "present_b": tb is not None}
            continue
        fa = [fr.FeatureTag for fr in ta.table.FeatureList.FeatureRecord]
        fb = [fr.FeatureTag for fr in tb.table.FeatureList.FeatureRecord]
        la = len(ta.table.LookupList.Lookup)
        lb = len(tb.table.LookupList.Lookup)
        entry = {
            "present_a": True,
            "present_b": True,
            "version_a": ta.table.Version,
            "version_b": tb.table.Version,
            "lookups_a": la,
            "lookups_b": lb,
            "features_a": len(fa),
            "features_b": len(fb),
            "features_only_a": sorted(set(fa) - set(fb)),
            "features_only_b": sorted(set(fb) - set(fa)),
            "features_multiset_equal": sorted(fa) == sorted(fb),
        }
        if xml:
            ha = hashlib.sha1(a.getTableData(tag)).hexdigest()[:12]
            hb = hashlib.sha1(b.getTableData(tag)).hexdigest()[:12]
            entry["bytes_equal"] = ha == hb
            entry["hash_a"], entry["hash_b"] = ha, hb
        out[tag] = entry
    out["GDEF"] = {"present_a": a.get("GDEF") is not None, "present_b": b.get("GDEF") is not None}
    return out


def name_diff(a: TTFont, b: TTFont) -> dict:
    def pick(font: TTFont) -> dict[str, str]:
        got: dict[str, str] = {}
        for rec in font["name"].names:
            label = NAME_FIELDS.get(rec.nameID)
            if label and rec.platformID == 3 and rec.langID == 0x409 and label not in got:
                try:
                    got[label] = rec.toUnicode()
                except Exception:  # noqa: BLE001  坏编码不影响其它条目
                    got[label] = "<decode error>"
        return got

    na, nb = pick(a), pick(b)
    return {
        "a": na,
        "b": nb,
        "diff": {k: (na.get(k), nb.get(k)) for k in sorted(set(na) | set(nb)) if na.get(k) != nb.get(k)},
    }


def fmt_cp(cp: int) -> str:
    ch = chr(cp)
    show = ch if ch.isprintable() and not ch.isspace() else "·"
    return f"U+{cp:04X} {show}"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="通用两字体差异比对")
    p.add_argument("a", help="基准字体（可 path:N 选 TTC 面）")
    p.add_argument("b", help="待比对字体")
    p.add_argument(
        "--sections",
        default="upm,glyphs,cmap,outlines,hmtx,layout,names",
        help="逗号分隔，可选 upm,glyphs,cmap,outlines,hmtx,layout,names",
    )
    p.add_argument("--examples", type=int, default=8, help="每节打印多少个示例")
    p.add_argument("--chars", nargs="+", default=None, help="只在这些字符上比 cmap / 轮廓 / 度量")
    p.add_argument("--layout-xml", action="store_true", help="layout 节额外比表字节哈希")
    p.add_argument("--json", help="落 JSON")
    p.add_argument("--fail-on-diff", action="store_true", help="有差异时退出码 1")
    args = p.parse_args(argv)

    try:
        fa, fb = load(args.a), load(args.b)
    except Exception as exc:  # noqa: BLE001  读取失败直接报出来
        print(f"读取失败：{exc}", file=sys.stderr)
        return 2

    wanted = {s.strip() for s in args.sections.split(",") if s.strip()}
    report: dict[str, object] = {"a": args.a, "b": args.b}
    diff_flags: list[str] = []

    if "upm" in wanted:
        ua, ub = upm(fa), upm(fb)
        report["upm"] = {"a": ua, "b": ub}
        if ua != ub:
            diff_flags.append("upm")
        print(f"[upm] {args.a}={ua} {args.b}={ub}" + ("" if ua == ub else "  ← 不一致"))

    if "glyphs" in wanted:
        d = glyph_order_diff(fa, fb)
        if args.chars:
            keep = {f"U+{ord(c):04X}" for c in args.chars}
            d["only_a"] = [n for n in d["only_a"] if n in keep]
            d["only_b"] = [n for n in d["only_b"] if n in keep]
        report["glyphs"] = d
        if d["identical"]:
            print(f"[glyphs] 顺序与名字完全一致（{d['count_a']} 个）")
        else:
            diff_flags.append("glyphs")
            print(
                f"[glyphs] {d['count_a']} vs {d['count_b']}；仅 A {len(d['only_a'])}，"
                f"仅 B {len(d['only_b'])}" + ("；仅顺序不同" if d["order_only"] else "")
            )
            for name in d["only_a"][: args.examples]:
                print(f"    仅 A: {name}")
            for name in d["only_b"][: args.examples]:
                print(f"    仅 B: {name}")

    if "cmap" in wanted:
        d = cmap_diff(fa, fb)
        if args.chars:
            want_cp = {ord(c) for c in args.chars}
            d["only_a"] = [cp for cp in d["only_a"] if cp in want_cp]
            d["only_b"] = [cp for cp in d["only_b"] if cp in want_cp]
            d["remapped"] = [t for t in d["remapped"] if t[0] in want_cp]
        report["cmap"] = d
        total = len(d["only_a"]) + len(d["only_b"]) + len(d["remapped"])
        if total == 0:
            print(f"[cmap] 一致（各 {d['count_a']} / {d['count_b']} 码位）")
        else:
            diff_flags.append("cmap")
            print(
                f"[cmap] 仅 A {len(d['only_a'])}，仅 B {len(d['only_b'])}，"
                f"改挂 {len(d['remapped'])}（共 {d['count_a']} / {d['count_b']}）"
            )
            for cp in d["only_a"][: args.examples]:
                print(f"    仅 A: {fmt_cp(cp)}")
            for cp in d["only_b"][: args.examples]:
                print(f"    仅 B: {fmt_cp(cp)}")
            for cp, na, nb in d["remapped"][: args.examples]:
                print(f"    改挂: {fmt_cp(cp)}  {na} → {nb}")

    if "outlines" in wanted:
        d = outline_diff(fa, fb)
        report["outlines"] = d
        if not d.get("supported"):
            print("[outlines] 有字体不是 glyf 轮廓，跳过")
        elif d["diff_count"] == 0:
            print(f"[outlines] 共有字形的轮廓全一致（{d['compared']} 个）")
        else:
            diff_flags.append("outlines")
            print(f"[outlines] {d['diff_count']} / {d['compared']} 个字形轮廓不同")
            for name in d["diff_names"][: args.examples]:
                print(f"    {name}")

    if "hmtx" in wanted:
        d = hmtx_diff(fa, fb)
        report["hmtx"] = {"diff_count": d["diff_count"], "diff_items": d["diff_items"][:200]}
        if d["diff_count"] == 0:
            print("[hmtx] advance / lsb 全一致")
        else:
            diff_flags.append("hmtx")
            print(f"[hmtx] {d['diff_count']} 个字形度量不同（按 advance 差排序）")
            for name, ma, mb, dd in d["diff_items"][: args.examples]:
                print(f"    {name:24s} {ma} → {mb}  Δadv {dd:+d}")

    if "layout" in wanted:
        d = layout_diff(fa, fb, xml=args.layout_xml)
        report["layout"] = d
        same = True
        for tag in ("GSUB", "GPOS"):
            e = d[tag]
            if not e.get("present_a") or not e.get("present_b"):
                if e.get("present_a") != e.get("present_b"):
                    same = False
                    print(f"[layout] {tag} 仅一侧存在：A={e.get('present_a')} B={e.get('present_b')}")
                continue
            ok = (
                e["lookups_a"] == e["lookups_b"]
                and e["features_multiset_equal"]
                and e.get("bytes_equal", True)
            )
            same &= ok
            line = (
                f"[layout] {tag}: lookup {e['lookups_a']} vs {e['lookups_b']}，"
                f"feature {e['features_a']} vs {e['features_b']}"
            )
            if not ok:
                line += "  ← 不同"
                if e["features_only_a"]:
                    line += f"；仅 A 特性 {','.join(e['features_only_a'][:8])}"
                if e["features_only_b"]:
                    line += f"；仅 B 特性 {','.join(e['features_only_b'][:8])}"
            print(line)
        if d["GDEF"]["present_a"] != d["GDEF"]["present_b"]:
            same = False
            print(f"[layout] GDEF 仅一侧存在：A={d['GDEF']['present_a']} B={d['GDEF']['present_b']}")
        if not same:
            diff_flags.append("layout")

    if "names" in wanted:
        d = name_diff(fa, fb)
        report["names"] = d
        if not d["diff"]:
            print("[names] family / subfamily / version / copyright 一致")
        else:
            diff_flags.append("names")
            for key, (va, vb) in d["diff"].items():
                print(f"[names] {key}: {va!r} → {vb!r}")

    print(f"\n差异节：{', '.join(diff_flags) if diff_flags else '无'}")

    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(
            json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
        )

    return 1 if (diff_flags and args.fail_on_diff) else 0


if __name__ == "__main__":
    sys.exit(main())
