#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""字体字符覆盖检测核心，供 probe_coverage / probe_script_coverage / probe_cjk_coverage 共用。

设计要点：

1. 区块表来自 Unicode 16.0.0 的 Blocks.txt（``data/Blocks-16.0.0.txt``），
   覆盖全部区块：基本拉丁到增补私用区 B、CJK 扩展 A–I、Emoji、古文字等，
   不再维护手写子集；``--only`` 支持按 key / 区块名 / 子串筛选。
2. 分析结果是统一的定长记录矩阵，每条记录为::

       (kind, key, name, label, plane, start, end, span, assigned, covered,
        missing, coverage_span, coverage_assigned, sample_covered, sample_missing)

   ``CoverageReport.matrix()`` 返回二维数组（行 = 区块或编码集），
   ``CoverageReport.to_ndarray()`` 在装有 numpy 时返回结构化 ndarray，
   ``CoverageReport.write_csv()`` 直接落 CSV（UTF-8 BOM，Excel 友好）。
3. 覆盖率给出两种分母：``span``（区块完整码位跨度，含未分配码位）与
   ``assigned``（运行环境 UCD 已分配码位）。``assigned`` 依赖当前 Python 的
   ``unicodedata`` 版本；对于比运行环境更新的区块（如 16.0 的 CJK 扩展 I），
   其已分配数会被算成 0，输出里以「—」表示而不是伪装成 100%。

双字节/多字节编码集也按同一矩阵输出：逐个字节对（GB18030 的 4 字节区逐四元组）
喂给 Python 解码器，得到的字符集合才是分母。

