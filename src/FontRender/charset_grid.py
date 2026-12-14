#!/usr/bin/env python3
"""把一套编码集（或一批码位）排成网格图，逐格标出目标字体是否覆盖。

适合看「某个标准还差哪些字」「同族序列是否连续」：已覆盖的字用目标字体绘制，
缺的字用参照字体绘制并加红框（红框是缺口，字形只是参照形态）。

用法（按编码集取整区）：
    python src/FontRender/charset_grid.py \
        --font dist/FulinSemiFang-Regular.ttf \
        --set GB2312 --zones 1,2,8 \
        --ref ref.ttf \
        -o tmp/gb2312-zones.png

用法（只给一段码位，按 Unicode 区块分组）：
    python src/FontRender/charset_grid.py \
        --font dist/FulinSemiFang-Regular.ttf \
        --range 2500-257F --group-by block \
        -o tmp/symtab-grid.png

用法（逐字状态导出 CSV，不画图）：
    python src/FontRender/charset_grid.py \
        --font dist/FulinSemiFang-Regular.ttf \
        --set GB2312 --csv tmp/gb2312-status.csv

格子标签的构成是「码位 + 区内位置」；按区块分组时位置列换成区块内序号。
"""

from __future__ import annotations

import argparse
import csv
import io
import sys
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTCollection, TTFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ToolAnalyze"))

INK = (17, 17, 17)
MISS = (196, 60, 60)
GRID = (228, 228, 228)
GREY = (110, 110, 110)


# ---------------------------------------------------------------- 码位来源


def _core():
    """拿 ToolAnalyze 的编码集表；失败时给出明确提示。"""
    try:
        import coverage_core  # noqa: F401
    except ImportError as exc:  # pragma: no cover - 依赖缺失时的兜底
        raise SystemExit(f"找不到 coverage_core：{exc}") from exc
    return coverage_core


def parse_cp(token: str) -> int:
    t = token.strip()
    if t.lower().startswith("u+"):
        t = t[2:]
    elif t.lower().startswith("0x"):
        t = t[2:]
    return int(t, 16)


def charset_from_args(args) -> list[int]:
    if args.text_file:
        text = Path(args.text_file).read_text(encoding=args.encoding)
        return sorted({ord(ch) for ch in text if not ch.isspace()})
    if args.text:
        return sorted({ord(ch) for ch in args.text if not ch.isspace()})
    if args.codepoints:
        return sorted({parse_cp(t) for t in args.codepoints})
    if args.range:
        lo, hi = (parse_cp(t) for t in args.range.split("-", 1))
        if hi < lo:
            raise SystemExit(f"码位范围反向：{args.range}")
        return list(range(lo, hi + 1))
    if args.set:
        core = _core()
        key = args.set
        if key not in core.ENCODING_BY_KEY:
            hits = [s.key for s in core.ENCODINGS
                    if key.lower() in s.key.lower() or key.lower() in s.name.lower()]
            if not hits:
                raise SystemExit(f"未知编码集：{key}（用 --list-sets 查看）")
            key = hits[0]
        return list(core.charset_for(core.ENCODING_BY_KEY[key]))
    raise SystemExit("需要 --set / --range / --codepoints / --text / --text-file 之一")


def zone_of(cp: int, specs) -> tuple[int | None, int | None]:
    """按编码集双字节结构反推 (区号, 位号)；单字节或多字节返回 (None, None)。"""
    for codec in specs:
        try:
            raw = chr(cp).encode(codec)
        except (UnicodeEncodeError, ValueError):
            continue
        if len(raw) == 2:
            return raw[0] - 0xA0, raw[1] - 0xA0
    return None, None


# ---------------------------------------------------------------- 字体


