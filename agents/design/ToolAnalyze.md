# ToolAnalyze 简述

`src/ToolAnalyze` 是不进构建链路的一次性分析脚本集合，用来回答「这个字体够不够用」「这次改动是否等价」「内存花在哪」。产物与日志只写 `tmp/`、`log/`，不污染仓库。

## 三类用途

**字型覆盖检查**

统一的实现在 `coverage_core.py`，三个入口只是预设不同：

- `probe_coverage.py`：统一入口，默认统计全部 338 个 Unicode 区块与全部「非耗时」编码集；`--only` 按 key / 区块名 / 子串筛选，`--set` 指定编码集，`--all-sets` 才枚举 GB 18030 四字节区。
- `probe_script_coverage.py`：保留旧的「全区块」命令行。
- `probe_cjk_coverage.py`：CJK 预设，默认只看中日韩区块与中文相关编码集，可 `--all-blocks` 放宽。

数据与判定：

- 区块表来自 `data/Blocks-16.0.0.txt`（Unicode 16.0.0 Blocks.txt 原样落盘），覆盖 BMP、SMP、SIP、TIP、SSP、私用区与全部 CJK 扩展 A–I，不再维护手写子集。
- `data/` 同时保存数据来源的许可与版权声明原件：`www.unicode.org_terms_of_use.html`、`www.unicode.org_copyright.html`（两地址当前返回同一份 Terms of Use 页面）。
- 编码集按「地区 / 标准族」组织：GB 2312 / GBK / GB 18030（双字节 / 四字节 / 全量）、Big5 / Big5-HKSCS / CP950、JIS X 0201 / 0208 / 0212 / 0213、Shift_JIS / Shift_JIS-2004、EUC-JP / EUC-JIS-2004、KS X 1001 / EUC-KR / CP949 / Johab、ISO 8859 全系、Windows-1250–1258、KOI8-R/U、DOS 代码页、Mac 系列、TIS-620 / CP874 / Windows-1258。枚举方式是把候选字节序列交给 Python 解码器，能解码出的字符集合就是分母。
- 运行环境没有编解码器的标准（VISCII、TCVN 5712、CNS 11643、ISCII）在 `--list` 里明确标注，不伪造覆盖率。
- 覆盖率给两种分母：`span`（区块完整码位，含未分配）与 `assigned`（运行环境 `unicodedata` 已分配的码位）。后者随 Python 的 UCD 版本变化，比运行环境新的区块显示「—」。

输出结构：

- 结果统一为定长行矩阵，列见 `coverage_core.MATRIX_COLUMNS`：`kind, group, key, name, label, plane, start, end, span, assigned, covered, missing, coverage_span, coverage_assigned, sample_covered, sample_missing`。
- `-o/--csv PATH` 落 CSV（UTF-8 BOM，Excel 直接打开）；`--json PATH` 落含汇总、CJK 表意字合计与同一行矩阵的 JSON；程序内用 `CoverageReport.matrix()` 取二维数组，装了 numpy 可再取 `to_ndarray()` 结构化数组。

**产物一致性检查**

- `compare_build_outputs.py`：比对两次构建的字形顺序、`cmap`、`glyf` 坐标/端点/flags、`hhea` 五项、`upem`。
- `verify_pipeline_equiv.py`、`verify_stream_release_equiv.py`：验证流式路径与非流式路径的 UFO 产物逐文件字节一致，是 patch 化的回归依据。

**内存与流程探针**

- `probe_glyphslib_memory.py`、`probe_pipeline_steps.py`、`probe_merge_memory.py`、`streaming_load_probe.py`：分阶段测当前/峰值工作集，定位峰值跳变发生在哪一步。
- `probe_pipeline_memory.py`、`probe_propagate_ws.py`、`analyze_objtree.py`：抽样量化对象树为何远大于原始数据、高 RSS 是活数据还是分配器碎片。

结论只在文档与日志里沉淀（如 [`review/GlyphsObjectTreeMemory.md`](../review/GlyphsObjectTreeMemory.md)），脚本本身不承担构建职责。
