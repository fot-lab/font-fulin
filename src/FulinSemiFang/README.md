# FulinSemiFang

FulinSemiFang 是一款中文仿宋混合字体：以 Zhuque Fangsong（朱雀仿宋）为基底，
把 Gowun Batang 的全部非韩文字形——西文字母、阿拉伯数字、西文标点、全角标点与
各类符号（共 1,227 个码位）——连同 Gowun Batang 的韩文一起换入，全部走韩文那套
统一换算（scale 0.9422、dy −19.4、字宽 × scale）；阿拉伯数字在这套换算之后再统一到
同一个字宽（取十个数字里最宽的那个），窄的 `1` 按两端字宽之差平移一半。基底内置的
Alegreya 西文只在 Gowun 覆盖不到的拉丁扩展字母上保留。

对 Zhuque 和 Gowun 两个上游都从 Glyphs 源码编译，不取公开发布的成品 TTF：Zhuque 取自仓库内的
`.glyphspackage` 源码；Gowun 取自仓库内的 `sources/GowunBatang.zip` 源码，构建时解压再编译
Regular 实例（该源是双 master 文件，Regular 恰好落在第一个 master 上，无需插值）。数学运算符区
U+2200–22FF 改由 STIX Two Math 提供，同样从仓库内的 UFO 源码编译。

## 基础字母同源的两段处理

同一文种的基础字母只能来自一个源头，附标允许混搭。换供体时会破坏这条规则的地方有两处，各自独立成模块，由命令行开关启用：

| 模块 | 作用 | 开关 |
| --- | --- | --- |
| `own_script_flatten.py` | 西里尔、希腊的基础字母是 zhuque 拿拉丁字形拼的复合字；换供体前就地展平，锁住 zhuque 轮廓 | `--own-script-flatten` / `--no-own-script-flatten`，默认开 |
| `latin_marks.py` | 拉丁复合字的附标已换 Gowun、位移还留在基底；按 Gowun 自己的基字—附标关系重排，整字展平（基字也来自 Gowun 时 advance 取基字字宽） | `--latin-marks donor` / `--latin-marks keep`，默认 donor |

两个模块与 `build.py` 分离维护，只通过 `font` 对象与开关交互；`keep` 与 `--no-own-script-flatten` 是留作对照的取值。实测与设计说明见 `agents/design/FulinSemiFang.md`。

## 上游来源与署名

