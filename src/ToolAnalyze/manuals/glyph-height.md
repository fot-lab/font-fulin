# 按字符集量度量：`probe_glyph_height.py`

## 要回答的问题

「这批字（某个编码集 / 某个区块 / 手挑的几个字）的字面落在哪、宽窄如何」，而不是整库一把量。

原工具只支持「cmap 全部」或「glyphOrder 全部」。可是实际判断从来是按集合来的：GB2312 的汉字是否统一高度、
制表符区是不是整区 1 em、几个候选字与现成字的高度差多少。这类需求此前的做法是每换一个子集就写一个
小脚本：26 个大写的宽度、advance 是否原样保留、分区块的 advance 分布、字面高度、UPM 清单、
上下边界合计——每个脚本都是「换一个子集 + 一个统计量」。

## 判据

统计量没变，仍是 `yMin / yMax / bbox 高度 / xMin / xMax / bbox 宽度 / bbox 中心 / advance / LSB / RSB`
的 count / 范围 / mean / median / mode / p10 / p25 / p75 / p90。变的是**取样范围**：

| 参数 | 取样 |
|---|---|
| （默认） | cmap 里全部有码位的字形 |
| `--include-all` | `glyphOrder` 全部（含 `.notdef`、空格） |
| `--chars 及充关` | 这些字符 |
| `--codepoints 3005 3105` | 这些码位（十六进制，也认 `U+3005`） |
| `--range 2500-257F` | 码位区间 |
| `--set GB2312 GBK` | 编码集或码位清单型标准，名字复用 `coverage_core.STANDARD_SETS`（如 `TGH IICore`） |
| `--by-block` | 把上述集合按 Unicode 区块拆开，各出一张表 |

多个参数可叠加（并集）。指定了集合时，报告里多一行「指定码位里字体没有的」，缺失不再混进
「字形缺失」里。

## 用法

```bash
# 只看几个字
.venv/Scripts/python.exe src/ToolAnalyze/probe_glyph_height.py ZhuqueFangsong.ttf --chars 及充关国

# 按编码集、按区块分组，两字体并排（并排时仍输出差值节）
.venv/Scripts/python.exe src/ToolAnalyze/probe_glyph_height.py \
    Gowun.ttf FulinSemiFang-Regular.ttf --set GB2312 --by-block

# 制表符区整区的 advance / bbox 分布
.venv/Scripts/python.exe src/ToolAnalyze/probe_glyph_height.py F.ttf --range 2500-257F
```

`--json` 输出结构化结果，供后续脚本取数。

## 输出

每张表：`## 标签`（给了 `--by-block` 时标签带区块名）、upem、统计字形数 / 缺失数、
（指定集合时）集合内缺字数，然后垂直 / 水平 / advance 三组统计。两个字体并排时追加
「差值统计（B - A）」节。

## 边界

- **`--by-block` 与两字体差值节互斥**：分组后每个区块各成一张表，差值含义会糊掉，此时只出单表。
- **`--set` 的分母来自运行环境解码器**，与 `probe_coverage.py` 同一套定义，两家数字天然一致；
  GB 18030 四字节区极大，别直接 `--set GB18030`（会统计到上百万个空码位）。
- **advance 分布看到的是「同一字面宽度出现多少次」**，判断「全角固定 1000 还是比例宽度」看
  `advance.mode` 与 `count` 就够，不必再单独写脚本。
- **复合字按展开后的 bbox 计**，与 `compare_bbox.py` 的口径一致。

## 实测

`ZhuqueFangsong.ttf --chars 及充关国`：4 个字形，bbox 高 818–904、advance 全 1000、bbox 中心
481–522.5。`FulinSemiFang --set GB2312 --by-block`：CJK 统一表意 6763 / 6763、全角形式 98 / 98、
片假名 87 / 87、平假名 83 / 83、制表符 76 / 76、西里尔 66 / 66，缺字 0。
