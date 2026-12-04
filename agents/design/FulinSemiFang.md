# FulinSemiFang 字体：zhuque 中文 + zhuque (Alegreya) 西文 + Simonetta 阿拉伯数字 + Gowun-Batang 韩文

zhuque 朱雀仿宋（SIL OFL 1.1）已包含 Alegreya（SIL OFL 1.1）作为西文字母、标点与符号。

阿拉伯数字（U+0030–U+0039）不沿用 Alegreya，改用 `external/simonetta` 的 Simonetta（SIL OFL 1.1）等高（lining）数字，只取 Regular 一款。

Gowun-Batang 고무바탕（SIL OFL 1.1）为韩文字符。

因此 FulinSemiFang 的组成是：zhuque 中文与日文假名 + zhuque 内 Alegreya 西文字母/标点 + Simonetta 的 10 个阿拉伯数字 + Gowun-Batang 补充韩文。

本文档先确定数字方案；`src/FulinSemiFang/build.py` 的对应改动尚未落地，实施步骤见后文。

## 各字符类别的来源

| 字符类别 | 来源 | 授权 |
|---|---|---|
| 中文、日文假名、符号 | zhuque 朱雀仿宋 | SIL OFL 1.1 |
| 西文字母、标点、其余符号 | zhuque 内 Alegreya | SIL OFL 1.1 |
| 阿拉伯数字 U+0030–U+0039 | Simonetta Regular | SIL OFL 1.1 |
| 韩文 | Gowun-Batang Regular | SIL OFL 1.1 |

边界：只换阿拉伯数字这 10 个码位，西文字母与标点仍取 zhuque 内 Alegreya，不整体替换成 Simonetta。

## 阿拉伯数字的来源与取用范围

| 项目 | 值 |
|---|---|
| 目录 | `external/simonetta` |
| 字体 | Simonetta |
| 设计者 | Gayaneh Bagdasaryan for BrownFox |
| 版权 | Copyright (c) 2011, BrownFox，保留字体名 "Simonetta" |
| 授权 | SIL Open Font License 1.1（`OFL.txt`） |
| 上游字重 | Regular(400)、Italic(400)、Black(900)、BlackItalic(900) |
| 取用 | 仅 `Simonetta-Regular` 的 `zero`–`nine`（U+0030–U+0039） |
| 不取 | Italic / Black / BlackItalic；`¹²³`（U+00B2、U+00B3、U+00B9）、`⁴`（U+2074）、`¼½¾`（U+00BC–U+00BE）等数字类字符也不取，仍按 zhuque 原样 |

取用理由与边界：

- zhuque 的 10 个数字字形名同样是 `zero`–`nine`，同名可原地替换，`cmap` 不需要改动，也不影响以数字为组件的其他字形（基底中 1,413 个复合字形没有一个引用这 10 个数字）。
- Simonetta Regular 只有一套数字设计：等高（lining）数字——10 个数字基本共用一条上缘（1419，`5` 1497、`7` 1391，偏差 ≤6%），宽度为比例宽度；没有等宽（tabular）数字、没有旧式（oldstyle）数字、也没有上标/下标/分子/分母的数字字形。相比之下，zhuque/Alegreya 的默认数字是 590/598/599/631 高低不一、旧式变体又只有 505 高，换用 Simonetta 正是为了得到一套齐整的等高数字。上标/下标/分数等变体不属于「采用 Simonetta 数字」的范围，处理方式见「与 zhuque 数字特性的关系」。
- Simonetta 的数字是单侧衬线、末端柔和、整体略倾斜（上游 FONTLOG 自述 *slightly slanted, some two degrees*）的风格，与朱雀仿宋的书写感相近；但与 Alegreya 的圆润数字不同，和字母混排时的风格差异属于本方案已知代价。

### 上游形态：只有分表 ttx，没有二进制 TTF

