# 上游依赖 patch 原则（FontCompiler）

## 适用范围

`external/` 下的第三方库（glyphsLib、fontmake 等）是本项目的依赖来源，不 fork、不维护分支。当我们必须侵入上游源码才能达成目标时（典型场景：把一次性全量加载改成流式以降低峰值内存），一律采用本文档的 patch 工作流。

## 核心约定

- **patch 是本项目的源码资产**：以文件形式保存在 `src/FontCompiler/patches/`，随本项目提交、review、追踪版本；每个 patch 说明目的、上游版本、验证方式。
- **不向上游子模块提交**：`external/glyphsLib`、`external/fontmake` 是 git 子模块，本地工作树可以修改并保留，但**永远不要在子模块内 commit**。`git -C external/glyphsLib status` 出现 `M` 是预期状态。
- **用子模块 git diff 生成 patch**：修改子模块源码后执行 `git -C external/glyphsLib diff -- Lib/glyphsLib/parser.py > src/FontCompiler/patches/<name>.patch`。patch 路径基准是子模块根目录，便于 `git apply` 直接使用。
- **本地保留修改，按需恢复**：日常开发不还原子模块。只有需要验证「从干净状态重贴」时（patch 更新后、CI 行为复核、切换上游版本），才 `git -C external/glyphsLib checkout -- <path>` 还原，再跑构建确认 patch 能干净应用并产生一致产物。
- **构建时幂等应用**：`src/FontCompiler/patch_utils.py` 集中声明 patch 清单；`git apply --reverse --check` 成功视为已应用并跳过，否则先 `--check` 再应用。重复执行构建不会叠加 patch。
- **运行时必须导入 patch 后的源码**：`src/FontCompiler/paths.py` 把 external 的 `Lib` 目录 `insert(0)` 到 `sys.path` 最前。此前用 `append` 导致实际导入 `.venv` 的 pip 包，patch 完全不生效——这是采用 patch 方案的前提，改动上游前务必确认导入源。
- **依赖安装与源码来源分离**：CI 仍可用 `pip install fontmake skia-pathops` 提供 `ufo2ft`、`openstep_plist`、`fontTools` 等运行库；`fontmake/glyphsLib` 本身以应用了 patch 的 external 子模块源码为准。

## 变更流程

- 在子模块工作树直接修改上游源码，本地保留改动。
- 用 `git -C <submodule> diff -- <path> > src/FontCompiler/patches/<name>.patch` 刷新 patch。
- 若改动较大，先临时还原子模块并执行 `apply_patches()`，确认 patch 能从干净状态重贴；之后由构建流程再次应用，保持本地为 patch 状态。
- 跑真实构建验证产物一致性：新旧基底与成品逐字形比对字形顺序、cmap、`glyf` 坐标/端点/flags、`hhea` 五项、`upem`，并记录峰值内存与耗时。
- 通过后随本项目提交 patch 文件、应用逻辑与文档；子模块内的改动留在本地，不进入提交。

## 流式化目标

- 识别「一次性把全部字形/对象吃进内存」的节点，优先处理峰值贡献最大的部分，把全量构造改为逐项解析、逐项转换、立即释放中间对象。
- 流式化必须保持输出等价：字形顺序、内容、度量与原实现逐字形一致；排序语义（如 `glyphorder`、无引号 glyphname）不能被破坏。
- 对库固有、无法在不重写上游的前提下流式化的全量对象树，明确记录源码证据与量级，避免反复尝试无效方向。
- 阶段级峰值日志是定位手段：先看跳变发生在哪个阶段，再决定是本项目改分批，还是以 patch 改上游。

## 已有 patch

- `glyphsLib-streaming-package-load.patch`：修改 `glyphsLib/parser.py` 的加载层。
  - `.glyphspackage`：逐个 `.glyph` 解析并转成 `GSGlyph` 后立即释放 dict，避免原始实现先把 13,922 个 dict 全部驻留。实测单这一步工作集 1461 MB 降到 1072 MB。
  - 单文件 `.glyphs`：`openstep_plist` 没有增量接口，改在字节层解决——4 MB 窗口内用正则跳分隔符、配一个跨块字符串/转义状态机，切出 `glyphs = ( … )` 里每个字形的 `GlyphSlice(start, end)`；把该数组挖空成 `glyphs = ()` 后交给原解析器只构造字体外壳（familyName/upem/master id/features/instances），字形则逐段解析，meta（组件、export、vert、corner）在解析同时抽出。Gowun Batang 12,585 字形 / 双 master / 114 MB：整树解析 2615 MB → 147 MB，扫描 8.9 s。
