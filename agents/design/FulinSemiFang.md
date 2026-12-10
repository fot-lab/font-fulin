# FulinSemiFang 字体：zhuque 中文 + Gowun-Batang 西文/数字/标点/符号 + Gowun-Batang 韩文

zhuque 朱雀仿宋（SIL OFL 1.1）提供汉字与日文假名，其内置的西文是 Alegreya（SIL OFL 1.1）。

Gowun-Batang 고무바탕（SIL OFL 1.1）提供韩文，并且符号覆盖明显优于 zhuque：zhuque 的全角 ASCII 只有 24/94，Gowun 是 94/94；GB2312 里 zhuque 缺的 290 个非汉字符号，Gowun 能补 208 个。因此西文字母、阿拉伯数字、西文标点、全角标点与全部符号整体改用 Gowun，字宽也采用 Gowun 的宽度并施加同一转换系数。

**组成**：zhuque 汉字与日文假名 + Gowun-Batang 的西文、数字、标点与符号 + Gowun-Batang 韩文。基底 Alegreya 只在 Gowun 没有覆盖的拉丁扩展字母上保留。

## 各字符类别的来源

| 字符类别 | 来源 | 授权 |
|---|---|---|
| 汉字、日文假名 | zhuque 朱雀仿宋 | SIL OFL 1.1 |
| 西文字母（ASCII、Latin-1、Latin Extended 中被覆盖的部分）、全角字母 | Gowun-Batang Regular | SIL OFL 1.1 |
| 阿拉伯数字 U+0030–U+0039 | Gowun-Batang Regular | SIL OFL 1.1 |
| 西文标点、中文标点、全角标点 | Gowun-Batang Regular | SIL OFL 1.1 |
| 带圈数字、罗马数字、货币、数学、箭头、几何、制表符等符号 | Gowun-Batang Regular | SIL OFL 1.1 |
| 空白 U+0020、U+00A0、U+2002、U+2003、U+2005 | Gowun-Batang Regular | SIL OFL 1.1 |
| 全角空格 U+3000 | zhuque（保持 1 em） | SIL OFL 1.1 |
| Gowun 未覆盖的拉丁扩展字母 | zhuque 内 Alegreya | SIL OFL 1.1 |
| 韩文 | Gowun-Batang Regular | SIL OFL 1.1 |

边界：正则只有一条——**Gowun 的每一个非韩文码位都采纳，唯一例外是 U+3000**。U+3000 保持 1 em（1000），否则全角缩进与两端对齐会错位；Gowun 的 U+3000 是 900。空白其余码位（U+0020 = 310、U+00A0 = 310、U+2002 = 500、U+2003 = 1000、U+2005 = 250）同样采纳 Gowun 的文字设计，只改字宽、无轮廓。

## 采纳范围（实测）

`is_donor_glyph()` 的判定就是「Gowun 有、且不是韩文、且不是 U+3000」。实测 Gowun 非韩文码位 1,228 个，扣掉 U+3000 后采纳 **1,227 个**：基底已有 665 个（原地替换）、基底没有 562 个（追加）。

| 区块 | 采纳数 | 说明 |
|---|---|---|
| ASCII 0x20–0x7E | 95 | 字母、数字、标点、空格全覆盖 |
| Latin-1 0xA0–0xFF | 96 | 含 À–ÿ、ß、æøå、«»、°±×÷ |
| Latin Extended-A 0x100–0x17F | 127 | Gowun 多一个 ŉ |
| Latin Extended-B 0x180–0x24F | 62 | Gowun 只覆盖 62/92，其余仍 Alegreya |
| Latin Extended Additional 0x1E00–0x1EFF | 97 | 覆盖 97/164 |
| 全角形式 0xFF01–0xFF5E | 94 | 旧成品只有 24 个，其余靠此补 |
| 中文标点 U+3001–U+303F 等 | 按 Gowun 实有 | 、。《》「」【】〔〕等 |
| 符号区（货币、数学、箭头、几何、制表、带圈、罗马数字） | 按 Gowun 实有 | ① ⑴ Ⅰ ⅰ ─│┌ 等 |

## 换算口径：与韩文共用同一个变换

西文、数字、标点与符号不另立系数，直接复用韩文那一套 `scale` / `dy`（构建时从源字体重算，不写死）：

```
scale = 0.99 × 汉字字面高中位（U+4E00–9FFF） / 韩文音节字面高中位（U+AC00–D7A3）
dy    = 汉字底部中位 − 缩放后韩文音节底部中位
transform = (x·scale, y·scale + dy)
advance'  = round(Gowun advance × scale)
lsb       = 缩放后字形的 xMin（必须与 xMin 一致，否则 FreeType 会按 lsb 平移位图）
```