没有对应编解码器的标准（IICore、通用规范汉字表）按「码位清单」处理：
``data/`` 下的清单文件每行一个码位，可选一列级别（IICore 的 A/B/C、
通用规范汉字表的 1/2/3），``ListSpec`` 用 ``level`` 取某一级，留空取全表。
"""

from __future__ import annotations

import csv
import json
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(__file__).resolve().parent / "data"
BLOCKS_FILE = DATA_DIR / "Blocks-16.0.0.txt"
UNICODE_VERSION = "16.0.0"

MATRIX_COLUMNS: Tuple[str, ...] = (
    "kind",
    "group",
    "key",
    "name",
    "label",
    "plane",
    "start",
    "end",
    "span",
    "assigned",
    "covered",
    "missing",
    "coverage_span",
    "coverage_assigned",
    "sample_covered",
    "sample_missing",
)


# ---------------------------------------------------------------- 区块表


@dataclass(frozen=True)
class Block:
    key: str
    name: str
    label: str
    start: int
    end: int

    @property
    def span(self) -> int:
        return self.end - self.start + 1

    @property
    def display(self) -> str:
        """文本表里的短名：优先中文别名，其次官方英文名。"""
        return self.label or self.name


# 常见区块的中文别名；未列出的直接显示 Unicode 官方英文名
ZH_LABELS: Dict[str, str] = {
    "Basic Latin": "基本拉丁",
    "Latin-1 Supplement": "拉丁-1 补充",
    "Latin Extended-A": "拉丁扩展-A",
    "Latin Extended-B": "拉丁扩展-B",
    "IPA Extensions": "国际音标扩展",
    "Spacing Modifier Letters": "占位修饰符",
    "Combining Diacritical Marks": "组合附加符号",
    "Greek and Coptic": "希腊字母",
    "Cyrillic": "西里尔字母",
    "Cyrillic Supplement": "西里尔补充",
    "Hebrew": "希伯来文",
    "Arabic": "阿拉伯文",
    "Thai": "泰文",
    "General Punctuation": "通用标点",
    "Superscripts and Subscripts": "上标与下标",
    "Currency Symbols": "货币符号",
    "Letterlike Symbols": "字母式符号",
    "Number Forms": "数字形式",
    "Arrows": "箭头",
    "Mathematical Operators": "数学运算符",
    "Miscellaneous Technical": "杂项技术符号",
    "Box Drawing": "制表符",
    "Block Elements": "方块元素",
    "Geometric Shapes": "几何图形",
    "Miscellaneous Symbols": "杂项符号",
    "Dingbats": "装饰符号",
    "Supplemental Punctuation": "标点补充",
    "CJK Radicals Supplement": "CJK 部首补充",
    "Kangxi Radicals": "康熙部首",
    "Ideographic Description Characters": "表意文字描述符",
    "CJK Symbols and Punctuation": "CJK 符号和标点",
    "Hiragana": "平假名",
    "Katakana": "片假名",
    "Bopomofo": "注音符号",
    "Hangul Compatibility Jamo": "韩文兼容字母",
    "Kanbun": "汉文训读",
    "Bopomofo Extended": "注音扩展",
    "CJK Strokes": "CJK 笔画",
    "Katakana Phonetic Extensions": "片假名音声扩展",
    "Enclosed CJK Letters and Months": "带圈 CJK",
    "CJK Compatibility": "CJK 兼容字符",
    "CJK Unified Ideographs Extension A": "CJK 扩展-A",
    "CJK Unified Ideographs Extension B": "CJK 扩展-B",
    "CJK Unified Ideographs Extension C": "CJK 扩展-C",
    "CJK Unified Ideographs Extension D": "CJK 扩展-D",
    "CJK Unified Ideographs Extension E": "CJK 扩展-E",
    "CJK Unified Ideographs Extension F": "CJK 扩展-F",
    "CJK Unified Ideographs Extension G": "CJK 扩展-G",
    "CJK Unified Ideographs Extension H": "CJK 扩展-H",
    "CJK Unified Ideographs Extension I": "CJK 扩展-I",
    "CJK Unified Ideographs": "CJK 统一汉字（基本区）",
    "Yi Syllables": "彝文音节",
    "Yi Radicals": "彝文部首",
    "Hangul Syllables": "韩文音节",
    "Hangul Jamo": "韩文字母",
    "Hangul Jamo Extended-A": "韩文字母扩展-A",
    "Hangul Jamo Extended-B": "韩文字母扩展-B",
    "CJK Compatibility Ideographs": "CJK 兼容汉字",
    "CJK Compatibility Ideographs Supplement": "CJK 兼容汉字补充",
    "Vertical Forms": "竖排形式",
    "CJK Compatibility Forms": "CJK 兼容形式",
    "Small Form Variants": "小写变体形式",
    "Halfwidth and Fullwidth Forms": "半角与全角形式",
    "Variation Selectors": "变体选择符",
    "Variation Selectors Supplement": "变体选择符补充",
    "Private Use Area": "私用区",
    "Supplementary Private Use Area-A": "增补私用区-A",
    "Supplementary Private Use Area-B": "增补私用区-B",
    "Emoticons": "表情符号",
    "Miscellaneous Symbols and Pictographs": "杂项符号与象形",
    "Supplemental Symbols and Pictographs": "增补符号与象形",
    "Symbols and Pictographs Extended-A": "符号与象形扩展-A",
    "Mathematical Alphanumeric Symbols": "数学字母符号",
    "Musical Symbols": "音乐符号",
}

# key 的显式映射，保证与旧脚本的 --only 名称兼容
KEY_OVERRIDES: Dict[str, str] = {
    "Basic Latin": "ASCII",
    "Latin-1 Supplement": "Latin1",
    "Latin Extended-A": "LatinExtA",
    "Latin Extended-B": "LatinExtB",
    "IPA Extensions": "IPA",
    "Spacing Modifier Letters": "SpacingModifier",
    "Combining Diacritical Marks": "CombiningMarks",
    "Greek and Coptic": "Greek",
    "Cyrillic": "Cyrillic",
    "General Punctuation": "GeneralPunct",
    "Superscripts and Subscripts": "Superscripts",
    "Currency Symbols": "Currency",
    "Letterlike Symbols": "Letterlike",
    "Number Forms": "NumberForms",
    "Mathematical Operators": "MathOperators",
    "Miscellaneous Technical": "MiscTechnical",
    "Box Drawing": "BoxDrawing",
    "Block Elements": "BlockElements",
    "Geometric Shapes": "GeometricShapes",
    "Miscellaneous Symbols": "MiscSymbols",
    "Supplemental Punctuation": "GeneralPunctSupp",
    "CJK Radicals Supplement": "CJKRadicalsSupp",
    "CJK Symbols and Punctuation": "CJKSymbols",
    "Katakana Phonetic Extensions": "KatakanaPhoneticExt",
    "Enclosed CJK Letters and Months": "EnclosedCJK",
    "CJK Compatibility": "CJKCompat",
    "CJK Unified Ideographs Extension A": "CJKExtA",
    "CJK Unified Ideographs": "CJKUnified",
    "Hangul Compatibility Jamo": "HangulCompatJamo",
    "Yi Syllables": "YiSyllables",
    "Yi Radicals": "YiRadicals",
    "Latin Extended Additional": "LatinExtAdditional",
    "Greek Extended": "GreekExt",
    "Private Use Area": "PrivateUse",
    "Supplementary Private Use Area-A": "PrivateUseSuppA",
    "Supplementary Private Use Area-B": "PrivateUseSuppB",
    "Variation Selectors": "VariationSelectors",
    "Variation Selectors Supplement": "VariationSelectorsSupp",
    "Modifier Tone Letters": "ModifierTone",
    "Ideographic Symbols and Punctuation": "IdeographicSymbols",
    "CJK Compatibility Ideographs": "CJKCompatIdeographs",
    "CJK Compatibility Ideographs Supplement": "CJKCompatIdeographsSupp",
    "Halfwidth and Fullwidth Forms": "HalfwidthFullwidth",
    "CJK Compatibility Forms": "CJKCompatForms",
    "Hangul Jamo": "HangulJamo",
    "Hangul Jamo Extended-A": "HangulJamoExtA",
    "Hangul Jamo Extended-B": "HangulJamoExtB",
}

_IDEOGRAPH_RE = re.compile(r"CJK Unified Ideographs Extension (\w)")
_LATIN_EXT_RE = re.compile(r"Latin Extended-(\w)")


def _make_key(name: str) -> str:
    if name in KEY_OVERRIDES:
        return KEY_OVERRIDES[name]
    match = _IDEOGRAPH_RE.match(name)
    if match:
        return f"CJKExt{match.group(1)}"
    match = _LATIN_EXT_RE.match(name)
    if match:
        return f"LatinExt{match.group(1)}"
    return re.sub(r"[^0-9A-Za-z]", "", name)


def _load_blocks(path: Path = BLOCKS_FILE) -> Tuple[Block, ...]:
    blocks: List[Block] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = re.match(r"([0-9A-Fa-f]{4,6})\.\.([0-9A-Fa-f]{4,6})\s*;\s*(.*)", line)
        if not match:
            continue
        start, end, name = int(match.group(1), 16), int(match.group(2), 16), match.group(3).strip()
        blocks.append(Block(_make_key(name), name, ZH_LABELS.get(name, ""), start, end))
    blocks.sort(key=lambda b: b.start)
    return tuple(blocks)


BLOCKS: Tuple[Block, ...] = _load_blocks()
BLOCK_BY_KEY: Dict[str, Block] = {b.key: b for b in BLOCKS}
_BLOCK_STARTS: List[int] = [b.start for b in BLOCKS]

# CJK 表意字区块：用于「全部汉字」总量统计
CJK_IDEOGRAPH_KEYS = frozenset(
    {
        "CJKExtA",
        "CJKUnified",
        "CJKExtB",
        "CJKExtC",
        "CJKExtD",
        "CJKExtE",
        "CJKExtF",
        "CJKExtG",
        "CJKExtH",
        "CJKExtI",
        "CJKCompatIdeographs",
        "CJKCompatIdeographsSupp",
    }
)

# CJK 预设覆盖的区块（probe_cjk_coverage 默认展示这些）
CJK_BLOCK_KEYS = frozenset(
    {
        "CJKRadicalsSupp",
        "KangxiRadicals",
        "IdeographicDescriptionCharacters",
        "CJKSymbols",
        "Hiragana",
        "Katakana",
        "Bopomofo",
        "BopomofoExtended",
        "HangulCompatJamo",
        "HangulJamo",
        "HangulJamoExtA",
        "HangulJamoExtB",
        "Kanbun",
        "CJKStrokes",
        "KatakanaPhoneticExt",
        "EnclosedCJK",
        "CJKCompat",
        "CJKExtA",
        "CJKUnified",
        "HangulSyllables",
        "CJKCompatIdeographs",
        "VerticalForms",
        "CJKCompatForms",
        "SmallFormVariants",
        "HalfwidthFullwidth",
        "CJKExtB",
        "CJKExtC",
        "CJKExtD",
        "CJKExtE",
        "CJKExtF",
        "CJKExtI",
        "CJKCompatIdeographsSupp",
        "CJKExtG",
        "CJKExtH",
        "YiSyllables",
        "YiRadicals",
        "KanaSupplement",
        "KanaExtendedA",
        "KanaExtendedB",
        "SmallKanaExtension",
        "EnclosedIdeographicSupplement",
        "IdeographicSymbols",
    }
)


def plane_of(cp: int) -> str:
    if cp <= 0xFFFF:
        return "BMP"
    if cp <= 0x1FFFF:
        return "SMP"
    if cp <= 0x2FFFF:
        return "SIP"
    if cp <= 0x3FFFF:
        return "TIP"
    if cp <= 0xEFFFF:
        return "SSP"
    return "SPUA"


def block_of(cp: int) -> Optional[Block]:
    index = bisect_index(_BLOCK_STARTS, cp)
    if index < 0:
        return None
    block = BLOCKS[index]
    return block if block.start <= cp <= block.end else None


def bisect_index(starts: Sequence[int], cp: int) -> int:
    lo, hi = 0, len(starts)
    while lo < hi:
        mid = (lo + hi) // 2
        if starts[mid] <= cp:
            lo = mid + 1
        else:
            hi = mid
    return lo - 1


def resolve_block_patterns(patterns: Optional[Iterable[str]]) -> Optional[List[str]]:
    """把命令行里写的区块 key/名称/子串解析成 key 列表；None 表示全部。"""
    if not patterns:
        return None
    picked: List[str] = []
    normalized = lambda value: re.sub(r"[^0-9a-z]", "", value.lower())
    for raw in patterns:
        pattern = raw.strip()
        if not pattern:
            continue
        hits: List[str] = []
        if pattern in BLOCK_BY_KEY:
            hits = [pattern]
        else:
            norm = normalized(pattern)
            for block in BLOCKS:
                if normalized(block.name) == norm or normalized(block.key) == norm:
                    hits.append(block.key)
        if not hits:
            low = pattern.lower()
            for block in BLOCKS:
                if low in block.name.lower() or low in block.key.lower():
                    hits.append(block.key)
        if not hits and norm:
            for block in BLOCKS:
                if norm in normalized(block.name) or norm in normalized(block.key):
                    hits.append(block.key)
        picked.extend(hits)
    # 保持码位顺序
    keep = set(picked)
    return [b.key for b in BLOCKS if b.key in keep]


# ---------------------------------------------------------------- 读码位

UNICODE_LINE = re.compile(r"(?m)^unicode\s*=\s*(.*?);\s*$")
GLYPHNAME_LINE = re.compile(r"(?m)^glyphname\s*=\s*(.+?);\s*$")


def _split_tokens(raw: str) -> List[str]:
    raw = raw.replace("(", " ").replace(")", " ").replace('"', " ").replace(",", " ")
    return [t for t in raw.split() if t]


def _resolve_base(pairs: List[Tuple[str, List[str]]]) -> int:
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

    score = {10: 0, 16: 0}
    for base in score:
        for token in tokens[:2000]:
            try:
                code = int(token, base)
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
    for token in tokens:
        try:
            code = int(token, base)
        except ValueError:
            continue
        if 0 <= code <= 0x10FFFF:
            out.append(code)
    return out


def _read_glyphspackage(path: Path) -> Tuple[List[Tuple[str, int]], int]:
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
    """按路径形态自动分派读取器。返回 (条目, 未映射字形数, 格式名)。"""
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


# ---------------------------------------------------------------- UCD 已分配数


def _is_assigned(cp: int) -> bool:
    try:
        return unicodedata.category(chr(cp)) not in ("Cn", "Cs")
    except ValueError:
        return False


@lru_cache(maxsize=None)
def assigned_count(start: int, end: int) -> int:
    return sum(1 for cp in range(start, end + 1) if _is_assigned(cp))


# ---------------------------------------------------------------- 编码集


@dataclass(frozen=True)
class BytePart:
    """一段定长的双字节码区：lead / trail 矩形，prefix 为前置转义或 SS2 字节。"""

    lead: Tuple[int, int]
    trail: Tuple[int, int]
    prefix: Tuple[int, ...] = ()


@dataclass(frozen=True)
class EncodingSpec:
    key: str
    name: str
    codec: str
    group: str
    parts: Tuple[BytePart, ...] = ()
    single_range: Tuple[int, int] = (0x20, 0xFF)
    quad: bool = False
    custom: str = ""
    expensive: bool = False


@dataclass(frozen=True)
class ListSpec:
    """码位清单型标准：没有编解码器，字符集合直接取自 ``data/`` 下的清单文件。

    ``file`` 为清单文件名；``level`` 取清单里的级别列（IICore 的 A/B/C、
    通用规范汉字表的 1/2/3），留空表示整表。
    """

    key: str
    name: str
    group: str
    file: str
    level: str = ""
    expensive: bool = False


# 分组名用于文本表与 CSV 的 group 列，按「地区 / 标准族」组织
G_LATIN = "西欧 / 拉丁"
G_CENTRAL = "中欧 / 东欧"
G_CYRILLIC = "西里尔"
G_GREEK = "希腊"
G_TURKIC = "土耳其"
G_HEBREW = "希伯来"
G_ARABIC = "阿拉伯"
G_SOUTH = "南欧 / 北欧"
G_THAI = "泰国 / 越南"
G_CN = "中文（GB 系）"
G_CN_STD = "中文（规范字表）"
G_INTL = "国际（汉字集）"
G_TW = "中文（Big5 系）"
G_JP = "日文"
G_KR = "韩文"

ENCODINGS: Tuple[EncodingSpec, ...] = (
    # ---- 西欧 / 拉丁
    EncodingSpec("ASCII", "ASCII（基本拉丁）", "ascii", G_LATIN, single_range=(0x20, 0x7F)),
    EncodingSpec("ISO8859-1", "ISO 8859-1（Latin-1）", "iso8859-1", G_LATIN),
    EncodingSpec("ISO8859-15", "ISO 8859-15（Latin-9）", "iso8859-15", G_LATIN),
    EncodingSpec("Windows-1252", "Windows-1252（西欧）", "cp1252", G_LATIN),
    EncodingSpec("MacRoman", "Mac Roman", "mac_roman", G_LATIN),
    EncodingSpec("CP437", "IBM CP437（DOS 西欧）", "cp437", G_LATIN),
    EncodingSpec("CP850", "IBM CP850（DOS 西欧）", "cp850", G_LATIN),
    # ---- 中欧 / 东欧 / 波罗的海
    EncodingSpec("ISO8859-2", "ISO 8859-2（中欧）", "iso8859-2", G_CENTRAL),
    EncodingSpec("ISO8859-4", "ISO 8859-4（北欧）", "iso8859-4", G_CENTRAL),
    EncodingSpec("ISO8859-13", "ISO 8859-13（波罗的海）", "iso8859-13", G_CENTRAL),
    EncodingSpec("ISO8859-16", "ISO 8859-16（罗马尼亚）", "iso8859-16", G_CENTRAL),
    EncodingSpec("Windows-1250", "Windows-1250（中欧）", "cp1250", G_CENTRAL),
    EncodingSpec("Windows-1257", "Windows-1257（波罗的海）", "cp1257", G_CENTRAL),
    EncodingSpec("CP852", "IBM CP852（DOS 中欧）", "cp852", G_CENTRAL),
    EncodingSpec("MacLatin2", "Mac Latin-2（中欧）", "mac_latin2", G_CENTRAL),
    EncodingSpec("MacIceland", "Mac Icelandic", "mac_iceland", G_CENTRAL),
    # ---- 西里尔
    EncodingSpec("ISO8859-5", "ISO 8859-5（西里尔）", "iso8859-5", G_CYRILLIC),
    EncodingSpec("Windows-1251", "Windows-1251（西里尔）", "cp1251", G_CYRILLIC),
    EncodingSpec("KOI8-R", "KOI8-R（俄文）", "koi8-r", G_CYRILLIC),
    EncodingSpec("KOI8-U", "KOI8-U（乌克兰文）", "koi8-u", G_CYRILLIC),
    EncodingSpec("CP866", "IBM CP866（DOS 西里尔）", "cp866", G_CYRILLIC),
    EncodingSpec("MacCyrillic", "Mac Cyrillic", "mac_cyrillic", G_CYRILLIC),
    # ---- 希腊 / 土耳其 / 希伯来 / 阿拉伯
    EncodingSpec("ISO8859-7", "ISO 8859-7（希腊）", "iso8859-7", G_GREEK),
    EncodingSpec("Windows-1253", "Windows-1253（希腊）", "cp1253", G_GREEK),
    EncodingSpec("MacGreek", "Mac Greek", "mac_greek", G_GREEK),
    EncodingSpec("ISO8859-9", "ISO 8859-9（土耳其）", "iso8859-9", G_TURKIC),
    EncodingSpec("Windows-1254", "Windows-1254（土耳其）", "cp1254", G_TURKIC),
    EncodingSpec("MacTurkish", "Mac Turkish", "mac_turkish", G_TURKIC),
    EncodingSpec("ISO8859-8", "ISO 8859-8（希伯来）", "iso8859-8", G_HEBREW),
    EncodingSpec("Windows-1255", "Windows-1255（希伯来）", "cp1255", G_HEBREW),
    EncodingSpec("ISO8859-6", "ISO 8859-6（阿拉伯）", "iso8859-6", G_ARABIC),
    EncodingSpec("Windows-1256", "Windows-1256（阿拉伯）", "cp1256", G_ARABIC),
    # ---- 南欧 / 北欧
    EncodingSpec("ISO8859-3", "ISO 8859-3（南欧）", "iso8859-3", G_SOUTH),
    EncodingSpec("ISO8859-10", "ISO 8859-10（北欧）", "iso8859-10", G_SOUTH),
    EncodingSpec("ISO8859-14", "ISO 8859-14（凯尔特）", "iso8859-14", G_SOUTH),
    # ---- 泰国 / 越南
    EncodingSpec("TIS-620", "TIS-620（泰文）", "tis-620", G_THAI),
    EncodingSpec("CP874", "Windows-874（泰文）", "cp874", G_THAI),
    EncodingSpec("Windows-1258", "Windows-1258（越南文）", "cp1258", G_THAI),
    # ---- 中文（GB 系）
    EncodingSpec("GB2312", "GB 2312-1980", "gb2312", G_CN, (BytePart((0xA1, 0xF7), (0xA1, 0xFE)),)),
    EncodingSpec("GBK", "GBK（GB 2312 扩展）", "gbk", G_CN, (BytePart((0x81, 0xFE), (0x40, 0xFE)),)),
    EncodingSpec("GB18030-2B", "GB 18030 双字节区", "gb18030", G_CN, (BytePart((0x81, 0xFE), (0x40, 0xFE)),)),
    EncodingSpec("GB18030-4B", "GB 18030 四字节区", "gb18030", G_CN, quad=True, expensive=True),
    EncodingSpec("GB18030", "GB 18030（双字节 + 四字节）", "gb18030", G_CN, (BytePart((0x81, 0xFE), (0x40, 0xFE)),), quad=True, expensive=True),
    # ---- 中文（Big5 系，繁体 / 港台）
    EncodingSpec("Big5", "Big5（台湾）", "big5", G_TW, (BytePart((0xA1, 0xF9), (0x40, 0xFE)),)),
    EncodingSpec("Big5-HKSCS", "Big5-HKSCS（香港增补）", "big5hkscs", G_TW, (BytePart((0x87, 0xFE), (0x40, 0xFE)),)),
    EncodingSpec("CP950", "CP950（微软 Big5）", "cp950", G_TW, (BytePart((0x81, 0xFE), (0x40, 0xFE)),)),
    # ---- 日文
    EncodingSpec("JISX0201", "JIS X 0201（半角假名/罗马字）", "shift_jis", G_JP, custom="jis0201"),
    EncodingSpec("JISX0208", "JIS X 0208-1990", "euc_jp", G_JP, (BytePart((0xA1, 0xFE), (0xA1, 0xFE)),)),
    EncodingSpec("JISX0212", "JIS X 0212-1990", "euc_jp", G_JP, (BytePart((0xA1, 0xFE), (0xA1, 0xFE), (0x8F,)),)),
    EncodingSpec(
        "JISX0213",
        "JIS X 0213（2004 映射）",
        "euc_jis_2004",
        G_JP,
        (BytePart((0xA1, 0xFE), (0xA1, 0xFE)), BytePart((0xA1, 0xFE), (0xA1, 0xFE), (0x8F,))),
    ),
    EncodingSpec("ShiftJIS", "Shift_JIS（JIS X 0208）", "shift_jis", G_JP, (BytePart((0x81, 0xFC), (0x40, 0xFC)),)),
    EncodingSpec("ShiftJIS-2004", "Shift_JIS-2004（JIS X 0213）", "shift_jis_2004", G_JP, (BytePart((0x81, 0xFC), (0x40, 0xFC)),)),
    EncodingSpec(
        "EUC-JP",
        "EUC-JP（JIS X 0208 + 0212）",
        "euc_jp",
        G_JP,
        (BytePart((0xA1, 0xFE), (0xA1, 0xFE)), BytePart((0xA1, 0xFE), (0xA1, 0xFE), (0x8F,))),
    ),
    EncodingSpec(
        "EUC-JP-2004",
        "EUC-JIS-2004（JIS X 0213）",
        "euc_jis_2004",
        G_JP,
        (BytePart((0xA1, 0xFE), (0xA1, 0xFE)), BytePart((0xA1, 0xFE), (0xA1, 0xFE), (0x8F,))),
    ),
    # ---- 韩文
    EncodingSpec("KSX1001", "KS X 1001（韩文）", "euc_kr", G_KR, (BytePart((0xA1, 0xFE), (0xA1, 0xFE)),)),
    EncodingSpec("EUC-KR", "EUC-KR", "euc_kr", G_KR, (BytePart((0xA1, 0xFE), (0xA1, 0xFE)),)),
    EncodingSpec("CP949", "UHC / CP949（韩文扩展）", "cp949", G_KR, (BytePart((0x81, 0xFE), (0x41, 0xFE)),)),
    EncodingSpec("Johab", "Johab（韩文组合型）", "johab", G_KR, (BytePart((0x84, 0xF9), (0x31, 0xFE)),)),
)

ENCODING_BY_KEY: Dict[str, EncodingSpec] = {spec.key: spec for spec in ENCODINGS}

# ---- 码位清单型标准（无编解码器，按清单文件统计）
LIST_SETS: Tuple[ListSpec, ...] = (
    ListSpec("TGH", "通用规范汉字表（2013，8105 字）", G_CN_STD, "TGH-2013.txt"),
    ListSpec("TGH-1", "通用规范汉字表 一级字表（3500 字）", G_CN_STD, "TGH-2013.txt", level="1"),
    ListSpec("TGH-2", "通用规范汉字表 二级字表（3000 字）", G_CN_STD, "TGH-2013.txt", level="2"),
    ListSpec("TGH-3", "通用规范汉字表 三级字表（1605 字）", G_CN_STD, "TGH-2013.txt", level="3"),
    ListSpec("IICore", "IICore 国际表意文字核心（9810 字）", G_INTL, "IICore-18.0.0.txt"),
    ListSpec("IICore-A", "IICore A 级（7772 字）", G_INTL, "IICore-18.0.0.txt", level="A"),
    ListSpec("IICore-B", "IICore B 级（417 字）", G_INTL, "IICore-18.0.0.txt", level="B"),
    ListSpec("IICore-C", "IICore C 级（1621 字）", G_INTL, "IICore-18.0.0.txt", level="C"),
)

# 编码集与码位清单集统一参与统计；输出顺序按分组排：TGH 接在 GB 系之后，
# IICore 单列一组排在最后。
def _ordered_standard_sets() -> Tuple[EncodingSpec | ListSpec, ...]:
    out: List[EncodingSpec | ListSpec] = []
    for spec in ENCODINGS:
        out.append(spec)
        if spec.key == "GB18030":
            out.extend(LIST_SETS[:4])
    out.extend(LIST_SETS[4:])
    return tuple(out)


STANDARD_SETS: Tuple[EncodingSpec | ListSpec, ...] = _ordered_standard_sets()
SPEC_BY_KEY: Dict[str, EncodingSpec | ListSpec] = {spec.key: spec for spec in STANDARD_SETS}
CJK_ENCODING_KEYS: Tuple[str, ...] = tuple(
    spec.key
    for spec in STANDARD_SETS
    if spec.group in (G_CN, G_CN_STD, G_INTL, G_TW, G_JP, G_KR)
)
# 本环境没有对应编解码器、又未附码位清单的标准
UNSUPPORTED_STANDARDS: Tuple[str, ...] = (
    "VISCII（越南文）",
    "TCVN 5712 / VSCII（越南文）",
    "CNS 11643（台湾，需 euc-tw）",
    "ISCII / ISCII-91（印度诸文）",
)


def _decode_char(codec: str, payload: bytes) -> Optional[int]:
    try:
        text = payload.decode(codec)
    except (UnicodeDecodeError, UnicodeError, ValueError):
        return None
    if len(text) != 1:
        return None
    cp = ord(text)
    return cp if 0 <= cp <= 0x10FFFF else None


@lru_cache(maxsize=None)
def _single_byte_charset(codec: str, lo: int, hi: int) -> Tuple[int, ...]:
    chars = set()
    for byte in range(lo, hi + 1):
        if byte == 0x7F:
            continue
        cp = _decode_char(codec, bytes((byte,)))
        if cp is not None and unicodedata.category(chr(cp)) != "Cc":
            chars.add(cp)
    return tuple(sorted(chars))


@lru_cache(maxsize=None)
def _part_charset(codec: str, part: BytePart) -> Tuple[int, ...]:
    chars = set()
    for first in range(part.lead[0], part.lead[1] + 1):
        for second in range(part.trail[0], part.trail[1] + 1):
            cp = _decode_char(codec, bytes(part.prefix + (first, second)))
            if cp is not None:
                chars.add(cp)
    return tuple(sorted(chars))


@lru_cache(maxsize=None)
def _jis0201_charset() -> Tuple[int, ...]:
    """JIS X 0201：罗马字（0x5C→¥、0x7E→‾）+ 半角片假名 0xA1–0xDF。"""
    chars = set()
    for byte in range(0x20, 0x7F):
        if byte == 0x5C:
            chars.add(0x00A5)
        elif byte == 0x7E:
            chars.add(0x203E)
        else:
            chars.add(byte)
    for byte in range(0xA1, 0xE0):
        chars.add(0xFF61 + (byte - 0xA1))
    return tuple(sorted(chars))


@lru_cache(maxsize=None)
def _gb18030_quad_charset() -> Tuple[int, ...]:
    chars = set()
    for b1 in range(0x81, 0xFF):
        for b2 in range(0x30, 0x3A):
            for b3 in range(0x81, 0xFF):
                for b4 in range(0x30, 0x3A):
                    cp = _decode_char("gb18030", bytes((b1, b2, b3, b4)))
                    if cp is not None:
                        chars.add(cp)
    return tuple(sorted(chars))


@lru_cache(maxsize=None)
def _list_charset(filename: str, level: str) -> Tuple[int, ...]:
    """读取 ``data/`` 下的码位清单。每行：码位 [级别] [原值]，``#`` 起注释。"""
    path = DATA_DIR / filename
    if not path.exists():
        raise SystemExit(f"码位清单缺失：{path}")
    chars = set()
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        text = line.split("#", 1)[0].strip()
        if not text:
            continue
        fields = text.split()
        raw = fields[0]
        try:
            cp = int(raw[2:], 16) if raw.upper().startswith("U+") else int(raw, 16)
        except ValueError:
            raise SystemExit(f"{path}:{lineno} 码位无法解析：{raw}")
        if level and (len(fields) < 2 or fields[1] != level):
            continue
        chars.add(cp)
    if not chars:
        raise SystemExit(f"{path} 中没有级别为 {level} 的码位")
    return tuple(sorted(chars))


