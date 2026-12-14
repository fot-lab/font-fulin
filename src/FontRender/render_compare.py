#!/usr/bin/env python3
"""把两个（或三个）字体渲染同一段文字，对齐 baseline，输出对比图 + 残差图。

用法（两字体，原样）：
    python src/FontRender/render_compare.py \
        --font-a tmp/cns11643/extract/TW-Kai.ttf \
        --font-b tmp/cns11643/extract/ukai.ttc --face-b CN \
        --text "及充关。" \
        --output-dir tmp/arplkai/render

用法（三字体叠加 / 分层对比）：
    python src/FontRender/render_compare.py --stack \
        --font-a <提案字体> --font-b <参考字体> --font-c <成品字体> --face-c 0 \
        --text-file chars.txt --font-size 96 \
        --output-dir out --name enclosure

输出文件（两字体模式）：
    <name>-a.png          字体 A 的原始渲染（紧包内容）
    <name>-b.png          字体 B 的原始渲染
    <name>-a-aligned.png  A 对齐 baseline 后的渲染
    <name>-b-aligned.png  B 对齐 baseline 后的渲染
    <name>-overlay.png    RGB 叠加：红=A独有，蓝=B独有，黑=重叠
    <name>-diff.png       灰度残差（黑=完全相同，亮=差异大）
    <name>-report.txt     度量 + 像素统计

输出文件（三字体 stack 模式）：
    <name>-stack.png          三条彩色分层（红=A、蓝=B、黄=C）+ 一条三色叠加
    <name>-stack-report.txt   逐字墨迹度量（高/宽/中心偏移）与两两差，含汇总
"""

from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps
from fontTools.ttLib import TTCollection

# 和 info.py / glyph_diff.py 共用
sys.path.insert(0, str(Path(__file__).resolve().parent))
from info import load_font as _load_font  # noqa: E402

INK_A = (215, 35, 35)      # 红 = A（提案）
INK_B = (35, 75, 215)      # 蓝 = B（参考）
INK_C = (205, 145, 0)      # 黄 = C（成品落地）
INK_MIX_AB = (140, 60, 165)
INK_MIX_AC = (200, 95, 30)
INK_MIX_BC = (30, 140, 130)
INK_ALL = (20, 20, 20)
DARK = 200                 # 灰度低于此值视为上墨


def open_imagefont(font_path: Path, face: str | int | None, size: int) -> ImageFont.FreeTypeFont:
    """打开 .ttf/.otf/.ttc（选面）交给 FreeType。"""
    font_path = Path(font_path)
    if font_path.suffix.lower() == ".ttc":
        col = TTCollection(str(font_path), lazy=False)
        if face is None:
            face = 0
        if isinstance(face, int):
            f = col.fonts[face]
        else:
            f = next((ff for ff in col.fonts
                      if face.lower() in (ff["name"].getDebugName(1) or "").lower()), col.fonts[0])
        buf = io.BytesIO()
        f.save(buf)
        buf.seek(0)
        return ImageFont.truetype(buf, size)
    return ImageFont.truetype(str(font_path), size)


