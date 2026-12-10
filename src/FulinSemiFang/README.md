# FulinSemiFang

FulinSemiFang 是一款中文仿宋混合字体：以 Zhuque Fangsong（朱雀仿宋）为基底，
把 Gowun Batang 的全部非韩文字形——西文字母、阿拉伯数字、西文标点、全角标点与
各类符号（共 1,227 个码位）——连同 Gowun Batang 的韩文一起换入，全部走韩文那套
统一换算（scale 0.9422、dy −19.4、字宽 × scale）。基底内置的 Alegreya 西文只在
Gowun 覆盖不到的拉丁扩展字母上保留。

两个上游都从 Glyphs 源码编译，不取公开发布的成品 TTF：Zhuque 取自仓库内的
`.glyphspackage`；Gowun 取自仓库内的 `sources/GowunBatang.zip`，构建时解压再编译
Regular 实例（该源是双 master 文件，Regular 恰好落在第一个 master 上，无需插值）。

## 上游来源与署名

| 内容 | 来源 | 版权 | 许可 |
| --- | --- | --- | --- |
| 中文仿宋 + 日文假名 | [Zhuque Fangsong](https://github.com/JadeFoci/zhuque) | Copyright 2023 JadeFoci | SIL OFL 1.1 |
| 西文字母、数字、西文标点、全角标点、各类符号 | [Gowun Batang Regular](https://github.com/fonts/Gowun-Batang) | Copyright 2021 The Gowun Batang Project Authors | SIL OFL 1.1 |
| 韩文 | [Gowun Batang Regular](https://github.com/fonts/Gowun-Batang) | Copyright 2021 The Gowun Batang Project Authors | SIL OFL 1.1 |
| Gowun 未覆盖的拉丁扩展字母 | Zhuque 内置 [Alegreya](https://github.com/huertatipografica/Alegreya) | Copyright 2011 The Alegreya Project Authors | SIL OFL 1.1 |

可选：构建时显式给出 `--simonetta` 会让 Simonetta Regular（Copyright 2011 BrownFox,
Reserved Font Name "Simonetta", SIL OFL 1.1）的 10 个数字覆盖 Gowun 数字，属旧方案，
默认不启用。

## 许可

本字体包以 **SIL Open Font License 1.1** 发布。
详见随包 `LICENSE.TXT`。

各上游字体均以 OFL 1.1 许可分发，本产物在其基础上进行拼接与轮廓替换，
保留所有上游版权声明与许可条款。