def charset_for(spec: EncodingSpec | ListSpec) -> Tuple[int, ...]:
    """返回编码集可解码出的全部字符码位（按码位升序）。

    GB 18030 的四字节区按双字节区 ∪ 四字节区计算；EUC-JP / JIS X 0213 等由
    多段（含 SS2 前缀）拼成；码位清单型标准直接读清单文件。
    """
    if isinstance(spec, ListSpec):
        return _list_charset(spec.file, spec.level)
    if spec.custom == "jis0201":
        return _jis0201_charset()
    if spec.parts:
        chars = set()
        for part in spec.parts:
            chars.update(_part_charset(spec.codec, part))
    else:
        chars = set(_single_byte_charset(spec.codec, spec.single_range[0], spec.single_range[1]))
    if spec.quad:
        chars.update(_gb18030_quad_charset())
    return tuple(sorted(chars))


def resolve_encoding_keys(keys: Optional[Iterable[str]]) -> Optional[List[str]]:
    if not keys:
        return None
    out: List[str] = []
    for raw in keys:
        key = raw.strip()
        if not key:
            continue
        if key not in SPEC_BY_KEY:
            normalized = re.sub(r"[^0-9a-z]", "", key.lower())
            hits = [s.key for s in STANDARD_SETS if normalized and re.sub(r"[^0-9a-z]", "", s.key.lower()) == normalized]
            if not hits:
                hits = [s.key for s in STANDARD_SETS if key == s.name.split("（")[0].strip()]
            if not hits:
                hits = [s.key for s in STANDARD_SETS if key in s.name]
            if not hits:
                hits = [
                    s.key
                    for s in STANDARD_SETS
                    if normalized and normalized in re.sub(r"[^0-9a-z]", "", s.name.lower())
                ]
            if not hits:
                raise SystemExit(f"未知编码集：{raw}（用 --list 查看）")
            out.extend(hits)
        else:
            out.append(key)
    return [s.key for s in STANDARD_SETS if s.key in set(out)]


