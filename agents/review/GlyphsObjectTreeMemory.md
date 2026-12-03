# Glyphs 对象树内存调研（FulinSemiFang 构建链路）

## 背景

- FulinSemiFang 构建链路已完成流式 patch 化：原始 dict 一次性驻留、UFO 一次性物化两个峰值节点均已改为逐字形流式处理。
- 剩余峰值约 1.1 GB（最新全量构建 707.8 s，流式加载 + 流式 UFO 物化阶段峰值 1127 MB）。为了判断「还能不能降、该往哪个方向降」，对对象树的构成做了实测调研。
- 调研脚本：`src/ToolAnalyze/analyze_objtree.py`（可复跑），抽样 Zhuque 源码包 `external/zhuque/src/ZhuqueFangsong.glyphspackage/glyphs/` 前 200 个 `.glyph` 文件，逐层测量 `sys.getsizeof` 深度遍历开销。

## 实测数据

- 磁盘 `.glyph` 文本：平均 1,041 B/字形，全量 13,922 字形约 14.5 MB。
- 解析为 plain dict（OpenStep → dict）：平均 9,849 B/字形，外推约 137 MB。
- GS 对象树（`GSGlyph` 及子树，deep size）：平均 25,594 B/字形，为 dict 的 2.6 倍，外推约 356 MB。
- 每字形平均对象构成：37.8 个 `GSNode`、2.6 个 `GSComponent`、1.8 个 `GSLayer`、1.3 个 `GSPath`、0.6 个 `GSAnchor`、0.3 个 `GSBackgroundLayer`。
- 峰值时刻的 ~1.1 GB = GSFont 树（~356 MB）+ ufoLib2 UFO 树 + fontmake 内部结构并存（`to_designspace` 后 GS 树与 UFO 树同时存活）。

## 对象树为什么大

- **Python 对象开销是主体，数据本身很小**：磁盘 14.5 MB 的文本变成对象图后膨胀 70+ 倍。glyphsLib 的 `GSBase` 系列类不是 `__slots__`，每个对象携带一个 `__dict__`（单个 100+ B）。
- **节点层是最大单项**：13,922 字形 × 37.8 节点 ≈ 52.7 万个 `GSNode`，每个节点 = 对象本体 + `__dict__` + `position` tuple（~72 B）+ 坐标 int + 父/层反向引用，仅节点层就 ~150 MB 量级。
- **元数据对象数量爆炸**：layer、anchor、component、userData、kerning group 等小对象每字形几十个，单个几十字节，乘上字形总数后不可忽略。
- **两棵树并存**：UFO 侧 ufoLib2 每 glyph 又是独立对象图（glif 内容再解析一层），`to_designspace` 之后 GSFont 树与 UFO 树同时存活，构成峰值的主体。

## 结论与方向

- 对象树大不是数据问题（源文件才 14.5 MB），是对象图表示的开销问题；继续压只能动对象图的生存期或表示方式。
- **逐字形释放 GS 树**（P1 方向）：转换完一个字形立即从 `font.glyphs` 摘除，把 ~356 MB 那份压到接近 0；UFO 侧已有流式落盘驱逐。风险点：GS 树被 designspace / features 二次遍历引用，摘除时机需逐处确认，此前评估为高风险故暂缓。
- **热类 `__slots__` 化**：可根治每对象 `__dict__` 开销，但属于上游侵入更深、易破坏序列化与反射逻辑的方案，不建议优先。
- 不值得再投入的方向：继续压 plain dict 阶段（已被流式加载消除为瞬态）、编译进程分批（已确认 257 MB 峰值来自批次内驻留，batch=500 已是合理折中）。

## GS 树二次遍历与逐字形释放可行性

问题：GS 树为什么「后续还要遍历」？逐字形释放后下游怎么办？源码查证结论如下。

