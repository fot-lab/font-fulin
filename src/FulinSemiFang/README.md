# FulinSemiFang

FulinSemiFang 是一款中文仿宋混合字体：以 Zhuque Fangsong（朱雀仿宋）为基底，
把 Gowun Batang 的全部非韩文字形——西文字母、阿拉伯数字、西文标点、全角标点与
各类符号（共 1,227 个码位）——连同 Gowun Batang 的韩文一起换入，全部走韩文那套
统一换算（scale 0.9422、dy −19.4、字宽 × scale）。基底内置的 Alegreya 西文只在
Gowun 覆盖不到的拉丁扩展字母上保留。

对 Zhuque 和 Gowun 两个上游都从 Glyphs 源码编译，不取公开发布的成品 TTF：Zhuque 取自仓库内的
`.glyphspackage` 源码；Gowun 取自仓库内的 `sources/GowunBatang.zip` 源码，构建时解压再编译
Regular 实例（该源是双 master 文件，Regular 恰好落在第一个 master 上，无需插值）。

## 上游来源与署名

| 内容 | 来源 | 版权 | 许可 |
| --- | --- | --- | --- |
| 中文仿宋 + 日文假名 | [Zhuque Fangsong](https://github.com/JadeFoci/zhuque) | Copyright 2023 JadeFoci | SIL OFL 1.1 |
| 西文字母、数字、西文标点、全角标点、各类符号 | [Gowun Batang](https://github.com/yangheeryu/Gowun-Batang) | Copyright 2021 The Gowun Batang Project Authors | SIL OFL 1.1 |
| 韩文 | [Gowun Batang](https://github.com/yangheeryu/Gowun-Batang) | Copyright 2021 The Gowun Batang Project Authors | SIL OFL 1.1 |
| Gowun 未覆盖的拉丁扩展字母 | Zhuque 内置 [Alegreya](https://github.com/huertatipografica/Alegreya) | Copyright 2011 The Alegreya Project Authors | SIL OFL 1.1 |
| 制表符 U+2500–257F（`--lxgw-symtab`，默认开启） | [LXGW WenKai 霞鹜文楷](https://github.com/lxgw/LxgwWenKai)（基于 Fontworks Klee One） | Copyright 2021-2026 LXGW；Copyright 2020 The Klee Project Authors | SIL OFL 1.1（含保留字体名「霞鹜／落霞孤鹜／LXGW」，本产物未使用这些名称） |
| 带圈带点数字、数学运算符（`--chillkai-gentium-numath`） | ChillKai 2.000 内的 Gentium 与全字库正楷体 | Copyright (c) 2003-2022 SIL International；Copyright (c) 2022 Ministry of Digital Affairs | SIL OFL 1.1（ChillKai发布者同时提供 OGDL 1.0 和 OFL 二者择一） |

可选：构建时显式给出 `--simonetta` 会让 [Simonetta](https://github.com/librefonts/simonetta) （Copyright 2011 BrownFox,
Reserved Font Name "Simonetta", SIL OFL 1.1）的 10 个数字覆盖 Gowun 数字，属旧方案，
默认不启用。

## 制表符：LXGW WenKai（`--lxgw-symtab`，默认开启）

Gowun 的制表符不能用来制表（字宽 942 而非 1 em、格子 942 高、只有 68 个），所以整区
U+2500–257F 换成 LXGW WenKai 的 128 格（顶替 Gowun 的 68 个，净增 60）。

只做 em 对齐：两边 upem 都是 1000，单位换算系数 1.0；x 本来就对齐，只竖直平移
`dy = −30`（源 em 中心 380 → 成品 em 中心 350），字形本身照源设计。
`scale`/`dy` 是开发时量好的定值，写在 `build.py` 的 `LXGW_SYMTAB` 里，构建时只读取并执行
一次平移；源字体换版导致 upem 变化时构建会直接报错，需重新定值。

`--no-lxgw-symtab` 可关掉这一块；`--chillkai-symtab` 保留的是已废弃的旧方案（从 ChillKai
取字并做归一/外扩），仅供对照，默认关闭。
LXGW WenKai 声明了保留字体名「霞鹜／霞鶩／落霞孤鹜／落霞孤鶩／LXGW」，本 FulinSemiFang 未使用其中任何名称。

## 第三来源 ChillKai

上表最后一行来自 ChillKai 2.000，用 `--chillkai-gentium-numath` 开启，默认关闭：
补齐 238 个码位——30 个带圈带点数字（U+2488–249B、U+24F5–24FE）与数学运算符区
U+2200–22FF 的 208 个缺口，该区由 48/256 补到 256/256。

这批字形在 ChillKai 内出自 Gentium（SIL International）与数位发展部字形。ChillKai
原发布把这批同时挂在「政府资料开放授权条款 1.0」和 OFL 1.1 下，任选其一即可；本包
统一按 OFL 1.1 分发。仓库只收 `ChillKai.ttf`， woff/woff2 没有被实际使用。

## 许可

本字体包以 **SIL Open Font License 1.1** 发布，全文见 `LICENSE.TXT`。

各上游字体均以 OFL 1.1 许可分发，本产物在其基础上进行拼接与轮廓替换，
保留所有上游版权声明与许可条款。

LXGW WenKai 声明了保留字体名「霞鹜／霞鶩／落霞孤鹜／落霞孤鶩／LXGW」，
本产物名为 FulinSemiFang，未使用其中任何名称。