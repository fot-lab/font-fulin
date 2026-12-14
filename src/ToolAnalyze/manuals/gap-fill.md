# 缺口归因：`probe_gap_fill.py`

## 要回答的问题

「这批缺字，谁能补？」以及更关键的第二问：「补进来的字度量合不合」。

这件事以前被拆成四五个脚本各答一半：一个出缺口明细，一个在 external 里扫一遍，一个专扫某个 zip 包，
一个再单独比 upem 和样例字宽，一个只看单一候选。候选列表写死在文件里，换一批候选就得改代码。
合并成一个工具后，候选是参数。

## 判据

输入是**码位集合**，来源三选一（可叠加）：

1. `--missing tmp/gaps.csv` —— `probe_coverage.py --missing` 的产物，按 `codepoint` 列去重，保留
   `encoding` 列做后续分组；
2. `--chars` / `--codepoints` / `--range`；
3. `--exclude-covered-by 某字体.ttf` —— 先以它为准剔除已覆盖的码位，剩下的才是真缺口。

对每个候选字体、每个码位取四件事：**有没有**（cmap）、**挂哪个字形名**、**advance**、**包围盒**。
给了 `--expect-advance 1000` 就额外统计「advance 达标」的数量——这一步才是决定能不能直接搬的关键，
以前的脚本要另跑一个度量工具才看得到。

## 用法

```bash
# 从缺字清单出发，三候选对比，落逐字长表
.venv/Scripts/python.exe src/ToolAnalyze/probe_gap_fill.py \
    --missing tmp/gaps.csv \
    --font external/Gowun-Batang/fonts/ttf/GowunBatang-Regular.ttf \
    --font external/Chillkai-release/ChillKai/ChillKai.ttf \
    --font build/work/FulinSemiFang/inputs/ZhuqueFangsong.ttf \
    --expect-advance 1000 -o tmp/gap-fill.csv

# 手挑几个字，看制表符区谁有
.venv/Scripts/python.exe src/ToolAnalyze/probe_gap_fill.py --range 2500-257F \
    --font external/Chillkai-release/ChillKai/ChillKai.ttf --expect-advance 1000 --detail
```

## 输出

两段文字 + 一张长表：

- **按候选汇总**：覆盖数 / 占比 /（给了期望 advance 时）达标数；
- **按区块分布**：缺口集中在哪些 Unicode 区块（用 `fontTools.unicodedata.block`）；
- **逐字明细**：`--detail` 全打，默认前 `--limit` 个；
- `-o` CSV：列是 `codepoint, char, block, encoding` 加上每个候选的
  `present / glyph / advance / xMin / yMin / xMax / yMax`。一个（码位, 候选）一行，
  在 Excel 里透视「每个候选各能补多少、宽度合不合」。

## 边界

- **只看 cmap 与度量，不看字形长得对不对。** 补进去会不会变成另一种风格，需要渲染对照
  （`src/FontRender/render_compare.py`）。
- **不做子集化**：它回答「谁有」，不负责抠出来。
- **advance 达标不等于能用**：全角字 1000 达标但墨迹可能在 em 框里偏上偏下，
  纵向要另看 `probe_vertical_bands.py --derive`。
- **`--missing` 的 CSV 里同一码位可能出现在多套编码集**，工具按码位去重，`encoding` 记首次出现的
  那一套；要多套全貌就直接看原 CSV。

## 实测

制表符区 8 个码位 + `々` + `ㄅ` 在三候选上的覆盖：

```
ChillKai          10 / 10   100%   advance=1000 达标 10
GowunBatang        4 / 10    40%   达标 4
ZhuqueFangsong     0 / 10     0%   达标 0
```

与「制表符必须整区从 ChillKai 搬」的决策一致，也解释了为什么 Gowun 只能给 `─ ━ │ ┃` 四个。