- **356 MB 驻留不是「被遍历」，只是「没被释放」**：`font_project.py` 的 `build_master_ufos()` 里 `font` 是局部变量，`to_designspace` 返回后直到函数退出才被 GC；期间没有任何代码再按字形访问它。fontmake 侧全文 grep 证实：`to_designspace` 之后只碰 UFO/designspace。
- **转换前的 font 级全量遍历（跑完即不再需要）**：glyphOrder 提取（`font.py:138`）、kerning group 校验（`groups.py:55,115`）、feature glyphNames 集合（`features.py:217`）、smart components 预扫（`builders.py:239,316`）、source 预扫（`sources.py:155`）。这些全部发生在逐字形转换循环开始之前，此时树是完整的，不受释放影响。
- **转换后的二次遍历（原版有、流式路径已消除）**：GDEF 分类原本走 `font.glyphs`——我们的 patch 已改为转换期 records；`mark_empty_master_glyphs`、brace/color 层——流式 guard 直接抛 `NotImplementedError`。
- **逐字形转换期间唯一需要他人 GS 数据的场景**：普通组件走 `pen.addComponent(name, transform)`（`components.py:71`），不查 `font.glyphs`；color palette 组件分支会查（`components.py:60`）但已被 guard 拒绝。残余风险是 metricsSource / anchor 对齐的跨字形查找（`glyph.py`、`components.py`），最稳妥做法是预扫描组件与 metricsSource 依赖图，只释放「不再被引用」的字形。
- **释放实现**：在流式转换循环内，每个字形转换 + 落盘完成后从 `font.glyphs`（OrderedDict）摘除。GS 子树是自包含的（parent 反向引用随子树一起释放），摘除即整体可回收。font 级数据（features、kerning、info）在转换时已写入 UFO/designspace，不在释放范围，也不是体积大头。
- **回退路径不受影响**：捕获 `NotImplementedError` 后回退到全量路径会重新 `load` 整树，与释放逻辑互不干扰；但需在 patch 中为「多 master 兼容性检查（Enforce Compatibility Check）」这类后处理遍历加 guard 或显式不支持。
- **预期收益**：GS 树 ~356 MB 从「全程驻留」变为「循环开始时的瞬时峰值 + 单字形驻留」，UFO 侧已有流式落盘驱逐，理论峰值可再降 300 MB 左右，逼近 UFO 树 + fontmake 结构的下限。

## 实施结果：逐字形 GS 释放 patch（2026-12-02）

- **实现**：扩展 `glyphsLib-streaming-ufo-write.patch`。`UFOBuilder` 新增 `_stream_keep_glyphs` 集合；主转换循环中，有 supplementary 层（brace/bracket/color/background）的字形登记保留，其余字形在其 master 层全部写入磁盘后立即 `glyph._layers.clear()` 释放轮廓数据。GSGlyph 外壳（name、kerning group 等 font 级属性）保留，供循环后的 to_ufo_groups / features glyphNames / color 扫描 / brace designspace source 扫描使用。
- **验证**：干净子模块重贴 + 幂等通过；mini fixture 流式与非流式 UFO 逐文件字节一致（含组件字形与 supplementary 层字形）；全量真实构建（stream4）产物与 stream3 逐字形比对（顺序、cmap、glyf 坐标/端点/flags/bounds/program、hhea 五项、upem）全部 PASS；总耗时 759.2 s。
- **峰值未降的原因**：Glyphs→UFO 子进程峰值 1129 MB ≈ stream3 的 1127 MB。实测确认峰值出现在**流式加载完成的瞬间**——整棵 GS 树（~356 MB）刚建好、尚未开始转换时，逐字形释放只作用于转换循环内，救不到这个峰值点。释放的意义是压低转换后半段与保存期的常驻内存，且为下一步扫清障碍。
- **下一步（若要真正压峰值）**：把「加载」与「转换」流水线化——第一遍只对 `.glyph` 文件做轻量 dict 扫描提取 font 级元数据（glyphOrder、kerning attrs、component names、brace/color/corner hints），第二遍逐字形「解析 → 建 GSGlyph → 转换 → 释放」，GS 树从整树驻留降为单字形驻留，理论峰值可逼近 UFO 元数据下限。工程量较大，需要新 patch。

## 实施结果：全流式 pipeline patch（2026-12-02 第二轮）

按「从根源上消灭全树构建」的要求，实施了完整的解析↔转换流水线化，GS 树在任意时刻都不再完整驻留：

