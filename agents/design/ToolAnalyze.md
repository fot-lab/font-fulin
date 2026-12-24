# ToolAnalyze 简述

`src/ToolAnalyze` 收集不参与构建链路的分析脚本，用来回答「这个字体够不够用」「这次改动是否等价」「这些码位是谁给的」「内存花在哪」。产物与日志落在 `tmp/`、`log/`。

## 用途一览

**字型覆盖检查**

统一的实现在 `coverage_core.py`，四个入口只是预设不同：

- `probe_coverage.py`：统一入口，默认统计全部 338 个 Unicode 区块与全部「非耗时」编码集；`--only` 按 key / 区块名 / 子串筛选，`--set` 指定编码集，`--all-sets` 才枚举 GB 18030 四字节区。
- `probe_script_coverage.py`：保留旧的「全区块」命令行。
- `probe_cjk_coverage.py`：CJK 预设，默认只看中日韩区块与中文相关编码集，可 `--all-blocks` 放宽。
- `probe_gb_coverage.py`：国标预设，默认只跑 GB 2312 / GBK / GB 18030 三套、不打印区块表；常与 `--missing` 一起用来出缺字台账。

数据与判定：

- 区块表来自 `data/Blocks-16.0.0.txt`（Unicode 16.0.0 Blocks.txt 原样落盘），覆盖 BMP、SMP、SIP、TIP、SSP、私用区与全部 CJK 扩展 A–I，不再维护手写子集。
- `data/` 同时保存数据来源的许可与版权声明原件：`www.unicode.org_terms_of_use.html`、`www.unicode.org_copyright.html`（两地址当前返回同一份 Terms of Use 页面）。
- 编码集按「地区 / 标准族」组织：GB 2312 / GBK / GB 18030（双字节 / 四字节 / 全量）、Big5 / Big5-HKSCS / CP950、JIS X 0201 / 0208 / 0212 / 0213、Shift_JIS / Shift_JIS-2004、EUC-JP / EUC-JIS-2004、KS X 1001 / EUC-KR / CP949 / Johab、ISO 8859 全系、Windows-1250–1258、KOI8-R/U、DOS 代码页、Mac 系列、TIS-620 / CP874 / Windows-1258。枚举方式是把候选字节序列交给 Python 解码器，能解码出的字符集合就是分母。没有对应编解码器的一类标准（通用规范汉字表、IICore）按 `data/` 下的码位清单统计：`ListSpec` 记文件名与级别列，清单每行「码位 + 级别」，`TGH` / `TGH-1/2/3`、`IICore` / `IICore-A/B/C` 由此定义，`--set` 里与编码集同名使用。
- 运行环境没有编解码器的标准（VISCII、TCVN 5712、CNS 11643、ISCII）在 `--list` 里明确标注，不伪造覆盖率。
- 覆盖率给两种分母：`span`（区块完整码位，含未分配）与 `assigned`（运行环境 `unicodedata` 已分配的码位）。后者随 Python 的 UCD 版本变化，比运行环境新的区块显示「—」。
- 国标三套的分母是 7,445 / 21,791 / 1,111,936。GB 18030 的四字节区覆盖全部 Unicode（含未分配与私用区），行尾覆盖率天然极低，看缺字拆分比看百分比有意义，因此 `--missing` 会把缺口按「汉字 / 非汉字」和区块拆开。

输出结构：

- 结果统一为定长行矩阵，列见 `coverage_core.MATRIX_COLUMNS`：`kind, group, key, name, label, plane, start, end, span, assigned, covered, missing, coverage_span, coverage_assigned, sample_covered, sample_missing`。
- `-o/--csv PATH` 落 CSV（UTF-8 BOM，Excel 直接打开）；`--json PATH` 落含汇总、CJK 表意字合计与同一行矩阵的 JSON；程序内用 `CoverageReport.matrix()` 取二维数组，装了 numpy 可再取 `to_ndarray()` 结构化数组。
- `--missing PATH` 额外落完整缺字清单 CSV（列见 `coverage_core.GAP_COLUMNS`：`encoding, group, name, total, missing_total, codepoint, char, han, block, block_name`），并打印每套的汉字 / 非汉字拆分与缺口最集中的区块；`--missing-limit N` 控制每套最多导出多少行（GB 18030 全量约 108 万行）。
- `--no-blocks` 跳过区块表，只出编码集结果；`--gb` 等价于 `--set GB2312,GBK,GB18030`。