def _render_text(font_path: Path, face: str | int | None, text: str, size: int,
                 max_width_px: int | None = None) -> tuple[Image.Image, list[int], tuple[int, int]]:
    """渲染文字（自动按 \\n 分行），返回 (image, baseline_ys, (ascent, descent))。

    baseline_ys: 每行 baseline 在裁剪后图像中的 y 坐标列表（第一行=baseline_ys[0]）。
    ascent/descent 是 FreeType 返回的度量；行高 = max(1, ascent + descent)。
    如果给了 max_width_px，会像 render.py 那样按字符自动换行（只支持 CJK）。
    """
    font = open_imagefont(font_path, face, size)

    ascent, descent = font.getmetrics()
    line_height = max(1, ascent + descent)

    # 分行 + 自动换行
    lines: list[str] = []
    for paragraph in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if max_width_px is None:
            lines.append(paragraph)
            continue
        current = ""
        for ch in paragraph:
            trial = current + ch
            if font.getlength(trial) > max_width_px and current:
                lines.append(current)
                current = ch
            else:
                current = trial
        lines.append(current)

    if not lines:
        lines = [""]

    # 量每行 bbox，求整体画布
    # 用一个大画布逐行画，再 crop 到紧包内容
    pad_top = ascent + 20
    pad_bot = descent + 20
    pad_l = 15
    pad_r = 15
    # 先量总宽最高
    max_bbox_right = pad_l
    min_bbox_left = pad_l
    for line in lines:
        bbox = font.getbbox(line) if line else (0, 0, 0, 0)
        if bbox[2] - bbox[0] > 0:
            min_bbox_left = min(min_bbox_left, pad_l - bbox[0])
            max_bbox_right = max(max_bbox_right, pad_l - bbox[0] + bbox[2] - bbox[0])
    # 画布
    total_h = len(lines) * line_height + pad_top + pad_bot
    total_w = max_bbox_right + pad_r
    canvas = Image.new("L", (total_w, total_h), 255)
    draw = ImageDraw.Draw(canvas)

    baseline_ys: list[int] = []
    for row, line in enumerate(lines):
        bbox = font.getbbox(line) if line else (0, ascent, 0, ascent)
        x = pad_l - bbox[0]
        y_top = pad_top + row * line_height - bbox[1]
        draw.text((x, y_top), line, font=font, fill=0)
        baseline_ys.append(pad_top + row * line_height)

    # 裁剪：去掉末尾完全空白的行，但保留 baseline 至少 5px 可见
    bbox_crop = canvas.getbbox()
    if bbox_crop is None:
        # 空画布
        canvas = canvas.crop((0, pad_top - 5, total_w, pad_top + ascent + descent + 5))
        return canvas, [pad_top - (pad_top - 5)], (ascent, descent)

    crop_top = min(bbox_crop[1], pad_top - 5)
    crop_bot = max(bbox_crop[3], baseline_ys[-1] + max(5, descent + 5))
    crop_left = bbox_crop[0]
    crop_right = max(bbox_crop[2], max_bbox_right + pad_r)
    canvas = canvas.crop((crop_left, crop_top, crop_right, crop_bot))

    # baseline_ys 转换成裁剪后坐标
    baseline_ys = [y - crop_top for y in baseline_ys]
    return canvas, baseline_ys, (ascent, descent)


