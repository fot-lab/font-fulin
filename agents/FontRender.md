# FontRender 内存优化记录

## 目标与约束

- 输入文本 + 字体，输出**一张** A4 / 600 dpi JPEG。
- 维持纯函数：`render_image()` 只吃入参、只返回图像，不读写文件；`render()` 只负责落盘。
- 输出可复现：同一输入在同一字体上必须得到同一图像。

## 峰值来源（实测拆解）

A4 在 600 dpi 下是 4961 x 7016 像素，共 3480 万像素：

| 画布 | 像素缓冲 | 空白页 + JPEG 编码峰值 |
| --- | --- | --- |
| RGB | 约 104 MB | 152.7 MB |
| L（8 位灰度） | 约 35 MB | 53.1 MB |

也就是说，峰值几乎全部由整页位图及其编码构成；字体解析不是主因（`TTFont` 默认惰性读表，`ImageFont.truetype` 以 mmap 方式打开文件）。实测换字体（9 MB 朱雀 / 35 MB 寒蝉）峰值只差 0.8 MB。

## 改动

1. **灰度画布**：`Image.new("L", ...)`。黑字白纸没有色度信息，灰度与 RGB 在视觉上等价，缓冲降到三分之一，JPEG 体积也小 5%。
2. **字体按路径交给 FreeType**：不再 `TTFont.save(BytesIO)` 转交，去掉一份完整字体副本。
3. **可变轴交给 FreeType**：`FreeTypeFont.set_variation_by_axes()` 直接按 fvar 顺序设置轴值，不再 `instantiateVariableFont` 生成静态实例；大字体上省掉「原字体 + 实例 + 序列化副本」三份驻留。
4. **惰性元数据**：`TTFont(path, lazy=True)` 只解压表目录、`fvar`、`OS/2`、`head`，用于静态字体的字重/斜体校验。
5. **精确路径保留为选项**：`instantiate=True` / `--instantiate` 走旧的 fontTools 实例化，像素与旧实现完全一致，代价是内存回升。
6. 异常路径 `image.close()`，避免失败时整页缓冲滞留到 GC。

## 实测（Windows 11 / Python 3.13.14 / Pillow 13.0.0 / fontTools 4.69.1）

峰值取进程 PeakWorkingSet。文本为 54 行中文（10 bp）或 48 行英文（8 bp）。

| 场景 | 旧实现 | 新默认（灰度 + 原生轴） | 新 `--instantiate` |
| --- | --- | --- | --- |
| 朱雀 9.0 MB 静态字体 | 170.6 MB / 0.78 s | **59.2 MB / 0.60 s** | — |
| 寒蝉 35.0 MB 静态字体 | 171.4 MB / 0.85 s | **59.6 MB / 0.69 s** | — |
| Cooper 可变字体 wght=700 | 171.3 MB / 1.33 s | **58.0 MB / 0.64 s** | 71.8 MB / 1.60 s |

静态字体峰值下降约 65%，耗时下降约 20%；可变字体耗时下降一半以上。`--instantiate` 多出的约 13 MB 来自 `fontTools.varLib` 与实例序列化，默认路径不导入该模块。新默认实现只比空白页灰度下限（53.1 MB）高 6 MB 左右，这部分是 FreeType 字形位图缓存与排版测量。

## 像素一致性

- 静态字体（朱雀、寒蝉）：新旧渲染逐像素相同，`diff bbox = None`。
- 可变字体：默认路径（FreeType 原生轴）与旧路径存在亚像素差异——8.1% 像素有 1–255 级差异，平均绝对差 3.1/255，主要落在笔画边缘；墨迹包围盒相差 1–3 px。原因是 fontTools 实例化按字体设计单位取整，FreeType 在 26.6 定点下插值，两者舍入相位不同。
- `--instantiate`：与旧实现逐像素相同（`diff bbox = None`），用于像素基线回归。

如果 CI 有「渲染结果逐像素比对」的基线，请让比对任务使用 `--instantiate`；追求低内存的常规出图走默认路径即可。

## 库调研

| 方案 | 许可 | 实测/评估 | 结论 |
| --- | --- | --- | --- |
| Pillow + FreeType（现状） | MIT / FreeType | 灰度整页下限 53.1 MB；原生可变轴、字形缓存可复用 | **采用** |
| PDF 路径：pypdfium2 (PDFium) | Apache-2.0 / BSD-3-Clause | 空白 A4 灰度页渲染到 JPEG 下限 **61.2 MB**，已高于 Pillow 的 53.1 MB，且尚未计入 PDF 生成、字体嵌入/子集化 | 不采用 |
| PostScript/PDF 路径：Ghostscript | AGPL-3.0 | 唯一能「流式」直接写 JPEG 的成熟方案，峰值可低于整页缓冲；但本机未安装，需随仓库分发 gs 二进制，许可与体积代价大 | 不采用 |
| PyMuPDF | AGPL-3.0 或商业许可 | 同样是整页 pixmap，许可不适配本仓库 | 不采用 |
| libvips / pyvips | LGPL-2.1 | 天然流式、内存极低，但文字排版要另配 Pango/Cairo，安装体积大，本机没有 | 不采用 |
| reportlab | BSD | 能生成 PDF，但 CJK 子集化会把整字体与子集同时驻留 | 不采用 |
| uharfbuzz | MIT | 只解决复杂文种整形，不降低位图峰值 | 不采用 |

关键结论：**任何「先整页光栅化再编码」的路线都逃不开 35 MB 的灰度缓冲**（PDFium 的实测下限还更高），PDF/PS 只有在渲染器能逐扫描线写出 JPEG（Ghostscript）时才真正更快，而这需要额外分发原生二进制。当前方案在既有依赖内已接近下限。

## 复现

```powershell
# 默认路径
.\.venv\Scripts\python.exe src\FontRender\render.py `
  --text-file .trae\fontrender-opt\text-cn.txt `
  --font log\FulinSemiFang\work\ZhuqueFangsong.ttf `
  --font-size 10 --output-dir .trae\fontrender-opt\out-cli --name zhuque

# 精确路径（像素与旧版一致）
.\.venv\Scripts\python.exe src\FontRender\render.py `
  --text-file .trae\fontrender-opt\text-en.txt `
  --font "external\Cooper\fonts\variable\Cooper[wght].ttf" `
  --font-size 8 --weight 700 --instantiate `
  --output-dir .trae\fontrender-opt\out-cli --name cooper-exact
```

基准脚本与输出在 `.trae/fontrender-opt/`（已被 `.gitignore` 忽略）。

## 若还要更低

低于 53 MB 需要绕开 Pillow 的整页编码：自己用 ctypes 驱动 Pillow 内置的 libjpeg-turbo 逐扫描线写 JPEG，或引入 Ghostscript 流式渲染。前者要维护 JPEG 编码细节，后者要分发 AGPL 二进制；相对现在只多省 6–10 MB，收益不足以承担复杂度。