**来源归属检查**

`probe_attribution.py` 回答「成品里每个码位是谁给的」：给定成品、基底、donor 三份字体，按合并规则把成品 cmap 拆成「donor 采用」与「基底保留」，并列出 donor 有、成品却没有的码位。

- 规则用参数表达：`--keep U+3000` 表示即便 donor 有也不采用（全角空格必须恒 1 em 就是一例）；韩文单独算一条通道，donor 的韩文码位出现在成品里就算 donor 提供，否则计入未采用，因此「韩文整批关掉」的构建也自然对得上。`--hangul` 可改韩文区间，默认与 `src/FulinSemiFang/build.py` 的 `HANGUL_RANGES` 一致。
- 自洽校验四条：成品 ⊆ 基底 ∪ donor、规则判定的采用项都在成品里、基底保留 ⊆ 基底、基底保留 = 基底 − 被 donor 顶掉。任何一条不符都会打印「不符」并以退出码 1 结束。
- `--extra` 声明第三个来源（可重复），用于 FulinSemiFang 引入额外来源后的成品（如 `--chillkai-digits` 的带圈带点数字、`--stix-math` 的数学运算符区）：只有「基底与 donor 都没有」的那部分码位算额外来源提供，它既不破坏 `基底保留 ⊆ 基底`，也不再被报成孤儿；矩阵与 JSON 多一列 `extra`。
- `--noncjk` 只统计非 CJK 区（排除表意字、假名、韩文、注音、汉文训读，CJK 符号和标点保留），用于看清西文、希腊、西里尔、标点、符号这些「非汉字底盘」到底由谁提供。
- `-o/--csv` 出逐区块矩阵（`base / donor / overlap / donor_adopted / donor_unused / base_surviving / final`），`--dump-dir` 出范围压缩的逐码位清单，`--json` 出汇总 + 校验 + 矩阵 + 未采用清单。

例（FulinSemiFang）：

```bash
.venv/Scripts/python.exe src/ToolAnalyze/probe_attribution.py \
    dist/FulinSemiFang-Regular.ttf \
    --base build/work/FulinSemiFang/inputs/ZhuqueFangsong.ttf \
    --donor external/Gowun-Batang/fonts/ttf/GowunBatang-Regular.ttf \
    --keep U+3000 --noncjk -o tmp/attribution.csv
```

对应的实测结论见 [`review/FulinSemiFangCoverageAttribution.md`](../review/FulinSemiFangCoverageAttribution.md)。

**文种同源检查**

`probe_script_mix.py` 按 Unicode 文种追到组件根，查成品里有没有哪个文种的基础字母被外来来源混入（cmap 上看不见的替换：基底用拉丁字形拼出西里尔与希腊）。默认 `--allow Latn`，`--allow none --fail-on-mixed` 可当门禁。判据与实测见 [`manuals/script-mix.md`](../../src/ToolAnalyze/manuals/script-mix.md)。

**通用比对与字面抽取**

- `compare_fonts.py`：任意两字体的按节差异——`upm / glyphs / cmap / outlines / hmtx / layout / names`，节可单选，`--chars` 限定字，`--json` 落盘，`--fail-on-diff` 当门禁。轮廓比的是原值（坐标 + 端点 + flags / 复合组件序列），不是渲染采样，所以不会被曲线离散差异误伤。以前按目标各写一份、比法各异的那几套比对，现在都走同一套口径。
- `extract_face.py`：TTC / OTC 按序号或 family 片段取面另存，抽完自检「不再是集合」「表目录 4 字节对齐」。只取面，不改轮廓与 cmap。
- 按节口径、边界与实测见 [`manuals/compare-fonts.md`](../../src/ToolAnalyze/manuals/compare-fonts.md)、[`manuals/extract-face.md`](../../src/ToolAnalyze/manuals/extract-face.md)。

