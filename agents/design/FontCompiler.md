# FontCompiler 简述

`src/FontCompiler` 把 Glyphs 源（`.glyphspackage` / `.glyphs`）编译成单 master TTF，核心不是「能编译」，而是**把 fontmake 与 glyphsLib 的全量流程流式化，压低构建峰值内存**。

## 主要工作

- **阶段一：Glyphs → UFO**，放在独立子进程里跑 `FontProject.build_master_ufos`，进程退出即释放 GSFont；加载与 UFO 物化改为逐字形流式（`.glyphspackage` 读一个 `.glyph` 转一个 `GSGlyph`；单个 `.glyphs` 先按字节窗口切出每个字形的区间再逐段解析；写一个 glif 就从内存驱逐），不再先驻留上万个 dict 再整体建对象树。实测子进程峰值：朱雀 `.glyphspackage`（13,922 字形、单 master）1774 MB → 约 1127 MB；Gowun `.glyphs`（12,585 字形、双 master、114 MB 单文件）2615 MB → 147 MB。
- **阶段二：骨架 + 分批轮廓**，先编译「全字形、空轮廓」的轻量 UFO 拿到顺序、`hmtx`、`cmap`、布局表等全局数据，再按 `--batch-size`（默认 500）分批加载本批及组件闭包编译 `glyf`，写完即释放；编译进程峰值稳定在约 253 MB。
- **成品层面的流式工具**：`extract.py` 从已编译 TTF 分批抽取子集，`merge.py` 把捐赠者原地追加进基底（FulinScriptKai 就是「抽取 + 追加合并」路线）。
- **UFO 直编入口**：`compile_ufo_to_ttf()` 复用阶段二的同一段实现，供已经有 UFO 的源（如 STIX Two Math）省掉 Glyphs→UFO 一段。

## 上游改动如何处理

不 fork、不在 `external/` 子模块里 commit，改动用 patch 存在 `src/FontCompiler/patches/`，构建前由 `patch_utils.py` 幂等应用，`paths.py` 把 external 的 `Lib` 插到 `sys.path` 最前保证真读到 patch 后的源码。原则见 [`struct/UpstreamPatchPolicy.md`](../struct/UpstreamPatchPolicy.md)。

## 入口

```bash
python src/FontCompiler/cli.py external/zhuque/src/ZhuqueFangsong.glyphspackage \
  -o build/inputs/ZhuqueFangsong.ttf --work-dir build/inputs/work --batch-size 500
```

Python 侧调用 `compile_glyphs_to_ttf(...)`；源已经是 UFO 时（如 `external/stixfonts/source/STIXTwoMath.ufo`）调用 `compile_ufo_to_ttf(...)`，跳过阶段一直接进阶段二，`compile_options` 透传给 ufo2ft（STIX 的轮廓含 `qcurve`，需 `removeOverlaps: False`）。只支持单 master；阶段耗时与峰值会逐段打印。细节与实测量表见 [`src/FontCompiler/README.md`](../../src/FontCompiler/README.md)。