| 内容 | 来源 | 版权 | 许可 |
| --- | --- | --- | --- |
| 中文仿宋 + 日文假名 | [Zhuque Fangsong](https://github.com/TrionesType/zhuque) | Copyright 2023 JadeFoci | SIL OFL 1.1 |
| 西文字母、数字、西文标点、全角标点、各类符号 | [Gowun Batang](https://github.com/yangheeryu/Gowun-Batang) | Copyright 2021 The Gowun Batang Project Authors | SIL OFL 1.1 |
| 韩文 | [Gowun Batang](https://github.com/yangheeryu/Gowun-Batang) | Copyright 2021 The Gowun Batang Project Authors | SIL OFL 1.1 |
| Gowun 未覆盖的拉丁扩展字母 | Zhuque 内置 [Alegreya](https://github.com/huertatipografica/Alegreya) | Copyright 2011 The Alegreya Project Authors | SIL OFL 1.1 |
| 制表符 U+2500–257F（`--lxgw-symtab`，默认开启） | [LXGW WenKai 霞鹜文楷](https://github.com/lxgw/LxgwWenKai)（基于 Fontworks Klee One） | Copyright 2021-2026 LXGW；Copyright 2020 The Klee Project Authors | SIL OFL 1.1（含保留字体名「霞鹜／落霞孤鹜／LXGW」，本产物未使用这些名称） |
| 数学运算符 U+2200–22FF（`--stix-math`，默认开启；∂ U+2202 除外） | [STIX Two Math](https://github.com/stipub/stixfonts) | Copyright 2001-2021 The STIX Fonts Project Authors | SIL OFL 1.1 |
| 带圈带点数字 ⓵–⓾ ⒈–⒛（`--chillkai-digits`） | ChillKai 2.000 内的 Gentium 与全字库正楷体 | Copyright (c) 2003-2022 SIL International；Copyright (c) 2022 Ministry of Digital Affairs | SIL OFL 1.1（ChillKai发布者同时提供 OGDL 1.0 和 OFL 二者择一） |
| 注音符号 ㄅ–ㄩ 与 々（`--chillkai-zhuyin`） | ChillKai 2.000 内的全字库正楷体 | Copyright (c) 2022 Ministry of Digital Affairs | SIL OFL 1.1（同上，二者择一） |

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

## 数学运算符：STIX Two Math（`--stix-math`，默认开启）

数学运算符区 U+2200–22FF 整区换成 STIX Two Math 的设计（Gowun 在本区实有 47 个，其中 46
个被顶掉、缺的 209 个补齐，覆盖 256/256），∂ U+2202 仍取 Gowun 的写法。

STIX 取自仓库内 `external/stixfonts/source/STIXTwoMath.ufo`（upem 1000），构建时经
`FontCompiler.compile_ufo_to_ttf()` 编成 TTF 再取字。源轮廓含 `qcurve` 段，编译时关闭
`removeOverlaps`（约 33 秒、峰值内存约 88 MB）。

缩放与落位按「参照竖线」定：∣ ∤ ∥ ∦ 在 STIX 里都是 0.90 em 通高（900），与成品汉字体高
907 只差 7，与成品大写 H 高 643 差 257，因此整套按汉字高度缩放（`scale = 907/900`）。
纵向不做外框对齐，而是把数学轴对到成品已有的数学轴：`dy = 287 − scale × 259`。
∑ 本身超过汉字高度，不参与定标。

## 第三来源 ChillKai

上表 ChillKai 一行用 `--chillkai-digits` 开启，默认关闭：只补 30 个带圈带点数字
（U+2488–249B ⒈–⒛、U+24F5–24FE ⓵–⓾），只填空位不覆盖。

这批字形在 ChillKai 内出自 Gentium（SIL International）与数位发展部字形。ChillKai
原发布把这批同时挂在「政府资料开放授权条款 1.0」和 OFL 1.1 下，任选其一即可；本包
统一按 OFL 1.1 分发。仓库只收 `ChillKai.ttf`， woff/woff2 没有被实际使用。

## 注音符号与 々：ChillKai（`--chillkai-zhuyin`，默认关闭）

zhuque 基底与 Gowun 都没有 U+3105–3129（ㄅ–ㄩ，37 个）与 U+3005（々），这批字在成品里
一直是缺口。`chillkai_zhuyin.py` 把它们从 ChillKai 搬进来，只填空位。

落地参数按墨迹定，不按 em 框：两边的 em 框与字身框并不重合，照 em 换算会让一批本来
大小不一的字母整体错位。参照尺子是 ChillKai 的常 U+5E38（字重满框），目标高度取成品
的 H（U+0048）：注音按拉丁的大写字母高度落位，不按汉字高度——汉字满框 928、H 只有
655，按汉字落位会让注音字母比正文汉字的字面还大。

    成品 H  bbox=(33, −12, 636, 643)      h=655.0  y 中心 315.5
    ChillKai 常 bbox=(123, −130, 877, 795)  h=925.0  x 中心 500.0  y 中心 332.5

    scale = 655.0 / 925.0 = 0.708108
    dx    = 500 − 500 × scale = +145.946        （常摆回 em 中心）
    dy    = 315.5 − 332.5 × scale = +80.054     （竖直中心对 H）

三个数一次拟合好写在 `chillkai_zhuyin.CHILLKAI_ZHUYIN_FIT` 里，构建时只读取。整套注音
符号套同一个变换，相对大小与相对位置保持 ChillKai 的设计。

**字宽跟着同一比例收**。这批在 ChillKai 里都是 1 em 全角，照 1 em 摆进成品，墨迹
（286–584 单位）两侧各空出 200 单位以上，声调符号跟在后面像隔了一格。改成
`ZHUYIN_ADVANCE = round(upem × scale) = 708`，墨迹随批次左移，em 中心落到新字宽中心，
边距回到 60–220。收窄比例与高度缩放同一个 0.708，所以疏密仍是 ChillKai 自己的比例
（源字体墨迹 702 / em 1000、边距 149，乘 0.708 得 105）。

`chillkai_zhuyin.fit_from_reference()` 是同一套拟合的实现，需要重新定值时单独跑它，
把结果写回常量。

## 西文附标的字宽（`tone_marks.py`）

ˉ ˊ ˇ ˋ ˙ 五个码位既是拼音声调也是注音声调，和它们同族的还有 ¨ ¯ ´ ¸ ˆ ˘ ˚ ˛ ˜ ˝，
一共 15 个间格附标，轮廓全部来自 Gowun（ˊ ˋ 由 acutecomb / gravecomb 复合）。字宽原本
各自为政：Gowun 给 600（ˉ 是 350），基底又留下 398 / 600，成品里同时存在三种宽度，
而墨迹只有 103–293。

`tone_marks.py` 只改字宽、不动轮廓与纵向位置：字宽按墨迹宽度分档，墨迹按新字宽居中，
`lsb` 按墨迹重算。分档规则是「墨迹 + 37 向上取到 10，十位为奇再上一层」（即向上取到
20 的整倍数），再落到 `ACCENT_TIERS = (200, 240, 300, 340)` 里第一个不小于它的档位：

| 档位 | 成员（墨迹宽） |
|---|---|
| 340 | ˝（293）˜（279）¨ ˘（264） |
| 300 | ˆ ˇ（255）ˉ（226）¯（217） |
| 240 | ˚（189）´ ˊ ˋ（184） |
| 200 | ¸（163）˛（160）˙（103） |

收完之后的左右边距：˝ 23 / 24、˜ 30 / 31、¨ ˘ 38 / 38、ˆ ˇ 22 / 23、ˉ 37 / 37、
¯ 41 / 42、˚ 25 / 26、´ ˊ ˋ 28 / 28、¸ 18 / 19、˛ 20 / 20、˙ 48 / 49。

这一步在 `build.py` 里无条件执行，是拉丁落地之后的一段收尾，与 ChillKai 的注音补字
开关无关。

## 序号 ⒈–⒛ 与 🄀–🄊：成品数字与标点拼装（`composed_numbers.py`，`--compose-numbers`）

⒈–⒛（U+2488–249B）与 🄀–🄊（U+1F100–1F10A）都是「数字 + 句点／逗点」，与正文里的
`1.` `9,` 同一套笔画，zhuque 与 Gowun 都没有。打开 `--compose-numbers` 后，这两族直接
取成品自己的 `0`–`9`、`.`、`,`，在同一个字形里按各部件 advance 累加摆位再合成：

- ⒈–⒛：数字串 + `.`，⒈ = 1 + .、⒕ = 1 + 4 + .、⒛ = 2 + 0 + .；
- 🄀：`0` + `.`；🄁–🄊：数字 + `,`（DIGIT ZERO COMMA … DIGIT NINE COMMA）。

advance 等于各部件之和（数字统一 509、标点 273），所以 ⒈–⒛ 落在
782（一位数）与 1291（两位数）两档、🄀–🄊 十个都在 782；竖直方向与基底字形位置一致，
墨迹高度、笔画、字重全部继承本字体数字，句点下探 −50、逗点下探 −120，与正文
`1.` `9,` 逐格重合。字形名以 `.composed` 结尾。

这一步排在 ChillKai 补字之前，所以打开后 `--chillkai-digits` 只剩带圈数字 ⓵–⓾。开关
默认关闭，CI 构建打开。

### 可选来源：STIX Two Math（`stix_enclosed.py`，`--stix-enclosed-numbers`）

`stix_enclosed.py` 提供 ⒈–⒛ 的另一条来源，只在显式打开 `--stix-enclosed-numbers` 时
接管这 20 个码位（同时给出时它排在拼装之后）。它的字形也是「数字 + 句点」，宽度天然
不等（⒈ 651、⒛ 1251），所以字宽按源 advance 等比换算，不做统一槽位。

对齐只用一套参数：放大比取「成品数字 1 的墨迹高 660 ÷ STIX 数字 1 的墨迹高 639」=
`1.032864`，平移把 STIX 数字 1 的顶边落到成品数字 1 的顶边，得 `dy = −12`。写成
`stix_enclosed.ENCLOSED_FIT`，构建只读取；`fit_from_digits()` 是同一套测量的实现。
落地后 20 个序号的墨迹高落在 659–681（数字 1 是 660），与正文数字混排不跳。

## 带括号汉字数字 ㈠–㈩（`parenthesized_ideographs.py`，`--paren-ideographs`）

㈠ ㈡ … ㈩（U+3220–3229）是 GB 2312 的最后十个缺口，结构与 ⑴–⒇ 同构：同一对括号，
中间放一个数字。打开 `--paren-ideographs` 后用成品自己的件拼出来：

- **括号**：从 ⑴（U+2474）拆出两条落在两端的轮廓（左 `52…234`、右 `803…985`），原样
  搬进新字形，位置与形状不变；
- **标尺**：逐字量 ⑴–⒇ 括号内数字的墨迹，取最高者（⒁ 里 `4` 下探 −38、`1` 顶到 579，
  墨迹高 617）；
- **比例**：一–十里最高的是 十（917），统一比例 `617 ÷ 917 = 0.672846`，十个字共用；
- **落位**：汉字按该比例放大后，墨迹中心对到括号内侧中点 `x=518` 与数字墨迹竖直中心
  `y=270`，整字 advance 沿用 ⑴ 的 1036（与 ⑴–⒇、①、⓪ 同宽），`lsb = xMin`。

字形名以 `.ideoparen` 结尾。开关默认关闭，CI 构建打开；门禁核对 10 个码位齐全、字宽
等于 ⑴、墨迹框与 ⑴ 完全一致（±2）、每个字形的轮廓数多于括号本身。

## 带圈汉字数字 ㊀–㊉（`circled_ideographs.py`，`--circled-ideographs`）

㊀ ㊁ … ㊉（U+3280–3289）与 ㈠–㈩ 是一对，差别只是外面用圆圈。打开
`--circled-ideographs` 后同样按「搬外壳 + 换内容」拼：

- **圆环**：从 ①（U+2460）取横向占位最宽的两条轮廓 —— 就是圆环的内外两个圆（外
  `57…980 × −191…732`、内 `93…943 × −154…696`），原样搬入，位置与粗细不变；圆圈里的
  阿拉伯数字不取；
- **标尺**：内圆就是可用空间，半径 425，圆心 `(518, 271)`；
- **比例**：一–十里墨迹对角最长的是 十（`887 × 917`，对角 1276），统一比例
  `2 × 425 × 0.92 ÷ 1276 = 0.612950`，十个字共用；0.92 是留给汉字与圆环之间的余量；
- **落位**：汉字按该比例放大后，墨迹中心对到圆心，整字 advance 沿用 ① 的 1036。

字形名以 `.ideocircle` 结尾。开关默认关闭，CI 构建打开；门禁核对 10 个码位齐全、字宽
等于 ①、墨迹框与 ① 完全一致（±2）、每个字形轮廓数不少于 3，并逐字复算汉字墨迹四角到
圆心的距离，全部落在内圆之内。

## 许可

本字体包以 **SIL Open Font License 1.1** 发布，全文见 `LICENSE.TXT`。

各上游字体均以 OFL 1.1 许可分发，本产物在其基础上进行拼接与轮廓替换，
保留所有上游版权声明与许可条款。

LXGW WenKai 声明了保留字体名「霞鹜／霞鶩／落霞孤鹜／落霞孤鶩／LXGW」，
本产物名为 FulinSemiFang，未使用其中任何名称。