**字形度量统计**

- `probe_glyph_height.py` 新增取样范围：`--chars` / `--codepoints` / `--range` / `--set`（复用 `coverage_core` 的编码集与码位清单定义）/ `--by-block`（按区块分组各出一张表），并单列「指定码位里字体没有的」。统计量不变，仍是 bbox 与 advance 的 count / 范围 / mean / median / mode / p10–p90。
- `probe_vertical_bands.py` 管按字符类别的纵向 band 与两字体之间的变换反解（`--derive`），`compare_bbox.py` 管逐字 bbox 与变换后理论值核对。三者分工写在 [`manuals/glyph-height.md`](../../src/ToolAnalyze/manuals/glyph-height.md)。
- `probe_digit_metrics.py` 专管数字：逐码位列 advance、`lsb`、墨迹框、墨宽，以及「墨迹中心 − advance/2」这个偏移；`--donor` 并排供体原值与 `× scale` 后的换算偏移（scale 由 `--base` 走构建脚本的 `_donor_params()` 反算，或 `--scale` 直接给），`--figures` 另查 GSUB 九个数字特性里仍指向数字的替换与 `.tf/.osf` 变体的 advance。统一字宽的判据是「等宽 + 偏移等于供体换算值」，可以逐码位核对。见 [`manuals/digit-metrics.md`](../../src/ToolAnalyze/manuals/digit-metrics.md)。

**门禁复跑**

- `verify_workflow_gates.py`：把 workflow 步骤内 `python - <<'PY'` 的片段按步骤抽到 `tmp/gates/`，`--replace OLD=NEW` 改产物路径后在本地执行，逐段给通过 / 失败。CI 门禁写进 YAML 之后，本机即可复核；依赖前序 shell 动作（`mkdir`、下载 artifact）的片段需要人工备好环境再跑。见 [`manuals/workflow-gates.md`](../../src/ToolAnalyze/manuals/workflow-gates.md)。

**缺口归因**

- `probe_gap_fill.py`：输入码位集合（`--missing` 读 `probe_coverage.py --missing` 的 CSV，或 `--chars` / `--codepoints` / `--range`），逐候选报「有没有、挂什么字形名、advance、包围盒」，`--expect-advance` 另计达标数，`--exclude-covered-by` 先剔已覆盖。`probe_gb_gap_arphic/external/metrics`、`probe_gowun_gap` 那几条把候选写死在代码里的分支，改由 `--font` 重复给。

**制表符验收**

- `verify_symtab.py`：`coverage / advance / bands / bbox / stroke / connectivity` 六项可选。带心与线型复用 `probe_symtab_centers.py` 的量法（同一套扫描线函数），本工具只判定不拟合；默认只报数，`--center-x/--center-y`、`--expect-thin/--expect-heavy`、`--box`、`--strict` 才升级为判定。连通性按 1 em 行距渲 3×3 网格数连通域，需 `--ref` 做「不差于源」的相对比较。

**产物一致性检查**

- `compare_build_outputs.py`：比对两次构建的字形顺序、`cmap`、`glyf` 坐标/端点/flags、`hhea` 五项、`upem`。
- `verify_pipeline_equiv.py`、`verify_stream_release_equiv.py`：验证流式路径与非流式路径的 UFO 产物逐文件字节一致，是 patch 化的回归依据。

**内存与流程探针**

- `probe_glyphslib_memory.py`、`probe_pipeline_steps.py`、`probe_merge_memory.py`、`streaming_load_probe.py`：分阶段测当前/峰值工作集，定位峰值跳变发生在哪一步。
- `probe_pipeline_memory.py`、`probe_propagate_ws.py`、`analyze_objtree.py`：抽样量化对象树为何远大于原始数据、高 RSS 是活数据还是分配器碎片。

结论只在文档与日志里沉淀（如 [`review/GlyphsObjectTreeMemory.md`](../review/GlyphsObjectTreeMemory.md)），脚本本身不承担构建职责。
