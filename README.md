# font-fulin

font-fulin 是一个开源字体合集，汇集了多款优秀的开源字体，便于统一管理与使用。

## 收录字体

字体以 Git submodule 的形式存放在 `external/` 目录下：

- **Alegreya**
- **zhuque**
- **Gowun-Batang**

## 使用

克隆仓库时请带上 `--recurse-submodules` 以一并拉取所有字体子模块：

```bash
git clone --recurse-submodules <仓库地址>
```

如果已经克隆过仓库，可以执行：

```bash
git submodule update --init --recursive
```

## 构建

需要 Python 3.12，并在 `.venv` 中安装 `fontmake`、`fonttools`、`skia-pathops`、`ufoLib2`。

FulinScriptKai（ChillKai 中文 + Cooper 西文）由成品抽取与追加式合并生成，抽取按批流式处理：

```bash
python src/FulinScriptKai/build.py \
  --chillkai build/inputs/ChillKai.ttf \
  --cooper external/Cooper/fonts/ttf/Cooper-Regular.ttf \
  --output-dir dist \
  --work-dir build/inputs/work \
  --batch-size 500 \
  --version 0.1.0
```

FulinSemiFang（Zhuque 仿宋 + Gowun Batang 韩文）默认用 `src/FontCompiler` 从 Glyphs 源分批编译基底，再合并捐赠者：

```bash
python src/FulinSemiFang/build.py \
  --zhuque external/zhuque/src/ZhuqueFangsong.glyphspackage \
  --regular external/Gowun-Batang/fonts/ttf/GowunBatang-Regular.ttf \
  --bold external/Gowun-Batang/fonts/ttf/GowunBatang-Bold.ttf \
  --output-dir dist \
  --version 0.1.0
```

`--base` 可直接指定已编译的 Zhuque TTF，跳过源码编译。中间产物集中在 `--work-dir`，源文件未变化时复用。

## 许可证

各字体遵循其各自的开源许可证，详情请参阅对应字体仓库。