实测 `scale = 0.942214`、`dy = −19.374`（汉字体高 907、韩文体高 953）。也就是说：西文的轮廓、字宽、左承边与韩文走同一条代码路径、同一个系数；不逐字调宽、不加 tracking、不改字宽比例。整组随之整体下移约 19 em，与韩文一致地以汉字底部为锚，横向不缩放位置。

复合字形（① ㈠ 等由组件拼成）在重绘前用 `DecomposingRecordingPen` 展平，否则会引用成品里不存在的组件名。

### 一个字名服务两个码位时的一处特殊处理

zhuque 把 U+2026（…，基线上的省略号）与 U+22EF（⋯，居中省略号）映射到同一个字形名 `ellipsis`，而 Gowun 是两套不同设计。原地重绘时两者会互相覆盖（第一版实测 U+2026 被 U+22EF 顶掉，纵向位置从 18…122 变成 339…442）。构建时检测到这种情况就克隆字形并改 cmap：U+22EF 落到 `ellipsis.uni22EF`，两个码位各留自己的设计。

## 实测结果（本地 Regular 构建，`tmp/semifang-symbols/dist/`）

| 项目 | 旧成品 | 新成品 |
|---|---|---|
| cmap 码位 | 24,148 | 24,710（+562） |
| 字形数 | 25,072 | 25,718（+646，含 1 个克隆字形） |
| GB2312 缺失的非汉字符号 | 290 | 82 |
| 全角 ASCII 覆盖 | 24/94 | 94/94 |
| 韩文音节 advance 分布 | 16 档 801–905 | 完全一致 |
| U+3000 全角空格 | 1000 | 1000（未动） |
| `sCapHeight` / `sxHeight` | 637 / 452（Alegreya） | 711 / 489（Gowun H / x） |

1,227 个采纳码位逐个核对：`advance` 全部等于 `round(Gowun advance × 0.942214)`，`lsb` 全部等于 xMin，包围盒与「Gowun 包围盒 × scale + dy」一致（0 例外），无空轮廓（除 7 个空白字符），`glyf` 指令为 0。基底已有的 665 个码位全部与旧成品不同，证明确实是替换而非保留。

## 字宽变化的可见后果

按「全面采用 Gowun 宽度并施加同一系数」的要求，以下变化是设计选择而非缺陷：

| 字符类 | 旧字宽 | 新字宽 | 观感 |
|---|---|---|---|
| 中文标点 、。，：；？！ 及全角标点 （）！？ | 1000 | 848 | 不再占满一个字宽，中文行内标点间距收紧约 15% |
| 书名号、单双书名号、方头括号 《》「」【】 | 1000 | 471 | 半字宽，中文书名号明显变窄 |
| 破折号 —、省略号 … | 1000 | 848 | 破折号不再跨满一个字 |
| 带圈／括号数字 ① ⑴ | 缺 | 1036 | 宽于一个字（Gowun 原设计 1100） |
| 罗马数字 Ⅰ ⅰ | 缺 | 264 | 比例宽度，不占一个字 |
| 制表符 ─ │ ┌ | 缺 | 942 | 不占一个字，横竖线无法首尾相接 |
| 拉丁大写 A | 584 | 641 | 随 Gowun 侧宽 |
| 拉丁小写 a | 466 | 466 | 恰好相同（Gowun 495 × 0.9422） |
| 数字 0 / 1 | 537 / 314 | 509 / 424 | 不再是等高窄数字，随 Gowun 比例 |
| ASCII 标点 . , ! + | 305/294/285/506 | 273/273/283/612 | 全部随 Gowun |

## GSUB：剪掉会切回 Alegreya 的替换

西文、数字都换成 Gowun 之后，基底 GSUB 里指向 Alegreya 的替换就成了陷阱：`lnum`/`onum` 是另一套数字，`tnum`/`pnum` 是等宽与比例数字，`sups`/`subs`/`numr`/`dnom`/`sinf`/`frac` 是上下标与分数变体，`liga` 会把 `fi`/`fl`/`Th` 换成 Alegreya 连字，`smcp`/`c2sc` 是小型大写，`aalt` 一条特性就覆盖 491 个采纳码位，`case`/`fwid`/`dlig`/`locl`/`ordn` 同类，连默认开启的 `ccmp` 也会把 Ǆ 这类预组合字拆回 Alegreya 组件。

