# 文种同源检查：`probe_script_mix.py`

## 要回答的问题

多来源合并后，成品里**有没有哪个文种的基础字母不是来自它该来的地方**。

`cmap` 看不出这种问题。基底 ZhuqueFangsong 的 180 个西里尔字里，83 个是复合字，其中 60 个直接把拉丁字形当组件（`uni0410` 由 `A` 拼、`uni0415` 由 `E` 拼、`Ӕ` 由 `AE` 拼）。Gowun 一旦把 `A`/`AE` 这些**名字**顶掉，这 60 个西里尔字就在没有任何 cmap 变化的情况下换了一身 Gowun 笔画。希腊更严重：大写 24 个里 12 个（`Α Β Ε Ζ Η Ι Κ Μ Ν Ο Ρ Τ Χ`）同样是复合字，不处理就是「大写字表一半 zhuque 一半 Gowun」。

`probe_attribution.py` 回答「每个码位是谁给的」，那是按 cmap 归属算的，正好对这一类**码位没变、外形变了**的问题失明。本工具补的就是这个盲区。

## 判据

逐码位走四步：

1. **文种**：`fontTools.unicodedata.script(chr(cp))`，`Zyyy` / `Zinh` / `Zzzz` 统一并入 `Zyyy`（通用符号）。
2. **追到根**：递归展开 `glyf` 组件直到简单轮廓。复合字按**名字**引用组件，所以「名字」就是身份的传递链，必须一路走到底——只查一层会漏掉 `Ӕ ← AE`、`҃` 这类间接引用。
3. **谁被顶掉了**：`被顶掉的名字 = {donor cmap 里、基底 cmap 同名同码位的名字}`。名字相同才算顶掉；只按码位比对会把「名字不同但码位相同」误判。
4. **根是字母还是附标**：拿根的 Unicode 类别 `L*` 记 **letter**、`M*` 记 **mark**、其余记 **other**。只有 letter 计入「借基字母」，mark 单列「借附标」。

第 4 步的根名经常没有码位（`a.sc`、`acutecomb.case`、`dotlessi.cy`、`gamma.sc`），所以类别解析依次尝试：

1. 名字在任一输入字体的 cmap 里 → 直接用该码位类别；
2. 剥后缀 `.sc/.case/.dnom/.numr/.sinf/.lower/.cy/...` 再查（后缀可叠加）；
3. 解析 `uniXXXX` / `uXXXXX`；
4. 希腊字母名表（`alpha`…`omega`）→ letter；拉丁扩展名表（`AE/oe/Oslash/hbar/dotlessi/germandbls/…`）→ letter；
5. 名字含 `comb` 或在附标名表（`acute/grave/macron/cedilla/…`）→ mark；在标点名表（`colon/semicolon/parenleft/…`）→ other；
6. 单/双字符 ASCII 字母名（`A`、`AE`、`ij`）→ letter；
7. 都判不出 → 记进 `unresolved`，`--verbose` 下列出，**不静默当成无事**。

## 规则

「每个文种的基础字母必须源头一致；附标允许混搭。」

落到工具上：

- 默认 `--allow Latn`：拉丁的基字母本来就该是 Gowun，`Ǎ ǔ ș ţ ẹ` 这类借 `A u s t e` 属正常，不算违规。
- `--allow none`：严格模式，任何文种（含拉丁）借被顶掉的基础字母都算违规。
- `--allow all`：只做盘点，不做门禁。
- 附标（`uni0308`、`acutecomb`、`uni0304`）永远不判定违规，只计数。

## 用法

```bash
# 例行体检：拉一份成品、一份基底、一个 donor，带基线看前后
.venv/Scripts/python.exe src/ToolAnalyze/probe_script_mix.py \
    dist/FulinSemiFang-Regular.ttf \
    --base build/work/FulinSemiFang/inputs/ZhuqueFangsong.ttf \
    --donor external/Gowun-Batang/fonts/ttf/GowunBatang-Regular.ttf \
    --baseline baseline/FulinSemiFang-Regular.ttf

# 门禁：任何文种借到外来基字母即计违规，退出码 1
.venv/Scripts/python.exe src/ToolAnalyze/probe_script_mix.py ... --allow none --fail-on-mixed

# 落表：CSV 给 Excel，JSON 给后续脚本
... -o tmp/script-mix.csv --json tmp/script-mix.json
```

参数：

