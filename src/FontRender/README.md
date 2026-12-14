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

## 对比工具 `render_compare.py`

同一段文字用不同字体渲染、按 baseline 对齐，出对比图与残差。

```bash
# 两字体模式（原有）
python src/FontRender/render_compare.py \
  --font-a tmp/cns11643/extract/TW-Kai.ttf \
  --font-b tmp/cns11643/extract/ukai.ttc --face-b 0 \
  --text "及充关。" --output-dir out --name two

# 三字体分层模式（2026-12-10 新增）
python src/FontRender/render_compare.py --stack \
  --font-a 提案.ttf --font-b 参考.ttf --font-c 成品.ttc --face-c 0 \
  --text-file chars.txt --font-size 96 \
  --output-dir out --name three
```

`--stack` 输出 `<name>-stack.png`：每个字体一条彩色带（A 红、B 蓝、C 黄，背景白、字上色），最后一条是三色叠加（独占各保留本色、两两重合给混色、三色重合近黑）；右侧带标签列。同时输出 `<name>-stack-report.txt`：逐字墨迹 `高/宽/中心x/中心y`，其中中心 x 以**字身中心（advance/2）**为基准、中心 y 以**基线**为基准，避免把各字体 lsb/advance 差当成位置误差；末尾给 A-B / A-C / B-C 三组差的中位数与最大值。

两个字体的 `--stack` 同样可用（叠加走 `compare()`，红=A、蓝=B、黑=重合）。

想让"候选参数"参与对比时，先把参数烘焙成静态字体再喂给本工具：字形变换与原口径一致（`x'=x·s+dx, y'=y·s+dy`，y 向上、基线 `y=0`、字形原点 `x=0`、em 1024），且 **hmtx 的 lsb 必须等于字形 xMin**，否则 FreeType 会按 lsb 平移位图、把"原点对齐"渲染成整体偏左。

## 字符集网格 `charset_grid.py`

把一套编码集或一段码位排成网格图，一屏看清「哪些字有、哪些字没有」，以及同族序列是否连续。已覆盖的字用目标字体绘制，缺的字用参照字体绘制并加红框 —— 红框标记的是缺口，红字形只用来示意形态。

```bash
# 按编码集取整区（GB2312 第 1、2、8 区）
python src/FontRender/charset_grid.py \
  --font dist/FulinSemiFang-Regular.ttf \
  --set GB2312 --zones 1,2,8 \
  --ref reference.ttf \
  -o tmp/gb2312-zones.png

# 只看一段码位，按 Unicode 区块分组
python src/FontRender/charset_grid.py \
  --font dist/FulinSemiFang-Regular.ttf \
  --range 2160-216B --group-by block \
  -o tmp/roman-grid.png

# 逐字状态导出 CSV（画不画图都行）
python src/FontRender/charset_grid.py \
  --font dist/FulinSemiFang-Regular.ttf \
  --set GB2312 --csv tmp/gb2312-status.csv
```

### 多字体横向对照

给 `--compare` 补几套字体，就从「单字体网格」切成「一行一个码位、一列一个字体」的对照表：缺字画红叉，全缺的行淡红底、部分有淡黄底，名称列超宽自动截断，长清单用 `--bands` 折成并排几栏，避免图片过高。

```bash
python src/FontRender/charset_grid.py \
  --font reference-a.ttf \
  --compare reference-b.ttf dist/FulinSemiFang-Regular.ttf \
  --range 0300-036F --assigned-only --bands 2 \
  --title "组合附标：来源 A / 来源 B / 成品" \
  -o tmp/combining-marks.png
```

`--font` 是基准字体，`--compare` 的字体依次排在它右边，列图例编号对应；`--compare-face` 按列顺序给 TTC 面。统计行按全部列输出，末行给出「全部字体都有」与「任一字体缺」的条数。`--assigned-only` 跳过 Unicode 未分配码位，`--name-width` 调名称列宽。

格子标签是「码位 + 区内位置」：`--group-by zone` 给标准区位码（如 `3005 0109` 表示第 1 区第 9 位），`--group-by block` 给区块内序号。分组内的顺序按编码位置排，不是按码位排，这样同一区里的连续位次在图上也是连续的。

码位来源五选一：`--set`（编码集键，见 `--list-sets`）、`--range`、`--codepoints`、`--text`、`--text-file`。`--zones` 只在 `--set` 下生效。

常用微调：`--columns` 每行格数、`--glyph-size` 字号、`--cell-width/--cell-height` 格子尺寸、`--label-font` 标签字体（默认找系统无衬线）。`--fail-on-missing` 有缺字时退出码 1，可当门禁用。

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
