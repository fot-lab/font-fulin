# UFO 树流式处理可行性调研

## 背景

- 前一篇调研（`GlyphsObjectTreeMemory.md`）确认峰值 ~1.1 GB = GSFont 树（~356 MB）+ ufoLib2 UFO 树 + fontmake 内部结构并存。本篇针对「UFO 树」专项调查：它在哪里被完整驻留、ufoLib2 自身的流式/惰性能力上限、以及哪些驻留还能流式化。
- 结论先行：**UFO 树的完整驻留已被现有流式物化 patch 消除大半（实测 -325 MB），残余仅在阶段一回退路径与编译进程的 `light_ufo`（空轮廓轻量树，量级小）**。UFO 侧已无大的可削减驻留，下一档收益在 GS 树逐字形释放（~300 MB，见前篇 P1 方向）。

## UFO 树驻留点盘点（全链路）

### 阶段一：Glyphs → UFO（子进程，`src/FontCompiler/source_glyphs.py`）

| 调用点 | 位置 | 加载方式 |
|---|---|---|
| 流式物化入口 | source_glyphs.py:45-53 | `build_master_ufos(..., stream_ufo_dir=...)`，glyphsLib patch 逐字形转换即落盘即驱逐 |
| 回退全量路径 | source_glyphs.py:54-66 | 捕获 `NotImplementedError` 后重跑无流式参数的调用，**ufoLib2 UFO 树完整驻留**（全部 glif 解析为 Glyph 对象），直到 `save_ufo_as` 写盘、函数退出才释放 |
| 子进程隔离 | source_glyphs.py:79-142 | `build_master_ufos_isolated` 独立进程执行；退出后 GSFont/UFO 全部释放，不进编译进程峰值 |

流式路径生效时，阶段一驻留的只有 UFO font 级数据（info/lib/features/groups/kerning）+ 被置为 `_GLYPH_NOT_LOADED` 的字形壳；真实轮廓 glif 逐个落盘即释放。

### 阶段二：UFO → TTF（编译进程）

| 调用点 | 位置 | 说明 |
|---|---|---|
| 构造轻量 UFO | skeleton.py:28-46（入口 pipeline.py:170） | `ufoLib2.Font.open(ufo_path, lazy=True)`，逐字形读 width/height/unicodes/anchors 构造 `light` UFO，读完即 `evict`（skeleton.py:41-44）。**但 `light_ufo` 本身是全量 UFO 树**（~13,922 个空轮廓 Glyph 对象），从 pipeline.py:170 驻留到 pipeline.py:199 PostProcessor 用完 |
| 骨架编译 | skeleton.py:49-56 | `ufo2ft.compileTTF(light_ufo, ...)`——ufo2ft 全程消费 ufoLib2 Font 对象，非 TTFont 直开 UFO |
| 分批轮廓 | outlines.py:76-82 | 每批 lazy open 新 UFO，`collect_glyphs` 只加载本批 + 组件闭包并逐个 evict（inventory.py:38-56），批结束 `del` + `gc.collect()`（outlines.py:100-101） |
| 批内小 UFO | inventory.py:67-74 | 纯内存自包含小 UFO（deepcopy info + 本批字形）供 `TTFPreProcessor`/`OutlineTTFCompiler` 消费 |
| production 收尾 | pipeline.py:197-199 | `PostProcessor(skeleton, light_ufo, glyphSet=glyph_set_of(light_ufo))`；`glyph_set_of`（skeleton.py:59-61）再构造一份全量 name→Glyph dict |

全仓 `ufoLib2.Font.open` 仅 3 处（skeleton.py:30、outlines.py:77、inventory.py:19），均 `lazy=True`。

### 驻留结论

- 编译进程中真实轮廓的 UFO 树**从未完整驻留**（逐批惰性 + 驱逐），峰值稳定 ~253-257 MB，主要来自骨架 TTFont（glyf 全量注入后驻留）+ 批次内 TTFPreProcessor 产物，与 batch_size 无关（README.md:104-111 已确认）。
- 编译进程内 UFO 树相关驻留仅剩 `light_ufo`（空轮廓轻量树）+ 瞬时批树。
- 完整 UFO 树驻留只剩阶段一子进程的**回退路径**（当前 FulinSemiFang 源不触发）。

## 现有流式机制（patch 现状）

### glyphsLib-streaming-ufo-write.patch（核心，改 `builders.py`）

- `UFOBuilder.__init__` 新增 `stream_ufo_dir`（builders.py:63、146-153），维护 `_stream_glyph_sets`（master_id → fontTools GlyphSet）、`_stream_categories`、`_stream_keep_glyphs` 等。
- 主层循环每转换完一个字形调 `_stream_write_glyph`（builders.py:334-335、410-462）：收集 GDEF 轻量元数据 → 首遇 master 时造最小 UFO 壳并开 GlyphSet → `glyph_set.writeGlyph` 直接写 glif → `ufo_layer._glyphs[name] = _GLYPH_NOT_LOADED` 驱逐（键保留、对象释放）。
- GS 侧同步释放：写盘后 `glyph._layers.clear()`（builders.py:343-346）；有补充层的字形先记入 `_stream_keep_glyphs` 豁免（builders.py:327-328）。
- `_stream_finalize`（builders.py:464-479）：写 contents.plist、把 staged 目录挂到 designspace、GDEF records 转分类表（不再依赖字形对象）。
- **guard（NotImplementedError）触发条件**：minimal 未开（:467-468）、bracket layers（:469-470）、color layer mapping（:471-473）、brace 等补充层第二遍（:399-401）、fontmake 侧仅支持 `ufo_structure == "package"`（font_project.py:355-356）。