def codepoints_of(font_path: Path, face) -> set[int]:
    """读字体所有 cmap 子表的码位并集，支持 .ttc 选面。"""
    if font_path.suffix.lower() == ".ttc":
        col = TTCollection(str(font_path), lazy=False)
        font = col.fonts[0] if face is None else (
            col.fonts[face] if isinstance(face, int)
            else next((f for f in col.fonts
                       if (face.lower() in (f["name"].getDebugName(1) or "").lower())), col.fonts[0]))
    else:
        font = TTFont(str(font_path), lazy=True)
    codes: set[int] = set()
    for table in font["cmap"].tables:
        codes.update(table.cmap.keys())
    return codes


def open_imagefont(font_path: Path, face, size: int) -> ImageFont.FreeTypeFont:
    """交 FreeType 打开；.ttc 先按面另存到内存。"""
    if font_path.suffix.lower() == ".ttc":
        col = TTCollection(str(font_path), lazy=False)
        if face is None:
            face = 0
        f = col.fonts[face] if isinstance(face, int) else next(
            (ff for ff in col.fonts
             if face.lower() in (ff["name"].getDebugName(1) or "").lower()), col.fonts[0])
        buf = io.BytesIO()
        f.save(buf)
        buf.seek(0)
        return ImageFont.truetype(buf, size)
    return ImageFont.truetype(str(font_path), size)