规则：**凡是「源字形已采纳 Gowun、目标字形不是 Gowun」的映射一律删除**；源与目标都在采纳集合内的映射保留（例如 `fwid` 把 ASCII 标点换成同属 Gowun 的全角标点）。实测剪掉 1,289 条映射，按特性分布如下：

| 特性 | 剪掉 | 特性 | 剪掉 |
|---|---|---|---|
| aalt | 596 | subs | 10 |
| smcp | 212 | sinf | 10 |
| c2sc | 211 | numr | 10 |
| sups | 36 | dnom | 10 |
| vert / vrt2 | 34 / 34 | tnum | 10 |
| case | 29 | onum | 10 |
| ccmp | 18 | fwid | 5 |
| ss06 | 14 | dlig | 4 |
| | | locl / calt / liga | 3 / 1 / 1 |

剪枝后仍有映射的特性（`aalt` 33、`fwid` 25、`ccmp` 11、`frac` 5、`locl` 4、`liga` 1、`ordn` 1 个采纳码位）目标全部是 Gowun 字形，不会出现 Alegreya 设计：`fwid` 指向全角标点，`frac` 指向 Gowun 的 ¼½¾ 一类合字，`liga` 只剩 Gowun 自带的 `fi`/`fl`（U+FB01/FB02）。

实现要点：subtable 必须先 `deepcopy` 再整体替换。lazy 载入的 OT 表在 compile 时会把原始数据回填（早前在 `Feature.LookupListIndex` 上实测过），原地改字典会被覆盖。

## 已知残留不一致（已确认可接受，需记录）

- Gowun 覆盖不到的拉丁扩展字母仍是 Alegreya 设计：Latin Extended-B 30 个、Latin Extended Additional 67 个。它们的复合字形可能引用已被替换的基础字母，属混合设计。
- 竖排变体 `vert`/`vrt2` 随剪枝一并去掉（原本指向 zhuque 的竖排标点）。竖排中文标点因此直接使用 Gowun 的横向设计，不再移位；若日后需要竖排排版，应另行从 Gowun 派生竖排字形，而不是取回 zhuque 的。
- Gowun 也没有的 82 个 GB2312 符号仍然缺失：㈠–㈩、ㄅ–ㄩ、⒈–⒛、┄–┋、Ⅺ Ⅻ、∷ ≌ ≮ ≯、々。
- 制表符按 Gowun 字宽 942 落地，横线无法首尾相接；需要能连线的表格请改用等宽制表方案。
- 基底以数字/字母为组件的其他字形（如带圈字母、预组合字符）仍是 Alegreya 派生轮廓，未重绘。

## 上游来源：从 Glyphs 源编译 Regular，不取公开成品

两侧都尽量靠近源头，只有拿不到源码时才退回成品：

- **zhuque**：`external/zhuque/src/ZhuqueFangsong.glyphspackage` → `FontCompiler.compile_glyphs_to_ttf()` → `build/work/FulinSemiFang/inputs/ZhuqueFangsong.ttf`，作为合并基底。
- **Gowun**：子模块里跟踪的是 `external/Gowun-Batang/sources/GowunBatang.zip`（14 MB，内含 `GowunBatang.glyphs` 114 MB）。构建时先解压到 `build/work/FulinSemiFang/inputs/GowunBatang.glyphs`，再编成 `build/work/FulinSemiFang/inputs/GowunBatang-Regular.ttf`（8.4 MB）作为 donor；`fonts/ttf/GowunBatang-Regular.ttf` 那份公开成品不再进入链路，只留作 `--regular` 的离线比对回退。

Gowun 源是双 master 插值文件（`Weight` 60 / 95），而 `FontCompiler` 只支持单 master。**Regular 实例恰好落在 60 那个 master 上，不需要插值**：`compile_glyphs_to_ttf(..., instance="Regular")` 先让 glyphsLib 生成 designspace，再按 `styleName` 找到实例、要求其实例位置与某个 master 完全重合，然后直接采用那个 master。若将来实例落到两个 master 之间，代码会明确抛「插值导出未实现」，而不是悄悄产出错的字重。Bold 同理可用 `--gowun-instance Bold` 导出，但 FulinSemiFang 只产出 Regular。

两处缓存都以 mtime 判定：解压出的 `.glyphs` 看 zip 的 mtime，编译出的 TTF 看 `.glyphs` 的 mtime，donor 子集额外写一份 `.stamp.json`（记录 donor 与基底的路径、字节数），所以「源码编译」与「成品回退」来回切换时不会误用上一份子集。