`external/simonetta` 子模块里没有任何 `.ttf`/`.otf` 二进制，只有按表拆分的 ttx 转储：`Simonetta-Regular.ttf.ttx` 用 `src=` 引用 `Simonetta-Regular.ttf._g_l_y_f.ttx`、`..._h_m_t_x.ttx` 等 20 多个分表（文件名里的 `.ttf` 只是 ttx 的命名习惯）。因此构建前必须先组装：

```python
from fontTools.ttLib import TTFont

font = TTFont()
font.importXML("external/simonetta/Simonetta-Regular.ttf.ttx")  # 自动解析 src= 引用的分表
font.save("build/work/FulinSemiFang/inputs/Simonetta-Regular.ttf")
```

实测（fontTools 4.69.1）：`importXML` 可直接解析分表引用并把整字体组装出来（约 1.9 s），产物 133,860 字节，数字轮廓与字宽和 ttx 一致。命令行 `python -m fontTools.ttx` 同样可用，但会打印两条 `Table version value is a float` 警告，属上游 ttx 的写法问题，不影响结果。构建脚本内用 `importXML`，按目录下所有 `.ttx` 的 mtime 判断缓存是否新鲜。产物放 `build/work`，不改子模块。若以后子模块补入原始 TTF，可直接跳到该二进制，不再组装。

## 度量对照与缩放

| 度量 | Simonetta（UPM 2048） | zhuque / Alegreya（UPM 1000） |
|---|---|---|
| unitsPerEm | 2048 | 1000 |
| sCapHeight | 1391 | 637（实测 `A` 649、`H` 646） |
| sxHeight | 897 | 452 |
| 数字上缘 | 1419（8 个）、`7` 1391、`5` 1497；基本等高 | 590/598/599/631 高低不一（`.osf` 仅 505） |
| 默认数字字宽 | 676–1157（比例数字） | 354–533（比例数字） |
| 基线／下缘 | 0（`one`/`two`/`four` 下缘 0，其余 −29） | 0（下缘 −11/−12） |

**换算原则：统一对齐 zhuque 西文大写高度，字宽跟随同一系数、保持 Simonetta 原比例。** 取 `646/1391 ≈ 0.4644`（646 为实测 `A` 649、`H` 646 的大写高度），x、y 同比例、基线 0 不动。字宽不做单独调整，只随这个系数落到 1000 UPM，因此每个数字的宽高比例仍是 Simonetta 原设计；也不为个别字（如偏高的 `5`）加减比例、不加 tracking：

| 字形 | Simonetta 字宽（2048） | 换算后字宽（1000） | 换算后上缘 |
|---|---|---|---|
| zero | 1157 | 537 | 659 |
| one | 676 | 314 | 659 |
| two | 1014 | 471 | 659 |
| three | 983 | 457 | 659 |
| four | 1016 | 472 | 659 |
| five | 950 | 441 | 695 |
| six | 1042 | 484 | 659 |
| seven | 883 | 410 | 646 |
| eight | 1012 | 470 | 659 |
| nine | 1038 | 482 | 659 |

换算后：8 个数字上缘 659、`seven` 646、`five` 695，与大写 646 齐平；`5` 比其余高 5.5%，是上游自带特征，保留原样。下缘 −13，与 zhuque 的 −11/−12 基本一致。合计字宽 4,538，比原来的 4,467 宽 1.6%，数字串基本不变松紧。

不采用的换算基准：

- 按 UPM 等比 `1000/2048 = 0.4883`：上缘到 693（`5` 为 731），比西文大写高约 7%，数字会明显大一号。
- 按替换前的 598 高度压缩 `598/1419 ≈ 0.4214`：上缘 586–631、合计 4,116（窄 7.9%），会把等高设计重新套回 Alegreya 的低基准。

其他取舍：

- Simonetta 数字自带 TrueType hinting 指令，换入后一律丢弃（zhuque 基底没有 hinting，`glyf` 中数字指令长度为 0），只保留轮廓。
- 不搬运 Simonetta 的 `kern` 表：UPM 与设计都不同，且 zhuque 本身没有 kern GPOS（GPOS 只有 mark/mkmk），数字的间距完全由换算后的 `hmtx` 字宽决定。
- 不加 tracking、不做侧边距补偿：字宽就是同一系数换算后的 `hmtx` 值（例如 `zero` 左边距 38 → 47）。

