#!/usr/bin/env python3
"""按字符类别统计纵向 band（字面上下沿）与基线偏移，并可反解两个字体之间的变换。

回答的问题：
  - 同一字体里，汉字 / 韩文 / 拉丁大写 / 小写 / 数字 / 全角 / 标点的字面
    分别落在基线的哪一段？底边离基线多远？（西文"漂浮"就是 yMin 明显 > 0）
  - 从 A 到 B，实际被施加了什么 scale / dy？（最小二乘拟合共享码位）

用法：
    python src/ToolAnalyze/probe_vertical_bands.py A.ttf
    python src/ToolAnalyze/probe_vertical_bands.py Gowun.ttf FulinSemiFang.ttf --derive
    python src/ToolAnalyze/probe_vertical_bands.py A.ttf B.ttf --letters HEIx0 --json

--derive 对相邻两个字体拟合 B ≈ A × scale + dy，并分字符类别给出，
便于判断"西文是不是复用韩文那套变换"。
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTCollection, TTFont

# 字符类别 → (判定函数, 说明)
GROUPS: list[tuple[str, str, callable]] = [
    ("hanzi", "汉字 URO", lambda cp: 0x4E00 <= cp <= 0x9FFF),
    ("hanzi_exta", "汉字 ExtA", lambda cp: 0x3400 <= cp <= 0x4DBF),
    ("hangul", "韩文音节", lambda cp: 0xAC00 <= cp <= 0xD7A3),
    ("latin_upper", "拉丁大写", lambda cp: 0x41 <= cp <= 0x5A),
    ("latin_lower", "拉丁小写", lambda cp: 0x61 <= cp <= 0x7A),
    ("digits", "数字", lambda cp: 0x30 <= cp <= 0x39),
    ("latin_ext", "拉丁扩展 A/B", lambda cp: 0x00C0 <= cp <= 0x024F),
    ("greek_cyr", "希腊/西里尔", lambda cp: 0x0370 <= cp <= 0x04FF),
    ("fw_ascii", "全角 ASCII", lambda cp: 0xFF01 <= cp <= 0xFF5E),
    ("hw_forms", "半角 Forms", lambda cp: 0xFF61 <= cp <= 0xFFDC),
    ("cjk_punct", "CJK 标点", lambda cp: 0x3000 <= cp <= 0x303F),
    ("gen_punct", "通用标点", lambda cp: 0x2000 <= cp <= 0x206F),
    ("math_ops", "数学运算符", lambda cp: 0x2200 <= cp <= 0x22FF),
    ("box_draw", "制表符", lambda cp: 0x2500 <= cp <= 0x257F),
    ("enclosed", "带圈/带括号", lambda cp: 0x2460 <= cp <= 0x24FF),
    ("cjk_sym", "CJK 符号兼容", lambda cp: 0xFE30 <= cp <= 0xFE4F),
]

DEFAULT_LETTERS = "HELATZxaeonm0＋，。"


def load_font(path: Path, face: str | int | None = None) -> TTFont:
    suffix = path.suffix.lower()
    if suffix in (".ttf", ".otf"):
        return TTFont(str(path), lazy=True)
    if suffix == ".ttc":
        col = TTCollection(str(path), lazy=False)
        if face is None:
            return col.fonts[0]
        if isinstance(face, int):
            return col.fonts[face]
        for idx, f in enumerate(col.fonts):
            if face.lower() in (f["name"].getDebugName(1) or "").lower():
                return col.fonts[idx]
        raise ValueError(f"TTC 中没有匹配 {face!r} 的面")
    raise ValueError(f"不支持：{suffix}")


def ink_bounds(font: TTFont, name: str) -> tuple[float, float, float, float] | None:
    """真实轮廓 bbox（会展开复合字形）；空字形返回 None。"""
    gs = font.getGlyphSet()
    if name not in gs:
        return None
    pen = BoundsPen(gs)
    try:
        gs[name].draw(pen)
    except Exception:  # noqa: BLE001 - 个别字形的 draw 可能失败
        return None
    return pen.bounds


def collect(font: TTFont) -> dict:
    upem = font["head"].unitsPerEm
    os2 = font["OS/2"]
    hhea = font["hhea"]
    cmap = font.getBestCmap()
    per_cp: dict[int, tuple[float, float]] = {}
    for cp, name in cmap.items():
        b = ink_bounds(font, name)
        if not b:
            continue
        per_cp[cp] = (b[1], b[3])  # (yMin, yMax)
    return {
        "upem": upem,
        "metrics": {
            "hhea": [hhea.ascent, hhea.descent, getattr(hhea, "lineGap", 0)],
            "typo": [os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap],
            "win": [os2.usWinAscent, os2.usWinDescent],
            "sCapHeight": getattr(os2, "sCapHeight", None),
            "sxHeight": getattr(os2, "sxHeight", None),
        },
        "bands": {label: band(per_cp, pred) for label, _desc, pred in GROUPS},
        "per_cp": per_cp,
    }


def band(per_cp: dict[int, tuple[float, float]], pred) -> dict:
    tops, bots = [], []
    for cp, (ymin, ymax) in per_cp.items():
        if pred(cp):
            tops.append(ymax)
            bots.append(ymin)
    if not tops:
        return {"count": 0}
    return {
        "count": len(tops),
        "yMax_med": round(statistics.median(tops), 1),
        "yMin_med": round(statistics.median(bots), 1),
        "body_med": round(statistics.median(tops) - statistics.median(bots), 1),
        "yMax_range": [round(min(tops), 1), round(max(tops), 1)],
        "yMin_range": [round(min(bots), 1), round(max(bots), 1)],
    }


def fit_transform(a: dict, b: dict, preds: list[callable] | None = None) -> dict | None:
    """最小二乘拟合 b ≈ a × scale + dy（用 yMin/yMax 两组点）。"""
    us, vs = [], []
    for cp, (amin, amax) in a["per_cp"].items():
        if cp not in b["per_cp"]:
            continue
        if preds and not any(p(cp) for p in preds):
            continue
        bmin, bmax = b["per_cp"][cp]
        us.extend([amin, amax])
        vs.extend([bmin, bmax])
    if len(us) < 3:
        return None
    u_mean = sum(us) / len(us)
    v_mean = sum(vs) / len(vs)
    var = sum((u - u_mean) ** 2 for u in us)
    if var == 0:
        return None
    cov = sum((u - u_mean) * (v - v_mean) for u, v in zip(us, vs))
    scale = cov / var
    dy = v_mean - scale * u_mean
    # 残差
    resid = max(abs(scale * u + dy - v) for u, v in zip(us, vs))
    return {
        "scale": round(scale, 5),
        "dy": round(dy, 2),
        "points": len(us) // 2,
        "max_abs_resid": round(resid, 1),
    }


def _pct(v: float, upem: int) -> str:
    return f"{v / upem * 100:+.1f}%"


def format_report(label: str, data: dict, letters: str) -> str:
    upem = data["upem"]
    m = data["metrics"]
    lines = [
        f"## {label}",
        f"  upem={upem}  hhea(ascent/descent/gap)={tuple(m['hhea'])}  "
        f"typo={tuple(m['typo'])}  win={tuple(m['win'])}",
        f"  sCapHeight={m['sCapHeight']}  sxHeight={m['sxHeight']}",
        "",
        "  类别            字形数    yMax中位    yMin中位    体高   底边偏离基线",
    ]
    for gname, desc, _pred in GROUPS:
        b = data["bands"][gname]
        if not b.get("count"):
            continue
        lines.append(
            f"  {desc:<12} {b['count']:>7}  {b['yMax_med']:>9}  {b['yMin_med']:>9}  "
            f"{b['body_med']:>7}  {b['yMin_med']:>+7} ({_pct(b['yMin_med'], upem)})"
        )
    if letters:
        lines.append("")
        lines.append("  逐字（yMin / yMax / advance）:")
        for ch in letters:
            cp = ord(ch)
            if cp not in data["per_cp"]:
                continue
            ymin, ymax = data["per_cp"][cp]
            lines.append(
                f"    U+{cp:04X} {ch}  yMin={ymin:>7.1f}  yMax={ymax:>7.1f}  "
                f"({_pct(ymin, upem)} ~ {_pct(ymax, upem)})"
            )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fonts", type=Path, nargs="+", help="字体路径，可多个（相邻两个会自动做变换反解）")
    parser.add_argument("--face", default=None, help="TTC 面名或序号（只对单字体时有效）")
    parser.add_argument("--letters", default=DEFAULT_LETTERS, help="额外逐字列出的字符，空串关闭")
    parser.add_argument("--derive", action="store_true", help="对相邻字体反解 scale/dy，并分类别给出")
    parser.add_argument("--json", action="store_true", help="JSON 输出（不含逐字明细）")
    args = parser.parse_args(argv)

    datasets: list[tuple[str, dict]] = []
    for path in args.fonts:
        if not path.is_file():
            print(f"文件不存在：{path}", file=sys.stderr)
            return 1
        font = load_font(path, args.face if len(args.fonts) == 1 else None)
        label = f"{path.name} ({font['name'].getDebugName(1) or '?'})"
        datasets.append((label, collect(font)))
        font.close()

    if args.json:
        payload = []
        for label, data in datasets:
            payload.append({
                "label": label,
                "upem": data["upem"],
                "metrics": data["metrics"],
                "bands": data["bands"],
            })
        if args.derive:
            payload.append({"derived": _derive_all(datasets)})
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    print("\n\n".join(format_report(label, data, args.letters) for label, data in datasets))

    if args.derive and len(datasets) >= 2:
        print("\n\n## 变换反解（B ≈ A × scale + dy，最小二乘，单位=源字体 EM 空间）")
        for (la, da), (lb, db) in zip(datasets, datasets[1:]):
            print(f"\n  {la}  →  {lb}")
            overall = fit_transform(da, db)
            if not overall:
                print("    共享轮廓码位不足，无法反解")
                continue
            print(
                f"    全部共享码位: scale={overall['scale']:.5f} dy={overall['dy']:+.2f} "
                f"（{overall['points']} 个码位，最大残差 {overall['max_abs_resid']}）"
            )
            for gname, desc, pred in GROUPS:
                r = fit_transform(da, db, [pred])
                if not r:
                    continue
                print(
                    f"    {desc:<12} scale={r['scale']:.5f} dy={r['dy']:+.2f} "
                    f"n={r['points']:<5} 残差 {r['max_abs_resid']}"
                )
    return 0


def _derive_all(datasets) -> list[dict]:
    out = []
    for (la, da), (lb, db) in zip(datasets, datasets[1:]):
        entry = {"from": la, "to": lb, "overall": fit_transform(da, db), "by_group": {}}
        for gname, desc, pred in GROUPS:
            r = fit_transform(da, db, [pred])
            if r:
                entry["by_group"][gname] = r
        out.append(entry)
    return out


if __name__ == "__main__":
    raise SystemExit(main())