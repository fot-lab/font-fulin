# FontCompiler

把 Glyphs 源编译成单 master TTF，核心目标是**降低峰值内存**：不一次性把全部字形交给 fontmake，而是拆成「骨架 + 分批轮廓」。

## 为什么不用 fontmake 一条命令

`fontmake` 的 `<glyphs> -> ttf` 会走 `FontProject.build_ttfs` → `_iter_compile`，对每个 UFO 直接调用 `ufo2ft.compileTTF(ufo, ...)`，即**整层字形一次性**完成预处理（去重叠、cu2qu）、轮廓编译与特性编译。朱鹊约 1.39 万字形，峰值集中在这里。

本工具仍然复用 `external/fontmake`，但只复用其中不产生大峰值的部分：

- 复用 `FontProject.build_master_ufos`：Glyphs → UFO + designspace（`glyphsLib.load` + `to_designspace`），完成后即可释放 GSFont。
- 不复用 `save_otfs/_iter_compile/build_ttfs`，改为直接驱动 `ufo2ft` 的组成步骤。

## 流程

1. **阶段一（source_glyphs.py）**：`Glyphs -> UFO`，在**独立子进程**执行（`build_master_ufos_isolated`，直接调用 fontmake 的 `FontProject.build_master_ufos`）。产物落在 `work/masters`，并用 `masters.json` 记录，源文件未变化时复用。子进程退出即释放 GSFont / 全部 UFO 对象，使 glyphsLib 的峰值与轮廓编译进程隔离；子进程峰值单独回报。流式加载由**本项目追踪的上游 patch** 提供（见下节），两种源格式都覆盖：`.glyphspackage` 逐个 `.glyph` 解析，单个 `.glyphs` 先在 4 MB 窗口内切出 `glyphs` 数组里每个字形的字节区间，再逐段解析并转成 `GSGlyph`——两者都不让 `glyphsLib.load` 先把上万个中间 dict 全部驻留再一次性构造对象树。保存流程（designspace 先写、UFO 后写、`minimal=True`、`generate_GDEF=True`、`store_editor_state=False`、`ufo_structure=package`）保持 fontmake 原实现不变。
2. **阶段二 a（skeleton.py）**：构造「全字形、空轮廓」的轻量 UFO，编译字体骨架，一次得到字形顺序、`hmtx`、`cmap`、`name`、`OS/2`、`post`、GSUB/GPOS、kerning。
3. **阶段二 b（outlines.py）**：按 `--batch-size` 分批，每批新开惰性 UFO，只加载「本批 + 组件闭包」，跑 `TTFPreProcessor.process()` 与 `OutlineTTFCompiler.compile()`，把本批 `glyf` 写回骨架后立即释放。
4. **收尾（pipeline.py）**：`maxp.recalc` 重算字体包围盒与 maxp 指标；按最终轮廓重算 `hmtx` 左侧边距与 `hhea` 侧边距统计（骨架阶段的空字形会让 lsb 停留在 0）；最后统一做一次 production name 重命名，写临时文件后 `os.replace` 原子落盘。

`inventory.py` 负责按名读取字形并把 ufoLib2 的惰性缓存置回未加载状态，保证驻留内存只与批大小相关。

## 用法

```bash
python src/FontCompiler/cli.py \
  external/zhuque/src/ZhuqueFangsong.glyphspackage \
  -o build/inputs/ZhuqueFangsong.ttf \
  --work-dir build/inputs/work \
  --batch-size 500
```

也可以在 Python 中调用：

```python
from FontCompiler import compile_glyphs_to_ttf

compile_glyphs_to_ttf(
    "external/zhuque/src/ZhuqueFangsong.glyphspackage",
    "build/inputs/ZhuqueFangsong.ttf",
    batch_size=500,
)
```

### 直接从 UFO 编译（`compile_ufo_to_ttf`）

已经有 UFO（例如 `external/stixfonts/source/STIXTwoMath.ufo`）时用这条入口，跳过「Glyphs → UFO」阶段，直接从 master UFO 进阶段二：

```python
from FontCompiler import compile_ufo_to_ttf

compile_ufo_to_ttf(
    "external/stixfonts/source/STIXTwoMath.ufo",
    "build/inputs/STIXTwoMath.ttf",
    batch_size=500,
    compile_options={"removeOverlaps": False},
)
```

- 单 master：UFO 里 `fontinfo` 只有一个 master 时直接编译，不做实例选择与插值（Glyphs 多 master 的实例选取仍走 `compile_glyphs_to_ttf(..., instance=...)`）。
- `compile_options` 透传给 ufo2ft 的 `compileTTF`。STIX Two Math 的轮廓含 `qcurve` 段，而 `booleanOperations` 不支持 qcurve（`UnsupportedContourError`），因此这类源必须传 `removeOverlaps: False`；实测 6,760 字形约 32–33 秒、峰值内存约 88 MB（14 批 × 500）。
- 内部与 `compile_glyphs_to_ttf` 共用同一段实现（`_compile_ufo_to_ttf`），骨架、分批轮廓、收尾三步完全一致。