def label_font(size: int, explicit: str | None) -> ImageFont.FreeTypeFont:
    """标签用字体：显式指定优先，否则找一份系统里的无衬线。"""
    candidates = [
        explicit,
        r"C:\Windows\Fonts\msyh.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]
    for path in candidates:
        if path and Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


# ---------------------------------------------------------------- 分组


def group_items(items, mode: str, specs):
    """把码位切成分组：zone 按编码集区号，block 按 Unicode 区块，none 单组。"""
    if mode == "none":
        return [("全部", sorted(items))]
    if mode == "block":
        core = _core()
        buckets: dict[str, list[int]] = {}
        for cp in sorted(items):
            block = core.block_of(cp)
            key = block.name if block is not None else "Outside"
            buckets.setdefault(key, []).append(cp)
        return sorted(buckets.items(), key=lambda kv: kv[1][0])
    buckets: dict[int, list[tuple[int, int]]] = {}
    for cp in items:
        z, pos = zone_of(cp, specs)
        z = z if z is not None else 0
        buckets.setdefault(z, []).append((pos if pos is not None else cp, cp))
    out = []
    for z, pairs in sorted(buckets.items()):
        pairs.sort()
        out.append((f"第 {z} 区" if z else "无区位", [cp for _, cp in pairs]))
    return out


# ---------------------------------------------------------------- 绘制


def draw_grid(rows, font_path, ref_path, args, out_path: Path) -> None:
    f_glyph = open_imagefont(font_path, args.face, args.glyph_size)
    f_ref = open_imagefont(ref_path, args.ref_face, args.glyph_size) if ref_path else None
    f_lab = label_font(args.label_size, args.label_font)
    f_head = label_font(args.head_size, args.label_font)

    cols = args.columns
    cw, ch = args.cell_width, args.cell_height
    pad = args.padding
    total_w = pad * 2 + cols * cw
    total_h = pad + sum(args.head_height + len(items) // cols * ch
                        + (ch if len(items) % cols else 0) + 26
                        for _, items, _ in rows)
    img = Image.new("RGB", (total_w, total_h), "white")
    d = ImageDraw.Draw(img)

    y = pad
    for title, items, extra in rows:
        head = f"{title}　{len(items)} 字"
        if extra:
            head += f"，缺 {extra}"
        d.text((pad, y + 10), head, font=f_head, fill=INK)
        y += args.head_height
        for idx, (cp, covered) in enumerate(items):
            r, c = divmod(idx, cols)
            x0, y0 = pad + c * cw, y + r * ch
            d.rectangle([x0, y0, x0 + cw - 1, y0 + ch - 1], outline=GRID)
            if not covered:
                d.rectangle([x0 + 2, y0 + 2, x0 + cw - 3, y0 + ch - 3], outline=MISS, width=2)
            ch_text = chr(cp)
            use_ref = (not covered) and f_ref is not None
            font = f_ref if use_ref else f_glyph
            color = MISS if not covered else INK
            try:
                l, t, rr, b = font.getbbox(ch_text)
                gw = rr - l
                d.text((x0 + (cw - gw) / 2 - l, y0 + ch * 0.46 - (t + b) / 2),
                       ch_text, font=font, fill=color)
            except Exception:
                pass
            label = f"{cp:04X}  {items_label(idx, cp, args, title)}"
            tw = d.textlength(label, font=f_lab)
            d.text((x0 + (cw - tw) / 2, y0 + ch - 34), label, font=f_lab,
                   fill=GREY if covered else MISS)
        y += len(items) // cols * ch + (ch if len(items) % cols else 0) + 26

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    print(f"已写出 {out_path}（{img.width}×{img.height}）")


def items_label(idx: int, cp: int, args, title: str) -> str:
    """格子第二行：区位分组给区/位，区块分组给区块内序号。"""
    if args.set and args.group_by == "zone":
        core = _core()
        codec = core.ENCODING_BY_KEY[args.set].codec if args.set in core.ENCODING_BY_KEY else None
        z, pos = zone_of(cp, [codec] if codec else [])
        if z is not None:
            return f"{z:02d}{pos:02d}"
    return f"{idx + 1:03d}"


def _fit(d: ImageDraw.ImageDraw, text: str, font, max_w: float) -> str:
    """把文本截到指定宽度内，尾部用省略号。"""
    if d.textlength(text, font=font) <= max_w:
        return text
    while text and d.textlength(text + "…", font=font) > max_w:
        text = text[:-1]
    return text + "…"


def draw_compare(codes, fonts, args, out_path: Path) -> None:
    """多字体横向对照：一行一个码位，一列一个字体，缺的格子画红杠。

    ``args.bands`` 把清单折成几栏并排，避免长清单拉出一条过高的图。
    """
    labels = [label for label, _p, _f, _s in fonts]
    pens = [open_imagefont(p, _coerce_face(f), args.glyph_size) for _l, p, f, _s in fonts]
    f_lab = label_font(args.label_size, args.label_font)
    f_head = label_font(args.head_size, args.label_font)

    name_w = args.name_width
    col_w, row_h = args.cell_width, args.cell_height
    pad, gap = args.padding, 36
    band_w = name_w + col_w * len(fonts)
    bands = max(1, args.bands)
    per_band = -(-len(codes) // bands)
    width = pad * 2 + bands * band_w + (bands - 1) * gap
    height = pad + args.head_height + args.head_height + per_band * row_h + 20
    img = Image.new("RGB", (width, height), "white")
    d = ImageDraw.Draw(img)

    d.text((pad, pad + 8), args.title or "码位覆盖对照", font=f_head, fill=INK)
    legend = "　".join(f"{i + 1}. {label}" for i, label in enumerate(labels))
    d.text((pad, pad + args.head_height + 4), _fit(d, legend, f_lab, width - pad * 2),
           font=f_lab, fill=GREY)

    for band in range(bands):
        chunk = codes[band * per_band:(band + 1) * per_band]
        if not chunk:
            break
        bx = pad + band * (band_w + gap)
        y = pad + args.head_height * 2
        for i in range(len(fonts)):
            num = str(i + 1)
            nw = d.textlength(num, font=f_lab)
            d.text((bx + name_w + i * col_w + (col_w - nw) / 2, y + 6), num, font=f_lab, fill=GREY)
        y += args.head_height
        for cp in chunk:
            hits = [cp in f[3] for f in fonts]
            if not all(hits):
                fill = (255, 250, 235) if any(hits) else (255, 240, 240)
                d.rectangle([bx, y, bx + band_w - 1, y + row_h - 1], fill=fill)
            short = unicodedata.name(chr(cp), "UNASSIGNED").replace("COMBINING ", "")
            label = _fit(d, f"U+{cp:04X}  {short}", f_lab, name_w - 12)
            d.text((bx + 4, y + row_h / 2 - args.label_size * 0.7), label, font=f_lab, fill=INK)
            for i, (present, pen) in enumerate(zip(hits, pens)):
                x0 = bx + name_w + i * col_w
                d.rectangle([x0, y, x0 + col_w - 1, y + row_h - 1], outline=GRID)
                if not present:
                    d.line([(x0 + col_w * 0.3, y + row_h * 0.3),
                            (x0 + col_w * 0.7, y + row_h * 0.7)], fill=MISS, width=3)
                    d.line([(x0 + col_w * 0.7, y + row_h * 0.3),
                            (x0 + col_w * 0.3, y + row_h * 0.7)], fill=MISS, width=3)
                    continue
                glyph = chr(cp)
                try:
                    l, t, r, b = pen.getbbox(glyph)
                    gw = r - l
                    d.text((x0 + (col_w - gw) / 2 - l, y + row_h * 0.5 - (t + b) / 2),
                           glyph, font=pen, fill=INK)
                except Exception:
                    pass
            y += row_h

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    print(f"已写出 {out_path}（{img.width}×{img.height}）")


# ---------------------------------------------------------------- 入口


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--font", type=Path, default=None, help="被检查覆盖情况的目标字体")
    p.add_argument("--face", default=None, help="目标字体是 .ttc 时选面（名或索引）")
    p.add_argument("--ref", type=Path, default=None, help="绘制缺字用的参照字体")
    p.add_argument("--ref-face", default=None, help="参照字体的 TTC 面")
    p.add_argument("--set", default=None, help="编码集键，如 GB2312 / GBK / KSX1001")
    p.add_argument("--range", default=None, help="码位范围，如 2500-257F")
    p.add_argument("--codepoints", nargs="+", default=None, help="码位列表，如 U+3005 U+216A")
    p.add_argument("--text", default=None, help="直接给一段字符")
    p.add_argument("--text-file", type=Path, default=None, help="从文件读字符")
    p.add_argument("--encoding", default="utf-8", help="--text-file 的编码，默认 utf-8")
    p.add_argument("--zones", default=None, help="只保留这些区号，逗号分隔，如 1,2,8")
    p.add_argument("--group-by", choices=("zone", "block", "none"), default="zone")
    p.add_argument("--columns", type=int, default=12, help="每行格数，默认 12")
    p.add_argument("--glyph-size", type=int, default=72, help="字形字号（像素），默认 72")
    p.add_argument("--cell-width", type=int, default=118)
    p.add_argument("--cell-height", type=int, default=132)
    p.add_argument("--label-size", type=int, default=15)
    p.add_argument("--head-size", type=int, default=26)
    p.add_argument("--head-height", type=int, default=54)
    p.add_argument("--padding", type=int, default=40)
    p.add_argument("--label-font", default=None, help="标签字体路径，默认用系统无衬线")
    p.add_argument("-o", "--output", type=Path, default=None, help="网格图输出路径 PNG")
    p.add_argument("--csv", type=Path, default=None, help="逐字状态表输出路径")
    p.add_argument("--list-sets", action="store_true", help="列出可用编码集后退出")
    p.add_argument("--fail-on-missing", action="store_true", help="有缺字时退出码 1")
    p.add_argument("--compare", nargs="+", default=None, metavar="FONT",
                   help="横向对照：再给若干字体，一行一个码位、一列一个字体")
    p.add_argument("--compare-face", nargs="+", default=None, help="对照字体的 TTC 面，按列顺序")
    p.add_argument("--title", default=None, help="对照图的标题")
    p.add_argument("--name-width", type=int, default=300, help="对照图左侧名称列宽度")
    p.add_argument("--assigned-only", action="store_true", help="跳过未分配的码位")
    p.add_argument("--bands", type=int, default=1, help="对照图分几栏并排，默认 1")
    args = p.parse_args(argv)

    if args.list_sets:
        core = _core()
        for spec in core.ENCODINGS:
            if spec.expensive:
                continue
            print(f"{spec.key:<16}{spec.name}")
        return 0

    font_path = args.font
    if font_path is None:
        raise SystemExit("需要 --font 指定目标字体")
    if not font_path.is_file():
        raise SystemExit(f"找不到目标字体：{font_path}")
    if args.ref and not Path(args.ref).is_file():
        raise SystemExit(f"找不到参照字体：{args.ref}")

    codes = charset_from_args(args)
    if args.assigned_only:
        codes = [cp for cp in codes if unicodedata.category(chr(cp)) != "Cn"]
    covered_set = codepoints_of(font_path, _coerce_face(args.face))

    if args.compare:
        faces = args.compare_face or []
        fonts = [(font_path.stem, font_path, args.face, covered_set)]
        for i, path in enumerate(Path(t) for t in args.compare):
            if not path.is_file():
                raise SystemExit(f"找不到对照字体：{path}")
            face = faces[i] if i < len(faces) else None
            fonts.append((path.stem, path, face, codepoints_of(path, _coerce_face(face))))
        draw_compare(codes, fonts, args, args.output or Path("tmp/charset-compare.png"))
        if args.csv:
            args.csv.parent.mkdir(parents=True, exist_ok=True)
            with args.csv.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["codepoint", "char", "name"] + [f[0] for f in fonts])
                for cp in codes:
                    w.writerow([f"U+{cp:04X}", chr(cp), unicodedata.name(chr(cp), "UNASSIGNED")]
                               + ["yes" if cp in f[3] else "no" for f in fonts])
            print(f"已写出 {args.csv}")
        for label, _p, _f, cps in fonts:
            print(f"  {label:<24}{sum(1 for cp in codes if cp in cps):>5} / {len(codes)}")
        all_have = sum(1 for cp in codes if all(cp in f[3] for f in fonts))
        print(f"全部字体都有的：{all_have}；任一字体缺的：{len(codes) - all_have}")
        return 1 if (args.fail_on_missing and any(
            cp not in covered_set for cp in codes)) else 0

    core = _core()
    codec = None
    if args.set and args.set in core.ENCODING_BY_KEY:
        codec = core.ENCODING_BY_KEY[args.set].codec

    groups = group_items(codes, args.group_by, [codec] if codec else [])
    if args.zones:
        wanted = {int(t) for t in args.zones.replace(" ", "").split(",") if t}
        groups = [(t, v) for t, v in groups if any(
            (zone_of(cp, [codec])[0] if codec else None) in wanted for cp in v)]

    rows = []
    total_missing = 0
    for title, cps in groups:
        items = [(cp, cp in covered_set) for cp in cps]
        miss = sum(1 for _, ok in items if not ok)
        total_missing += miss
        rows.append((title, items, miss))

    if args.output:
        draw_grid(rows, font_path, args.ref, args, args.output)

    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["group", "codepoint", "char", "name", "zone", "position", "covered"])
            for title, items, _ in rows:
                for idx, (cp, ok) in enumerate(items):
                    z, pos = zone_of(cp, [codec] if codec else [])
                    w.writerow([title, f"U+{cp:04X}", chr(cp),
                                unicodedata.name(chr(cp), "UNASSIGNED"),
                                "" if z is None else z, "" if pos is None else pos,
                                "yes" if ok else "no"])
        print(f"已写出 {args.csv}")

    shown = sum(len(items) for _, items, _ in rows)
    print(f"合计 {shown} 个码位，缺 {total_missing} 个")
    for title, items, miss in rows:
        print(f"  {title:<12}{len(items):>6} 字，缺 {miss}")
    return 1 if (args.fail_on_missing and total_missing) else 0


def _coerce_face(face):
    if face is None:
        return None
    try:
        return int(face)
    except (TypeError, ValueError):
        return face


if __name__ == "__main__":
    raise SystemExit(main())