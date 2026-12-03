#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 Unicode 区块统计字体源码或成品的字符集覆盖。

适用于任意字体：Glyphs 包（.glyphspackage）、单个 .glyphs 源文件、
UFO 目录、TTF/OTF/TTC 成品都可以直接喂进来，输出每个 Unicode 区块的
实有字形数与覆盖率，用于复用「假名是否齐全、韩文有多少字形」这类检查。

用法（仓库根下，任选其一）：

  .venv/Scripts/python.exe src/ToolAnalyze/probe_script_coverage.py \
      external/zhuque/src/ZhuqueFangsong.glyphspackage

  .venv/Scripts/python.exe src/ToolAnalyze/probe_script_coverage.py \
      external/Gowun-Batang/fonts/ttf/GowunBatang-Regular.ttf --json tmp/cov.json

  .venv/Scripts/python.exe src/ToolAnalyze/probe_script_coverage.py \
      external/Gowun-Batang/sources/GowunBatang.glyphs --only Hiragana,Katakana,HangulSyllables

常用参数：
  --json PATH      额外写一份 JSON（含每区块样例字形名）
  --sample N       每区块打印的样例字形数，默认 4
  --only KEYS      只看指定区块（逗号分隔的区块 key，见 --list-blocks）
  --skip-empty     不打印实有字形为 0 的区块
  --list-blocks    只列出内置区块表后退出

注意：覆盖率的分母是区块的完整码位跨度（含未分配码位），只作横向对比的
粗粒度指标，不代表该区块在 Unicode 中的已分配比例。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Tuple

ROOT = Path(__file__).resolve().parents[2]

# (key, 中文名, 起始码位, 结束码位)；只列正文排版常见区块，按码位升序
BLOCKS: Tuple[Tuple[str, str, int, int], ...] = (
    ("ASCII", "基本拉丁", 0x0020, 0x007E),
    ("Latin1", "拉丁-1 补充", 0x00A0, 0x00FF),
    ("LatinExtA", "拉丁扩展-A", 0x0100, 0x017F),
    ("LatinExtB", "拉丁扩展-B", 0x0180, 0x024F),
    ("IPA", "国际音标扩展", 0x0250, 0x02AF),
    ("SpacingModifier", "占位修饰符", 0x02B0, 0x02FF),
    ("CombiningMarks", "组合附加符号", 0x0300, 0x036F),
    ("Greek", "希腊字母", 0x0370, 0x03FF),
    ("Cyrillic", "西里尔字母", 0x0400, 0x04FF),
    ("Hebrew", "希伯来文", 0x0590, 0x05FF),
    ("Arabic", "阿拉伯文", 0x0600, 0x06FF),
    ("LatinExtAdditional", "拉丁扩展附加", 0x1E00, 0x1EFF),
    ("GreekExt", "希腊字母扩展", 0x1F00, 0x1FFF),
    ("GeneralPunct", "通用标点", 0x2000, 0x206F),
    ("Superscripts", "上标与下标", 0x2070, 0x209F),
    ("Currency", "货币符号", 0x20A0, 0x20CF),
    ("Letterlike", "字母式符号", 0x2100, 0x214F),
    ("NumberForms", "数字形式", 0x2150, 0x218F),
    ("Arrows", "箭头", 0x2190, 0x21FF),
    ("MathOperators", "数学运算符", 0x2200, 0x22FF),
    ("MiscTechnical", "杂项技术符号", 0x2300, 0x23FF),
    ("BoxDrawing", "制表符", 0x2500, 0x257F),
    ("BlockElements", "方块元素", 0x2580, 0x259F),
    ("GeometricShapes", "几何图形", 0x25A0, 0x25FF),
    ("MiscSymbols", "杂项符号", 0x2600, 0x26FF),
    ("Dingbats", "装饰符号", 0x2700, 0x27BF),
    ("GeneralPunctSupp", "标点补充", 0x2E00, 0x2E7F),
    ("CJKRadicals", "CJK 部首补充", 0x2E80, 0x2EFF),
    ("KangxiRadicals", "康熙部首", 0x2F00, 0x2FDF),
    ("CJKSymbols", "CJK 符号和标点", 0x3000, 0x303F),
    ("Hiragana", "平假名", 0x3041, 0x309F),
    ("Katakana", "片假名", 0x30A1, 0x30FF),
    ("Bopomofo", "注音符号", 0x3100, 0x312F),
    ("HangulCompatJamo", "韩文兼容字母", 0x3131, 0x318E),
    ("CJKStrokes", "CJK 笔画", 0x31C0, 0x31EF),
    ("KatakanaPhoneticExt", "片假名音声扩展", 0x31F0, 0x31FF),
    ("EnclosedCJK", "带圈 CJK", 0x3200, 0x32FF),
    ("CJKCompatIdeographs", "CJK 兼容汉字", 0x3300, 0x33FF),
    ("CJKExtA", "CJK 扩展-A", 0x3400, 0x4DBF),
    ("CJKUnified", "CJK 统一汉字", 0x4E00, 0x9FFF),
    ("Yi", "彝文", 0xA000, 0xA48F),
    ("HangulJamoExtA", "韩文字母扩展-A", 0xA960, 0xA97F),
    ("HangulSyllables", "韩文音节", 0xAC00, 0xD7A3),
    ("HangulJamo", "韩文字母", 0x1100, 0x11FF),
    ("HangulJamoExtB", "韩文字母扩展-B", 0xD7B0, 0xD7FF),
    ("CJKCompatIdeographsSupp", "CJK 兼容汉字补充", 0x2F800, 0x2FA1F),
    ("VerticalForms", "竖排形式", 0xFE10, 0xFE1F),
    ("CJKCompatForms", "CJK 兼容形式", 0xFE30, 0xFE4F),
    ("SmallFormVariants", "小写变体形式", 0xFE50, 0xFE6F),
    ("HalfwidthFullwidth", "半角与全角形式", 0xFF00, 0xFFEF),
)