## 韩文度量对照与缩放

韩文由 Gowun-Batang 抽取合并进 zhuque。两边 UPM 都是 1000，基线坐标同为 0，成品的 OS/2、hhea 垂直度量沿用基底；供体的 GSUB/GPOS/GDEF/vhea/vmtx 在合并时丢弃。早期本地成品未带字号补偿，实测韩文音节字面比汉字高约 5%、顶边高出约 60 em、底边抬高约 14 em（Regular 中位：汉字 top 800 / min −107 / 体高 905；韩文 top 860 / min −93 / 体高 949）；当前构建脚本已按下述口径补偿。

**换算原则与数字一路一致：x、y 同一系数缩放，保持 Gowun 原设计的横竖比例；字宽随同一系数换算，不单独调宽高、不加 tracking。** 韩文属于全角 CJK 类，对齐基准取**汉字字面高度**（不像数字对齐拉丁大写高度）。韩文字面高度压到汉字的 0.99 上限（不超过 0.99），再对整组 Gowun Batang 做一次统一垂直平移，使底边中位对齐汉字底部：

```
scale = 0.99 × 汉字字面高中位（U+4E00–9FFF） / 韩文音节字面高中位（U+AC00–D7A3）
dy    = 汉字底部中位 − 缩放后韩文音节底部中位
```

系数与平移量都在构建时从源字体重算，不写死度量；整组共用同一个 `scale` 和 `dy`。实测 `scale ≈ 0.9422`、`dy ≈ −19.4`；对齐后韩文音节底边中位与汉字重合，体高比 0.99，顶边中位比汉字低约 9 em。

取舍记录：

- 不按 UPM 等比换算：两边 UPM 已一致，等比 `1000/1000 = 1` 解决不了设计体量差。
- 整组平移只做一次、对所有韩文字形用同一个 `dy`，不逐字形上下微调；平移作用于轮廓，`hmtx` 字宽与左承边仍按缩放口径换算。
- 供体轮廓本身不带 TrueType hinting，抽取子集复合字形已展开；补偿只重绘轮廓并改写 `hmtx` 字宽与左承边。

## 与 zhuque 数字特性的关系

zhuque 现有的数字特性建立在 Alegreya 的多套数字变体上：默认 `zero`（598 高、比例宽度）、`onum`→`zero.osf`（505 高）、`tnum`→`zero.tf`（450 等宽）、`lnum` 回默认、`pnum` 回默认，另有 `numr`/`dnom`/`subs`/`sinf`/`sups` 变体。数字换入 Simonetta 后处理如下：

| 特性 | 处理 | 说明 |
|---|---|---|
| `lnum`、`pnum` | 改为恒等（清空数字 lookup） | 默认数字已是 Simonetta，没有第二套可切 |
| `onum` | 改为恒等 | 不暴露 Alegreya 旧式数字，避免同一行出现两种数字设计 |
| `tnum` | 改为恒等 | Simonetta 没有等宽数字；不伪造等宽，等宽需求列为后续可选项 |
| `subs`、`sups`、`numr`、`dnom`、`sinf`、`frac` | 暂保留 Alegreya 变体 | Simonetta 上游没有这些变体；第一版不动，属已知的视觉不一致，待后续用 Simonetta 数字派生后再统一 |
| `aalt` | 不改 | 实测 `aalt` 的 1,015 条映射不引用数字 |

旧的 `zero.osf`、`zero.tf`、`zero.tosf` 及 Alegreya 派生的数字变体字形保留在字体里但不被上述特性暴露，避免破坏基底编译产物与其他字体共用同一份 `build/work/FulinSemiFang/inputs/ZhuqueFangsong.ttf`。

## 落地步骤（`src/FulinSemiFang/build.py`）

