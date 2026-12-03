# FontRender 简述

`src/FontRender` 把一段文本用一个字体排到**单张** A4 / 600 dpi 的 JPEG 上，作用是**输出人类可读的成品样张，直接看字形与版式的实际效果**，同时可作为渲染结果的像素基线。

## 要点

- 纯函数拆分：`render_image()` 只吃入参、只返回图像，不碰文件；`render()` 只负责落盘。同输入同字体必须得到同一图像。
- 固定版面：4961 x 7016 像素、25 mm 边距，`--font-size` 以 bp 计。
- 内存路线：灰度（L）画布替代 RGB，可变字体把字重/斜体直接交给 FreeType 原生轴而不实例化，字体按路径打开不做副本——峰值从约 170 MB 降到约 59 MB，静态字体像素与旧实现完全一致。
- `--instantiate` 保留旧 fontTools 实例化路径，供「逐像素比对」的回归使用（可变字体默认路径与旧版有亚像素差异）。

## 入口

```bash
python src/FontRender/render.py --text-file input.txt --font fonts/X.ttf \
  --font-size 10 --output-dir out --name sample
```

用法见 [`src/FontRender/README.md`](../../src/FontRender/README.md)，内存优化过程、实测数据与库选型见 [`agents/FontRender.md`](../FontRender.md)。
