# ToolAnalyze 使用手册（索引）

这里放单个工具的**方法学与完整用法**。`src/ToolAnalyze` 的脚本各有各的判定前提，光看 `--help` 看不出「为什么这样判、什么时候会误判」，这些内容集中写在这里，避免把设计文档撑成说明书。

- 设计概览与用途分类：[`agents/design/ToolAnalyze.md`](../../../agents/design/ToolAnalyze.md)
- 本目录只讲「怎么用、判据是什么、边界在哪」，不讲构建。

## 现有手册

| 手册 | 对应脚本 | 一句话 |
|---|---|---|
| [script-mix.md](script-mix.md) | `probe_script_mix.py` | 按 Unicode 文种排查成品字体里「基础字母被外来来源混入」的码位 |
| [compare-fonts.md](compare-fonts.md) | `compare_fonts.py` | 任意两字体的按节差异：UPM / 字形集 / cmap / 轮廓 / 度量 / 布局 / name |
| [gap-fill.md](gap-fill.md) | `probe_gap_fill.py` | 一批缺字在多个候选字体里谁有、advance 达不达标 |
| [symtab-verify.md](symtab-verify.md) | `verify_symtab.py` | 制表符区验收：覆盖、advance、带心、出界、粗细、连通性 |
| [glyph-height.md](glyph-height.md) | `probe_glyph_height.py` | 按字符集 / 区块 / 手挑字符量 bbox 与 advance 分布 |
| [digit-metrics.md](digit-metrics.md) | `probe_digit_metrics.py` | 数字的 advance / 墨迹框 / 墨迹偏移，与供体换算值并排，另查 GSUB 数字特性 |
| [workflow-gates.md](workflow-gates.md) | `verify_workflow_gates.py` | 把 workflow 里内嵌的门禁片段抽出来在本地复跑 |
| [extract-face.md](extract-face.md) | `extract_face.py` | 从 TTC / OTC 抽出单个字面另存 |

## 新增手册的写法

一个脚本一份 `kebab-case.md`，和脚本名对得上（`probe_script_mix.py` → `script-mix.md`），固定写这几节：

1. **要回答的问题**：一句话，说清它替代了哪种手工排查。
2. **判据**：判定链逐步写，包括每个阈值、每个名字表的来历。
3. **用法**：可直接复制的命令行，含真实路径与真实输出。
4. **输出**：列名逐个解释；CSV / JSON 的字段。
5. **边界**：已知误判、不覆盖的情况。
6. **实测**：贴真实跑出来的数字，指向 `agents/review/` 里的结论文档，不在这里复制结论。

加完在本文的表格里补一行。
