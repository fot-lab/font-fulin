# 数字度量与统一字宽核对：`probe_digit_metrics.py`

## 要回答的问题

「这十个数字的 advance 一样吗、墨迹落在哪、统一字宽之后有没有把墨迹挪偏」，以及「GSUB 里的
`lnum/tnum/pnum` 这类数字特性还在把默认数字换成别的设计吗」。

此前这三件事分三个一次性脚本：量 advance 与 bbox、翻 GSUB 数字特性、核对供体偏移。换一颗
字体就要把三个脚本各改一遍路径，且判断「统一对没对」要人工把三张表的数对齐——偏移
（墨迹中心相对 `advance/2`）必须与供体同一偏移 × scale 对上，单看 advance 看不出偏没偏。
## 判据

每个码位一行，四组量：

| 列 | 含义 |
|---|---|
| `advance` / `lsb` | `hmtx` 原值 |
| `墨迹框` | 展开复合字后的 `xMin,yMin,xMax,yMax` |
| `墨宽` | `xMax − xMin` |
| `偏移` | 墨迹中心 − `advance/2`，正数表示墨迹偏右 |

给了 `--donor` 时追加三列：`供体adv`、`供体偏移`、`换算偏移`（= 供体偏移 × scale）、`差`（成品
偏移 − 换算偏移）。差在 ±2 内即认为「只按字宽之差平移、保留了供体自己的左右承边」；把它改
成墨迹居中会让差跳到 `（供体偏移 + 统一字宽差的一半）`，一眼能看出来。

`scale` 的来源有两档：`--base` 给基底 + `--donor` 给供体时，`importlib` 载入
`src/FulinSemiFang/build.py` 调 `_donor_params()` 反算，与构建同源，不手抄定值；`--scale` 直接给
系数，用于别的字体对。

报告末尾的「统一预案」按惯例推一遍：最宽 advance 为准，逐字给出应右移的量
`(最宽 − 自身) / 2`。它只算落地量，实际改写由构建脚本负责。

`--figures` 查 GSUB：只列 `lnum/onum/tnum/pnum/subs/sups/numr/dnom/frac` 九个特性里仍指向数字
的替换（`源→目标` 逐条），并列出 `.tf/.osf/.lf/.pnum/.tnum` 变体字形的个数与 advance 档位。
「特性有映射但目标就是默认数字」不算陷阱；真正会造成观感跳变的是「目标不是默认数字」。

## 用法

```bash
# 只量成品 0–9
.venv/Scripts/python.exe src/ToolAnalyze/probe_digit_metrics.py \
    dist/FulinSemiFang-Regular.ttf

# 与供体并排，scale 由构建脚本反算，另查数字特性
.venv/Scripts/python.exe src/ToolAnalyze/probe_digit_metrics.py \
    tmp/digit-unify/dist/FulinSemiFang-Regular.ttf \
    --donor build/inputs/GowunBatang-Regular.ttf \
    --base build/inputs/ZhuqueFangsong.ttf \
    --figures

# 量带圈数字等别的码位区间
.venv/Scripts/python.exe src/ToolAnalyze/probe_digit_metrics.py \
    dist/FulinSemiFang-Regular.ttf --codepoints 24F5-24FE
```

`--json` 输出结构化结果（`rows` / `donor` / `figures` / `scale`），供门禁或后续脚本取数。

## 输出

单节 `## 字体名 (家族名)`，`upem` 与（给了供体时）供体行、scale 一行；随后逐码位表；
再后「advance 档位 / 合计 / 均值」与「统一预案」；`--figures` 时追加数字特性节与变体字形节；
集合内有缺失时末尾列出缺失码位。

## 边界

- **墨迹框来自 `getGlyphSet()` 的绘制结果**，复合字已展开，与 `probe_glyph_height.py`、
  `compare_bbox.py` 口径一致；与 `glyf` 表里缓存的 `xMin/yMin/xMax/yMax` 可能有 ±1 的取整差。
- **偏移用 `advance/2` 而不是「墨宽中心」**：字身中心才是排版对齐的依据；空字形（无墨迹）不
  参与偏移与墨宽，`偏移` 列按 0 显示。
- **`--base` 只服务于 FulinSemiFang 的锚点体系**：`_donor_params()` 的 scale 是「韩文体高 =
  0.99 × 汉字体高」那套换算，别的字体对请用 `--scale` 显式给。
- **数字特性只解读**：GSUB 与 hmtx 的改写由构建脚本负责，改完用它复核。

## 实测

FulinSemiFang 统一字宽后的成品（`tmp/digit-unify/dist/FulinSemiFang-Regular.ttf`，upem 1000）：
十个数字 advance 全 509、合计 5090；`one` 墨迹 `109,−12,420,648`、偏移 `+10.0`，供体
`one`（advance 450）偏移 `+10.0`、换算 `+9.4`，差 0.6——即位移只来自 advance 之差，供体原本
的轻微右偏保留。`lnum`（lookup 33）仍把 `zero.osf…nine.osf` 换成默认数字、`pnum`（lookup 34）
把 `.tf` 换成默认数字，`tnum`（lookup 35）无数字映射，`.tf` 十个 advance 全 450 但默认排版切不过去。