# ---------------------------------------------------------------- 报告


@dataclass
class BlockCoverage:
    block: Block
    covered: int = 0
    covered_assigned: int = 0
    span: int = 0
    assigned: int = 0
    samples: List[str] = field(default_factory=list)
    missing_samples: List[str] = field(default_factory=list)

    @property
    def missing(self) -> int:
        return self.assigned - self.covered_assigned

    @property
    def coverage_span(self) -> float:
        return self.covered / self.span if self.span else 0.0

    @property
    def coverage_assigned(self) -> Optional[float]:
        return self.covered_assigned / self.assigned if self.assigned else None


@dataclass
class EncodingCoverage:
    spec: EncodingSpec | ListSpec
    total: int
    covered: int
    samples: List[str] = field(default_factory=list)
    missing_samples: List[str] = field(default_factory=list)
    # 仅当 build_encodings(collect_missing=True) 时填充，按码位升序保存全部缺字
    missing_list: List[int] = field(default_factory=list)

    @property
    def missing(self) -> int:
        return self.total - self.covered

    @property
    def coverage(self) -> float:
        return self.covered / self.total if self.total else 0.0


@dataclass
class CoverageReport:
    path: Path
    fmt: str
    entries: List[Tuple[str, int]]
    unmapped: int
    blocks: List[BlockCoverage]
    encodings: List[EncodingCoverage]
    ucd_version: str = field(default_factory=lambda: unicodedata.unidata_version)

    @property
    def codes(self) -> Dict[int, str]:
        return self._code_map

    def __post_init__(self) -> None:
        self._code_map: Dict[int, str] = {}
        for name, code in self.entries:
            self._code_map.setdefault(code, name)

    @property
    def unique_codepoints(self) -> int:
        return len(self._code_map)

    @property
    def non_bmp(self) -> int:
        return sum(1 for cp in self._code_map if cp > 0xFFFF)

    @property
    def outside_covered(self) -> int:
        inside = 0
        for cp in self._code_map:
            if block_of(cp) is not None:
                inside += 1
        return len(self._code_map) - inside

    def block_rows(self) -> List[BlockCoverage]:
        return self.blocks

    def encoding_rows(self) -> List[EncodingCoverage]:
        return self.encodings

    # ---- 统一矩阵 -------------------------------------------------

    def matrix(self) -> List[Tuple]:
        rows: List[Tuple] = []
        for item in self.blocks:
            rows.append(
                (
                    "block",
                    "Unicode 区块",
                    item.block.key,
                    item.block.name,
                    item.block.label,
                    plane_of(item.block.start),
                    f"U+{item.block.start:04X}",
                    f"U+{item.block.end:04X}",
                    item.span,
                    item.assigned,
                    item.covered,
                    item.missing,
                    round(item.coverage_span, 6),
                    round(item.coverage_assigned, 6) if item.coverage_assigned is not None else None,
                    " ".join(item.samples),
                    " ".join(item.missing_samples),
                )
            )
        for item in self.encodings:
            charset = charset_for(item.spec)
            rows.append(
                (
                    "encoding",
                    item.spec.group,
                    item.spec.key,
                    item.spec.name,
                    "",
                    "charset",
                    f"U+{charset[0]:04X}" if charset else "",
                    f"U+{charset[-1]:04X}" if charset else "",
                    item.total,
                    item.total,
                    item.covered,
                    item.missing,
                    round(item.coverage, 6),
                    round(item.coverage, 6),
                    " ".join(item.samples),
                    " ".join(item.missing_samples),
                )
            )
        return rows

    def to_ndarray(self):
        """numpy 可用时返回结构化 ndarray；未安装 numpy 时抛出 ImportError。"""
        import numpy as np  # 可选依赖

        dtype = np.dtype(
            [
                ("kind", "U10"),
                ("group", "U24"),
                ("key", "U40"),
                ("name", "U64"),
                ("label", "U48"),
                ("plane", "U8"),
                ("start", "U12"),
                ("end", "U12"),
                ("span", "i8"),
                ("assigned", "i8"),
                ("covered", "i8"),
                ("missing", "i8"),
                ("coverage_span", "f8"),
                ("coverage_assigned", "f8"),
                ("sample_covered", "U256"),
                ("sample_missing", "U256"),
            ]
        )
        data = []
        for row in self.matrix():
            data.append(
                tuple(
                    float("nan") if value is None else value for value in row
                )
            )
        return np.array(data, dtype=dtype)

    def write_csv(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(MATRIX_COLUMNS)
            for row in self.matrix():
                writer.writerow(["" if value is None else value for value in row])

    def write_json(self, path: Path, extra: Optional[dict] = None) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "path": str(self.path),
            "format": self.fmt,
            "unicode_version": UNICODE_VERSION,
            "ucd_version": self.ucd_version,
            "unique_codepoints": self.unique_codepoints,
            "non_bmp_codepoints": self.non_bmp,
            "unmapped_glyphs": self.unmapped,
            "outside_block_codepoints": self.outside_covered,
            "cjk_ideographs": self.cjk_ideograph_summary(),
            "columns": list(MATRIX_COLUMNS),
            "rows": [list(row) for row in self.matrix()],
        }
        if extra:
            payload.update(extra)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def cjk_ideograph_summary(self) -> dict:
        span = sum(b.span for b in BLOCKS if b.key in CJK_IDEOGRAPH_KEYS)
        assigned = sum(assigned_count(b.start, b.end) for b in BLOCKS if b.key in CJK_IDEOGRAPH_KEYS)
        covered = 0
        covered_assigned = 0
        for cp in self._code_map:
            block = block_of(cp)
            if block is not None and block.key in CJK_IDEOGRAPH_KEYS:
                covered += 1
                if _is_assigned(cp):
                    covered_assigned += 1
        return {
            "covered": covered,
            "covered_assigned": covered_assigned,
            "span": span,
            "assigned": assigned,
            "coverage_span": round(covered / span, 6) if span else 0.0,
            "coverage_assigned": round(covered_assigned / assigned, 6) if assigned else None,
        }

    def summary(self) -> dict:
        nonempty = sum(1 for item in self.blocks if item.covered)
        return {
            "path": str(self.path),
            "format": self.fmt,
            "unique_codepoints": self.unique_codepoints,
            "non_bmp_codepoints": self.non_bmp,
            "unmapped_glyphs": self.unmapped,
            "blocks_total": len(self.blocks),
            "blocks_covered": nonempty,
            "outside_block_codepoints": self.outside_covered,
        }