def _align_multiline(img_a: Image.Image, baselines_a: list[int],
                     img_b: Image.Image, baselines_b: list[int],
                     ascent_a: int, ascent_b: int, descent_a: int, descent_b: int,
                     max_width: int | None = None) -> tuple[Image.Image, Image.Image, list[int], list[int], int, int]:
    """多行 baseline 对齐。返回 (a_padded, b_padded, new_baselines_a, new_baselines_b, ascent_used, descent_used)。

    策略：取两者 max(ascent) 作为公共 ascent，max(descent) 作为公共 descent。
    每一行：baseline 放在 top_pad + row_line_height 位置，top_pad 相同。
    """
    n = min(len(baselines_a), len(baselines_b))
    if n == 0:
        return img_a, img_b, baselines_a, baselines_b, max(ascent_a, ascent_b), max(descent_a, descent_b)

    pad_top = max(ascent_a, ascent_b) + 10
    row_height = max(ascent_a + descent_a, ascent_b + descent_b)
    pad_bot = max(descent_a, descent_b) + 10

    new_baselines_a = [pad_top + row * row_height for row in range(n)]
    new_baselines_b = list(new_baselines_a)

    # 确定每幅图的行高和 padding 需要多少
    new_h = pad_top + n * row_height + pad_bot
    common_w = max(img_a.width, img_b.width) if max_width is None else max_width

    def pad_to(img: Image.Image, old_baseline_first_row: int, old_nrows: int, old_row_height: int):
        # 计算每一行需要上下扩多少
        out = Image.new("L", (common_w, new_h), 255)
        for row in range(min(old_nrows, n)):
            # old image 中这一行的 y 范围
            old_top = old_baseline_first_row + row * old_row_height - ascent_a  # 近似
            # 简化做法：把整张旧图贴到一个对齐位置
            pass
        # 更简单：按第一行 baseline 对齐，直接整体 pad
        delta_baseline = new_baselines_a[0] - old_baseline_first_row
        top_pad = max(0, delta_baseline)
        bottom_pad = new_h - top_pad - img.height
        if bottom_pad < 0:
            img = img.crop((0, -bottom_pad, img.width, img.height))
            bottom_pad = 0
        return ImageOps.expand(img, (0, top_pad, max(0, common_w - img.width), bottom_pad), fill=255)

    # 计算各自的行高（用 baseline 差）
    old_row_h_a = baselines_a[1] - baselines_a[0] if len(baselines_a) > 1 else ascent_a + descent_a
    old_row_h_b = baselines_b[1] - baselines_b[0] if len(baselines_b) > 1 else ascent_b + descent_b

    # 多行图像：我们用统一 row_height，但原图每行 baseline 间距可能不同
    # 简化：直接按第一行 baseline 对齐后，整张图 pad 到相同高度
    a_padded = pad_to(img_a, baselines_a[0], len(baselines_a), old_row_h_a)
    b_padded = pad_to(img_b, baselines_b[0], len(baselines_b), old_row_h_b)

    return a_padded, b_padded, new_baselines_a, new_baselines_b, max(ascent_a, ascent_b), max(descent_a, descent_b)


def align_to_baseline(
    img: Image.Image,
    baseline_y: int,
    target_h: int,
    target_baseline_y: int,
    common_w: int,
) -> Image.Image:
    """把图像 pad 到目标尺寸，baseline 对齐到 target_baseline_y。"""
    top_pad = max(0, target_baseline_y - baseline_y)
    bottom_pad = target_h - top_pad - img.height
    left_pad = 0
    right_pad = max(0, common_w - img.width)
    if bottom_pad < 0:
        img = img.crop((0, -bottom_pad, img.width, img.height))
        bottom_pad = 0
    return ImageOps.expand(img, (left_pad, top_pad, right_pad, bottom_pad), fill=255)


def compare(a_img: Image.Image, b_img: Image.Image) -> tuple[Image.Image, Image.Image, Image.Image]:
    """返回 (overlay_rgb, diff_gray, row_diff_projection)。"""
    import math

    w = a_img.width
    h = a_img.height

    # 叠加图
    overlay = Image.new("RGB", (w, h), (255, 255, 255))
    ap = a_img.load()
    bp = b_img.load()
    op = overlay.load()
    row_diff = [0] * h
    for y in range(h):
        for x in range(w):
            av = ap[x, y]
            bv = bp[x, y]
            # 黑字 = 0；白底 = 255
            # A 独有（A 暗、B 亮）：红
            # B 独有（B 暗、A 亮）：蓝
            # 重叠：黑
            # 都白：白
            a_dark = av < 200
            b_dark = bv < 200
            if a_dark and b_dark:
                op[x, y] = (0, 0, 0)
                row_diff[y] += abs(av - bv)
            elif a_dark and not b_dark:
                op[x, y] = (220, 40, 40)  # 红=A
                row_diff[y] += 255
            elif b_dark and not a_dark:
                op[x, y] = (40, 40, 220)  # 蓝=B
                row_diff[y] += 255
            else:
                op[x, y] = (255, 255, 255)

    # 灰度残差
    diff = Image.new("L", (w, h), 255)
    dp = diff.load()
    for y in range(h):
        for x in range(w):
            dp[x, y] = min(255, abs(ap[x, y] - bp[x, y]))

    # 行投影图（一维柱状图）
    proj_h = min(h, 400)
    proj = Image.new("L", (w, proj_h), 255)
    max_d = max(row_diff) if row_diff else 1
    pmax = max(1, max_d)
    # 画每个 y 的差异柱
    draw = ImageDraw.Draw(proj)
    cell_h = proj_h // h if h > 0 else 1
    for y in range(h):
        col_height = int(row_diff[y] / pmax * proj_h)
        # 从顶部画 down
        y_start = y * cell_h
        draw.line([(0, y_start), (col_height, y_start)], fill=0, width=cell_h)

    return overlay, diff, proj


