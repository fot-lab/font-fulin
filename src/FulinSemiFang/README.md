# FulinSemiFang

FulinSemiFang 是一款中文仿宋混合字体：以 Zhuque Fangsong（朱雀仿宋）为基底，
把 Gowun Batang 的全部非韩文字形——西文字母、阿拉伯数字、西文标点、全角标点与
各类符号（共 1,227 个码位）——连同 Gowun Batang 的韩文一起换入，全部走韩文那套
统一换算（scale 0.9422、dy −19.4、字宽 × scale）。基底内置的 Alegreya 西文只在
Gowun 覆盖不到的拉丁扩展字母上保留。

两个上游都从 Glyphs 源码编译，不取公开发布的成品 TTF：Zhuque 取自仓库内的
`.glyphspackage`；Gowun 取自仓库内的 `sources/GowunBatang.zip`，构建时解压再编译
Regular 实例（该源是双 master 文件，Regular 恰好落在第一个 master 上，无需插值）。
第三来源 ChillKai 例外：直接用它发布的 TTF，见下。

## 上游来源与署名

| 内容 | 来源 | 版权 | 许可 |
| --- | --- | --- | --- |
| 中文仿宋 + 日文假名 | [Zhuque Fangsong](https://github.com/JadeFoci/zhuque) | Copyright 2023 JadeFoci | SIL OFL 1.1 |
| 西文字母、数字、西文标点、全角标点、各类符号 | [Gowun Batang Regular](https://github.com/fonts/Gowun-Batang) | Copyright 2021 The Gowun Batang Project Authors | SIL OFL 1.1 |
| 韩文 | [Gowun Batang Regular](https://github.com/fonts/Gowun-Batang) | Copyright 2021 The Gowun Batang Project Authors | SIL OFL 1.1 |
| Gowun 未覆盖的拉丁扩展字母 | Zhuque 内置 [Alegreya](https://github.com/huertatipografica/Alegreya) | Copyright 2011 The Alegreya Project Authors | SIL OFL 1.1 |
| 制表符 U+2500–257F（`--chillkai-gentium-symtab`） | ChillKai 2.000（寒蝉字型 / ChillType） | Copyright (c) 2018-2022 ChillType (ChillKai) | SIL OFL 1.1 |
| 带圈带点数字、数学运算符（`--chillkai-gentium-numath`） | ChillKai 2.000 内的 Gentium 与数位发展部字形 | Copyright (c) 2003-2022 SIL International；Copyright (c) 2022 Ministry of Digital Affairs | SIL OFL 1.1（原发布同时提供政府资料开放授权条款 1.0，二者择一） |

可选：构建时显式给出 `--simonetta` 会让 Simonetta Regular（Copyright 2011 BrownFox,
Reserved Font Name "Simonetta", SIL OFL 1.1）的 10 个数字覆盖 Gowun 数字，属旧方案，
默认不启用。

## 第三来源 ChillKai

后两行来自 ChillKai 2.000，作为第三来源按需启用，两个开关互相独立、默认都关：

- `--chillkai-gentium-symtab`：制表符整区 U+2500–257F 共 128 个码位改用 ChillKai
  （顶替 Gowun 的 68 个，净增 60）。落位、裁剪、笔画截面归一由 `symtab.py` 的固定
  数值表给出，构建时只查表不拟合。
- `--chillkai-gentium-numath`：补齐 238 个码位——30 个带圈带点数字（U+2488–249B、
  U+24F5–24FE）与数学运算符区 U+2200–22FF 的 208 个缺口，该区由 48/256 补到 256/256。

这批字形在 ChillKai 内分属两个上游：制表符出自 ChillType 自绘，带圈数字与数学运算符
出自 Gentium（SIL International）与数位发展部字形，因此上表分列两行署名。ChillKai
原发布把后一批同时挂在「政府资料开放授权条款 1.0」和 OFL 1.1 下，任选其一即可；本包
统一按 OFL 1.1 分发。仓库只收 `ChillKai.ttf`，网页用的 woff/woff2 不入库。

## 许可

本字体包以 **SIL Open Font License 1.1** 发布。
详见随包 `LICENSE.TXT`。

各上游字体均以 OFL 1.1 许可分发，本产物在其基础上进行拼接与轮廓替换，
保留所有上游版权声明与许可条款。