# ---------------------------------------------------------------- 分析


def _sample_name(code_map: Dict[int, str], cp: int) -> str:
    name = code_map.get(cp, "")
    return f"{name}=U+{cp:04X}" if name else f"U+{cp:04X}"


def build_blocks(
    code_map: Dict[int, str],
    keys: Optional[Sequence[str]] = None,
    sample: int = 4,
) -> List[BlockCoverage]:
    wanted_keys = None if keys is None else set(keys)
    wanted = {b.key: b for b in BLOCKS if wanted_keys is None or b.key in wanted_keys}
    output: List[BlockCoverage] = []
    for key in sorted(wanted, key=lambda k: wanted[k].start):
        block = wanted[key]
        item = BlockCoverage(block=block, span=block.span)
        item.assigned = assigned_count(block.start, block.end)
        for cp in range(block.start, block.end + 1):
            name = code_map.get(cp)
            if name is None:
                continue
            item.covered += 1
            if _is_assigned(cp):
                item.covered_assigned += 1
            if len(item.samples) < sample:
                item.samples.append(f"{name}=U+{cp:04X}" if name else f"U+{cp:04X}")
        if sample and item.assigned:
            for cp in range(block.start, block.end + 1):
                if _is_assigned(cp) and cp not in code_map:
                    item.missing_samples.append(f"U+{cp:04X}")
                    if len(item.missing_samples) >= sample:
                        break
        output.append(item)
    return output