1. `is_donor_glyph(cp)`：除韩文与 U+3000 外的全部 Gowun 码位。
2. `_donor_scale()`：从源字体重算 `scale`/`dy`/汉文体高/韩文体高。
3. `resolve_gowun_source()` / `compile_gowun_regular()`：zip → 解压 → 编 Regular 实例 → donor TTF（`build/.../inputs/GowunBatang-Regular.ttf`）；不传 `--regular` 时走这条路。
4. `_collect_donor_codepoints()` / `_prepare_donor_part()`：donor 子集抽「基底缺失的韩文 + 基底缺失的采纳码位」，产物缓存为 `donors/GowunBatang-Regular-adopted.ttf`，旁边 `.stamp.json` 记录 donor 身份（规则变化时须换名，缓存只看 mtime）。
5. `apply_donor_transform()`：韩文与全部采纳码位共用同一个 `Transform(scale, 0, 0, scale, 0, dy)`；`hmtx = (round(advance × scale), xMin)`；遇到一字两码位冲突时走 `_clone_glyph_for_codepoint()`。
6. `prune_foreign_substitutions()`：按上述规则剪 GSUB。
7. `update_latin_metrics()`：`sCapHeight`/`sxHeight` 由替换后的 `H`/`x` 重算（637/452 → 711/489）。
8. `--simonetta` 为可选（`nargs="?"`，裸写取内置 ttx），默认不启用；启用时 Simonetta 数字在上述变换之后覆盖 U+0030–U+0039，版权串才追加 Simonetta 一段。
9. 版本与字重：只产出 Regular，不接收 `--bold`，不生成 `FulinSemiFang-Bold.ttf`（见 `agents/review/FulinSemiFangBoldInvestigation.md`）。

## 验收

- 1,227 个采纳码位全部在位；`advance == round(Gowun advance × scale)`；`lsb == xMin`；包围盒等于「Gowun 包围盒 × scale + dy」；无空轮廓；`glyf` 指令为 0。
- 基底已有的 665 个采纳码位轮廓必须与上一版不同（证明是替换）。
- 保护项：U+3000 仍为 1000；11,172 个韩文音节 advance 分布与上一版逐档一致；旧成品 24,148 个码位零丢失。
- GSUB 不存在「源为采纳字形、目标非采纳字形」的映射。
- `sCapHeight`/`sxHeight` 等于替换后 `H`/`x` 的 yMax。
- 全角 ASCII 覆盖 94/94，GB2312 非汉字缺口 290 → 82。
- 用 `src/FontRender` 出「西文 + 数字 + 西文标点」「全角形式」「中文标点 + 汉字混排」三组样张，重点确认中文标点收紧 15%、书名号半字宽、制表符断线、数字比例宽是否可接受。
- 采纳字形纵向范围落在 `head` 包围盒内。

## 可选方案：Simonetta 数字（默认关闭）

早期方案让 `external/simonetta` 的 Simonetta Regular 提供 10 个等高数字，缩放 `646/1391 ≈ 0.4644`（对齐 Alegreya 大写高度），Simonetta 没有 ttx 之外的二进制，构建前用 `TTFont.importXML` 组装。现在数字统一取 Gowun，该方案只在显式传 `--simonetta` 时启用，用于对比或用旧数字方案出样张；启用时才在 `name` ID 0 追加 `Copyright (c) 2011, BrownFox (www.brownfox.org), with Reserved Font Name "Simonetta"`。

## 上游字重与斜体统计

| 上游字体 | 字重数 | 字重清单 | 斜体数 |
|---|---|---|---|
| Zhuque Fangsong（朱雀仿宋） | 1 | Regular（仅此一个） | 0 |
| Gowun-Batang | 2 | Regular、Bold | 0 |
| Simonetta | 4 | Regular、Italic、Black(900)、BlackItalic | 2 |

统计依据：

- `external/zhuque/src/ZhuqueFangsong.glyphspackage/fontinfo.plist`：`fontMaster` 仅一个 master（`id = m01; name = Regular`），无 `instances`，即上游只发布 Regular 单字重（预览测试版，versionMinor 212）。
- `external/Gowun-Batang/sources/GowunBatang.glyphs`：`instances` 段仅 Regular（`interpolationWeight = 60`）与 Bold（`interpolationWeight = 95; weightClass = Bold`），无 `isItalic`/`italicAngle`/`linkStyle`；导出目录 `fonts/ttf` 只有这两个 TTF。
- `external/simonetta/METADATA.json`：`fonts` 段四项 —— Regular、Italic、Black、BlackItalic。