- `font`（位置参数）：待检查的成品。
- `--base`：基底，必需。自有文字的来源，也是「名字→码位」的第一份映射。
- `--donor`：可重复。每个 donor 的 cmap 与基底比对得出「被顶掉的名字」。不给就只做文种盘点，reuse 全 0。
- `--extra`：可重复。第三来源（FulinSemiFang 的 ChillKai），**不参与**「被顶掉」判定，只用来解析根名类别、以及解释成品里基底与 donor 都没有的码位。
- `--baseline`：旧版成品，多打印两列「基线 / 差」。
- `--exclude`：不打印的文种，`--exclude Latn` 只看非拉丁。
- `--fail-on-mixed`：有违规时退出码 1；`--verbose`：打印全量违规与判不出的根名。
- `-o/--csv`、`--json`：落盘。

## 输出

定长矩阵，与 `coverage_core.MATRIX_COLUMNS` 同一套做法（`MATRIX_COLUMNS` 里是列名）：

| 列 | 含义 |
|---|---|
| `script` | Unicode script code（`Hang/Hani/Zyyy/Latn/Grek/Cyrl/Kana/Hira`） |
| `codepoints` | 该文种在成品 cmap 里的码位数 |
| `composites` | 其中是复合字的个数（真正在「复用别人的轮廓」的候选） |
| `aliased` | 一个 glyf 挂多个码位的个数（正常构建应为 0，重名会被克隆） |
| `reuse_letters` | 借了被顶掉**基字母**的码位数 ← 判定依据 |
| `reuse_marks` | 只借了被顶掉**附标**的码位数（允许） |
| `self_drawn` | `codepoints - composites`，纯自绘 |
| `reuse_ratio` | `composites / codepoints` |
| `borrowed_roots` | `根名(码位数)` 按数量降序，用 `;` 连起来，直接看出是谁在借 |

CSV 带 UTF-8 BOM；JSON 另含 `replaced_names` 计数、`violations` 逐字清单、`unresolved_roots`。

## 边界

- **只有「名字相同」才算顶掉。** 如果 donor 用别的名字给出同一码位（构建里会克隆重名），本工具看不到——这种情况由 `probe_attribution.py` 的 `adopted_codepoints` 覆盖，两个工具的盲区正好互补，别用其一否定其二。
- **只查 `glyf` 复合引用。** `gvar`/`COLR` 之类的变形不算；拉丁基字母被整字替换属于 cmap 层面的问题，也归 `probe_attribution.py`。
- **附标不判违规是刻意的**，但 §「借附标」这一列要盯住：数值大说明该文种严重依赖外来附标，视觉上会看出风格夹生。
- **通用符号区（Zyyy）不做字母判定**：`︐ ︑ ︵ ︶ ﹙ ﹚` 这些竖排/兼容形式底座是 ASCII 标点，跟着横排走才对，判成违规是错的。
- **`unresolved` 要读到 0**：它表示名字表没覆盖到某个根，若该根正是被顶掉的基础字母，这类借用会被静默漏掉。`--verbose` 的 `unresolved` 为 0，上面的结论才完整。

## 实测（FulinSemiFang，Gowun 顶掉 665 个名字）

冻结前 → 冻结后（`build.py` 的 `FREEZE_RANGES` 生效）：

| script | 码位 | 复合 | 借基字母 | 借附标 |
|---|---|---|---|---|
| Hang | 11,324 | 0 | 0 → 0 | 0 → 0 |
| Hani | 11,293 | 0 | 0 → 0 | 0 → 0 |
| Zyyy | 1,049 | 31 → 30 | 0 → 0 | 2 → 2 |
| Latn | 667 | 89 | 87 → 87（允许） | 1 → 1 |
| Grek | 312 | 253 → 225 | **88 → 0** | 9 → 0 |
| Cyrl | 186 | 87 → 30 | **54 → 0** | 10 → 0 |
| Kana | 91 | 0 | 0 → 0 | 0 → 0 |
| Hira | 86 | 0 | 0 → 0 | 0 → 0 |

`--allow none --fail-on-mixed` 在冻结前退出码 1（229 个违规 = 87 + 88 + 54），冻结后退出码 0。字体里只有这 8 个文种，没有希伯来、亚美尼亚、泰文、格鲁吉亚、阿拉伯，所以不存在「没排查到的文种」。

方法与实现细节见 [`agents/design/FulinSemiFang.md`](../../../agents/design/FulinSemiFang.md) 的「基础字母必须同源」一节。