def build_encodings(
    code_map: Dict[int, str],
    keys: Optional[Sequence[str]] = None,
    sample: int = 4,
    collect_missing: bool = False,
) -> List[EncodingCoverage]:
    wanted_keys = None if keys is None else set(keys)
    selected = [spec for spec in STANDARD_SETS if wanted_keys is None or spec.key in wanted_keys]
    output: List[EncodingCoverage] = []
    for spec in selected:
        charset = charset_for(spec)
        covered = sum(1 for cp in charset if cp in code_map)
        item = EncodingCoverage(spec=spec, total=len(charset), covered=covered)
        if sample:
            for cp in charset:
                if cp in code_map:
                    item.samples.append(_sample_name(code_map, cp))
                    if len(item.samples) >= sample:
                        break
            for cp in charset:
                if cp not in code_map:
                    item.missing_samples.append(f"U+{cp:04X}")
                    if len(item.missing_samples) >= sample:
                        break
        if collect_missing:
            item.missing_list = [cp for cp in charset if cp not in code_map]
        output.append(item)
    return output


# ---------------------------------------------------------------- 缺字清单


GAP_COLUMNS: Tuple[str, ...] = (
    "encoding",
    "group",
    "name",
    "total",
    "missing_total",
    "codepoint",
    "char",
    "han",
    "block",
    "block_name",
)
"""缺字清单 CSV 的列定义：一行一个缺失码位。"""