## 结论：FulinSemiFang 只做 Regular

zhuque 上游只有 Regular、不提供斜体，FulinSemiFang 作为以 zhuque 为主体的拼凑字体只做 Regular 单一字重，不设 Bold/Light，也不提供斜体。Gowun-Batang 虽有 Bold，但为保持中、韩两部分字重一一对应，韩文也只取 Regular。

## 上游字符集覆盖：假名完整、韩文仅 110 字形

| 区块 | 码位范围 | zhuque 实有字形数 | 覆盖情况 |
|---|---|---|---|
| 平假名 | U+3041–3096、U+309D–309E | 88 | 基本齐全（含小写、浊音／半浊音、繰り返し記号、`.vert`） |
| 片假名 | U+30A1–30FA、U+30FD–30FE | 93 | 基本齐全（含小写、`prolonged-kana`、`.vert`） |
| 假名音声扩展 | U+31F0–31FF | 0 | 无 |
| 韩文音节 | U+AC00–D7A3 | 43 | 极少，故韩文必须由 Gowun 补齐 |
| 韩文字母 | U+1100–11FF | 67 | 仅初声／终声若干辅音 |

- 日文只覆盖到假名层：日文汉字缺失，只能借用中文字符集中共享汉字的中国写法。
- 韩文只有字样级支持（110 个 `-ko` 字形），正文排版必须靠 Gowun-Batang。
- 数字不依赖 zhuque 覆盖：U+0030–U+0039 由 Gowun 保证。

## cmap 子表：只支持 format 4 与 format 12

**范围边界：成品 `cmap` 只认 format 4 与 format 12 两类子表，其余旧格式与兜底格式一律放弃支持。**

| 子表 | platformID / platEncID | 作用 |
|---|---|---|
| format 4 | 0 / 3（Unicode BMP） | BMP 码位映射 |
| format 12 | 0 / 4（Unicode full） | 全码位映射 |
| format 4 | 3 / 1（Windows Unicode BMP） | 同上，Windows 侧记录 |
| format 12 | 3 / 10（Windows Unicode full） | 同上，Windows 侧记录 |

- format 4 + format 12 已覆盖本项目全部码位，再加一类子表不带来可用码位。
- 不维护 format 0/2/6/8（旧格式）与 format 10/13/14（兜底与变体序列）。`append_ttf` 只往受支持子表写，写不进去就抛错，不会悄悄落到旧格式。
- `src/FontCompiler/merge.py` 的 `_supports_format` 仍留有 format 0/6/13 三条历史分支，属待收敛项。

## CI 与发版（`.github/workflows/fulin-semifang.yml`）

- **路径门禁**：`src/FulinSemiFang/**`、`src/FontCompiler/**`、本 workflow 与 `setup-font-build`、以及 `external/zhuque`、`external/Gowun-Batang`、`external/Alegreya`、`external/fontmake`、`external/glyphsLib`。只改文档、样张、日志不触发。`external/simonetta` 已退出默认链路，不再触发。
- **子模块门禁**：checkout 后 sparse-checkout 只取 `Gowun-Batang` 的 `sources/GowunBatang.zip` 与 `OFL.txt`（`fonts/ttf/` 不再进工作区），并断言 `ZhuqueFangsong.glyphspackage`、`GowunBatang.zip`、`Alegreya/OFL.txt` 存在。
- **采纳门禁**：先断言 `build/inputs/GowunBatang-Regular.ttf` 存在（证明 donor 是本次源码编译产物、不是上游成品），再用与构建相同的 `is_donor_glyph()` 与 `_donor_scale()` 从源重算（不写死 1,227 与 0.9422），逐个比对成品中采纳码位的 `advance`/`lsb`/`xMin`、断言 `glyf` 指令为 0、U+3000 为 1000，并检查不存在「源采纳、目标非采纳」的 GSUB 映射。
- **发版模型**：PR 只构建与跑门禁；`main` push 与手动触发才发版。发版标题 `FulinSemiFang YYYY-MM-DDThh:mm:ssZ`（UTC），tag 为 `fulinsemifang-YYYYMMDDThhmmssZ`，时间戳在流程第一步生成。
- **发版资产**：只有 `FulinSemiFang-Regular.zip`（内含成品 TTF），licenses 只留在构建 artifact：`Zhuque.txt`、`Alegreya.txt`、`Gowun-Batang.txt`。
- **并发**：`cancel-in-progress: false`，避免发版中途被取消。