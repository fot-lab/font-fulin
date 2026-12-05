#!/usr/bin/env python3
"""把两个字体渲染同一段文字，对齐 baseline，输出对比图 + 残差图。

用法：
    python src/FontRender/render_compare.py \
        --font-a tmp/cns11643/extract/TW-Kai.ttf \
        --font-b tmp/cns11643/extract/ukai.ttc --face-b CN \
        --text "及充关。" \
        --output-dir tmp/arplkai/render

输出文件：
    <name>-a.png          字体 A 的原始渲染（紧包内容）
    <name>-b.png          字体 B 的原始渲染
    <name>-a-aligned.png  A 对齐 baseline 后的渲染
    <name>-b-aligned.png  B 对齐 baseline 后的渲染
    <name>-overlay.png    RGB 叠加：红=A独有，蓝=B独有，黑=重叠
    <name>-diff.png       灰度残差（黑=完全相同，亮=差异大）
    <name>-report.txt     度量 + 像素统计
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

# 和 info.py / glyph_diff.py 共用
sys.path.insert(0, str(Path(__file__).resolve().parent))
from info import load_font as _load_font  # noqa: E402


def _render_text(font_path: Path, face: str | int | None, text: str, size: int,
                 max_width_px: int | None = None) -> tuple[Image.Image, list[int], tuple[int, int]]:
    """渲染文字（自动按 \\n 分行），返回 (image, baseline_ys, (ascent, descent))。

    baseline_ys: 每行 baseline 在裁剪后图像中的 y 坐标列表（第一行=baseline_ys[0]）。
    ascent/descent 是 FreeType 返回的度量；行高 = max(1, ascent + descent)。
    如果给了 max_width_px，会像 render.py 那样按字符自动换行（只支持 CJK）。
    """
    import io
    from fontTools.ttLib import TTCollection

    # 从 ttc 抽出 ttf
    if font_path.suffix.lower() == ".ttc":
        col = TTCollection(str(font_path), lazy=False)
        if face is None:
            face = 0
        if isinstance(face, int):
            f = col.fonts[face]
        else:
            f = next((ff for ff in col.fonts if face.lower() in (ff["name"].getDebugName(1) or "").lower()), col.fonts[0])
        buf = io.BytesIO()
        f.save(buf)
        buf.seek(0)
        font = ImageFont.truetype(buf, size)
    else:
        font = ImageFont.truetype(str(font_path), size)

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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font-a", required=True, type=Path)
    parser.add_argument("--font-b", required=True, type=Path)
    parser.add_argument("--face-a", default=None)
    parser.add_argument("--face-b", default=None)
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

    face_a: str | int | None = None
    if args.face_a is not None:
        try:
            face_a = int(args.face_a)
        except ValueError:
            face_a = args.face_a
    face_b: str | int | None = None
    if args.face_b is not None:
        try:
            face_b = int(args.face_b)
        except ValueError:
            face_b = args.face_b

    text = args.text or args.text_file.read_text(encoding="utf-8")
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