def char_repr(cp: int) -> str:
    """缺字清单里可读的字符表示：不可见/空白字符退化成 ``U+XXXX``。"""
    if cp < 0x20 or 0x7F <= cp <= 0xA0:
        return f"U+{cp:04X}"
    try:
        char = chr(cp)
    except ValueError:
        return f"U+{cp:04X}"
    if char.isspace() or unicodedata.category(char) in ("Cc", "Cf", "Cs", "Co", "Cn"):
        return f"U+{cp:04X}"
    return char


def encoding_gap(code_map: Dict[int, str], spec: EncodingSpec | ListSpec) -> dict:
    """返回某个编码集的完整缺口：缺字码位、汉字/非汉字拆分、按区块计数。"""
    charset = charset_for(spec)
    missing = [cp for cp in charset if cp not in code_map]
    han = 0
    by_block: Dict[str, int] = {}
    for cp in missing:
        block = block_of(cp)
        key = block.key if block is not None else "Outside"
        by_block[key] = by_block.get(key, 0) + 1
        if block is not None and block.key in CJK_IDEOGRAPH_KEYS:
            han += 1
    return {
        "spec": spec,
        "total": len(charset),
        "missing": missing,
        "han": han,
        "non_han": len(missing) - han,
        "by_block": by_block,
    }