1. 新增 `--simonetta` 参数，默认指向 `external/simonetta/Simonetta-Regular.ttf.ttx`（或组装后的 TTF 路径）。
2. 新增数字子集准备：若 `build/work/FulinSemiFang/inputs/Simonetta-Regular.ttf` 缺失或不比 ttx 新，则用 `TTFont.importXML` 组装（缓存规则与现有 `_is_fresh` 一致）。
3. 在 `_finalize_merged` 的 `transform` 里原地替换：按同名 `zero`–`nine` 读入 Simonetta 轮廓，用 TransformPen/TTGlyphPen 以 `646/1391 ≈ 0.4644` 对 x、y 同比换算（字宽随同一系数移动，不单独修正宽或高）、四舍五入到 1000 UPM 网格后重绘，同步写入 `hmtx` 字宽，丢弃 hinting 指令。`append_ttf` 只做追加、不做覆盖，所以替换必须在 transform 阶段完成，不能走 donor 路径。
4. 改写 GSUB：清空 `lnum`/`pnum`/`onum`/`tnum` 的数字 lookup（保留空特性记录），其余数字特性不动。注意不能在原 `Feature` 上直接改 `LookupListIndex`：lazy 载入的 OT 表在 compile 时会用原始数据回填该字段（实测保存后仍为原 lookup），必须 `deepcopy` 一份 `Feature`、清空后再整体替换 `record.Feature`。
5. 版权：`name` 表 ID 0 在原有 zhuque/Alegreya/Gowun 版权之外追加 `Copyright (c) 2011, BrownFox (www.brownfox.org), with Reserved Font Name "Simonetta"`；ID 13/14 的 OFL 声明不变。字体名仍为 FulinSemiFang，不使用保留字体名。
6. 版本与字重：只产出 Regular。`build.py` 不再接收 `--bold`，也不再生成 `FulinSemiFang-Bold.ttf`——上游没有可用的粗体字形，改名产出的「Bold」只是 Regular 轮廓（见 `agents/review/FulinSemiFangBoldInvestigation.md`）。

## 验收

- `cmap` 中 U+0030–U+0039 仍指向 `zero`–`nine`，码位集合与替换前一致。
- 10 个字形度量落在上表范围（字宽 314–537、上缘 646–695、下缘 −13），且 `glyf` 无指令。
- `onum`/`lnum`/`tnum`/`pnum` 打开后字形不变；`numr`/`dnom`/`subs`/`sups`/`sinf`/`frac` 仍能正常替换。
- 用 `src/FontRender` 出「数字 + 汉字 + 西文字母」混排样张，对比替换前后的灰度、字距与基线；重点看数字与西文大写齐平后的观感、数字串略宽（+1.6%）、`1` 偏窄、`5` 偏高是否可接受。
- 构建耗时与峰值内存不因数字替换明显上升；产物 `FulinSemiFang-Regular.ttf` 在 `name`、`OS/2`、`post` 上仍与既有产物一致。
- `cmap` 只有 format 4 与 format 12 共 4 个子表（0/3、0/4、3/1、3/10），不出现 format 0/2/6/8/10/13/14。

## 上游字重与斜体统计

| 上游字体 | 字重数 | 字重清单 | 斜体数 |
|---|---|---|---|
| Zhuque Fangsong（朱雀仿宋） | 1 | Regular（仅此一个） | 0 |
| Gowun-Batang | 2 | Regular、Bold | 0 |
| Simonetta | 4 | Regular、Italic、Black(900)、BlackItalic | 2 |

统计依据：

- `external/zhuque/src/ZhuqueFangsong.glyphspackage/fontinfo.plist`：`fontMaster` 仅一个 master（`id = m01; name = Regular`），整个 fontinfo 中不存在 `instances` 定义，即上游只发布 Regular 单字重（预览测试版，versionMinor 212）。
- `external/Gowun-Batang/sources/GowunBatang.glyphs`：`instances` 段仅两项 —— Regular（`interpolationWeight = 60`）与 Bold（`interpolationWeight = 95; weightClass = Bold`）；文件中无 `isItalic`、`italicAngle`、`linkStyle` 等斜体标记。导出目录 `fonts/ttf` 同样只有 `GowunBatang-Regular.ttf` 与 `GowunBatang-Bold.ttf`（二者宽度均为 `interpolationWidth = 5`，只有单一宽度）。
- `external/simonetta/METADATA.json`：`fonts` 段四项 —— Regular、Italic、Black、BlackItalic；`src/` 下每款字重各有 TTF/OTF 两套 `.vfb` 源（共 8 个），与 `FONTLOG.txt` 的「eight Source files」一致。本项目只取 Regular。