def make_report(
    a_label: str,
    b_label: str,
    a_metrics: tuple[int, int],
    b_metrics: tuple[int, int],
    baseline_diff_px: int,
    a_img: Image.Image,
    b_img: Image.Image,
    diff_img: Image.Image,
) -> str:
    from collections import Counter
    import math

    w = diff_img.width
    h = diff_img.height
    dp = diff_img.load()

    total = w * h
    same = 0
    minor = 0  # 差 1-10
    mid = 0    # 差 11-50
    big = 0    # 差 >50
    row_sums = [0] * h

    for y in range(h):
        rs = 0
        for x in range(w):
            v = dp[x, y]
            rs += v
            if v == 0:
                same += 1
            elif v <= 10:
                minor += 1
            elif v <= 50:
                mid += 1
            else:
                big += 1
        row_sums[y] = rs

    lines = [
        f"字体 A: {a_label}",
        f"  FreeType metrics: ascent={a_metrics[0]}, descent={a_metrics[1]}, 总高={a_metrics[0] + a_metrics[1]}",
        f"字体 B: {b_label}",
        f"  FreeType metrics: ascent={b_metrics[0]}, descent={b_metrics[1]}, 总高={b_metrics[0] + b_metrics[1]}",
        f"baseline 对齐后垂直差: {baseline_diff_px:+d} px（正值 = B 的 baseline 比 A 低）",
        "",
        f"图像尺寸: {w}x{h} px，baseline 已对齐",
        "",
        f"像素差异分布（{total} px）:",
        f"  完全相同 (差=0): {same} ({same/total*100:.1f}%)",
        f"  差 1-10:         {minor} ({minor/total*100:.1f}%)",
        f"  差 11-50:        {mid} ({mid/total*100:.1f}%)",
        f"  差 >50:          {big} ({big/total*100:.1f}%)",
        "",
        "行投影（baseline 在 y=0，正数向下）:",
    ]
    # 分成 baseline 上/下三段
    half = h // 2
    for label, start, end in [("baseline 上", 0, half), ("baseline 下", half, h)]:
        chunk = row_sums[start:end]
        avg = sum(chunk) / len(chunk) if chunk else 0
        mx = max(chunk) if chunk else 0
        lines.append(f"  {label}（y={start}-{end-1}）: 平均差异 {avg:.0f}/行，最大 {mx}")

    # baseline 附近的差异峰值
    peak_row = max(range(h), key=lambda y: row_sums[y]) if row_sums else 0
    lines.append(f"  差异峰值行: y={peak_row}（baseline {'上方' if peak_row < half else '下方'}）")

    return "\n".join(lines)


def char_metrics(font: ImageFont.FreeTypeFont, ch: str) -> tuple[int, int, float, float] | None:
    """单字墨迹度量：渲染到已知基线原点后取墨迹 bbox。

    返回 (高, 宽, 中心x, 中心y)，单位像素；中心x 以**字身中心（advance/2）**为基准，
    中心y 以**基线**为基准，避免各字体 lsb/advance 差把原点口径算进误差。
    """
    box, ox, oy = font.size * 3, font.size, font.size * 2
    img = Image.new("L", (box, box), 0)
    ImageDraw.Draw(img).text((ox, oy), ch, font=font, anchor="ls", fill=255)
    bb = img.getbbox()
    if bb is None:
        return None
    x0, y0, x1, y1 = bb
    advance = font.getlength(ch)
    return (y1 - y0, x1 - x0, (x0 + x1) / 2 - ox - advance / 2, (y0 + y1) / 2 - oy)