def write_gap_csv(
    path: Path,
    code_map: Dict[int, str],
    specs: Sequence[EncodingSpec | ListSpec],
    limit: int = 0,
) -> List[dict]:
    """把若干编码集的完整缺字清单写成一张 CSV（UTF-8 BOM），返回各集汇总。

    ``limit`` > 0 时每个编码集最多导出这么多个缺字（防止 GB18030 全量百万行）。
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    summaries: List[dict] = []
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(GAP_COLUMNS)
        for spec in specs:
            gap = encoding_gap(code_map, spec)
            summaries.append(
                {
                    "spec": spec,
                    "total": gap["total"],
                    "missing_count": len(gap["missing"]),
                    "han": gap["han"],
                    "non_han": gap["non_han"],
                    "by_block": gap["by_block"],
                }
            )
            wanted = gap["missing"] if limit <= 0 else gap["missing"][:limit]
            for cp in wanted:
                block = block_of(cp)
                writer.writerow(
                    (
                        spec.key,
                        spec.group,
                        spec.name,
                        gap["total"],
                        len(gap["missing"]),
                        f"U+{cp:04X}",
                        char_repr(cp),
                        "是" if block is not None and block.key in CJK_IDEOGRAPH_KEYS else "否",
                        block.key if block is not None else "Outside",
                        block.name if block is not None else "区块外",
                    )
                )
    return summaries


def analyze(
    path: Path,
    *,
    block_keys: Optional[Sequence[str]] = None,
    encoding_keys: Optional[Sequence[str]] = None,
    sample: int = 4,
    collect_missing: bool = False,
) -> CoverageReport:
    entries, unmapped, fmt = read_codepoints(path)
    code_map: Dict[int, str] = {}
    for name, code in entries:
        code_map.setdefault(code, name)
    blocks = build_blocks(code_map, block_keys, sample)
    encodings = build_encodings(code_map, encoding_keys, sample, collect_missing)
    return CoverageReport(path=path, fmt=fmt, entries=entries, unmapped=unmapped, blocks=blocks, encodings=encodings)


def resolve_path(raw: Optional[str]) -> Path:
    if raw is None:
        raise SystemExit("缺少输入路径（或使用 --list）")
    path = Path(raw)
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
    if not path.exists():
        raise SystemExit(f"路径不存在：{path}")
    return path