## 结论：FulinSemiFang 只做 Regular

由于 zhuque 上游只有 Regular 一个字重、且不提供任何斜体，FulinSemiFang 作为以 zhuque 为主体的拼凑字体，同样只制作 Regular 单一字重，不设 Bold、Light 等其它字重，也不提供斜体。

Gowun-Batang 虽有 Bold，但为保持中、西、韩三部分字重一一对应、避免出现「中文无粗体而韩文有粗体」的混排不一致，韩文部分也只取 Gowun-Batang Regular 参与拼凑。Simonetta 虽有 Italic、Black、BlackItalic，但数字只取 Regular，理由相同：不引入中文与韩国侧都没有对应字重的西文变体。

## 上游字符集覆盖：假名完整、韩文仅 110 字形

对 `external/zhuque/src/ZhuqueFangsong.glyphspackage/glyphs/` 全量 13,922 个 glyph 文件逐个读取 `unicode` 字段并按码位归类的结果：

| 区块 | 码位范围 | zhuque 实有字形数 | 覆盖情况 |
|---|---|---|---|
| 平假名 Hiragana | U+3041–3096、U+309D–309E | 88 | 基本齐全（含小写假名、浊音／半浊音、繰り返し記号，并有 `.vert` 竖排变体） |
| 片假名 Katakana | U+30A1–30FA、U+30FD–30FE | 93 | 基本齐全（含 `prolonged-kana`、`voicedcomb-kana`、小写片假名及 `.vert` 竖排变体） |
| 假名音声扩展 | U+31F0–31FF | 0 | 无 |
| 韩文音节 Hangul Syllables | U+AC00–D7A3 | 43 | 极少（11,172 个音节中仅 43 个零散字样） |
| 韩文字母 Hangul Jamo | U+1100–11FF | 67 | 仅初声／终声若干辅音字母 |

结论：

- **日文只覆盖到假名层。** 上游团队分工为「假名与符号：韩泳思」，日文 README 亦注明「日本語版の開発は現在進行中」「日本語の漢字はまだ完全には含まれていません」，即假名（含竖排）已相当完整，但日文汉字（日本特有新字体／字形差异）缺失，只能借用中文字符集中共享汉字的中国写法字形。
- **韩文只有字样级支持。** 共 110 个 `-ko` 字形（43 个整音节 + 67 个字母，如 가／각／그／글／한／정 等零星字样），远达不到韩文正文排版可用规模，故 FulinSemiFang 必须引入 Gowun-Batang 补齐韩文，而不能依赖 zhuque 自带的韩文部分。
- 这 110 个韩文字形同样只有 Regular 一套，与上文「只做 Regular」的结论一致。
- 数字不依赖 zhuque 的覆盖：U+0030–U+0039 这 10 个码位由 Simonetta 保证，zhuque 原有的 Alegreya 数字只作为保留变体存在。

## cmap 子表：只支持 format 4 与 format 12

**范围边界：成品 `cmap` 只认 format 4 与 format 12 两类子表，其余旧格式与兜底格式一律放弃支持。**

实测现状（`FulinSemiFang-Regular.ttf`、`ZhuqueFangsong.ttf`、`GowunBatang-Regular-hangul.ttf` 三者一致）都只有 4 个子表，正好覆盖这两类格式：

| 子表 | platformID / platEncID | 作用 |
|---|---|---|
| format 4 | 0 / 3（Unicode BMP） | BMP 码位映射，U+0000–U+FFFF |
| format 12 | 0 / 4（Unicode full） | 全码位映射，含 U+10000 以上 |
| format 4 | 3 / 1（Windows Unicode BMP） | 同上，Windows 侧记录 |
| format 12 | 3 / 10（Windows Unicode full） | 同上，Windows 侧记录 |