- **新 patch `glyphsLib-streaming-pipeline.patch`**（加上对既有三个 patch 的扩展），核心机制：
  - `parser.load_glyphspackage_pipeline()`：只解析 fontinfo 得到 GSFont 外壳（glyphs 为空）+ 字形索引 `[(name, path)]` + 元数据记录（组件名、kerning group、corner/vert 标记、brace/color palette/smart 组件、export 标志），全部来自对 `.glyph` 原始 dict 的标量扫描，不建 GS 对象。
  - `_LazyGlyphsMap`：按需从 `.glyph` 文件解析 GSGlyph（带 LRU 缓存上限 2048），替代全树 dict。
  - **锚点传播流式化**：复用 `propagate_all_anchors_impl` 的遍历函数，但驱动循环改为元数据驱动的 depth 排序（复制 `compute_max_component_depths` 语义），惰性字形映射按需解析 base 字形；计算出的锚点状态存 `_stream_done_anchors`，转换时注入合成字形（精确镜像原 write-back 条件：仅含组件字形）。
  - **全部全树预扫描替换为元数据记录**：glyphOrder（font.py）、corner components（font.py）、vhea vert 检查（builders.py）、color palette 兼容性警告（color_layers.py）、kerning groups + RTL（groups.py）、brace designspace source 扫描（sources.py）、features include 展开的 glyphNames（features.py）。
  - **转换循环惰性化**：主循环逐字形「解析 → 注入锚点 → 转换 → 落盘 → 释放」，`font._glyphs` 只保留单字形窗口（供 metricsSource 等同字形查找）。
  - 显式拒绝：smart components、`UFO_ORIGINAL_KERNING_GROUPS`（roundtrip 数据）。
- **实测（13,922 字形全量）**：
  - Glyphs→UFO 子进程峰值 **368 MB**（stream3/stream4 的 1127/1129 MB → 降 68%，逼近理论下限）
  - 总耗时 740.2 s（vs stream4 759.2 s，惰性解析的开销被释放收益抵消）
  - 产物与 stream3 基准逐字形比对（顺序、cmap、glyf 坐标/flags/bounds、hhea 五项、upem）**全部 PASS**
  - mini fixture 管线 vs 非流式字节一致 PASS；干净子模块重贴 + 幂等 PASS
- **剩余 368 MB 的构成**：font 外壳 + 元数据 + done_anchors（全字形锚点状态，小对象）+ LRU 缓存 + UFO 元数据树 + fontmake 结构。锚点状态如需再压可改为按需重算，但量级已小。

## 实施结果：propagate 驱动集裁剪（2026-12-02 第三轮）

对「剩余 368 MB 里 dict 树还有没有优化空间」的追查结论：**大头不是元数据 dict（全量仅 6.6 MB），而是锚点传播阶段的字形解析集与 LRU 缓存**。实测拆解（`probe_pipeline_steps.py`）：

- 加载阶段峰值仅 65.6 MB：glyph_index 3.0 MB、meta 3.6 MB、GSFont 外壳 ~0。
- 峰值全部出现在 propagate 阶段（65.6 → 362 MB），而 `done_anchors` 仅 5.1 MB。
- 根因一：propagate 循环按 depth 排序遍历**全部 13,922 个字形**，但锚点传播只需合成字形（1,446 个）及其传递闭包内的 base 字形——12,000+ 个简单字形被白解析。
- 根因二：`_LazyGlyphsMap` LRU 缓存默认 2048，实测驻留 ~210 MB（缓存中持有完整 GSGlyph 子树）。
- gc 验证：propagate 结束后 gc.collect() 后 GS 对象计数归零（仅余 4,664 个 GSAnchor），说明峰值是解析集本身而非环引用泄漏。

修复（扩展 `glyphsLib-streaming-ufo-write.patch`）：

- `_depth_sorted_names_from_meta` 先从组件记录计算「合成字形 ∪ 传递 base 闭包」needed 集合，只迭代该集合。
- LRU 缓存默认 2048 → 256（可用环境变量 `STREAM_CACHE_LIMIT` 覆盖）。

实测（13,922 字形全量，stream6）：

- Glyphs→UFO 子进程峰值 **175 MB**（368 → 再降 52%；与最初 1774 MB 相比累计降 90%）
- 该阶段耗时 90.9 s（比上一轮 119.5 s 更快，因少解析 1.2 万字形）
- 总构建 690.0 s；产物与 stream3 基准逐字形比对 **PASS**（Regular + Bold）
- mini fixture 等价 PASS；干净子模块重贴 + 幂等 PASS

剩余 175 MB 构成：Python 解释器 + 库加载基线 ~50 MB、字形索引 + 元数据 ~7 MB、done_anchors ~5 MB、其余为转换期 ufoLib2/designspace/fontmake 工作结构。元数据 dict 已无进一步优化价值；要再降只剩减少基线依赖或更激进的 streaming 设计，收益有限。

## 复现方式

- 运行 `src/ToolAnalyze/analyze_objtree.py`（.venv 环境），输出抽样均值、对象计数与全量外推。
- 脚本要点：用 `glyphsLib.parser.Parser(current_type=GSFont)` 且 `format_version = 3` 构建单字形 GS 树；`format_version` 不设为 3 时 `GSNode.read`（字符串形式）会因 Glyphs 3 的 `[x, y, type]` 数组节点而崩溃。