UNICODE_LINE = re.compile(r"(?m)^unicode\s*=\s*(.*?);\s*$")
GLYPHNAME_LINE = re.compile(r"(?m)^glyphname\s*=\s*(.+?);\s*$")
HEX_TOKEN = re.compile(r"[0-9A-Fa-f]{2,6}")


# ---------------------------------------------------------------- 读码位


def _split_tokens(raw: str) -> List[str]:
    """把 `unicode = 0041;` / `unicode = "0041";` / `unicode = (0041,0042);` 拆成 token。"""
    raw = raw.replace("(", " ").replace(")", " ").replace('"', " ").replace(",", " ")
    return [t for t in raw.split() if t]


def _resolve_base(pairs: List[Tuple[str, List[str]]]) -> int:
    """判断源码里的 unicode 记法是十进制还是十六进制。

    Glyphs 包（.glyphspackage）用十进制（`unicode = 12354;`），旧版 .glyphs
    用十六进制（`unicode = 0041;`）。这里先看有没有十六进制字母，再用
    space/A 这类锚点校验，最后用 unicodedata 的识别率兜底。
    """
    tokens = [t for _, ts in pairs for t in ts]
    if any(re.search(r"[A-Fa-f]", t) for t in tokens):
        return 16

    anchors = {name.strip(): ts[0] for name, ts in pairs if ts}
    for name, expected in (("space", 0x20), ("A", 0x41), ("a", 0x61)):
        if name in anchors:
            token = anchors[name]
            if int(token, 16) == expected:
                return 16
            if int(token, 10) == expected:
                return 10

    # 兜底：哪种解读得到更多「有 Unicode 名字」的字符就用哪种
    score = {10: 0, 16: 0}
    for base in score:
        for t in tokens[:2000]:
            try:
                code = int(t, base)
            except ValueError:
                continue
            try:
                if unicodedata.name(chr(code)):
                    score[base] += 1
            except (ValueError, TypeError):
                pass
    return 16 if score[16] >= score[10] else 10