def _tint(mask: Image.Image, color: tuple[int, int, int]) -> Image.Image:
    """mask: 白底黑字的灰度带 → 白底彩色字。"""
    rgb = Image.new("RGB", mask.size, (255, 255, 255))
    rgb.paste(Image.new("RGB", mask.size, color), (0, 0), ImageOps.invert(mask))
    return rgb


def _mix_three(masks: list[Image.Image]) -> Image.Image:
    """三色叠加（非零分类）：独占各保留本色，两两重合给混色，三色重合近黑。"""
    try:
        import numpy as np
    except ImportError:  # 退化路径：逐通道 paste，慢但结果一致
        np = None
    if np is None:
        r, g, b = (m.load() for m in masks)
        out = Image.new("RGB", masks[0].size, (255, 255, 255))
        op = out.load()
        for y in range(out.height):
            for x in range(out.width):
                ink = [m[x, y] < DARK for m in (r, g, b)]
                if all(ink):
                    op[x, y] = INK_ALL
                elif sum(ink) == 2:
                    i = [j for j, v in enumerate(ink) if v]
                    op[x, y] = [INK_MIX_AB, INK_MIX_AC, INK_MIX_BC][
                        0 if i == [0, 1] else (1 if i == [0, 2] else 2)]
                elif sum(ink) == 1:
                    op[x, y] = [INK_A, INK_B, INK_C][ink.index(True)]
        return out

    arr = [np.asarray(m, dtype=np.uint8) < DARK for m in masks]
    a, b, c = arr
    out = np.full((masks[0].height, masks[0].width, 3), 255, np.uint8)
    out[a & ~b & ~c] = INK_A
    out[b & ~a & ~c] = INK_B
    out[c & ~a & ~b] = INK_C
    out[a & b & ~c] = INK_MIX_AB
    out[a & c & ~b] = INK_MIX_AC
    out[b & c & ~a] = INK_MIX_BC
    out[a & b & c] = INK_ALL
    return Image.fromarray(out, "RGB")


def _label_font(font_paths: list[Path], size: int) -> ImageFont.ImageFont:
    """标签字体：优先用参数字体（能画中文标签），失败退回 Pillow 默认字体。"""
    for path in font_paths[1:] + font_paths[:1]:
        try:
            return open_imagefont(Path(path), None, size)
        except Exception:  # noqa: BLE001 - 只为挑选可用字体
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow<10
        return ImageFont.load_default()


