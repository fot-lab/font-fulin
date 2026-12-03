# FontRender

把一段文本用指定字体排到一张 A4 / 600 dpi 的 JPEG 上。核心是纯函数：`render_image()` 只返回图像，`render()` 只负责落盘。

## 用法

```bash
python src/FontRender/render.py \
  --text-file input.txt \
  --font path/to/font.ttf \
  --font-size 10 \
  --output-dir out \
  --name sample
```

```python
from FontRender.render import render, render_image

image = render_image("Hello", "font.ttf", 10.0)          # 纯图像，不写盘
path = render("Hello", "font.ttf", 10.0, "out", output_name="sample")
```

`--font-size` 以 bp 计（72 bp = 1 英寸），输出恒为 A4、25 mm 边距。

## 使用建议

以下是经验性建议，不是硬性要求，可按实际样张需要调整。

- **推荐的测试字号是 14**：`--font-size 14` 约合 14 pt（中文习惯里的四号字），在 A4 / 25 mm 边距下版面松紧适中，既看得清笔画细节、转折与字面灰度，又能容纳足够多的字来检查行距、字距和整段排版。字号过小（如 8–10 bp）更适合压测内存或看小字清晰度，不适合判断整体版式；字号过大则一页放不下几句话。
- **内容挤不下一页时，建议分页，而不是继续压字号**：本工具一次只输出一张 A4，超出 25 mm 边距内的可用高度会直接报错（提示需要多少行、实际能放多少行）。遇到这种情况，建议把文本按段落或大致等量拆成多个文件，分几次渲染（如 `--name page-1`、`--name page-2`），保持字号、边距一致，得到连续的样张。为了塞进一页而调小字号，会让样张失真，失去检查版式的意义。

## 输出

- 尺寸固定 4961 x 7016，DPI 元数据 600 x 600。
- 图像模式为 **L（8 位灰度）**：黑字白纸的版面没有色度信息，灰度缓冲只需 RGB 的三分之一，JPEG 也更小；视觉结果与 RGB 输出逐像素一致。

## 可变字体

默认把字重/斜体直接交给 FreeType 的变体轴（`set_variation_by_axes`），按路径打开字体，不做实例化，内存最省。

如果需要对旧渲染结果做逐像素比对，加 `--instantiate`（或 `render(..., instantiate=True)`）：用 fontTools 烘出静态实例，字形数据与旧实现完全一致，但会多占一份字体内存。

## 内存

整页位图是主要开销：灰度约 35 MB，Pillow 编码后峰值约 53 MB；实测普通出图 58–60 MB。优化过程与库调研见 [`agents/FontRender.md`](../../agents/FontRender.md)。

## 依赖

Pillow 与 fontTools（已在 `.venv` 中）。
