#!/usr/bin/env python3
"""Build FulinArplKai: 一个 glyf 池 + 多张 cmap，打成一个 TTC。

三个混合面 SC-CN / TC-HK / TC-TW 的字形统一取自 TW-Kai：conf 中 `ukai` 角色列出的码位
改从 AR PL UKai 取（及声旁系列 25 字 + 充 U+5145、关 U+5173、永 U+6C38、虎 U+864E、
华 U+534E，清单见各 conf）；`base` 角色列出的码位保留 TW-Kai 原轮廓，仅做逐字缩放/平移调校。
池 = TW-Kai 全量字形（顺序原样）+ 追加的 UKai 字形与基底调校副本；三面共用这一份池，只差 cmap 与 name。

配置与代码解耦：每面一份 cmap_<face>_from_UKai.conf，加字只改 conf。

用法：
    python src/FulinArplKai/build.py --output-dir tmp/arplkai/dist
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from fontTools.ttLib import TTCollection, TTFont

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TW_KAI = REPO_ROOT / "tmp" / "cns11643" / "extract" / "TW-Kai.ttf"
DEFAULT_UKAI = REPO_ROOT / "tmp" / "cns11643" / "extract" / "ukai.ttc"
DEFAULT_EXT_B = REPO_ROOT / "tmp" / "cns11643" / "extract" / "TW-Kai-Ext-B.ttf"
DEFAULT_EXT_G = REPO_ROOT / "tmp" / "cns11643" / "extract" / "TW-Kai-Ext-G.ttf"
DEFAULT_CONF_DIR = Path(__file__).resolve().parent

EXT_SUFFIX_B = "tkextb"
EXT_SUFFIX_G = "tkextg"
EXT_FACE_NAME = "Ext"

FACES = ("SC-CN", "TC-HK", "TC-TW")
UKAI_FACE_INDEX = {"CN": 0, "HK": 1, "TW": 2, "TWMBE": 3}
BASE_TOKEN = "base"

FAMILY_PREFIX = "FulinArplKai"
TYPOGRAPHIC_FAMILY = "FulinArplKai"

U_PLUS = re.compile(r"^[Uu]\+([0-9A-Fa-f]{4,6})$")
KEY_VALUE = re.compile(r"^([A-Za-z_]+)\s*=\s*(\S+)$")
LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"


@dataclass
class Conf:
    """一份面的取字配置。"""

    face: str
    codepoints: list[int] = field(default_factory=list)
    # UKai donor 逐字绝对变换：码位 -> {"face": 面名, "scale": 等比系数, "dx": 水平平移, "dy": 纵向平移}
    params: dict[int, dict[str, float]] = field(default_factory=dict)
    # TW-Kai 基底字逐字调校：码位 -> {"scale": 等比系数, "dx": 水平平移, "dy": 纵向平移}
    base_tunes: dict[int, dict[str, float]] = field(default_factory=dict)
    source: Path | None = None


def parse_conf(text: str, face: str) -> Conf:
    """解析 conf 文本。`#` 起注释；不接受 key = value 头键。

    行首为来源选择器：
      `base  U+56FD scale=1.0  dx=0  dy=-17  # 国`  —— 保留 TW-Kai 原轮廓，逐字缩放/平移；
      `CN    U+53CA scale=0.95 dx=+9.6 dy=-138.8 # 及` —— 从 ukai.ttc 的 CN 面取轮廓。

    逐字参数（注释之前），均为绝对值：
      `scale=` 等比系数，直接乘到原轮廓，缺省 1.0；
      `dx=`    水平平移，缺省 0；
      `dy=`    纵向平移（字体坐标 y 向上），缺省 0。
    """
    codepoints: list[int] = []
    params: dict[int, dict[str, float]] = {}
    base_tunes: dict[int, dict[str, float]] = {}
    face_tokens = "/".join(UKAI_FACE_INDEX)
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        tokens = line.split()
        head = tokens[0].lower()
        if head == BASE_TOKEN:
            role, donor_face = "base", None
            tokens = tokens[1:]
        elif head.upper() in UKAI_FACE_INDEX:
            role, donor_face = "donor", head.upper()
            tokens = tokens[1:]
        else:
            raise ValueError(
                f"{face} 第 {lineno} 行：行首必须是 {BASE_TOKEN} 或 UKai 面名 "
                f"{face_tokens}，收到 {tokens[0]!r}"
            )
        role_params = base_tunes if role == "base" else params
        pending: int | None = None
        for token in tokens:
            kv = KEY_VALUE.match(token)
            if kv and kv.group(1).lower() in ("scale", "dx", "dy"):
                if pending is None:
                    raise ValueError(f"{face} 第 {lineno} 行：参数 {token} 未跟在码位之后")
                pkey = kv.group(1).lower()
                try:
                    pval = float(kv.group(2))
                except ValueError as exc:
                    raise ValueError(f"{face} 第 {lineno} 行：{token} 数值非法") from exc
                if pkey == "scale" and not pval > 0:
                    raise ValueError(f"{face} 第 {lineno} 行：scale 必须为正数，收到 {pval}")
                role_params.setdefault(pending, {})[pkey] = pval
                continue
            matched = U_PLUS.match(token)
            if matched:
                cp = int(matched.group(1), 16)
                if role == "donor":
                    codepoints.append(cp)
                    params.setdefault(cp, {})["face"] = donor_face
                pending = cp
                continue
            for ch in token:
                cp = ord(ch)
                if role == "donor":
                    codepoints.append(cp)
                    params.setdefault(cp, {})["face"] = donor_face
                pending = cp
    # 去重并保持书写顺序，便于产物可复现
    seen: set[int] = set()
    unique = [cp for cp in codepoints if cp not in seen and not seen.add(cp)]
    return Conf(face=face, codepoints=unique, params=params, base_tunes=base_tunes)


def load_conf(conf_dir: Path, face: str) -> Conf:
    path = conf_dir / f"cmap_{face}_from_UKai.conf"
    if not path.is_file():
        raise FileNotFoundError(f"缺少配置：{path}")
    conf = parse_conf(path.read_text(encoding="utf-8"), face)
    conf.source = path
    return conf


def glyph_signature(src, name: str) -> str | None:
    """简单字形的轮廓指纹，用于跨面去重；复合字形返回 None（不做去重）。"""
    import hashlib

    glyph = src["glyf"][name]
    if glyph.isComposite():
        return None
    glyph.expand(src["glyf"])
    glyph.recalcBounds(src["glyf"])
    return hashlib.sha1(glyph.compile(src["glyf"])).hexdigest()


def rename_glyphs(font, suffix: str, logger) -> dict[str, str]:
    """把 font 中非保留字形重命名为 `<原名>.<suffix>`。

    保留名（以 `.` 开头，如 `.notdef`）跳过不动，否则某些渲染引擎会硬编码找 `.notdef`。
    同步更新 glyphOrder、glyf、hmtx、vmtx、cmap 子表、post（format 2.0 的 glyphNameIndex 和 names）。
    返回 {原名: 新名} 映射表（保留名也映射到自己）。
    """
    rename_map: dict[str, str] = {}
    new_order: list[str] = []
    renamed_count = 0
    for name in font.getGlyphOrder():
        if name.startswith("."):
            rename_map[name] = name
            new_order.append(name)
        else:
            new_name = f"{name}.{suffix}"
            rename_map[name] = new_name
            new_order.append(new_name)
            renamed_count += 1

    # glyf（组件闭包里的引用也要换）
    new_glyf = {}
    for old, glyph in font["glyf"].glyphs.items():
        if glyph.isComposite():
            for component in glyph.components:
                component.glyphName = rename_map[component.glyphName]
        new_glyf[rename_map[old]] = glyph
    font["glyf"].glyphs = new_glyf

    # hmtx
    new_hmtx = {}
    for old, metric in font["hmtx"].metrics.items():
        new_hmtx[rename_map[old]] = metric
    font["hmtx"].metrics = new_hmtx

    # vmtx（可选，TW-Kai 有，UKai 也有）
    if "vmtx" in font:
        new_vmtx = {}
        for old, metric in font["vmtx"].metrics.items():
            new_vmtx[rename_map[old]] = metric
        font["vmtx"].metrics = new_vmtx

    # cmap 子表逐一替换值
    for sub in font["cmap"].tables:
        sub.cmap = {cp: rename_map[name] for cp, name in sub.cmap.items()}

    # post：fontTools encode_format_2_0 会**忽略** glyphNameIndex 和 names，
    # 它自己从 ttFont.getGlyphOrder() 读名，用 standardGlyphOrder + extraNames 重建。
    # 所以这里必须清掉 decode 时存的旧 extraNames / mapping，否则新旧混合会导致 index 溢出。
    if "post" in font:
        font["post"].extraNames = []
        font["post"].mapping = {}
        font["post"].glyphNameIndex = None
        font["post"].names = None
        font["post"].formatType = 2.0  # compile 时自动重建

    font.setGlyphOrder(new_order)
    logger.info("已改名 %d 字形（后缀 .%s），保留名 %d 个", renamed_count, suffix, len(new_order) - renamed_count)
    return rename_map


def import_glyph(src, name: str, pool, new_name: str, seen: dict[str, str],
                 scale: tuple[float, float] = (1.0, 1.0),
                 shift: tuple[float, float] = (0.0, 0.0),
                 suffix: str = "ukai") -> str:
    """把 src 中的字形（含组件闭包）复制进 pool，返回池内的新字形名。

    变换：先递归导入 sub glyph（它们各自也会被变换），再把复合字形展平成 simple，
    用仿射变换变换所有轮廓点。suffix 决定递归组件副本的命名后缀。

    坐标口径（必须与 tmp/arplkai/tune/normalize.py 完全一致，否则字形会漂移）：
      - 字面空间：1024 em（TW-Kai / ukai 的 head.unitsPerEm 都是 1024，无需再乘 em 比例）；
      - y 轴向上（fontTools glyf 原生方向），基线 y=0，横向原点 x=0（字形原点，不是左边界）；
      - 变换只有一条式子：p' = (x·sx + dx, y·sy + dy)，scale 绕 **字形原点** 缩放，
        再整体平移 dx/dy；不做「绕 bbox 中心缩放」「先平移后缩放」等其它合成顺序；
      - dx/dy 是"字面框中心对齐后"的绝对平移量，与 normalize.normalize()、
        normalize.apply_limits() 算出的 dx=B.cx−s·A.cx、dy=B.cy−s·A.cy 同一口径。
      conf 里的 scale/dx/dy 就是按这个顺序施加的绝对量，tune 与 build 共用同一套数值。
    """
    if name in seen:
        return seen[name]
    seen[name] = new_name
    glyph = copy.deepcopy(src["glyf"][name])

    # 递归导入 sub glyph（它们自己也会被 scale+shift 变换）
    if glyph.isComposite():
        for component in glyph.components:
            component.glyphName = import_glyph(
                src, component.glyphName, pool, f"{component.glyphName}.{suffix}", seen,
                scale, shift, suffix,
            )
        # 展平 composite，让 component 的轮廓变成 simple 的点
        glyph.expand(src["glyf"])

    # 对 simple glyph 做仿射变换：直接改轮廓点坐标
    if not glyph.isComposite():
        sx, sy = scale
        dx, dy = shift
        raw = None
        for attr in ("coordinates",):  # Glyph 对象的轮廓点容器
            coords = getattr(glyph, attr, None)
            if coords is None:
                continue
            if len(coords):
                raw = (min(c[0] for c in coords), min(c[1] for c in coords),
                       max(c[0] for c in coords), max(c[1] for c in coords))
            for i in range(len(coords)):
                # glyf 坐标与 hhea/hmtx 度量都是整型；先四舍五入，避免落盘时
                # hhea.recalc 把浮点 extent 打包进 int16 报错。
                coords[i] = (round(coords[i][0] * sx + dx), round(coords[i][1] * sy + dy))
        # 更新 bbox 缓存（xMin/xMax/yMin/yMax）
        if hasattr(glyph, "xMin") and len(glyph.coordinates) > 0:
            xs = [c[0] for c in glyph.coordinates]
            ys = [c[1] for c in glyph.coordinates]
            glyph.xMin, glyph.xMax = min(xs), max(xs)
            glyph.yMin, glyph.yMax = min(ys), max(ys)
            # 口径自检：bbox 必须等于 round((原始 bbox)·s + d)，与 tune/normalize 同一式子；
            # 逐点四舍五入最多带来 ±1 单位偏差，超出即说明变换顺序或原点口径被改坏。
            if raw is not None:
                expect = (round(raw[0] * sx + dx), round(raw[1] * sy + dy),
                          round(raw[2] * sx + dx), round(raw[3] * sy + dy))
                got = (glyph.xMin, glyph.yMin, glyph.xMax, glyph.yMax)
                if any(abs(g - e) > 1 for g, e in zip(got, expect)):
                    raise AssertionError(
                        f"{new_name} 坐标口径自检失败：bbox={got} 期望≈{expect}（p'=p·s+d）"
                    )

    pool["glyf"].glyphs[new_name] = glyph

    # hmtx: advanceWidth 保持 src 的（水平字距不变），但 LSB 跟着轮廓 xMin 变
    # LSB 是 origin(0) 到轮廓左边界 xMin 的距离；变换后 xMin' = xMin*sx + dx → LSB' = LSB*sx + dx
    if "hmtx" in src:
        adv, lsb = src["hmtx"].metrics[name]
        sx, _ = scale
        dx, _ = shift
        lsb = round(lsb * sx + dx)
        pool["hmtx"].metrics[new_name] = (adv, lsb)

    # vmtx 同理
    if "vmtx" in src and "vmtx" in pool and name in src["vmtx"].metrics:
        advv, tsb = src["vmtx"].metrics[name]
        pool["vmtx"].metrics[new_name] = (advv, tsb)  # 先不动垂直 advance

    order = pool.getGlyphOrder()
    order.append(new_name)
    pool.setGlyphOrder(order)
    return new_name


def transform_glyph_inplace(font, name: str,
                            scale: tuple[float, float] = (1.0, 1.0),
                            shift: tuple[float, float] = (0.0, 0.0)) -> None:
    """原地对 font 里已有的字形施加 `p' = p·s + d`，不复制字形。

    坐标口径与 import_glyph 完全一致：1024 em、y 向上、基线 y=0、横向原点 x=0 为字形原点、
    scale 绕字形原点、先缩放后平移一次合成；hmtx.LSB 随 xMin 同步换算。
    用于基底字（base 行）调校：TW-Kai 每个码位对应唯一字形（实测无共用），
    原地改点即可，省掉一份 `.twkai-tune` 副本——否则 URO 全表调校会把字形数顶破
    maxp 的 65535 上限。
    """
    glyf = font["glyf"]
    glyph = glyf[name]
    if glyph.isComposite():
        glyph.expand(glyf)
    sx, sy = scale
    dx, dy = shift
    coords = getattr(glyph, "coordinates", None)
    if coords is None or not len(coords):
        return
    raw = (min(c[0] for c in coords), min(c[1] for c in coords),
           max(c[0] for c in coords), max(c[1] for c in coords))
    for i in range(len(coords)):
        coords[i] = (round(coords[i][0] * sx + dx), round(coords[i][1] * sy + dy))
    xs = [c[0] for c in coords]
    ys = [c[1] for c in coords]
    glyph.xMin, glyph.xMax = min(xs), max(xs)
    glyph.yMin, glyph.yMax = min(ys), max(ys)
    expect = (round(raw[0] * sx + dx), round(raw[1] * sy + dy),
              round(raw[2] * sx + dx), round(raw[3] * sy + dy))
    got = (glyph.xMin, glyph.yMin, glyph.xMax, glyph.yMax)
    if any(abs(g - e) > 1 for g, e in zip(got, expect)):
        raise AssertionError(f"{name} 坐标口径自检失败：bbox={got} 期望≈{expect}（p'=p·s+d）")
    if "hmtx" in font and name in font["hmtx"].metrics:
        adv, lsb = font["hmtx"].metrics[name]
        font["hmtx"].metrics[name] = (adv, round(lsb * sx + dx))


def build_pool(tw_path: Path, ukai_path: Path, confs: list[Conf], logger):
    """构造池：TW-Kai 全量（加 .twkai 后缀）+ 各面 conf 指定的 UKai 字形（加 .ukai 后缀）。返回 (pool, overrides, stats)。"""
    from fontTools.ttLib import TTCollection, TTFont

    pool = TTFont(str(tw_path))
    rename_glyphs(pool, "twkai", logger)
    base_order = list(pool.getGlyphOrder())
    base_count = len(base_order)
    logger.info("池基底 TW-Kai（已加 .twkai 后缀）：%d 字形", base_count)

    collection = TTCollection(str(ukai_path), lazy=False)
    # 基底调校直接以池内已改名的 TW-Kai 字形为源，避免二次全量打开 TW 字体占用双倍内存
    base_src = pool
    base_cmap_src = pool.getBestCmap()
    overrides: dict[str, dict[int, str]] = {}
    stats = {"base_glyphs": base_count, "imported": [], "missing": [], "deduplicated": 0}
    by_signature: dict[str, str] = {}
    by_signature_params: dict[str, dict[str, float]] = {}
    base_by_signature: dict[str, str] = {}
    base_by_signature_params: dict[str, dict[str, float]] = {}
    reserved: set[str] = set(base_order)

    # 基底调校：直接在池内 TW-Kai 字形上原地变换（不复制），必要时才开干净副本。
    # 原因：每个 base 码位在 TW-Kai 里对应唯一字形，复制会让字形数越过 maxp 65535 上限。
    transformed: dict[str, dict[str, float]] = {}
    pristine: list = []

    def pristine_source():
        if not pristine:
            pristine.append(TTFont(str(tw_path), lazy=False))
        return pristine[0]

    for conf in confs:
        seen: dict[str, str] = {}
        table: dict[int, str] = {}
        donor_cache: dict[str, tuple[object, dict[int, str], str]] = {}

        def donor_for(face: str):
            if face not in donor_cache:
                face_index = UKAI_FACE_INDEX[face]
                donor = collection.fonts[face_index]
                name = donor["name"].getDebugName(1) or f"face{face_index}"
                donor_cache[face] = (donor, donor.getBestCmap(), name)
            return donor_cache[face]

        for codepoint in conf.codepoints:
            gp = conf.params.get(codepoint) or {}
            donor_face = str(gp.get("face") or "CN")
            donor, donor_cmap, donor_name = donor_for(donor_face)
            src_name = donor_cmap.get(codepoint)
            if src_name is None:
                logger.warning(
                    "%s：U+%04X 在 %s 中不存在，保留 TW-Kai 原字形",
                    conf.face,
                    codepoint,
                    donor_name,
                )
                stats["missing"].append({"face": conf.face, "codepoint": f"U+{codepoint:04X}"})
                continue

            # UKai 四面共用一份 glyf，同一字形会重复出现；按轮廓指纹复用池内副本
            glyph_k = float(gp.get("scale", 1.0))
            glyph_dx = float(gp.get("dx", 0.0))
            glyph_dy = float(gp.get("dy", 0.0))
            eff_scale = (glyph_k, glyph_k)
            eff_shift = (glyph_dx, glyph_dy)
            signature = glyph_signature(donor, src_name)
            params_key = {"scale": glyph_k, "dx": glyph_dx, "dy": glyph_dy}
            if signature is not None and signature in by_signature:
                new_name = by_signature[signature]
                prev = by_signature_params.get(signature)
                if prev != params_key:
                    logger.warning(
                        "%s：U+%04X 与已入池字形轮廓相同但逐字参数不同，沿用首份参数 %s",
                        conf.face, codepoint, prev,
                    )
                stats["deduplicated"] += 1
            else:
                base = f"{src_name}.ukai"
                new_name, suffix = base, 2
                while new_name in reserved:
                    new_name, suffix = f"{base}.{suffix}", suffix + 1
                reserved.add(new_name)
                import_glyph(donor, src_name, pool, new_name, seen,
                             scale=eff_scale, shift=eff_shift)
                if signature is not None:
                    by_signature[signature] = new_name
                    by_signature_params[signature] = params_key
            table[codepoint] = new_name
            stats["imported"].append(
                {
                    "face": conf.face,
                    "codepoint": f"U+{codepoint:04X}",
                    "donor_face": donor_name,
                    "from": src_name,
                    "to": new_name,
                }
            )

        # TW-Kai 基底字调校：保留原轮廓，按 base_tunes 复制一份缩放/平移副本入池
        base_seen: dict[str, str] = {}
        for codepoint, gp in conf.base_tunes.items():
            base_src_name = base_cmap_src.get(codepoint)
            if base_src_name is None:
                logger.warning(
                    "%s：基底调校 U+%04X 在 TW-Kai 中不存在，跳过",
                    conf.face, codepoint,
                )
                stats["missing"].append({"face": conf.face, "codepoint": f"U+{codepoint:04X}"})
                continue
            glyph_k = float(gp.get("scale", 1.0))
            glyph_dx = float(gp.get("dx", 0.0))
            glyph_dy = float(gp.get("dy", 0.0))
            eff_scale = (glyph_k, glyph_k)
            eff_shift = (glyph_dx, glyph_dy)
            base_params = {"scale": glyph_k, "dx": glyph_dx, "dy": glyph_dy}
            prev = transformed.get(base_src_name)
            if prev is None:
                # 首次用到该字形：原地变换，池里不留副本
                transform_glyph_inplace(pool, base_src_name, eff_scale, eff_shift)
                transformed[base_src_name] = base_params
                new_name = base_src_name
            elif prev == base_params:
                new_name = base_src_name
                stats["deduplicated"] += 1
            else:
                # 同一字形被另一个码位用不同参数调过：从干净源另开副本
                logger.warning(
                    "%s：基底调校 U+%04X 与已调过的字形 %s 参数不同，另开干净副本",
                    conf.face, codepoint, base_src_name,
                )
                srcf = pristine_source()
                src_name = srcf.getBestCmap().get(codepoint)
                if src_name is None:
                    logger.warning("%s：基底调校 U+%04X 在干净源里不存在，跳过", conf.face, codepoint)
                    stats["missing"].append({"face": conf.face, "codepoint": f"U+{codepoint:04X}"})
                    continue
                base = f"{base_src_name}.twkai-tune"
                new_name, suffix = base, 2
                while new_name in reserved:
                    new_name, suffix = f"{base}.{suffix}", suffix + 1
                reserved.add(new_name)
                import_glyph(srcf, src_name, pool, new_name, base_seen,
                             scale=eff_scale, shift=eff_shift, suffix="twkai-tune")
            table[codepoint] = new_name
            stats["imported"].append(
                {
                    "face": conf.face,
                    "codepoint": f"U+{codepoint:04X}",
                    "donor_face": "TW-Kai(base-tune)",
                    "from": base_src_name,
                    "to": new_name,
                }
            )

        overrides[conf.face] = table
        logger.info(
            "%s：从 %s 取 %d 个字形（配置 %d 个码位）",
            conf.face,
            donor_name,
            len(table),
            len(conf.codepoints),
        )

    stats["pool_glyphs"] = len(pool.getGlyphOrder())
    pool["maxp"].numGlyphs = stats["pool_glyphs"]
    return pool, overrides, stats


def _align_metrics(pool, baseline_path: Path, logger) -> None:
    """把 pool 的 hhea / OS/2 / head 水平+垂直度量覆盖为 baseline (TW-Kai) 的值。

    只动排版相关的度量字段，不碰 checkSum / modified 等自动生成的。
    """
    bs = TTFont(str(baseline_path), lazy=False)

    changed: list[str] = []

    # --- hhea ---
    hhea_src, hhea_dst = bs["hhea"], pool["hhea"]
    for attr in ("ascent", "descent", "lineGap", "advanceWidthMax", "minLSB", "minRSB",
                 "xMaxExtent", "caretOffset", "caretSlopeRise", "caretSlopeRun",
                 "metricDataFormat"):
        if getattr(hhea_dst, attr, None) != getattr(hhea_src, attr, None):
            setattr(hhea_dst, attr, getattr(hhea_src, attr))
            changed.append(f"hhea.{attr}")

    # --- vhea（TW-Kai 有，pool 也有）---
    if "vhea" in bs and "vhea" in pool:
        vh_src, vh_dst = bs["vhea"], pool["vhea"]
        for attr in ("ascent", "descent", "lineGap", "advanceHeightMax", "minTopSideBearing",
                     "minBottomSideBearing", "yMaxExtent", "caretOffset",
                     "caretSlopeRise", "caretSlopeRun", "metricDataFormat"):
            if getattr(vh_dst, attr, None) != getattr(vh_src, attr, None):
                setattr(vh_dst, attr, getattr(vh_src, attr))
                changed.append(f"vhea.{attr}")

    # --- OS/2 ---
    os_src, os_dst = bs["OS/2"], pool["OS/2"]
    for attr in ("sTypoAscender", "sTypoDescender", "sTypoLineGap",
                 "usWinAscent", "usWinDescent",
                 "sxHeight", "sCapHeight", "sLowerOpticalPointSize",
                 "sUpperOpticalPointSize"):
        if getattr(os_dst, attr, None) != getattr(os_src, attr, None):
            setattr(os_dst, attr, getattr(os_src, attr))
            changed.append(f"OS/2.{attr}")

    # --- head ---
    hd_src, hd_dst = bs["head"], pool["head"]
    for attr in ("unitsPerEm", "xMin", "xMax", "yMin", "yMax"):
        if attr == "unitsPerEm":
            continue  # 这个不能改
        if getattr(hd_dst, attr, None) != getattr(hd_src, attr, None):
            setattr(hd_dst, attr, getattr(hd_src, attr))
            changed.append(f"head.{attr}")

    bs.close()

    if changed:
        logger.info("外框已对齐（从 TW-Kai 复制 %d 项）：%s", len(changed), ", ".join(changed))
    else:
        logger.info("外框度量与 TW-Kai 一致，无需对齐")


def _ink_extents(pool) -> tuple[int, int]:
    """全池 ink 的上下界（所有有轮廓字形，base 与 donor 一视同仁）。"""
    glyf = pool["glyf"]
    top = bot = None
    for name in pool.getGlyphOrder():
        if name not in glyf.glyphs:
            continue
        g = glyf[name]
        if g.numberOfContours == 0:
            continue
        top = g.yMax if top is None else max(top, g.yMax)
        bot = g.yMin if bot is None else min(bot, g.yMin)
    return (top or 0), (bot or 0)


def _cover_ink(pool, ink_top: int, ink_bot: int, logger) -> None:
    """把裁剪范围扩到覆盖全池 ink：OS/2.usWinAscent/usWinDescent 与 head.bbox。

    hhea / sTypo 不动——行距沿用 TW-Kai；usWin 与 head 的语义就是"裁剪边界"，
    必须包住所有字形 ink，否则 Windows GDI 会截断超出部分。
    """
    changed: list[str] = []
    os2 = pool["OS/2"]
    if os2.usWinAscent < ink_top:
        os2.usWinAscent = ink_top
        changed.append(f"usWinAscent→{ink_top}")
    if os2.usWinDescent < -ink_bot:
        os2.usWinDescent = -ink_bot
        changed.append(f"usWinDescent→{-ink_bot}")
    head = pool["head"]
    if head.yMax < ink_top:
        head.yMax = ink_top
        changed.append(f"head.yMax→{ink_top}")
    if head.yMin > ink_bot:
        head.yMin = ink_bot
        changed.append(f"head.yMin→{ink_bot}")

    if changed:
        logger.info("裁剪范围已扩到覆盖全池 ink：%s", ", ".join(changed))
    else:
        logger.info("裁剪范围已覆盖全池 ink，无需扩展")


def build_cmap(mapping: dict[int, str]):
    """只生成格式 4（BMP）与格式 12（存在平面 1 以上码位时）的子表。"""
    from fontTools.ttLib import newTable
    from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

    cmap = newTable("cmap")
    cmap.tableVersion = 0
    bmp = {cp: name for cp, name in mapping.items() if 0 <= cp <= 0xFFFF}
    full = mapping

    def subtable(format_: int, platform_id: int, encoding_id: int, table: dict):
        sub = CmapSubtable.newSubtable(format_)
        sub.platformID = platform_id
        sub.platEncID = encoding_id
        sub.language = 0
        sub.cmap = dict(table)
        return sub

    tables = [
        subtable(4, 0, 3, bmp),
        subtable(4, 3, 1, bmp),
    ]
    if any(cp > 0xFFFF for cp in full):
        tables += [
            subtable(12, 0, 4, full),
            subtable(12, 3, 10, full),
        ]
    cmap.tables = tables
    return cmap


def set_names(font, family: str, style: str) -> None:
    name_table = font["name"]
    full = f"{family} {style}"
    postscript = f"{family.replace(' ', '')}-{style.replace(' ', '')}"
    values = {
        1: family,
        2: style,
        3: f"{full};FulinArplKai",
        4: full,
        6: postscript,
        16: TYPOGRAPHIC_FAMILY,
        17: family[len(FAMILY_PREFIX) :].strip() or style,
    }
    for record in list(name_table.names):
        if record.nameID in values:
            name_table.names.remove(record)
    for name_id, value in values.items():
        name_table.setName(value, name_id, 3, 1, 0x409)
        name_table.setName(value, name_id, 1, 0, 0)


def make_face(pool_path: Path, face: str, overrides: dict[int, str], logger):
    from fontTools.ttLib import TTFont

    font = TTFont(str(pool_path), lazy=False)
    mapping = dict(font.getBestCmap())
    for codepoint, glyph_name in overrides.items():
        mapping[codepoint] = glyph_name
    font["cmap"] = build_cmap(mapping)
    set_names(font, f"{FAMILY_PREFIX} {face}", "Regular")
    logger.info("%s：cmap %d 码位，覆盖 %d 个", face, len(mapping), len(overrides))
    return font


def build_ext_face(extb_path: Path, extg_path: Path, logger):
    """构建 Ext 独立面：TW-Kai-Ext-B.ttf（.tkextb 后缀）+ TW-Kai-Ext-G.ttf（.tkextg 后缀）合并。

    Ext-B 做基底（完整 glyf + cmap），Ext-G 的 glyf/hmtx/vmtx 全部追加（名字已带后缀不会冲突），
    cmap 只加 Ext-G 里 plane>0 的条目（Ext-G 的 BMP 部分已被 Ext-B 覆盖且字形名不同）。
    总字形 ~51K，远低于 uint16 上限 65,535。
    """
    extb = TTFont(str(extb_path), lazy=False)
    extg = TTFont(str(extg_path), lazy=False)

    rename_glyphs(extb, EXT_SUFFIX_B, logger)
    rename_glyphs(extg, EXT_SUFFIX_G, logger)

    # 1. 合并 glyf：Ext-G 的字形全部追加（后缀已改，名字不会和 Ext-B 冲突）
    for name, glyph in extg["glyf"].glyphs.items():
        extb["glyf"].glyphs[name] = copy.deepcopy(glyph)

    # 2. 合并 hmtx / vmtx
    for name, metric in extg["hmtx"].metrics.items():
        extb["hmtx"].metrics[name] = metric
    if "vmtx" in extb and "vmtx" in extg:
        for name, metric in extg["vmtx"].metrics.items():
            extb["vmtx"].metrics[name] = metric

    # 3. 合并 glyphOrder（Ext-B 原有顺序 + Ext-G 追加，去重）
    extb_order = list(extb.getGlyphOrder())
    extg_order = list(extg.getGlyphOrder())
    combined_order = extb_order + [g for g in extg_order if g not in set(extb_order)]
    extb.setGlyphOrder(combined_order)

    # 4. 合并 cmap：Ext-B 全量 + Ext-G 的 plane>0 码位
    merged_map = dict(extb.getBestCmap())
    extg_cmap = extg.getBestCmap()
    added_bmp = 0
    added_nonbmp = 0
    for cp, nm in extg_cmap.items():
        if cp > 0xFFFF:
            merged_map[cp] = nm
            added_nonbmp += 1
        elif cp not in merged_map:
            # BMP 里 Ext-G 独有（实际应该没有，但保险起见）
            merged_map[cp] = nm
            added_bmp += 1

    extb["cmap"] = build_cmap(merged_map)
    extb["maxp"].numGlyphs = len(combined_order)

    # 5. 命名
    set_names(extb, f"{FAMILY_PREFIX} {EXT_FACE_NAME}", "Regular")

    logger.info(
        "Ext 面：Ext-B (%d) + Ext-G (%d) → glyf %d 字形，cmap %d 码位（追加 plane>0: %d）",
        len(extb_order), len(extg_order),
        len(combined_order), len(merged_map), added_nonbmp,
    )

    extg.close()
    return extb


def save_ttc(fonts, output: Path) -> None:
    from fontTools.ttLib import TTCollection

    collection = TTCollection()
    collection.fonts = fonts
    output.parent.mkdir(parents=True, exist_ok=True)
    collection.save(str(output), shareTables=True)


def verify(output: Path, tw_path: Path, faces: dict[str, dict[int, str]], logger) -> dict:
    """读回产物，逐面核对名称、cmap 子表格式与覆盖码位指向。"""
    from fontTools.ttLib import TTCollection, TTFont

    report = {"path": str(output), "size": output.stat().st_size, "faces": []}
    base_font = TTFont(str(tw_path), lazy=True)
    src_cmap = base_font.getBestCmap()
    # 基底原名到 pool 名字的映射（非保留名加 .twkai 后缀，保留名保持不变）
    src_name_map = {
        name: name if name.startswith(".") else f"{name}.twkai"
        for name in base_font.getGlyphOrder()
    }
    collection = TTCollection(str(output), lazy=False)
    for index, font in enumerate(collection.fonts):
        name = font["name"].getDebugName(1)
        face_key = name.split()[-1]  # "FulinArplKai SC-CN" → "SC-CN", "FulinArplKai Ext" → "Ext"
        is_ext = (face_key == EXT_FACE_NAME)
        subtable_info = [
            {
                "platform": sub.platformID,
                "encoding": sub.platEncID,
                "format": sub.format,
                "entries": len(sub.cmap),
            }
            for sub in font["cmap"].tables
        ]
        formats = {item["format"] for item in subtable_info}
        best = font.getBestCmap()
        # 面里是否有非 BMP 码位 → 需要 fmt12
        has_nonbmp = any(cp > 0xFFFF for cp in best)

        if is_ext:
            # Ext 面：基底不是 TW-Kai，不做 src_cmap 对比
            num_glyphs = font["maxp"].numGlyphs
            num_glyphs_ok = 10000 < num_glyphs < 65535
            formats_ok = formats <= {4, 12} and 4 in formats and (12 in formats if has_nonbmp else True)
            entry = {
                "index": index,
                "family": name,
                "postscript": font["name"].getDebugName(6),
                "glyphs": num_glyphs,
                "cmap_entries": len(best),
                "subtables": subtable_info,
                "formats_ok": formats_ok,
                "num_glyphs_ok": num_glyphs_ok,
                "is_ext_face": True,
                "checks_ok": formats_ok and num_glyphs_ok,
            }
        else:
            overrides = []
            for codepoint, glyph_name in faces.get(face_key, {}).items():
                actual = best.get(codepoint)
                original_name = src_cmap.get(codepoint)
                differs = None
                if actual and original_name:
                    differs = glyph_signature(font, actual) != glyph_signature(base_font, original_name)
                overrides.append(
                    {
                        "codepoint": f"U+{codepoint:04X}",
                        "glyph": actual,
                        "expected": glyph_name,
                        "base_glyph": src_name_map.get(original_name, original_name),
                        "differs_from_base": differs,
                        "ok": actual == glyph_name,
                    }
                )
            diff = sum(
                1
                for cp, glyph in best.items()
                if cp not in faces.get(face_key, {})
                and src_name_map.get(src_cmap.get(cp)) != glyph
            )
            entry = {
                "index": index,
                "family": name,
                "postscript": font["name"].getDebugName(6),
                "glyphs": font["maxp"].numGlyphs,
                "cmap_entries": len(best),
                "subtables": subtable_info,
                "formats_ok": formats <= {4, 12} and 4 in formats and (12 in formats if has_nonbmp else True),
                "overrides": overrides,
                "untouched_codepoints_changed": diff,
                "is_ext_face": False,
                "checks_ok": bool(
                    formats <= {4, 12}
                    and 4 in formats
                    and diff == 0
                    and all(item["ok"] for item in overrides)
                ),
            }
        report["faces"].append(entry)
        logger.info(
            "面 %d %s：%d 字形 / %d 码位 / 子表 %s / 校验 %s",
            index,
            name,
            entry["glyphs"],
            entry["cmap_entries"],
            ",".join(f"{i['platform']}-{i['encoding']}f{i['format']}" for i in subtable_info),
            "通过" if entry["checks_ok"] else "失败",
        )
    collection.close()
    base_font.close()
    return report


def configure_logging(verbose: bool, log_file: Path | None) -> logging.Logger:
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format=LOG_FORMAT,
        handlers=handlers,
        force=True,
    )
    return logging.getLogger("FulinArplKai")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--tw-kai", type=Path, default=DEFAULT_TW_KAI, help="TW-Kai.ttf")
    parser.add_argument("--ukai", type=Path, default=DEFAULT_UKAI, help="ukai.ttc")
    parser.add_argument("--ext-b", type=Path, default=DEFAULT_EXT_B, help="TW-Kai-Ext-B.ttf")
    parser.add_argument("--ext-g", type=Path, default=DEFAULT_EXT_G, help="TW-Kai-Ext-G.ttf")
    parser.add_argument(
        "--no-ext", action="store_true", help="跳过 Ext 独立面（只构建 3 个混合面）"
    )
    parser.add_argument(
        "--conf-dir", type=Path, default=DEFAULT_CONF_DIR, help="cmap_*.conf 所在目录"
    )
    parser.add_argument(
        "--faces", default=",".join(FACES), help=f"参与构建的面，逗号分隔（默认 {','.join(FACES)}）"
    )
    parser.add_argument("--output-dir", type=Path, default=Path("tmp/arplkai/dist"))
    parser.add_argument(
        "--work-dir", type=Path, default=None, help="中间产物目录（默认 <output-dir>/work）"
    )
    parser.add_argument("--log-file", type=Path)
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logger = configure_logging(args.verbose, args.log_file)
    started = time.perf_counter()

    for label, path in (("TW-Kai", args.tw_kai), ("ukai.ttc", args.ukai)):
        if not path.is_file():
            raise FileNotFoundError(f"{label} 不存在：{path}")

    if not args.no_ext:
        for label, path in (("TW-Kai-Ext-B", args.ext_b), ("TW-Kai-Ext-G", args.ext_g)):
            if not path.is_file():
                raise FileNotFoundError(f"{label} 不存在：{path}")

    faces = [item.strip() for item in args.faces.split(",") if item.strip()]
    unknown = [face for face in faces if face not in FACES]
    if unknown:
        raise ValueError(f"未知面：{unknown}；可选 {FACES}")

    confs = [load_conf(args.conf_dir.resolve(), face) for face in faces]
    for conf in confs:
        logger.info("配置 %s：%d 个 donor 码位、%d 个基底调校码位",
                    conf.source.name, len(conf.codepoints), len(conf.base_tunes))

    work_dir = args.work_dir or (args.output_dir / "work")
    work_dir.mkdir(parents=True, exist_ok=True)

    pool, overrides, stats = build_pool(
        args.tw_kai.resolve(), args.ukai.resolve(), confs, logger
    )

    # ====== 垂直度量：统一口径（全池 ink 为准，不再拿单一来源字体的 hhea 当尺） ======
    # 判据只有一条：成品声明的垂直度量必须覆盖全池所有字形的 ink；
    # 因此 base 字与 donor 字用同一把尺，只有 ink 超出 em 方框才算真异常。
    # 行距仍沿用 TW-Kai 的 hhea / sTypo；裁剪范围（usWin / head.bbox）扩到覆盖 ink。
    baseline = TTFont(str(args.tw_kai), lazy=False)
    bx_ascent = baseline["hhea"].ascent
    bx_descent = baseline["hhea"].descent
    baseline.close()
    logger.info("行距基准：TW-Kai hhea ascent=%d descent=%d (高 %d)",
                bx_ascent, bx_descent, bx_ascent - bx_descent)

    ink_top, ink_bot = _ink_extents(pool)
    em = pool["head"].unitsPerEm
    donor_names = [g for g in pool.getGlyphOrder() if g.endswith("ukai") or "twkai-tune" in g]
    logger.info("全池 ink：yMax=%d yMin=%d（em=%d，字面高 %d）",
                ink_top, ink_bot, em, ink_top - ink_bot)
    if ink_top > bx_ascent or ink_bot < bx_descent:
        logger.info("  超出 TW-Kai 行距框属正常差异：上方 %d、下方 %d（由 usWin / head 覆盖，行距不变）",
                    max(0, ink_top - bx_ascent), max(0, bx_descent - ink_bot))

    oversized = []
    for name in donor_names:
        if name not in pool["glyf"].glyphs:
            continue
        g = pool["glyf"][name]
        if g.yMax > em or g.yMin < -em:
            oversized.append((name, g.yMin, g.yMax))
    if oversized:
        logger.warning("⚠ 有 %d 个 donor 字形 ink 超出 em 方框（±%d），属真实异常：",
                       len(oversized), em)
        for name, yMin, yMax in oversized[:10]:
            logger.warning("  %s: yMin=%d yMax=%d", name, yMin, yMax)
        if len(oversized) > 10:
            logger.warning("  ... 还有 %d 个省略", len(oversized) - 10)
    else:
        logger.info("donor %d 字形 ink 均在 em 方框内", len(donor_names))

    # 度量对齐（总是执行）：行距取 TW-Kai，裁剪范围再扩到覆盖全池 ink
    _align_metrics(pool, args.tw_kai, logger)
    _cover_ink(pool, ink_top, ink_bot, logger)

    pool_path = work_dir / "FulinArplKai-pool.ttf"
    pool.save(str(pool_path))
    logger.info("池落盘：%s（%d 字形，%.1f MB）", pool_path, stats["pool_glyphs"], pool_path.stat().st_size / 1e6)

    fonts = [make_face(pool_path, face, overrides[face], logger) for face in faces]

    if not args.no_ext:
        ext_face = build_ext_face(args.ext_b.resolve(), args.ext_g.resolve(), logger)
        fonts.append(ext_face)
    else:
        logger.info("--no-ext：跳过 Ext 独立面，仅构建 %d 个混合面", len(fonts))

    output = args.output_dir.resolve() / "FulinArplKai.ttc"
    save_ttc(fonts, output)
    logger.info("TTC 落盘：%s（%.1f MB）", output, output.stat().st_size / 1e6)

    report = verify(output, args.tw_kai.resolve(), overrides, logger)
    report_path = work_dir / "verify-report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info("校验报告：%s", report_path)

    ok = all(face["checks_ok"] for face in report["faces"])
    logger.info("完成（%.1f 秒）：%s", time.perf_counter() - started, "全部通过" if ok else "存在失败项")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())