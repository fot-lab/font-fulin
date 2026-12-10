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

FulinSemiFang（Zhuque 仿宋 + Gowun Batang 的西文/数字/标点/符号与韩文）两侧都从 Glyphs 源编译：Zhuque 取 `.glyphspackage`，Gowun 取仓库内的 `sources/GowunBatang.zip`（构建时解压出 `.glyphs` 并只导出 Regular 实例），不取上游公开成品。上游 Zhuque 只有 Regular，因此只产出 `FulinSemiFang-Regular.ttf`：

```bash
python src/FulinSemiFang/build.py \
  --zhuque external/zhuque/src/ZhuqueFangsong.glyphspackage \
  --gowun-source external/Gowun-Batang/sources/GowunBatang.zip \
  --output-dir dist \
  --version 0.1.0
```

`--base` 可直接指定已编译的 Zhuque TTF、`--regular` 可指定现成的 Gowun TTF，两者都跳过对应的源码编译（`--regular` 只留作离线比对）。中间产物集中在 `--work-root`，源文件未变化时复用。

## 许可证

各字体遵循其各自的开源许可证，详情请参阅对应字体仓库。
