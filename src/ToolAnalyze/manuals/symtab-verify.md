# 制表符区验收：`verify_symtab.py`

## 要回答的问题

「这一版制表符还能不能制表」。这件事以前被拆成六个脚本：覆盖与 advance 一个、带心一个、几何一个、
连通域两个、门禁复跑一个。检查项重叠、口径细节分散，改一次方案要跑五六遍。

现在一条命令跑完，检查项可单挑。

## 判据

| 检查 | 口径 |
|---|---|
| `coverage` | U+2500–257F 128 个码位齐全 |
| `advance` | 逐字 advance == `--expect-advance`（默认 1000） |
| `bands` | 横带 y 中心、竖带 x 中心。**默认自洽**：取全区中位数当基准，报出偏离超过 `--tol` 的字；给 `--center-x` / `--center-y` 才判绝对值 |
| `bbox` | 墨迹是否越出 `--box`（或 `--pad` 推出的 `[-pad, upem+pad]`）。**默认只报数**，`--strict` 或给 `--box` 才判 |
| `stroke` | 细线 / 粗线厚度。默认自洽报数，`--expect-thin` / `--expect-heavy` 才判绝对 |
| `connectivity` | 按 1 em 行距渲 3×3 网格数连通域，**必须配 `--ref`**：成品块数不多于源字体即通过 |

带心与线型的量法与 `probe_symtab_centers.py` 完全同一套函数（扫描线取带、斜向退回 bbox、
双线判为两段），所以这里报的数与拟合工具给出的数可以逐字对上。**本工具只判定，不拟合参数。**

三个检查默认「只报数不判定」是刻意的：半臂字（`╴ ╵ ╶ ╷`）与转角字的带心本来就不在 500，
虚线族厚度本来就有 40/42 两档，把这些当故障会让门禁天天红。只有给了绝对期望（设计已经把
带心钉死、粗细已经归一）或加了 `--strict`，才按故障算。

## 用法

```bash
# 报数 + 与源字体比连通性（推荐日常用法）
.venv/Scripts/python.exe src/ToolAnalyze/verify_symtab.py \
    dist/FulinSemiFang-Regular.ttf \
    --ref external/Chillkai-release/ChillKai/ChillKai.ttf --fail

# 绝对验收：带心钉 500/350、粗细 32.2/118.5、墨迹框显式给
.venv/Scripts/python.exe src/ToolAnalyze/verify_symtab.py dist/FulinSemiFang-Regular.ttf \
    --checks coverage,advance,bands,stroke,bbox \
    --center-x 500 --center-y 350 --tol 3 \
    --expect-thin 32.2 --expect-heavy 118.5 --box=-12,-170,1012,870 --fail

# 只查连通性并出图
.venv/Scripts/python.exe src/ToolAnalyze/verify_symtab.py F.ttf --checks connectivity \
    --ref ChillKai.ttf --em 160 --render tmp/symtab-render
```

退出码：0 全过；1 有未通过且给了 `--fail`；2 参数或读取失败。

## 输出

逐检查项 `[PASS]/[FAIL]` + 明细行，末行给结论。`--render DIR` 会把三张网格图存成
`grid-light|double|heavy-<em>.png`，可直接看。

## 边界

- **连通性依赖渲染器。** 同一字体在不同行距取法下块数会变（本项目 `double` 网格在 1 em 行距下
  恒为 5 块，源字体也是 5，所以只做「不差于源」的相对判定）。绝对「1 块」这个判法只在行距恰等于
  设计的 em 步进时成立。
- **斜向带的厚度不可信**：`╱ ╲` 的扫描线截面必然比笔画宽（几何效应），所以 `stroke` 会把它们
  报成 53.9 这类值。要真的量斜线宽度得做法向距离，本工具不做。
- **`bands` 的 bbox 兜底**会给出「看起来像带心」的假值（转角字常见），判定时以 `source=scan`
  为准更可靠。`--strict` 下的偏离清单要人工过一遍再当故障。
- **不查字偶距、不查 hinting**。

## 实测（freeze2）

```
[PASS] coverage   128 / 128
[PASS] advance    全部 1000
[PASS] bands      横带中位 350、竖带中位 500；4 个半臂字、22 个转角字偏离（参考）
[PASS] bbox       84 个越出 [-12,1012]²（竖线笔画设计上跨 -160…860，参考）
[PASS] stroke     light 中位 32.0（29.3…53.9）、heavy 118.0…120.0、双线单段 40/41/54.1/54.5
[PASS] connectivity  light 1/1、double 5/5、heavy 1/1（与源字体相同）
```

其中 40 / 42 两档虚线厚度、斜线 53.9 都是已知的源设计残留，属「未归一」而非「跑坏」。