取舍理由：

- format 4 + format 12 已能覆盖本项目全部码位（BMP 的汉字、假名、韩文音节、数字与西文，加上 format 12 对增补面的兜底），再加一类子表不带来任何可用码位。
- 其余格式按用途分两类，都不维护：**旧格式** format 0（Mac Roman，仅 ≤ U+00FF）、format 2（High-byte）、format 6（trimmed table）、format 8（mixed 16/32）；**兜底/特殊格式** format 10（trimmed array）、format 13（many-to-one，常用于 last-resort 字体）、format 14（Unicode Variation Sequences，另一套语义）。
- 放弃的含义是明确的：不为这些子表写入映射、不做正确性校验、也不做格式迁移。合并时 `_append_cmap_mapping` 只往受支持的子表里写；若某个码位在所有子表里都写不进去，`append_ttf` 直接抛错（`N 个码位没有可写入的 cmap 子表`），而不是悄悄落到某个旧格式里。当前上游与 donor 都只有 format 4/12，因此该分支从未触发。

边界说明：

- 本约束只管 `cmap` 的**子表格式**，与「哪些码位有映射」是两件事；码位覆盖见上一节。
- `src/FontCompiler/merge.py` 的 `_supports_format` 目前仍保留了 format 0、6、13 三条旧分支（历史上兼容其他字体用）。它们不影响上述结论——现有链路里根本不出现这些子表——但属于待收敛项：政策定为只支持 4/12 后，这三条分支应一并删除，使「不支持」由代码而非仅由输入现状保证。
- 不接受「加一个 format 0 或 13 兜底让老系统也能显示」这类做法：兜底子表只会掩盖映射错误，且 format 13 的 many-to-one 语义会让 `.notdef` 与真实字形混淆。

## CI 与发版（`.github/workflows/fulin-semifang.yml`）

- **路径门禁**：`src/FulinSemiFang/**`、`src/FontCompiler/**`、本 workflow 与 `setup-font-build`、以及 `external/zhuque`、`external/Gowun-Batang`、`external/Alegreya`、`external/simonetta`、`external/fontmake`、`external/glyphsLib`。simonetta 虽然只提供 10 个数字，改动它同样会改成品，所以必须纳入；只改文档、样张、日志不触发。
- **子模块门禁**：checkout 后逐个断言 `ZhuqueFangsong.glyphspackage`、`GowunBatang-Regular.ttf`、`Alegreya/OFL.txt`、`Simonetta-Regular.ttf.ttx`、`simonetta/OFL.txt` 存在，缺一个就地失败。
- **数字门禁**：构建后用 `build/inputs/Simonetta-Regular.ttf` 与 `build/inputs/ZhuqueFangsong.ttf` 重算一遍「H 大写高度 / Simonetta sCapHeight」缩放，逐点比对成品 10 个数字的轮廓、边界与字宽，再检查 `lnum`/`onum`/`tnum`/`pnum` 的 lookup 为空、`glyf` 指令为 0。门禁从源重算而不是写死度量，Simonetta 上游更新后仍然成立。
- **发版模型**：PR 只构建与跑门禁；`main` push 与手动触发才发版。发版标题为 `FulinSemiFang YYYY-MM-DDThh:mm:ssZ`（UTC），tag 参照 cns11643 的写法只用小写字母、数字与连字符：`fulinsemifang-YYYYMMDDThhmmssZ`。时间戳在流程第一步生成，构建与发版共用同一个值。
- **发版资产**：只有 `FulinSemiFang-Regular.zip`，压缩包内仅含编译成品 `FulinSemiFang-Regular.ttf`；licenses 只留在构建 artifact，不进 Release。构建本身也只产出 Regular，不生成 Bold。授权仍按 OFL 1.1，`external/simonetta/OFL.txt` 已复制到 `dist/licenses/Simonetta.txt`。
- **并发**：`cancel-in-progress: false`，避免发版中途被新 push 取消、留下没有 Release 的构建。
