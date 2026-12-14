# 通用两字体差异比对：`compare_fonts.py`

## 要回答的问题

「这次改动等于没改吗」「新旧两版到底差在哪」。以前这类问题每次都要现写比对脚本，口径还不一致：有的只比 cmap，有的只比坐标，有的把路径写死在文件头里。

## 判据

按「节」比对，节可单独选，每节只答一件事：

| 节 | 比什么 | 判定口径 |
|---|---|---|
| `upm` | `head.unitsPerEm` | 相等 |
| `glyphs` | `glyphOrder` | 逐名同名同序；不同则列出仅一侧存在的名字，并区分「只是顺序不同」 |
| `cmap` | 最佳 cmap | 仅 A / 仅 B / 同码位改挂 |
| `outlines` | 同名同形字形的轮廓 | 简单字比 `(坐标, 端点索引, flags)`；复合字比 `(组件名, 位移, flags)` 序列 |
| `hmtx` | `(advance, lsb)` | 逐字形相等，按 advance 差排序取示例 |
| `layout` | GSUB / GPOS / GDEF | 版本、Lookup 数、Feature 标签多重集；`--layout-xml` 再加表字节哈希 |
| `names` | name 表 | family / subfamily / version / copyright 四条（Windows-ASCII 平台） |

要点：**轮廓比的是原值，不是渲染值。** 坐标 + 端点 + flags 三项全等才算一致，
这样 hinting 之外的任何几何改动都会被抓到；用 `RecordingPen` 取签名再比则会在曲线离散方式变化时报出假差异。

## 用法

```bash
# 全节比对
.venv/Scripts/python.exe src/ToolAnalyze/compare_fonts.py A.ttf B.ttf

# 只比关心的节，TTC 用 :N 选面
.venv/Scripts/python.exe src/ToolAnalyze/compare_fonts.py A.ttc:2 B.ttf --sections cmap,outlines,hmtx

# 只比几个字，落 JSON
.venv/Scripts/python.exe src/ToolAnalyze/compare_fonts.py A.ttf B.ttf --chars 及充关 --json tmp/diff.json

# 当门禁用：有任何差异即退出码 1
.venv/Scripts/python.exe src/ToolAnalyze/compare_fonts.py A.ttf B.ttf --fail-on-diff
```

参数：`--sections`、`--examples N`（每节打印几个例子）、`--chars`（限定字符）、
`--layout-xml`、`--json PATH`、`--fail-on-diff`。

## 边界

- **不比 hinting 指令、不比 `gasp` / `prep`**：要查这些用 `compare_build_outputs.py`，它逐字形比
  `program` 字节码，是 streaming 两条路径等价的回归判据。
- **`outlines` 只比共有名字。** 名字不同意味着结构已经变了，`glyphs` 节会先报出来，不必重复。
- **分字体顺序无意义**：A/B 谁当基准影响差值方向，不影响是否一致。
- **`layout` 不比查找表内部细节。** Feature 标签相同但 Lookup 内容不同会被漏掉——那种场景加
  `--layout-xml`（比表字节哈希），或直接比两版的 `ttx` 差异。

## 实测

冻结前后两版 FulinSemiFang（`symtab9` → `freeze2`）：

```
[upm] 1000 = 1000
[glyphs] 顺序与名字完全一致（26084 个）
[cmap] 一致（各 25008 码位）
[outlines] 86 / 26084 个字形轮廓不同
[hmtx] advance / lsb 全一致
[layout] GSUB: lookup 48 = 48，feature 32 = 32；GPOS: lookup 13 = 13，feature 2 = 2
差异节：outlines
```

86 与 `build.py` 冻结日志的「展平 86 个复合字」严丝合缝，说明冻结只动了它该动的那批轮廓。