def _codes_from_tokens(tokens: Iterable[str], base: int) -> List[int]:
    out: List[int] = []
    for t in tokens:
        try:
            code = int(t, base)
        except ValueError:
            continue
        if 0 <= code <= 0x10FFFF:
            out.append(code)
    return out


def _read_glyphspackage(path: Path) -> Tuple[List[Tuple[str, int]], int]:
    """Glyphs 3 包：每个字形一个 .glyph 文件，unicode 为十进制。"""
    glyph_dir = path / "glyphs"
    if not glyph_dir.is_dir():
        raise SystemExit(f"不是 glyphspackage（缺少 glyphs/）：{path}")
    entries: List[Tuple[str, int]] = []
    unmapped = 0
    for glyph_file in sorted(glyph_dir.glob("*.glyph")):
        text = glyph_file.read_text(encoding="utf-8")
        found = UNICODE_LINE.search(text)
        if found is None:
            unmapped += 1
            continue
        codes = _codes_from_tokens(_split_tokens(found.group(1)), 10)
        if not codes:
            unmapped += 1
            continue
        for code in codes:
            entries.append((glyph_file.stem, code))
    return entries, unmapped


def _read_glyphs_file(path: Path) -> Tuple[List[Tuple[str, int]], int]:
    """单个 .glyphs 文件：流式按行扫描，避免 100MB+ 源文件整读解析。"""
    pairs: List[Tuple[str, List[str]]] = []
    unmapped = 0
    current = ""
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            match = GLYPHNAME_LINE.match(line)
            if match:
                current = match.group(1).strip().strip('"')
                continue
            match = UNICODE_LINE.match(line)
            if match:
                tokens = _split_tokens(match.group(1))
                if not tokens:
                    unmapped += 1
                    continue
                pairs.append((current, tokens))
    base = _resolve_base(pairs)
    entries: List[Tuple[str, int]] = []
    for name, tokens in pairs:
        for code in _codes_from_tokens(tokens, base):
            entries.append((name, code))
    return entries, unmapped


def _read_ufo(path: Path) -> Tuple[List[Tuple[str, int]], int]:
    """UFO 目录：读取 glyphs/*.glif 里的 <unicode hex="..."/>。"""
    glif_dir = path / "glyphs"
    if not glif_dir.is_dir():
        raise SystemExit(f"不是 UFO（缺少 glyphs/ 下的 .glif）：{path}")
    entries: List[Tuple[str, int]] = []
    unmapped = 0
    unicodes = re.compile(r'<unicode\s+hex="([0-9A-Fa-f]+)"')
    for glif in sorted(glif_dir.glob("*.glif")):
        text = glif.read_text(encoding="utf-8")
        codes = [int(h, 16) for h in unicodes.findall(text)]
        if not codes:
            unmapped += 1
            continue
        for code in codes:
            entries.append((glif.stem, code))
    return entries, unmapped


def _read_font_binary(path: Path) -> Tuple[List[Tuple[str, int]], int]:
    """TTF/OTF/TTC 成品：直接用 cmap。"""
    try:
        from fontTools.ttLib import TTFont, TTCollection
    except ImportError as exc:  # pragma: no cover
        raise SystemExit("需要 fontTools：pip install fonttools") from exc

    fonts = TTCollection(str(path)).fonts if path.suffix.lower() == ".ttc" else [TTFont(str(path))]
    entries: List[Tuple[str, int]] = []
    unmapped = 0
    for font in fonts:
        cmap = font.getBestCmap() or {}
        for code, glyph_name in cmap.items():
            entries.append((glyph_name, code))
        unmapped += max(0, len(font.getGlyphOrder()) - len(cmap))
        font.close()
    return entries, unmapped


def read_codepoints(path: Path) -> Tuple[List[Tuple[str, int]], int, str]:
    """按路径形态自动分派到对应读取器。返回 (条目, 未映射字形数, 格式名)。"""
    if path.is_dir():
        if (path / "glyphs").is_dir():
            if any((path / "glyphs").glob("*.glyph")):
                return (*_read_glyphspackage(path), "glyphspackage")
            return (*_read_ufo(path), "ufo")
        raise SystemExit(f"无法识别的目录：{path}")
    suffix = path.suffix.lower()
    if suffix == ".glyphs":
        return (*_read_glyphs_file(path), "glyphs")
    if suffix in {".ttf", ".otf", ".ttc", ".otc"}:
        return (*_read_font_binary(path), "sfnt")
    raise SystemExit(f"不支持的输入：{path}")


