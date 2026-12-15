# FulinScriptKai

FulinScriptKai 是一款中文楷体混合字体：中文字形来自 ChillKai 寒蝉正楷体（2.000 发布版），
西文字母、数字与西文标点来自 Cooper。只制作 Regular 一种字重——ChillKai 只提供单一字重，
中文侧没有其他字重来源。

成品共 33,848 个字形、33,081 个码位。

## 两部分来源

| 内容 | 来源 | 版权 | 许可 |
| --- | --- | --- | --- |
| 中文、日文假名，以及 ChillKai 自带的希腊、西里尔与排版表 | [ChillKai 寒蝉正楷体](https://github.com/ChillKai/ChillKai) 2.000 发布版的 `ChillKai.ttf` | Copyright 2023 The ChillKai Project Authors；Copyright (c) 2018-2022 ChillType；Copyright (c) 2003-2022 SIL International (Gentium) | SIL OFL 1.1 |
| 西文字母、数字、西文标点 | [Cooper](https://github.com/indestructibletype/Cooper) 的 `Cooper-Regular.ttf` | Copyright 2024 The Cooper* Project Authors | SIL OFL 1.1 |

ChillKai 的西文来自其内置的 Gentium，Cooper 是另一套设计。两套字体在同一个码位上各自提供字形，
本字体在西文范围内采用 Cooper 的设计。

## 替换范围

西文范围按码位划定，Cooper 在这些范围内实际拥有的 398 个码位换入：

| 区段 | 码位 | 换入数量 |
| --- | --- | --- |
| Basic Latin | U+0020–007E | 95 |
| Latin-1 Supplement + Latin Extended-A/B | U+00A0–024F | 234 |
| Spacing Modifier Letters + Combining Diacriticals | U+02B0–036F | 30 |
| General Punctuation | U+2000–206F | 38 |
| Currency Symbols | U+20A0–20CF | 1 |
| 合计 | | 398 |

这 398 个码位中 397 个 ChillKai 也有，U+0149 ŉ 只有 Cooper 提供。范围之外、ChillKai 已有而
Cooper 没有的 446 个西文码位（拉丁扩展字母、修饰字母、标点、货币符号等）继续由 ChillKai 提供，
因此成品的西文覆盖在 Cooper 之上还保留了 ChillKai 的补充。

## 合并方式

构建由 `FontCompiler.extract.extract_ttf` 与 `FontCompiler.merge.append_ttf` 完成，全程分批流式处理：

- 中文基底从 ChillKai 抽取时保留全部 33,441 个字形与 `GSUB`/`GPOS`/`GDEF`，把这 398 个码位从 cmap 中移出。
- Cooper 抽取时带出 407 个字形（398 个码位加复合字形组件闭包），UPEM 由 2000 缩放到 1000，垂直度量按基底补齐。
- 合并把 Cooper 的 407 个字形追加到基底之后，与基底重名的字形按 `.1`、`.2` 规则改名，复合字形的组件名同步改名，cmap 指向改名后的字形。

## 构建

```bash
python src/FulinScriptKai/build.py \
  --output-dir dist \
  --work-dir build/inputs/work \
  --batch-size 500 \
  --version 0.1.0
```

`--chillkai`、`--cooper` 默认指向 `external/` 下的两个成品 TTF。`--work-dir` 保存两侧的抽取产物，
源文件未变化时直接复用。

## 许可

本字体包以 **SIL Open Font License 1.1** 发布，全文见 `LICENSE.TXT`。

两个上游字体均以 OFL 1.1 分发，本产物在其基础上拼接并替换西文轮廓，保留上游版权声明与许可条款。