## 成品抽取与合并

除源码编译外，`FontCompiler` 还提供面向已编译 TTF 的流式工具，供 `FulinScriptKai` 这类「成品抽取 + 合并」的构建使用。

### `extract.py`

`extract_ttf(source, output, ...)` 从成品 TTF 抽取指定码位/字形，输出独立子集：

- 源字体以懒加载打开，按 `batch_size` 逐批复制 `glyf` 与 `hmtx`；每批处理完即把源字形恢复为原始字节，避免源表展开轮廓常驻。
- 选择集包含 `.notdef`、码位对应字形与复合字形的组件闭包。
- 可选 `unicodes`、`exclude_unicodes`、`keep_all_glyphs`、`copy_tables`、`drop_tables`、`upem`、`vertical_template`。
- 输出只保留必要表；布局表按需通过 `copy_tables` 保留，捐赠者通常丢弃布局表。
- 简单字形以原始字节落盘，只有复合字形展开并重写组件名。
- 先写 `.tmp` 再 `os.replace`，失败不会破坏已有产物。

实测量级：ChillKai 33,441 字形全量抽取约 31 秒、峰值约 268 MB；Cooper 398 个西文码位约 407 个字形，与 `fontTools.subset` 路径逐字形一致。

### `merge.py`

`append_ttf(base, donor, output, ...)` 把抽取后的捐赠者原地追加进基底，不复制基底：

- 基底与捐赠者都惰性打开；只更新 `glyf`、`hmtx`、`vmtx`、`cmap`、`post`、`maxp`、`head`。
- 重名字形沿用 `.1`、`.2`…… 规则，复合字形组件同步改名。
- `transform` 回调在落盘前执行，用于清理布局表、写元数据或最终校验；抛错则不写出文件。
- 基底原有布局表按字形名编译，追加字形不改变既有字形 ID。

### `FulinScriptKai` 用法

```bash
python src/FulinScriptKai/build.py \
  --chillkai build/inputs/ChillKai.ttf \
  --cooper external/Cooper/fonts/ttf/Cooper-Regular.ttf \
  --output-dir dist \
  --work-dir build/inputs/work \
  --batch-size 500 \
  --version 0.1.0
```

抽取产物落在 `--work-dir`，源文件未变化时复用；最终 TTF 原子写入 `--output-dir`。

## 批大小

**推荐每批 500 个字形，这也是默认值**：CLI 不传 `--batch-size`、Python 调用不传 `batch_size` 时都按 500 执行。

- 调小：批次更多、峰值内存更低、总耗时略增。
- 调大：批次更少、总耗时下降、峰值内存上升。
- 500 是实测下兼顾峰值内存与耗时的稳妥起点；朱鹊 13,922 字形约 28 批。

## 峰值内存观测

各阶段结束都会打印耗时与**截至该阶段的进程峰值工作集**（累计高水位，数值跳变处即内存来源）：

- `Glyphs→UFO 阶段`：子进程完成，`Glyphs→UFO 独立进程峰值内存约 … MB` 单独报告，不计入编译进程；
- `构造轻量 UFO` / `编译字体骨架` / `分批轮廓编译` / `收尾保存`：编译进程各阶段峰值。

实测（朱雀 13,922 字形，Windows，`PeakWorkingSet`）：

| 场景 | Glyphs→UFO 子进程 | 编译进程 |
| --- | --- | --- |
| `glyphsLib.load` + fontmake 原路径 | 1774 MB | 254 MB |
| 流式加载 + 同一 UFO 物化路径 | 1451 MB | 257 MB |
| 流式加载 + 流式 UFO 物化 | **约 1127 MB** | 257 MB |
| 复用已生成 UFO（batch=500） | — | 253 MB |

单文件 `.glyphs` 的收益更极端（Gowun Batang 源，12,585 字形 / 25,170 图层 / 5,091,763 个节点、114 MB 单文件，双 master）：

| 场景 | Glyphs→UFO 子进程 | 整链耗时 |
| --- | --- | --- |
| 整树解析（`glyphsLib.load` 全篇 OpenStep plist） | 2615 MB | 803 s |
| 字节区间流式加载 + 流式 UFO 物化 | **147 MB** | 734 s |

原因是双 master 的整树解析要同时驻留 2 × 12,585 个图层对象；流式路径按 `<master_id>` 分目录边转边落盘，驻留只与单个字形相关，峰值基本等于「文件窗口 + 一个 GSFont 外壳」。

拆解：原始 `glyphsLib.load` 单独就把工作集推到 1461 MB，因为它先把全部 `.glyph` 解析成 dict 列表、再一次性构造 GSGlyph 对象树，两套数据同时驻留；流式加载把这一步降到约 1072 MB。进一步把 UFO 物化流式化后，ufoLib2 字形对象转换完即落盘并驱逐，子进程峰值再降约 325 MB；剩余驻留主要是 GSFont 对象树（约 677 MB，转换过程中被 glyphsLib 反复需要），这是最后一层固有开销。