def stack_compare(
    font_paths: list[Path],
    faces: list[str | int | None],
    text: str,
    size: int,
    output_dir: Path,
    name: str,
    labels: list[str],
) -> int:
    """三条分层渲染 + 一条三色叠加，并输出逐字度量报告。"""
    fonts = [open_imagefont(p, f, size) for p, f in zip(font_paths, faces)]
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    lines = [ln for ln in lines if ln]

    metrics = [font.getmetrics() for font in fonts]          # (ascent, descent)
    max_asc = max(m[0] for m in metrics)
    max_desc = max(m[1] for m in metrics)
    row_h = max(1, size) + max(1, size // 4)                  # 1em + 0.25em 行距
    pad_l, pad_top, pad_bot = 24, 16, 16
    width = int(max(font.getlength(ln) for font in fonts for ln in lines)) + pad_l * 2
    band_h = pad_top + max_asc + len(lines) * row_h + pad_bot

    def band(font: ImageFont.FreeTypeFont) -> Image.Image:
        img = Image.new("L", (width, band_h), 255)
        draw = ImageDraw.Draw(img)
        for i, ln in enumerate(lines):
            draw.text((pad_l, pad_top + max_asc + i * row_h), ln, font=font, anchor="ls", fill=0)
        return img

    bands = [band(font) for font in fonts]
    label_h = 26
    canvas_w = width + 180
    canvas_h = label_h + (band_h + 10) * (len(bands) + 1)
    canvas = Image.new("RGB", (canvas_w, canvas_h), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)
    lab = _label_font(font_paths, 20)

    colors = [INK_A, INK_B, INK_C][:len(bands)]
    for i, (mask, color, label) in enumerate(zip(bands, colors, labels)):
        y = i * (band_h + 10)
        canvas.paste(_tint(mask, color), (0, y))
        draw.text((width + 8, y + 6), f"{'ABC'[i]} {label}", font=lab, fill=(0, 0, 0))
        draw.rectangle([width + 8, y + 30, width + 28, y + 44], fill=color)

    mix = compare(bands[0], bands[1])[0] if len(bands) == 2 else _mix_three(bands)
    y = len(bands) * (band_h + 10)
    canvas.paste(mix, (0, y))
    draw.text((width + 8, y + 6), "mix", font=lab, fill=(0, 0, 0))
    draw.text((width + 8, y + 28), "红=A 蓝=B 黄=C", font=lab, fill=(80, 80, 80))
    draw.text((width + 8, y + 50), "黑=三者重合", font=lab, fill=(80, 80, 80))

    out_png = output_dir / f"{name}-stack.png"
    canvas.save(out_png)

    # 逐字度量
    rows = []
    for ch in set("".join(lines)):
        if not ch.strip():
            continue
        ms = [char_metrics(font, ch) for font in fonts]
        if any(m is None for m in ms):
            continue
        rows.append((ch, ms))
    rows.sort(key=lambda r: ord(r[0]))

    def diff(x, y):
        return (round(y[0] - x[0]), round(y[1] - x[1]), round(y[2] - x[2], 1), round(y[3] - x[3], 1))

    report = [
        f"三体分层对比：{size} px/em，baseline 对齐（anchor='ls'），行距 {row_h} px",
        "标签：" + "；".join(f"{'ABC'[i]}={labels[i]}" for i in range(len(labels))),
        "",
        "列：字 | 高/宽/中心x/中心y（像素；中心x 相对字身中心 advance/2，中心y 相对基线）",
    ]
    for ch, ms in rows:
        parts = [f"{ch}"] + [f"{m[0]}/{m[1]}/{m[2]:+.1f}/{m[3]:+.1f}" for m in ms]
        report.append(" | ".join(parts))
    report.append("")
    report.append("两两差（高/宽/中心x/中心y）：")

    pairs = [(0, 1, "A-B"), (0, 2, "A-C"), (1, 2, "B-C")]
    for i, j, tag in pairs:
        if max(i, j) >= len(fonts):
            continue
        ds = [(ch, diff(ms[i], ms[j])) for ch, ms in rows]
        h = [abs(d[0]) for _, d in ds]
        w = [abs(d[1]) for _, d in ds]
        cx = [abs(d[2]) for _, d in ds]
        cy = [abs(d[3]) for _, d in ds]
        report.append(
            f"  {tag}: 字数 {len(ds)}；高差 中位 {sorted(h)[len(h)//2]} 最大 {max(h)}；"
            f"宽差 中位 {sorted(w)[len(w)//2]} 最大 {max(w)}；"
            f"中心x 中位 {sorted(cx)[len(cx)//2]:.1f} 最大 {max(cx):.1f}；"
            f"中心y 中位 {sorted(cy)[len(cy)//2]:.1f} 最大 {max(cy):.1f}"
        )
    report_path = output_dir / f"{name}-stack-report.txt"
    report_path.write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"输出: {out_png}  ({canvas.width}x{canvas.height})")
    print(f"      {report_path}  （{len(rows)} 字）")
    return 0