# ---------------------------------------------------------------- 统计


def block_of(code: int) -> str | None:
    for key, _label, start, end in BLOCKS:
        if start <= code <= end:
            return key
    return None


def summarize(entries: List[Tuple[str, int]], sample: int) -> Dict[str, dict]:
    stats = {key: {"count": 0, "samples": []} for key, *_ in BLOCKS}
    outside = 0
    for name, code in entries:
        key = block_of(code)
        if key is None:
            outside += 1
            continue
        bucket = stats[key]
        bucket["count"] += 1
        if len(bucket["samples"]) < sample:
            bucket["samples"].append(f"{name}=U+{code:04X}")
    stats["_outside"] = {"count": outside, "samples": []}
    return stats


def render(path: Path, fmt: str, entries, unmapped: int, stats, only, skip_empty) -> None:
    total = len(entries)
    block_total = total - stats["_outside"]["count"]
    print(f"输入: {path}")
    print(f"格式: {fmt}    映射到码位的字形记录: {total}（其中区块内 {block_total}，区块外 {stats['_outside']['count']}）")
    print(f"无 unicode 的字形: {unmapped}")
    print()
    print(f"{'区块':<24}{'码位范围':<18}{'字数':>7}{'覆盖率':>9}  样例")
    for key, label, start, end in BLOCKS:
        if only and key not in only:
            continue
        bucket = stats[key]
        count = bucket["count"]
        if skip_empty and count == 0:
            continue
        span = end - start + 1
        coverage = count / span if span else 0
        samples = ", ".join(bucket["samples"])
        print(f"{label + ' (' + key + ')':<24}{f'U+{start:04X}-{end:04X}':<18}{count:>7}{coverage:>8.1%}  {samples}")
    if not only and stats["_outside"]["count"]:
        print(f"{'其它（未归入上表）':<24}{'—':<18}{stats['_outside']['count']:>7}{'—':>9}")


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="按 Unicode 区块统计字体字符集覆盖")
    parser.add_argument("path", nargs="?", type=Path, help="字体源码或成品路径")
    parser.add_argument("--json", type=Path, help="额外输出 JSON 统计")
    parser.add_argument("--sample", type=int, default=4, help="每区块样例字形数，默认 4")
    parser.add_argument("--only", help="只看指定区块，逗号分隔的 key")
    parser.add_argument("--skip-empty", action="store_true", help="隐藏实有字形为 0 的区块")
    parser.add_argument("--list-blocks", action="store_true", help="列出内置区块表后退出")
    args = parser.parse_args(argv)

    if args.list_blocks:
        for key, label, start, end in BLOCKS:
            print(f"{key:<24}{label:<14}U+{start:04X}-U+{end:04X}  ({end - start + 1} 码位)")
        return 0

    if args.path is None:
        parser.error("缺少输入路径（或使用 --list-blocks）")
    path = args.path
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
    if not path.exists():
        raise SystemExit(f"路径不存在：{path}")

    entries, unmapped, fmt = read_codepoints(path)
    only = {k.strip() for k in args.only.split(",") if k.strip()} if args.only else None
    stats = summarize(entries, args.sample)
    render(path, fmt, entries, unmapped, stats, only, args.skip_empty)

    if args.json:
        out = {
            "path": str(path),
            "format": fmt,
            "mapped_records": len(entries),
            "unmapped_glyphs": unmapped,
            "blocks": {
                key: {
                    "label": label,
                    "range": f"U+{start:04X}-U+{end:04X}",
                    "count": stats[key]["count"],
                    "samples": stats[key]["samples"],
                }
                for key, label, start, end in BLOCKS
                if stats[key]["count"] or not only
            },
            "outside": stats["_outside"]["count"],
        }
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nJSON 已写入: {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