### fontmake-streaming-ufo-save.patch（改 `font_project.py`）

- `build_master_ufos` 透传 `stream_ufo_dir`（font_project.py:322、354-371），取回 `streamed_dirs` 逐 UFO 传入 `save_ufo_as`（:405-413）。
- `save_ufo_as` 新增 `streamed_glyphs_dir` 分支（:269-286）：staged UFO **原地保存**——`font.save(path=None)` 只补写 font 级数据，ufoLib2 原地保存时 `Layer.write` 对 `_GLYPH_NOT_LOADED` 字形直接跳过（.venv ufoLib2 layer.py:368-386），已落盘 glif 不重读不重写；随后 `shutil.move` staged 目录到最终路径。

### 实测数字（朱雀 13,922 字形，Windows PeakWorkingSet，README.md:100-111）

| 场景 | Glyphs→UFO 子进程 | 编译进程 |
|---|---|---|
| `glyphsLib.load` + fontmake 原路径 | 1774 MB | 254 MB |
| 流式加载 + 原 UFO 物化 | 1451 MB | 257 MB |
| 流式加载 + 流式 UFO 物化 | **约 1127 MB** | 257 MB |
| 复用已生成 UFO（batch=500） | — | 253 MB |

等价性已有 `verify_stream_release_equiv.py`（staged glif 与非流式 UFO 字节级一致）与 `streaming_load_probe.py`（`glyphsLib.dumps` 相等）兜底。

## ufoLib2 自身的能力上限

- **读取侧惰性内建**：`Font.open(lazy=True)` 是默认值；未加载字形以 `_GLYPH_NOT_LOADED` 哨兵占位，访问时才解析 glif。本项目 `inventory.evict`（inventory.py:25-27）正是利用该私有机制实现读了即驱逐。
- **写入侧无公开流式 Writer**：`Font.save` 输入必须是内存 Glyph 对象。关键区别：
  - 原地保存（saveAs=False）：未加载字形直接跳过——patch 的原地补写依赖此行为；
  - **另存（saveAs=True）：未加载字形会被全部加载**——对驱逐态 UFO 做 save-as 会打回全量驻留。这是库行为上限，但链路已用「staged 目录 + 原地保存 + move」绕开。
- **可行的流式写出路**：绕过 ufoLib2 高层 API，直接用 fontTools `ufoLib.glifLib.GlyphSet.writeGlyph` 逐字形落盘（glyphsLib patch 已这么做，builders.py:458-461）。

## 可流式化 vs 不可行/低收益

### 还能做的

1. **阶段一回退路径消除（收益取决于触发频率）**：当前源不触发回退；若源引入 brace/color 层，子进程峰值回到 ~1451 MB。消除方式是逐类扩 guard——补充层字形的数据在 `glyph._layers.clear()` 时已被 `_stream_keep_glyphs` 豁免保住，第二遍转换可按需取回。风险：每类补充层的 UFO 表示与 color layer mapping 改写（builders.py:276-279）需单独验证，有字节级等价验证兜底。
2. **GS 树逐字形释放（前篇 P1，~300 MB）**：patch 已释放 GS 层内容，但 GSGlyph 壳 + `font.glyphs` OrderedDict 仍全程驻留（~677 MB，README.md:109）。从 `font.glyphs` 摘除整棵子树，需预扫描 metricsSource/组件依赖，回退路径与兼容性检查处加 guard。这是当前最大单项收益。
3. **`light_ufo` 轻量化（中等收益、低风险小改）**：`glyph_set_of`（skeleton.py:59-61）复制了一份全量 dict，可直接传 `light_ufo.layers.defaultLayer` 或惰性视图给 PostProcessor，消掉重复 dict。把 light_ufo 整个降级为度量表需改 ufo2ft 输入契约（compileTTF/PostProcessor 都要求 Font/GlyphSet），不推荐。

### 不值得做 / 不可行

1. **阶段二轮廓读取流式化**：已经流式（lazy + 批内闭包驱逐），峰值 257 MB 来自批次内驻留与骨架 TTFont，调 batch_size 无效（README.md:111）。继续压收益低。
2. **ufoLib2 全量 save-as 场景**：库行为上限（saveAs 强制全量加载），但链路已绕开，无剩余问题。
3. **font 级数据（features/kerning/groups/info/designspace）**：必须整体写出，但为文本量级（MB 级），流式化无意义。
4. **plain dict 中间层**：已被流式加载消除为瞬态（1774 → 1451 MB），前篇已结论不值得再投入。

## 结论

- UFO 树的内存问题本质上是「转换完即驱逐」已被 patch 实现并实测验证（-325 MB），两个残余驻留点量级都小：回退路径（当前不触发）与 `light_ufo`（空轮廓，数十 MB）。
- **不建议再对 UFO 树单独投入流式化改造**；下一档收益在 GS 树逐字形释放（~300 MB，见 `GlyphsObjectTreeMemory.md` P1 方向），以及 `glyph_set_of` 的小改进。
- 若未来源引入 brace/bracket/color 层，优先扩展流式 guard 而不是回退全量路径，否则子进程峰值将回退 ~325 MB。

## 复现方式

- `src/ToolAnalyze/verify_stream_release_equiv.py`：流式与非流式产物字节级等价验证。
- `src/ToolAnalyze/probe_glyphslib_memory.py`：分阶段 WS/peakWS 测量。
- `src/FontCompiler/README.md:100-111`：各场景实测峰值表。
