# ToolAnalyze 简述

`src/ToolAnalyze` 是不进构建链路的一次性分析脚本集合，用来回答「这个字体够不够用」「这次改动是否等价」「内存花在哪」。产物与日志只写 `tmp/`、`log/`，不污染仓库。

## 三类用途

**字型覆盖检查**

- `probe_script_coverage.py`：按全部 Unicode 区块统计覆盖，输入可为 `.glyphspackage`、`.glyphs`、UFO 目录或 TTF/OTF/TTC，判断假名、韩文等区块是否齐全。
- `probe_cjk_coverage.py`：聚焦 CJK，给出扩展 B–H 覆盖与 GB2312 / GBK / GB18030 双字节区 / Big5 / Big5-HKSCS 等**实际交付字符集**的缺口数与缺字示例。

**产物一致性检查**

- `compare_build_outputs.py`：比对两次构建的字形顺序、`cmap`、`glyf` 坐标/端点/flags、`hhea` 五项、`upem`。
- `verify_pipeline_equiv.py`、`verify_stream_release_equiv.py`：验证流式路径与非流式路径的 UFO 产物逐文件字节一致，是 patch 化的回归依据。

**内存与流程探针**

- `probe_glyphslib_memory.py`、`probe_pipeline_steps.py`、`probe_merge_memory.py`、`streaming_load_probe.py`：分阶段测当前/峰值工作集，定位峰值跳变发生在哪一步。
- `probe_pipeline_memory.py`、`probe_propagate_ws.py`、`analyze_objtree.py`：抽样量化对象树为何远大于原始数据、高 RSS 是活数据还是分配器碎片。

结论只在文档与日志里沉淀（如 [`review/GlyphsObjectTreeMemory.md`](../review/GlyphsObjectTreeMemory.md)），脚本本身不承担构建职责。