def _has_np() -> bool:
    try:
        import numpy  # noqa: F401
        return True
    except ImportError:
        return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font-a", required=True, type=Path)
    parser.add_argument("--font-b", required=True, type=Path)
    parser.add_argument("--font-c", type=Path, default=None,
                        help="stack 模式下的第三个字体（如成品 ttc 的某一面）")
    parser.add_argument("--face-a", default=None)
    parser.add_argument("--face-b", default=None)
    parser.add_argument("--face-c", default=None)
    parser.add_argument("--stack", action="store_true",
                        help="分层模式：每个字体一条彩色带 + 一条叠加带，并出逐字度量报告")
    parser.add_argument("--label-a", default=None)
    parser.add_argument("--label-b", default=None)
    parser.add_argument("--label-c", default=None)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--text", help="literal text")
    src.add_argument("--text-file", type=Path, help="UTF-8 text file")
    parser.add_argument("--font-size", type=int, default=48, help="FreeType 像素大小")
    parser.add_argument("--max-width", type=int, default=None,
                        help="自动换行的最大宽度（px）；不指定则按原换行")
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--name", default="compare")
    args = parser.parse_args(argv)

    args.output_dir.mkdir(parents=True, exist_ok=True)

    def _face(value):
        if value is None:
            return None
        try:
            return int(value)
        except ValueError:
            return value

    face_a, face_b, face_c = _face(args.face_a), _face(args.face_b), _face(args.face_c)
    text = args.text or args.text_file.read_text(encoding="utf-8")

    if args.stack:
        paths = [args.font_a, args.font_b] + ([args.font_c] if args.font_c else [])
        faces = [face_a, face_b, face_c][:len(paths)]
        labels = [
            args.label_a or args.font_a.name,
            args.label_b or args.font_b.name,
            args.label_c or (args.font_c.name if args.font_c else ""),
        ][:len(paths)]
        return stack_compare(paths, faces, text, args.font_size, args.output_dir, args.name, labels)

    a_img, a_baselines, a_metrics = _render_text(args.font_a, face_a, text, args.font_size, args.max_width)
    b_img, b_baselines, b_metrics = _render_text(args.font_b, face_b, text, args.font_size, args.max_width)

    a_img.save(args.output_dir / f"{args.name}-a.png")
    b_img.save(args.output_dir / f"{args.name}-b.png")

    a_aligned, b_aligned, *_ = _align_multiline(
        a_img, a_baselines, b_img, b_baselines,
        a_metrics[0], b_metrics[0], a_metrics[1], b_metrics[1],
    )
    a_aligned.save(args.output_dir / f"{args.name}-a-aligned.png")
    b_aligned.save(args.output_dir / f"{args.name}-b-aligned.png")

    overlay, diff_img, proj = compare(a_aligned, b_aligned)
    overlay.save(args.output_dir / f"{args.name}-overlay.png")
    diff_img.save(args.output_dir / f"{args.name}-diff.png")
    proj.save(args.output_dir / f"{args.name}-proj.png")

    a_label = args.font_a.name + (f" [face {face_a}]" if face_a is not None else "")
    b_label = args.font_b.name + (f" [face {face_b}]" if face_b is not None else "")
    baseline_diff_px = a_baselines[0] - b_baselines[0]  # 第一行 baseline 偏移
    row_diff = (a_metrics[0] + a_metrics[1]) - (b_metrics[0] + b_metrics[1])

    report = make_report(a_label, b_label, a_metrics, b_metrics, baseline_diff_px, a_aligned, b_aligned, diff_img)
    report += f"\n\n行数: {len(a_baselines)} vs {len(b_baselines)}"
    report += f"\n第一行 baseline 差: {baseline_diff_px:+d} px (正=A在裁剪图中更低)"
    report += f"\n行高差: {row_diff:+d} px (正=A行更高)"
    report_path = args.output_dir / f"{args.name}-report.txt"
    report_path.write_text(report, encoding="utf-8")

    print(f"baseline(第1行)差: {baseline_diff_px:+d} px")
    print(f"ascent 差:         {a_metrics[0] - b_metrics[0]:+d} px")
    print(f"descent 差:        {a_metrics[1] - b_metrics[1]:+d} px")
    print(f"行高差:            {row_diff:+d} px")
    print(f"行数:              {len(a_baselines)}")
    print(f"输出: {args.output_dir}/{args.name}-*.png")
    print(f"      {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