结论：调小 `batch_size` 只会增加批数、拉长耗时，不会降低这一峰值；真正有效的是流式加载和把阶段一隔离到子进程。

## 上游 patch 工作流

第三方库不 fork、也不把改动提交到子模块，而是以 patch 文件随本项目追踪：

- patch 存放于 `src/FontCompiler/patches/`，当前有四个：
  - `glyphsLib-streaming-package-load.patch`：在 `parser.py` 中加两条流式加载路径。① `load_glyphspackage_pipeline()`：对 `.glyphspackage` 逐字形流式解析，修复约 320 MB 的中间 dict 峰值；② `load_glyphs_file_pipeline()`：对单个 `.glyphs` 用 4 MB 窗口扫 `{}();"` 与转义切出 `glyphs = ( )` 里每个字形的字节区间（`GlyphSlice`），把数组挖空后交给 `openstep_plist` 得字体外壳，再逐段解析字形并同步抽 meta（组件/brace/color/smart/export/vert/corner）。两者字形顺序与内容均与原实现一致，且 `parse_glyph_file()` 同时接受 `GSGlyph` 与 `GlyphSlice`。
  - `glyphsLib-streaming-ufo-write.patch`：`to_designspace(..., stream_ufo_dir=...)` 流式 UFO 物化——每个字形转换完立即用 fontTools `GlyphSet.writeGlyph` 落盘并从内存驱逐（置 `_GLYPH_NOT_LOADED`），GDEF 分类改用转换期收集的轻量元数据。`mark_empty_master_glyphs()` 需要读已驱逐的字形，故流式模式下改为在该字形唯一一次完整驻留的时机（`_stream_write_glyph`）就地判定"非默认 master 里画空"的 sparse 标记，因此**多 master 可用**；仍要求 minimal=True、无 brace/bracket/color 层，否则抛 `NotImplementedError`。
  - `glyphsLib-streaming-pipeline.patch`：把 `stream_ufo_dir / stream_glyph_index / stream_glyph_meta` 贯通 `to_designspace` 的 builder 管线（font/features/groups/components 等），使各构建阶段都能读到流式元数据。
  - `fontmake-streaming-ufo-save.patch`：`build_master_ufos(..., stream_ufo_dir=...)` 接入流式物化；`save_ufo_as` 对已流式落盘的 UFO 改为原地保存剩余字体级数据后整体移动到最终路径，避免重写已落盘的 glif。
- `src/FontCompiler/patch_utils.py` 在构建前用 `git apply` 幂等应用 patch 到 `external/glyphsLib` 与 `external/fontmake` 工作树；`git apply --reverse --check` 成功即视为已应用，重复运行不会叠加。`apply_patches(require=True)` 供 CI 使用（子模块或 patch 缺失直接报错），`verify_patches()` 只读校验、不应用。
- **CI 职责**：`.github/actions/setup-font-build` 统一 checkout `external/fontmake` 与 `external/glyphsLib` 并应用 patch；各字体 workflow 只 checkout 自己需要的字体子模块，随后调用 `verify_patches()` 做硬校验——校验失败直接退出，不在 workflow 侧重贴补丁兜底。

- `src/FontCompiler/paths.py` 把 `external/fontmake/Lib` 与 `external/glyphsLib/Lib` **插到 `sys.path` 最前**（不再是 append），确保运行时导入的是打了 patch 的 external 源码，而不是 `.venv` 的 pip 包。CI 仍需 `pip install fontmake skia-pathops` 提供 `ufo2ft/openstep_plist` 等依赖。
- 子模块工作树会保持 patch 后的未提交改动，**这是本地常态**：不用还原，也**不要**在 `external/*` 下 commit。只有需要验证 patch 能从干净状态重贴时（如 CI 模拟、patch 更新后），才临时 `git -C external/glyphsLib checkout -- Lib/glyphsLib/parser.py` 还原，再跑一次构建确认 `apply_patches()` 能干净应用。
- 要更新 patch 时：修改子模块源码 → `git -C external/glyphsLib diff -- Lib/glyphsLib/parser.py > src/FontCompiler/patches/<name>.patch` → 在本地验证后随本项目提交 patch 文件。

依赖 `.venv` 中已有的 `ufo2ft/fonttools/ufoLib2/openstep_plist` 等运行库；`fontmake/glyphsLib` 本身以 patch 后的 external 子模块源码为准。

## 约束

- 当前只处理**单 master**；多 master 会在阶段一结束后报错。
- 不向 `external/` 子模块提交任何改动；上游改动只以 patch 文件形式随本项目追踪并在构建时应用。
- 输出是尽量与 fontmake 默认参数对齐的静态 TTF（去重叠、cu2qu、反向轮廓、production names 等）。
- 中间产物与状态集中在 `--work-dir`，源文件变化后自动重建 UFO。
