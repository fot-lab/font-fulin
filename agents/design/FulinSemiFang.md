# FulinSemiFang 字体：zhuque 中文 + Gowun-Batang 西文/数字/标点/符号 + Gowun-Batang 韩文 + STIX Two Math 数学运算符

zhuque 朱雀仿宋（SIL OFL 1.1）提供汉字与日文假名，其内置的西文是 Alegreya（SIL OFL 1.1）。

Gowun-Batang 고무바탕（SIL OFL 1.1）提供韩文，并且符号覆盖明显优于 zhuque：zhuque 的全角 ASCII 只有 24/94，Gowun 是 94/94；GB2312 里 zhuque 缺的 290 个非汉字符号，Gowun 能补 208 个。因此西文字母、阿拉伯数字、西文标点、全角标点与全部符号整体改用 Gowun，字宽也采用 Gowun 的宽度并施加同一转换系数。

**组成**：zhuque 汉字与日文假名 + Gowun-Batang 的西文、数字、标点与符号 + Gowun-Batang 韩文 + STIX Two Math 的数学运算符区 U+2200–22FF（∂ U+2202 保留 Gowun）。基底 Alegreya 只在 Gowun 没有覆盖的拉丁扩展字母上保留。

## 各字符类别的来源

| 字符类别 | 来源 | 授权 |
|---|---|---|
| 汉字、日文假名 | zhuque 朱雀仿宋 | SIL OFL 1.1 |
| 西文字母（ASCII、Latin-1、Latin Extended 中被覆盖的部分）、全角字母 | Gowun-Batang Regular | SIL OFL 1.1 |
| 阿拉伯数字 U+0030–U+0039 | Gowun-Batang Regular | SIL OFL 1.1 |
| 西文标点、中文标点、全角标点 | Gowun-Batang Regular | SIL OFL 1.1 |
| 带圈数字、罗马数字、货币、箭头、几何、制表符等符号 | Gowun-Batang Regular | SIL OFL 1.1 |
| 数学运算符 U+2200–22FF（`--stix-math`，默认开启；∂ U+2202 除外） | STIX Two Math（由 UFO 源编译） | SIL OFL 1.1 |
| 空白 U+0020、U+00A0、U+2002、U+2003、U+2005 | Gowun-Batang Regular | SIL OFL 1.1 |
| 全角空格 U+3000 | zhuque（保持 1 em） | SIL OFL 1.1 |
| Gowun 未覆盖的拉丁扩展字母 | zhuque 内 Alegreya | SIL OFL 1.1 |
| 韩文 | Gowun-Batang Regular | SIL OFL 1.1 |
| 带圈带点数字 ⓵–⓾ ⒈–⒛（`--chillkai-digits`） | ChillKai | SIL OFL 1.1 或 OGDL 1.0 |
| 制表符整区 U+2500–257F（`--chillkai-gentium-symtab`） | ChillKai | SIL OFL 1.1 或 OGDL 1.0 |

边界：正则只有一条——**Gowun 的每一个非韩文码位都采纳**，U+3000 保持 1 em（1000），否则全角缩进与两端对齐会错位；Gowun 的 U+3000 是 900。空白其余码位（U+0020 = 310、U+00A0 = 310、U+2002 = 500、U+2003 = 1000、U+2005 = 250）同样采纳 Gowun 的文字设计，只改字宽、无轮廓。数学运算符区 U+2200–22FF 在采纳完成后由 STIX Two Math 整区替换，属合并之后的后续覆盖，不影响 `is_donor_glyph()` 的判定（见「第四来源：STIX Two Math」）。

## 采纳范围（实测）

`is_donor_glyph()` 的判定就是「Gowun 有、且不是韩文、且不是 U+3000」。实测 Gowun 非韩文码位 1,228 个，扣掉 U+3000 后采纳 **1,227 个**：基底已有 665 个（原地替换）、基底没有 562 个（追加）。

采纳之后还有两处整区覆盖：U+2200–22FF 换成 STIX Two Math（该区 Gowun 实有 47 个，其中 46 个被顶掉、∂ U+2202 留下）、U+2500–257F 换成 LXGW WenKai（其中 68 个原本是 Gowun 的）。所以成品里仍保留 Gowun 设计的非韩文字形是 1,227 − 68 − 46 = **1,113 个**（CI 门禁按同一套规则从源重算，不写死这个数）。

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

## 换算口径：一个缩放、一个供体基线、四个锚点

轮廓缩放只有一个系数，纵向位置按字符类别分四个锚点（都在构建时从源字体重算，不写死）：

```
scale      = 0.99 × 汉字字面高中位（U+4E00–9FFF） / 韩文音节字面高中位（U+AC00–D7A3）
baseline   = 供体自身拉丁基线（Gowun 平底大写字母底边中位，80）
offset_x   = 该类别的底边在成品里要落到的 y
dy_x       = offset_x − scale × baseline
transform  = (x·scale, y·scale + dy_x)
advance'   = round(Gowun advance × scale)
lsb        = 缩放后字形的 xMin（必须与 xMin 一致，否则 FreeType 会按 lsb 平移位图）
```

阿拉伯数字在这一步之后再走一次字宽统一：`DIGIT_CODEPOINTS`（U+0030–0039）取十个数字里最宽的供体 advance，`advance = round(最宽 advance × scale)`；自身字宽更窄的那个右移 `(统一字宽 − 自身字宽) / 2`，位移量由两端 advance 换算得到，供体自带的左右承边不对称随之保留。

| 锚点 | 落点 | dy | 作用对象 |
|---|---|---|---|
| 韩文（지） | 지 U+C9C0 的墨迹底边 = 汉字底边 −107 | −86.271 | 韩文音节 |
| 表意标点 | 供体韩文底边中位 = 汉字底边 | −19.374 | `HAN_ANCHOR_RANGES` |
| 逗号 | `,` `，` 底边 = `;` `；` 底边 −120 | −40.266 | `COMMA_CODEPOINTS` |
| 拉丁 | 供体基线 = zhuque 自己的拉丁基线 −12 | −87.377 | 西文、数字、一般符号 |

实测 `scale = 0.942214`、`baseline = 80`（汉字体高 907、韩文体高 953）。西文的轮廓、字宽、左承边与韩文共用同一个系数，不逐字调宽、不加 tracking、不改字宽比例。

韩文锚点取 지 而不取韩文底边中位数：Gowun 里无收音音节墨迹底边最高（지 `−22`、가 `−22`），带收音音节低 60~70（각 `−88`、한 `−57`），中位数为 `−93`。按中位数对齐时无收音音节浮在汉字底上方 67 em；按 지 对齐后 지/가 落到 −107，각 落到 −169、한 落到 −140，韩文顶 719~725 低于汉字顶 773~800。逗号在供体里比句号低 50 em（`,` `，` 底边 −85，`;` `；` 底边 −35），按拉丁锚点落地时半角逗号比全角逗号低 68 em，故单独给逗号一个锚点，两者同位移落到分号底边。

复合字形（① ㈠ 等由组件拼成）在重绘前用 `DecomposingRecordingPen` 展平，否则会引用成品里不存在的组件名。

### 一个字名服务两个码位时的克隆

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

1,227 个采纳码位逐个核对：`advance` 全部等于 `round(Gowun advance × 0.942214)`（0–9 十个数字按最宽的那个统一），`lsb` 全部等于 xMin，包围盒与「Gowun 包围盒 × scale + dy」一致（0 处偏差），无空轮廓（除 7 个空白字符），`glyf` 指令为 0。基底已有的 665 个码位全部与旧成品不同，证明确实是替换而非保留。

补 ChillKai 后的第二轮（`tmp/semifang-numath/dist/`，同样 TTF 直抽，当时两个 ChillKai 开关全开；数学运算符后来改由 STIX Two Math 整区提供，见「第四来源」）：

| 项目 | 不带开关 | 带开关 |
|---|---|---|
| cmap 码位 | 24,710 | 25,008（+298） |
| 字形数 | 25,718 | 26,084（+366） |
| U+2200–22FF | 48/256 | 256/256 |
| 带圈带点数字（30 个） | 0/30 | 30/30 |
| U+2500–257F | 68/128，advance 942 | 128/128，advance 1000，格子 1 em |

归属：12,217 基底保留 + 12,493 Gowun 采用 + 298 ChillKai 补入 = 25,008。上表第一轮成品的纵向数值（`①` 的 −123…800、`1` 的 +56…716）测于拉丁锚点还在「Gowun 抬升位」的旧版本；当前 `build.py` 已把拉丁锚点落到 zhuque 自己的基线 −12，两轮数值不可直接对比。

## 字宽变化的可见后果

按「全面采用 Gowun 宽度并施加同一系数」的要求，以下变化是设计选择而非缺陷：

| 字符类 | 旧字宽 | 新字宽 | 观感 |
|---|---|---|---|
| 中文标点 、。，：；？！ 及全角标点 （）！？ | 1000 | 848 | 不再占满一个字宽，中文行内标点间距收紧约 15% |
| 书名号、单双书名号、方头括号 《》「」【】 | 1000 | 471 | 半字宽，中文书名号明显变窄 |
| 破折号 —、省略号 … | 1000 | 848 | 破折号不再跨满一个字 |
| 带圈／括号数字 ① ⑴ | 缺 | 1036 | 宽于一个字（Gowun 原设计 1100） |
| 罗马数字 Ⅰ ⅰ | 缺 | 264 | 比例宽度，不占一个字 |
| 制表符 ─ │ ┌ | 缺 | 942 | 不占一个字，横竖线无法首尾相接；开 `--chillkai-gentium-symtab` 后为 1000 且按 em 对齐 |
| 拉丁大写 A | 584 | 641 | 随 Gowun 侧宽 |
| 拉丁小写 a | 466 | 466 | 恰好相同（Gowun 495 × 0.9422） |
| 数字 0 / 1 | 537 / 314 | 509 / 509（`1` 由 424 补齐到同一字宽） | 十个数字等高、等宽，`1` 的墨迹按字宽之差右移一半 |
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

## 基础字母必须同源：西里尔与希腊的冻结区

规则：**同一文种的基础字母只能来自一个源头，附标允许混搭**。拉丁的基字母归 Gowun，附标用 zhuque 还是 Gowun 都不影响同源，所以 Latin Extended 一类的混搭保留。西里尔与希腊的基字母是 zhuque 自己的设计，必须整套留 zhuque。

问题在于 zhuque 并不是逐字自绘：它大量用拉丁字形拼复合字。换供体时这些拉丁字形被 Gowun 顶掉，拼在它们上面的西里尔/希腊字母就跟着换了笔画，而旁边的自绘字母纹丝不动，同一字母表内部分裂。

| 文种 | 复合字 | 直接焊在拉丁字形上 | 后果 |
|---|---|---|---|
| 西里尔 U+0400–04FF | 83 / 180 | 60 个 | `А←A Р←P Е←E В←B М←M Н←H О←O С←C Т←T Х←X`、`а←a е←e р←p о←o с←c у←y х←y` 变 Gowun，而 `Б Д Ж И Л У Ф Ц Ч Ш Щ Э Ю Я` 仍是 zhuque |
| 西里尔补充 U+0500–052F | — | 4 个 | `Ԛ ԛ Ԝ ԝ` 焊在 `Q q W w` |
| 希腊大写 U+0391–03A9 | 24 个里 12 个 | 12 个 | `Α←A Β←B Ε←E Ζ←Z Η←H Ι←I Κ←K Μ←M Ν←N Ο←O Ρ←P Τ←T Χ←X`；而 `Γ Δ Θ Λ Ξ Π Σ Υ Φ Ψ Ω` 自绘，**大写字母表一半一半**，比西里尔更糟 |
| 希腊多调 U+1F00–1FFF | 76 个 | 大写带气符那批 | 同上，`Ἀ←A` 一类 |
| 希腊小写 | 0 | 0 | 全部自绘，本来就没问题 |

此外还有一层间接牵连：西里尔/希腊引用的不一定是纯拉丁字母，也可能是 `AE ae hbar dotlessi uni018F`、组合符 `uni0308 uni0304 acutecomb gravecomb uni0335` 这类共享底座。

**做法**：在 `apply_donor_transform()` 顶掉供体**之前**，把落在冻结区、且组件根引用了「即将被顶掉的字形名」的复合字就地展平，锁住 zhuque 轮廓。展平后组件替换够不到它，拉丁侧仍整套换 Gowun。

- 冻结区 `FREEZE_RANGES = ((0x0370, 0x03FF), (0x0400, 0x052F), (0x1F00, 0x1FFF))`，函数 `freeze_own_script_composites()`。实测展平 86 个字形（父字展平后，引用它的子字不再需要单独处理）。
- 不冻结的：拉丁（含 Latin Extended 混合附标）、标点与竖排形式（U+037E、U+FE10–FE4F）。后者不是字母，`︐ ︑ ︵ ︶` 引用的是 ASCII 逗号句号括号，而水平方向这些标点本来就是 Gowun，跟着走才能和横排一致。
- **坑**：`fontTools` 的 `Glyph.expand(glyf)` 只是解码惰性加载的数据，**不展平组件**。第一版用它，日志照样报「展平 162 个」，复查 `uni0410` 仍是 composite。必须用 `DecomposingRecordingPen` + `TTGlyphPen` 真正展开。

## 拉丁附标：位置跟供体，整字展平

- 冻结区与拉丁附标重排各自独立成模块，`build.py` 只负责按开关调用：

| 模块 | 入口 | 开关 |
|---|---|---|
| `own_script_flatten.py` | `freeze_own_script_composites()` | `--own-script-flatten / --no-own-script-flatten`（默认开） |
| `latin_marks.py` | `rebase_latin_composites()` | `--latin-marks {donor,keep}`（默认 donor） |

拉丁基字母换成 Gowun 之后，带附标的复合字仍留着基底那一套组件位移：组件名照旧、基字轮廓已换、附标位置没换。两套字体对附标原点的约定差一个常量（zhuque 附标墨迹中心约 199、Gowun 约 300，缩放后恒差约 83），于是 `ǎ ǐ ǒ ǔ` 一类整体右移，而 Gowun 自己画成简单轮廓的 `ā ē ě` 没有问题——观感就是「第三声只有 e 对得上」。

`latin_marks.py` 不再猜常量，而是从供体自己的预组合字反推两件事：

- 间距按**附标**取中位数：附标底边到基字顶边（上标）或基字底边到附标顶边（下标）。`U+0300` 65、`U+0301` 62、`U+0304` 119、`U+030C` 65、`U+0323` 60、`U+0327` 45（供体 em）。
- 水平位移按**基字**取中位数：附标墨迹中心减基字墨迹中心。它与附标无关、与基字强相关（同一基字换附标位移不变）：`a` −20、`e` +10、`o` −0.5、`u` 0、`c` +7.5、`s` +13.5。
- 供体没给预组合字的附标（如 `U+0331` macron below）退回同类附标的间距中位数与水平 0，仍按同一节奏排。

命中条件是「拉丁区块内、附标组件已被供体替换」——不是「基字被替换」。附标轮廓一换，它的原点约定也跟着换，底下压的是供体基字（`ǎ`）还是基底自绘的基字（`Ǯ = ʒ + 附标`）都一样要重算。重排后整字展平成简单轮廓；基字已换 Gowun 的，advance 取基字字宽（与 Gowun 自己的 `Í = I`、`Ā = A` 一致），基字没换的保持原 advance。

**实测（本地 TTF 直抽构建，208.2 s；对照组只差 `--latin-marks keep` 一个开关）**

- 64 个复合字被重排并展平（其中 62 个 advance 也一起归到基字宽度，`Ǯ ǯ` 的基字仍来自基底、advance 不变）；两者字形名与顺序、cmap 完全一致，只有这 64 个的轮廓与 62 个的 hmtx 不同。
- `ǎ` 附标中心偏移 +57.5 → −18.5、`ǒ` +104 → 0、`ǔ` +103 → 0、`ǐ` −146 → 展平后落在基字中心；对照 `ā`/`ō`/`ū` 的原值 −19 / −0.5 / 0，同基字上完全一致。
- advance 回到基字宽度：`uni01CF` Ǐ 361 → 264（= `I` 264）、`uni1E2A` Ḫ 754 → 669（= `H` 669）、`uni1E0C` Ḍ 703 → 641（= `D` 641）。

**实测（`tmp/semifang-freeze2`，含 ChillKai 补字，97.5 s）**

- 冻结区 501 个码位与 zhuque 归一化最大偏差 **0.0000**，>0.02 的 0 个，渲染 IoU 全 1.0。
- 非冻结区的 zhuque 自有码位与上一版 0 变更；字形数 26 084、cmap 25 008、advance 未变；制表符仍 `advance=1000`。
- 反证未冻结时的破坏：冻结区 704 个码位里 204 个渲染与 zhuque 不一致，最狠 `ј` IoU 0.086、`Ј` 0.115、`Ӕ` 0.252、`;` 0.324、`ї` 0.329；另一半字母完全一致（中位 IoU 1.0），所以观感是「少部分被顶替」。

## 已知残留不一致（已确认可接受，需记录）

- Gowun 覆盖不到的拉丁扩展字母，其基字母仍是 Gowun（同源成立），附标位置按供体关系重排并整字展平，见上一节；附标本身可以来自任一来源。
- 竖排变体 `vert`/`vrt2` 随剪枝一并去掉（原本指向 zhuque 的竖排标点）。竖排中文标点因此直接使用 Gowun 的横向设计，不再移位；若日后需要竖排排版，应另行从 Gowun 派生竖排字形，而不是取回 zhuque 的。
- Gowun 与 zhuque 都缺的 GB2312 符号在默认构建里仍有 70 个：㈠–㈩、ㄅ–ㄩ、⒈–⒛、Ⅺ Ⅻ、々（数学运算符区的 ∶ ∷ ≌ ≮ ≯ ∧ ∨ ⊥ ∠ ⊙ 等由 STIX Two Math 补齐，制表段的 ┄–┋ 由 LXGW WenKai 补齐，故比旧口径的 82 少 12）。开 `--chillkai-digits` 后降到 50（补上 ⒈–⒛）。
- 制表符在默认构建里按 Gowun 字宽 942 落地，横线无法首尾相接；开 `--chillkai-gentium-symtab` 后整区换成 ChillKai、advance 恒 1000、格子按 em 定位，才能连线制表。
- 基底以数字/字母为组件的其他字形（如带圈字母、预组合字符）仍是 Alegreya 派生轮廓，未重绘。

## 上游来源：从 Glyphs 源编译 Regular，不取公开成品

两侧都尽量靠近源头，只有拿不到源码时才退回成品：

- **zhuque**：`external/zhuque/src/ZhuqueFangsong.glyphspackage` → `FontCompiler.compile_glyphs_to_ttf()` → `build/work/FulinSemiFang/inputs/ZhuqueFangsong.ttf`，作为合并基底。
- **Gowun**：子模块里跟踪的是 `external/Gowun-Batang/sources/GowunBatang.zip`（14 MB，内含 `GowunBatang.glyphs` 114 MB）。构建时先解压到 `build/work/FulinSemiFang/inputs/GowunBatang.glyphs`，再编成 `build/work/FulinSemiFang/inputs/GowunBatang-Regular.ttf`（8.4 MB）作为 donor；`fonts/ttf/GowunBatang-Regular.ttf` 那份公开成品不再进入链路，只留作 `--regular` 的离线比对回退。
- **STIX Two Math**：`external/stixfonts/source/STIXTwoMath.ufo` → `FontCompiler.compile_ufo_to_ttf()` → `build/work/FulinSemiFang/inputs/STIXTwoMath.ttf`，供数学运算符整区替换（详见「第四来源」）。

两侧都走流式加载：zhuque 的 `.glyphspackage` 逐 `.glyph` 解析，Gowun 的单文件 `.glyphs` 按字节区间切分后逐段解析，字形转完即落盘驱逐。同一份 Gowun 源，整树解析的 Glyphs→UFO 子进程峰值 2 615 MB，流式后 147 MB；编出的 donor 与整树版字节数相同、逐字形轮廓无差异。CI 用默认 `--work-root build`（产物落 `build/inputs/`），本地建议显式给 `--work-root build/work/FulinSemiFang`。workflow 只传 `--zhuque` 与 `--gowun-source`，并在构建后用日志断言「没有走成品 TTF 回退」。

Gowun 源是双 master 插值文件（`Weight` 60 / 95），而 `FontCompiler` 只支持单 master。**Regular 实例恰好落在 60 那个 master 上，不需要插值**：`compile_glyphs_to_ttf(..., instance="Regular")` 先让 glyphsLib 生成 designspace，再按 `styleName` 找到实例、要求其实例位置与某个 master 完全重合，然后直接采用那个 master。若将来实例落到两个 master 之间，代码会明确抛「插值导出未实现」，而不是悄悄产出错的字重。Bold 同理可用 `--gowun-instance Bold` 导出，但 FulinSemiFang 只产出 Regular。

两处缓存都以 mtime 判定：解压出的 `.glyphs` 看 zip 的 mtime，编译出的 TTF 看 `.glyphs` 的 mtime，donor 子集额外写一份 `.stamp.json`（记录 donor 与基底的路径、字节数），所以「源码编译」与「成品回退」来回切换时不会误用上一份子集。

1. `is_donor_glyph(cp)`：除韩文与 U+3000 外的全部 Gowun 码位。
2. `_donor_params()`：从源字体重算 `scale`（韩文体高 = 0.99 × 汉字体高）、供体自身拉丁基线 `baseline`，以及四个锚点的落点——`offset_hangul`（지 底贴汉字底）、`offset_han`（表意标点按韩文底边中位贴汉字底）、`offset_comma`（逗号底贴分号底）、`offset_latin`（供体基线落到 zhuque 自己的拉丁基线）。
3. `resolve_gowun_source()` / `compile_gowun_regular()`：zip → 解压 → 编 Regular 实例 → donor TTF（`build/.../inputs/GowunBatang-Regular.ttf`）；不传 `--regular` 时走这条路。
4. `_collect_donor_codepoints()` / `_prepare_donor_part()`：donor 子集抽「基底缺失的韩文 + 基底缺失的采纳码位」，产物缓存为 `donors/GowunBatang-Regular-adopted.ttf`，旁边 `.stamp.json` 记录 donor 身份（规则变化时须换名，缓存只看 mtime）。
5. `apply_donor_transform()`：按四个锚点分批重绘——韩文走 `dy_hangul`，`COMMA_CODEPOINTS` 走 `dy_comma`，`HAN_ANCHOR_RANGES` 里的表意标点走 `dy_han`，西文/数字/一般符号走 `dy_latin`（四者共用 `scale` 与 `baseline`，只是基线落点不同）；`hmtx = (round(advance × scale), xMin)`；遇到一字两码位冲突时走 `_clone_glyph_for_codepoint()`。重绘后 `unify_digit_advances()` 把 U+0030–0039 统一到最宽的那个字宽，窄的按 `(统一 − 自身) / 2` 右移，`lsb` 按新墨迹重算；随后 `_verify_anchor()` 断言四个锚点都落在预期位置。
6. `prune_foreign_substitutions()`：按上述规则剪 GSUB。
7. `update_latin_metrics()`：`sCapHeight`/`sxHeight` 由替换后的 `H`/`x` 重算（637/452 → 711/489）。
8. `--simonetta` 为可选（`nargs="?"`，裸写取内置 ttx），默认不启用；启用时 Simonetta 数字在上述变换之后覆盖 U+0030–U+0039，版权串才追加 Simonetta 一段。
9. `--chillkai-digits` 为可选（`nargs="?"`，裸写取 `external/Chillkai-release/ChillKai/ChillKai.ttf`），默认不启用；启用时 `apply_chillkai_digits()` 在 Gowun 变换与 Simonetta 之后、STIX 整区之前补入 30 个带圈带点数字，版权串才追加 ChillKai 一段（见「第三来源」）。
10. `--stix-math` 为可选（`nargs="?"`，裸写取 `external/stixfonts/source/STIXTwoMath.ufo`），**默认启用**，`--no-stix-math` 可关；启用时先 `compile_stix_math()` 由 UFO 源编出 `inputs/STIXTwoMath.ttf`（mtime 缓存），再由 `apply_stix_math()` 把 U+2200–22FF 整区换成 STIX（保留 U+2202），版权串才前置 STIX 一段（见「第四来源」）。
11. `--lxgw-symtab` 为可选（同一份 LXGW WenKai），默认开启；`apply_lxgw_symtab()` 把 U+2500–257F **整区**换成 LXGW，advance 强制 1000、格子按 em 框定位（见下节）。
12. 版本与字重：只产出 Regular，不接收 `--bold`，不生成 `FulinSemiFang-Bold.ttf`（见 `agents/review/FulinSemiFangBoldInvestigation.md`）。

## 验收

- 1,227 个采纳码位全部在位；`advance == round(Gowun advance × scale)`（0–9 等于统一的 `digit_uniform`）；`lsb == xMin`；包围盒等于「Gowun 包围盒 × scale + 所属锚点的 dy」；无空轮廓；`glyf` 指令为 0。
- 数字：十个字宽都等于 `digit_uniform`；每个数字的墨迹中心相对字宽中心的偏移，等于供体同一偏移 × `scale`（±2），即位移量只由字宽之差决定。
- 四个锚点：지 底 = 汉字底（±1），逗号底 = 分号底（±1），merge 后实测的拉丁基线 = zhuque 原来的拉丁基线（±1）。
- 基底已有的 665 个采纳码位轮廓必须与上一版不同（证明是替换）。
- 保护项：U+3000 仍为 1000；11,172 个韩文音节 advance 分布与上一版逐档一致；旧成品 24,148 个码位零丢失。
- GSUB 不存在「源为采纳字形、目标非采纳字形」的映射。
- `sCapHeight`/`sxHeight` 等于替换后 `H`/`x` 的 yMax。
- 数学运算符 U+2200–22FF：覆盖 256/256；除 ∂ 外的 255 个字形名都是 `uni<CP>.stix`、∂ 仍是 Gowun 设计；整区 `bbox` 满足同一个 `Transform(scale=907/900, dy=成品数学轴−scale×259)`；− 与 + 的中心差 ≤ 4 单位；∑ 顶边高于汉字体高；∣ 体高等于汉字体高（±2）。
- 全角 ASCII 覆盖 94/94，GB2312 非汉字缺口 290 → 70（开 `--chillkai-digits` 后 50）。
- 开 `--chillkai-gentium-symtab` 时：U+2500–257F 覆盖 128/128、全部 advance = 1000、墨迹不越出 `−150…850` × `0…1000`；`─ │ ┼` 必须正好贴到格子四边，相邻格连线不断。
- 制表符连通性：按 1 em 行距渲染 2×2 表后数连通域，细线 / 粗线各 1 块、双线 5 块（外圈 1 + 每格内环 4），任一线型块数变多即为断开。
- 用 `src/FontRender` 出「西文 + 数字 + 西文标点」「全角形式」「中文标点 + 汉字混排」三组样张，重点确认中文标点收紧 15%、书名号半字宽、制表符断线、十个数字等宽后 `1` 的落位。
- 采纳字形纵向范围落在 `head` 包围盒内。
- 冻结区自洽：U+0370–03FF、U+0400–052F、U+1F00–1FFF 的每个码位与基底 zhuque 归一化一致（最大偏差 0，渲染 IoU 1.0）；同一批码位不应出现 Gowun 笔画。可复用 `tmp/probe_*` 的做法：`DecomposingRecordingPen` 取点后按「减去包围盒中心、除以最大边长」归一化比对。

## 可选方案：Simonetta 数字（默认关闭）

早期方案让 `external/simonetta` 的 Simonetta Regular 提供 10 个等高数字，缩放 `646/1391 ≈ 0.4644`（对齐 Alegreya 大写高度），Simonetta 没有 ttx 之外的二进制，构建前用 `TTFont.importXML` 组装。现在数字统一取 Gowun，该方案只在显式传 `--simonetta` 时启用，用于对比或用旧数字方案出样张；启用时才在 `name` ID 0 追加 `Copyright (c) 2011, BrownFox (www.brownfox.org), with Reserved Font Name "Simonetta"`。

## 第三来源：ChillKai（带圈带点数字，默认关闭）

ChillKai（`external/Chillkai-release/ChillKai/ChillKai.ttf`，upem 1000）只做一件事：`--chillkai-digits` 补入 30 个带圈带点数字（只填空位、不覆盖）。它的制表符**不再使用**（见下节），数学运算符**也不再使用**（整区改由 STIX Two Math 提供，见「第四来源」）。

### 补字：带圈带点数字（`--chillkai-digits`）

zhuque 与 Gowun 都没有的两块码位由 ChillKai 补齐：

| 组 | 码位 | 数量 | 落地方式 |
|---|---|---|---|
| 带圈数字 ⓵–⓾ | U+24F5–U+24FE | 10 | 对齐成品 ① 的外径与圆心 |
| 带点数字 ⒈–⒛ | U+2488–U+249B | 20 | 对齐成品数字的体高与底边 |

**只补空位，不覆盖**：`apply_chillkai_digits()` 逐码位先看合并后 cmap，已有的一律跳过，所以 zhuque / Gowun 永远优先。

**参数在构建时反解，不写死**（`_chillkai_anchors()`，只剩两个锚点）：

| 组 | 参照 | 实测 scale | 实测 dy |
|---|---|---|---|
| ⒈–⒛ | 成品 `1`（U+0031）的 yMin/yMax | 1.0510 | 9.02 |
| ⓵–⓾ | 成品 `①`（U+2460）的外径与中心 | 1.1803 | −87.13 |

字宽照 ChillKai 原值（数字恒 1000），轮廓在字身内水平居中。落地后 ⒈ 落到 `−12…648` 与成品 `1` 同框，⓵ 落到 `−191…732`、外径 923 与 `①` 完全同框。

新增字形命名 `uni<CP>.chillkai`，同时同步 `glyphOrder`、`glyf`、`hmtx` 与全部 cmap 子表（format 4/12 均能承载 BMP）。启用时 `name` ID 0 前置 `Copyright (c) 2018-2022 ChillType (ChillKai).`（该字体 name ID 13 允许在 OGDL 1.0 与 SIL OFL 1.1 之间二选一，仓库内 `external/Chillkai-release/` 带 OFL 文本）。

顺带效果：GB2312 缺口从 70 降到 50（补上 ⒈–⒛）。剩下 50 个里 38 个（々 与 ㄅ–ㄩ）由 `--chillkai-zhuyin` 补齐（见下节），余 12 个（㈠–㈩、Ⅺ Ⅻ）仍空。

**曾经用过 ChillKai 补数学运算符（已废除）**：早期版本用同一个开关（`--chillkai-gentium-numath`）把 U+2200–22FF 缺的 208 个码位从 ChillKai 补进来，按当时成品已有的 48 个 Gowun 数学符号的体高中位数/底边中位数定标（scale 1.0894、dy 8.86）。该做法把两套设计（Gowun 的 48 个 + ChillKai 的 208 个）混在同一区里，笔画风格与纵向比例都不统一，现整区改为 STIX Two Math，开关收窄为 `--chillkai-digits`。

## 注音符号与 々：从 ChillKai 搬，按大写字母高度定标（`--chillkai-zhuyin`，默认关闭）

U+3005（々）与 U+3105–3129（ㄅ–ㄩ）共 38 个码位在基底 zhuque 与 Gowun 里都是空的，成品此前 0/38。开关打开后整批从 ChillKai 引入，只填空位。`chillkai_zhuyin.py` 独立维护，`build.py` 只按开关调用。

**定标不按 em 框**。两套字体都是 1000 upem，但 em 框与字身框并不重合，照 em 换算会让这批本来大小不一的字母整体错位。改为量墨迹：ChillKai 的常 U+5E38 当尺子（字重满框），目标高度取成品的 H（U+0048）。

按汉字高度落位行不通：成品汉字满框 928，注音字母搬过来就和正文汉字一样大，而声调符号是拉丁的尺寸（492…666），比字母顶边低 118–188，排出来符号悬在字母腰部。改按 H 落位，注音字母缩到 0.71，顶边落到 627–651，声调符号正好压在字母顶边这一带。

| | bbox | 高 | x 中心 | y 中心 |
|---|---|---|---|---|
| 成品 H | (33, −12, 636, 643) | 655.0 | 334.5 | 315.5 |
| ChillKai 常 | (123, −130, 877, 795) | 925.0 | 500.0 | 332.5 |

\[ \text{scale} = \frac{655.0}{925.0} = 0.708108,\quad dx = 500 - 500 \times \text{scale} = +145.946,\quad dy = 315.5 - 332.5 \times \text{scale} = +80.054 \]

三个数拟合一次后写成 `chillkai_zhuyin.CHILLKAI_ZHUYIN_FIT`，构建时只读取、不重算；`fit_from_reference()` 是同一套拟合的实现，需要重新定值时单独跑。整套注音符号套同一个变换，所以它们彼此的相对大小与相对位置保持 ChillKai 的设计。

**字宽**：这批在 ChillKai 里都是 1 em 全角，照 1 em 摆进成品，墨迹（286–584 单位）两侧各空 200 单位以上，声调符号跟在后面像隔了一格。改成 `ZHUYIN_ADVANCE = round(upem × scale) = 708`，墨迹随批次左移、em 中心落到新字宽中心，边距回到 60–220。收窄用的是与高度同一个 0.708，疏密比例与 ChillKai 自己的排法一致（源字体墨迹 702 / em 1000、边距 149，乘 0.708 得 105）。判据是「供体字宽等于供体 upem」走 708，其余按缩放比算。

**实测**（本地 Regular 构建，65.1 s，字形 26,101 → 26,139）：

- 38 个码位全部补齐，命名 `uni<CP>.chillkai`，advance 全为 708。
- 字面随 0.708108 缩小：ㄅ 851 → 600（顶边 627，与 H 的 643 差 16）、ㄉ 866 → 612、ㄩ 668 → 471、ㄧ 155 → 109、々 657 → 464。
- 与声调符号的配合（以 ㄅ 为参照，负数即符号顶边高于字母顶边）：ˉ 31、ˊ −39、ˇ −25、ˋ −39、˙ −2。旧定标下同样是 ㄅ：ˉ 188、ˊ 118、ˇ 132、ˋ 118、˙ 155。
- 字宽收窄后，ㄅ 墨迹右侧到下一个 ˉ 墨迹左侧的空隙从 340 降到 144（ㄅ 右缘 600，ˉ 在 708+36 起笔），声调符号与前一音节连成一组。
- 参照字常未变：`h=928.0`，与补字前一致。
- 门禁逐字复算：每个码位的成品 bbox 与「供体 bbox × scale + (dx, dy)」偏差 ≤ 2，超出即报错；参照字常的墨迹高度须仍为 928。

## 西文附标的字宽：按墨迹分四档（`tone_marks.py`，始终执行）

ˉ ˊ ˇ ˋ ˙ 五个码位同时是拼音声调与注音声调，没有另一套码位可用，一个字必须兼两种用法。与它们同族的还有 ¨ ¯ ´ ¸ ˆ ˘ ˚ ˛ ˜ ˝，共 15 个间格附标，轮廓全部来自 Gowun（ˊ ˋ 由 acutecomb / gravecomb 复合，Gowun 没有独立的间格字形）。字宽却各自为政：

| 来源 | 落进成品时的字宽 | 涉及码位 |
|---|---|---|
| Gowun 600 槽 × 0.9422 | 565 | ¨ ¯ ´ ¸ ˆ ˘ ˚ ˛ ˜ ˝ |
| Gowun 350 槽 × 0.9422 | 330 | ˉ |
| 基底槽位 | 398 / 600 | ˊ / ˋ |

墨迹只有 103–293，三种宽度并存，排起来宽窄不一，其中 ˛ 的墨迹偏左 66、˝ 偏右 29。

`align_spacing_advances()` 只改字宽、不动轮廓与纵向位置：字宽按墨迹宽度分档，墨迹按新字宽居中，`lsb` 按新墨迹重算。分档规则是「墨迹 + 37 向上取到 10，十位为奇再上一层」（等价于向上取到 20 的整倍数），再落到 `ACCENT_TIERS = (200, 240, 300, 340)` 里第一个不小于它的档位：

| 档位 | 成员（墨迹宽） | 居中后左右边距 |
|---|---|---|
| 340 | ˝（293）˜（279）¨ ˘（264） | 23 / 24、30 / 31、38 / 38 |
| 300 | ˆ ˇ（255）ˉ（226）¯（217） | 22 / 23、37 / 37、41 / 42 |
| 240 | ˚（189）´ ˊ ˋ（184） | 25 / 26、28 / 28 |
| 200 | ¸（163）˛（160）˙（103） | 18 / 19、20 / 20、48 / 49 |

统一 298 时 ˝ 只剩 3 / 2、˙ 却有 97 / 98，同一族视觉密度差异极大；按墨迹分档后边距落在 18–49 之间，量级随墨迹递增，不再有贴边与空散并存。

副作用实测：拼音串里 ˇ ˙ 由 565 收到各自档位、ˋ 由 600 收到 240，`maˉ maˊ maˇ maˋ ma˙` 五个音节的间距随符号墨迹宽度变化；注音一侧的字宽只影响符号与前一个音节的距离，不参与注音字母的排布。

## 序号 ⒈–⒛ 与 🄀–🄊：成品数字与标点拼装（`composed_numbers.py`，`--compose-numbers`）

⒈ ⒉ ⒊ … ⒛（U+2488–249B）与 🄀 🄁 🄂 … 🄊（U+1F100–1F10A）本来都是「数字 + 句点／逗点」，和正文里的 `1.` `9,` 是同一套笔画，zhuque 与 Gowun 都没有。与其从外部字体搬一套尺寸不同的序号，不如直接取成品自己的 `0`–`9`、`.`、`,`，在同一个字形里按各部件 advance 累加摆位，再用 `TTGlyphPen` 合成一个平坦字形。

| 族 | 拼法 |
|---|---|
| ⒈–⒛ | `str(n)` 逐位拆开再拼 `.`：⒈ = 1 + .、⒕ = 1 + 4 + .、⒛ = 2 + 0 + . |
| 🄀 | `0` + `.`（该码位正名是 DIGIT ZERO FULL STOP） |
| 🄁–🄊 | 数字 + `,`（DIGIT ZERO COMMA … DIGIT NINE COMMA） |

- **advance = 各部件 advance 之和**：数字统一 509、`.` 与 `,` 都是 273。因此 ⒈–⒛ 落在 782（一位数）与 1291（两位数）两档，🄀–🄊 十个都在 782。
- **竖直方向不缩放、不平移**：墨迹高度、笔画、字重全部继承本字体数字（顶边 643–657），句点下探 −50、逗点下探 −120，与正文 `1.` `9,` 逐格重合。
- **命名** `uni<CP>.composed`，`lsb = xMin`；cmap 写入时跳过格式 4 子表装载不了的码位（🄀–🄊 在 BMP 之外，只进格式 12）。
- **位置**：`_finalize_merged` 里排在 `apply_chillkai_digits()` 之前，打开后 ChillKai 那一步只剩带圈数字 ⓵–⓾（U+24F5–24FE），两组来源互不干扰。开关 `--compose-numbers` 默认关闭，CI 打开；`--chillkai-digits` 仍默认打开。

### 可选来源：STIX Two Math 的带点序号（`stix_enclosed.py`，`--stix-enclosed-numbers`）

`stix_enclosed.py` 是 ⒈–⒛ 的另一条来源，只在显式打开 `--stix-enclosed-numbers` 时接管这 20 个码位（同时给出多个来源时它排在拼装之后，日志会列出被覆盖的映射）。它与数学运算符同源，但落地参数与 U+2200–22FF 那一块无关：那一块按汉字体高定标，这批按**正文数字高度**定标。

| 项 | 值 |
|---|---|
| 尺子 | 数字 1（U+0031），两边都量它的墨迹高 |
| 成品 数字 1 | 墨迹 109…420 × −12…648，高 660（按统一字宽右移后的位置） |
| STIX 数字 1 | 墨迹 74…426 × 0…639，高 639 |
| scale | 660 / 639 = 1.032864 |
| dy | 648 − 639 × 1.032864 = −12（顶边对齐） |
| 字宽 | 源 advance × scale，20 个各不相同（651–1251） |

20 个序号共用这一套 `ENCLOSED_FIT`，构建只读取；`fit_from_digits()` 是同一套测量的实现，需要重新定值时单独跑。字宽不做统一槽位，因为字形本身就是「数字 + 句点」，⒈ 与 ⒛ 的内容宽度差一倍，压成同一个宽度只会让短的那些空出一大截。

实测（本地构建，开关打开）：26,139 → 26,159 字形，20 个码位命名 `uni<CP>.stixenum`，墨迹高 659–681（数字 1 为 660），顶边 639…656，句点下探到 −20…−26，字宽 629（⒎）到 1251（⒛）。

GB 2312 覆盖率与来源无关：⒈–⒛ 的三种来源下，算上 Ⅺ Ⅻ 与下面的 ㈠–㈩ 之后是 7,445 / 7,445（100%）。

## 带括号汉字数字 ㈠–㈩（`parenthesized_ideographs.py`，`--paren-ideographs`）

㈠ ㈡ … ㈩（U+3220–3229）是 GB 2312 的最后十个缺口，zhuque、Gowun、ChillKai 都没有。它们的结构与 ⑴–⒇ 同构：同一对括号，中间放一个数字，所以按「搬括号 + 换内容」拼装：

| 项 | 做法 | 实测值 |
|---|---|---|
| 括号 | 从 ⑴（U+2474）按轮廓横向位置拆出两条（左右各 35% 区间），原样搬入 | 左 `52…234`、右 `803…985`，竖向 `−139…681` |
| 标尺 | 逐字量 ⑴–⒇ 括号内数字的墨迹，取最高者 | ⒁ 的 `4` 下探 −38、`1` 顶到 579，墨迹高 617 |
| 汉字 | 一–十里最高的一个 | 十，墨迹 917 |
| 比例 | 617 ÷ 917 | `0.672846`，十个字共用一套 |
| 落位 | 汉字墨迹中心对到括号内侧中点与数字墨迹竖直中心 | `x=518`、`y=270` |
| 字宽 | 沿用 ⑴ 的 advance | 1036（Gowun ⑴ 的 1100 × 供体缩放 0.942214） |

- 字形命名 `uni<CP>.ideoparen`，`lsb = xMin`，cmap 走 format 4 / 12 双写。
- 竖直方向不额外对齐基线：比例与中心同时定住，十个字的墨迹上下对称落在数字带里。
- **位置**：`_finalize_merged` 里紧跟 `compose_number_punctuation()`，此时 ⑴ 与 一–十 都已在成品内。
- 实测（本地在成品上单独跑）：10 个字形 advance 全 1036，整字墨迹 `52, −139, 985, 681` 与 ⑴ 完全一致；GB 2312 覆盖 7,445 / 7,445。

## 带圈汉字数字 ㊀–㊉（`circled_ideographs.py`，`--circled-ideographs`）

㊀ ㊁ … ㊉（U+3280–3289）与 ㈠–㈩ 是同一件事的圆圈版：外壳换成圆环，里面放同一个汉字。zhuque、Gowun、ChillKai 都没有，同样按「搬外壳 + 换内容」拼：

| 项 | 做法 | 实测值 |
|---|---|---|
| 圆环 | 从 ①（U+2460）取横向占位 ≥ 70% 整字宽的两条轮廓，即内外两圆，原样搬入 | 外 `57…980 × −191…732`、内 `93…943 × −154…696` |
| 数字 | ① 里的阿拉伯数字不取 | ① 共 3 条轮廓，只留两条圆环 |
| 标尺 | 内圆即可用空间 | 半径 425、圆心 `(518, 271)` |
| 汉字 | 一–十里墨迹对角最长的一个 | 十，`887 × 917`，对角 1276 |
| 比例 | 2 × 425 × 0.92 ÷ 1276 | `0.612950`，十个字共用一套 |
| 落位 | 汉字墨迹中心对到圆心 | `(518, 271)` |
| 字宽 | 沿用 ① 的 advance | 1036 |

- 用对角线而不是单纯的高度：圆圈里能放多大由「墨迹框四角是否出圈」决定，按对角定标，十个字都落在圆内且留同样的 8% 余量；`CIRCLE_FIT = 0.92`。
- 圆环一致性在拼装前先核对一遍：①–⑩ 的内外圆 bbox 必须逐字相同，有一处不同就报错，避免拿错字形。
- 字形命名 `uni<CP>.ideocircle`，`lsb = xMin`，cmap 走 format 4 / 12 双写。
- **位置**：`_finalize_merged` 里紧跟 `compose_parenthesized_ideographs()`，此时 ① 与 一–十 都已在成品内。
- 实测（本地在成品上单独跑）：10 个字形 advance 全 1036，整字墨迹 `57, −191, 980, 732` 与 ① 完全一致，汉字墨迹四角到圆心最远 392 ≤ 425；GBK 覆盖不受影响（㊀–㊉ 不在 GBK 内）。

## 第四来源：STIX Two Math（数学运算符区 U+2200–22FF，默认开启）

数学运算符整区改由 STIX Two Math 提供：源为 `external/stixfonts/source/STIXTwoMath.ufo`（upem 1000、6,760 字形、本区 256 个码位全覆盖），构建时经 `FontCompiler.compile_ufo_to_ttf()` 编成 `build/work/FulinSemiFang/inputs/STIXTwoMath.ttf`，mtime 缓存（UFO 目录、`fontinfo.plist`、`glyphs/` 任一更新即重编）。

- **整区替换，不做缺口补齐**：U+2200–22FF 的 256 个码位全部按 STIX 设计落位（Gowun 在本区实有 47 个，其中 46 个被顶掉、缺的 209 个补齐），255 个走 STIX、1 个留 Gowun。
- **U+2202 ∂ 取 Gowun**：该码位保留 Gowun 设计（`STIX_GOWUN_EXCEPTIONS`）。
- **位置**：`apply_stix_math()` 在 Gowun 变换与 Simonetta、ChillKai 数字之后，制表符与 GSUB 剪枝之前。
- 新增字形命名 `uni<CP>.stix`，同步 `glyphOrder`、`glyf`、`hmtx` 与 cmap 子表；`advance = round(STIX advance × scale)`。
- 启用时 `name` ID 0 前置 `Copyright 2001-2021 The STIX Fonts Project Authors (https://github.com/stipub/stixfonts)`。
- **编译约束**：源 UFO 轮廓含 `qcurve` 段，`booleanOperations` 不支持，`compile_ufo_to_ttf(..., compile_options={"removeOverlaps": False})` 是能编通的配置（6,760 字形约 32–33 s、峰值内存约 88 MB、14 批 × 500）。
- **字宽**：照 STIX 原值乘同一个 `scale`（`advance = round(STIX advance × scale)`）；多数数学符号 726（源 720），∑ 943、∣ 274，∂ 仍取 Gowun 的 490。整区共 49 档字宽，比例宽度而非统一半角。

### 定标：与汉字高度对齐，按数学轴定 dy

参照组只取通高竖线 ∣ ∤ ∥ ∦（U+2223–U+2226）。它们是行高记号（0.90 em 通高），不是大写字母记号，所以整区的缩放问的是「这一组竖线该跟汉字一样高，还是跟大写 H 一样高」：

| 量 | 实测 |
|---|---|
| 参照竖线体高（STIX） | 900（y −194…706，四条竖线完全同框） |
| 汉字体高中位（成品） | 907（顶 800 / 底 −107） |
| 大写 H 高（成品） | 655（yMax 643、yMin −12，与 `sCapHeight` 643 同源） |
| 判定 | 900 距 907 差 7，距 655 差 245 → **与汉字高度对齐** |
| `scale` | 907 / 900 = 1.007778 |

若按 H 定标，`scale` 只有 0.7278（655 / 900），∑（1030）、⋀（1046）、∫（953）会整块缩掉约 28%，算式中的大运算符反而矮于汉字，明显不成立。∑ 本身超出汉字高度，只作校验不作参照：`STIX_AXIS_REFS` 取 + − = ÷ × 五个符号定轴，不用 ∑。

`dy` 不对齐外框，而是把数学轴（横线高度）对到成品已有的数学轴：

```
dy = 成品数学轴 − scale × STIX 数学轴 = 287 − 1.007778 × 259 ≈ 26
```

成品数学轴 287 取 Gowun 的 `+ − = ÷ ×` 五个字形中心的中位（+ 284.5、− 287、= 282.5、× 289.5、÷ 292）；STIX 侧同为这五个码位的中心中位 259。

**反证（按外框对齐会错位）**：若要求 STIX 竖线顶底与汉字外框 800/−107 重合，`dy` 要抬到 +88.5；此时 STIX 的 `−`（原 225…293）被抬到 315…384、中心 349.5，而成品 `+`（63…506）中心只有 284.5，减号比加号高 65 单位，`a + b − c = d` 里一眼就能看出错位。按数学轴对齐后两者只差 2.5 单位。

落位实测（`tmp/semifang-stix/dist-full`）：∣ −170…737（高 907，正好等于汉字体高）、⋀ −241…813、⋂ −236…828、⋃ −247…818、∑ −224…814、∫ −202…759、⋿ −137…709、≤ −81…654、− 253…321（中心 287）、∂ −26…638（Gowun 设计）。

### 制表符整区：改由 LXGW WenKai 提供（`--lxgw-symtab`，默认开启）

Gowun 的制表符**根本没法用来制表**：字宽 942 而不是 1 em，格子也只有 942 高（`─` 墨迹 0…942、`│` −132…810），按 1 em 排版时行列之间会裂开 58 单位；而且 Gowun 只给了 68 个，缺 60 个（双线段、圆角段全缺）。

制表符改由 LXGW WenKai（`external/LxgwWenKai/fonts/TTF/LXGWWenKai-Regular.ttf`，upem 1000）整区提供：128/128 全有、`advance` 恒 1000、128 格的墨迹正好落在 `0…1000 × −120…880`，与成品 em 框 `0…1000 × −150…850` 只差一次竖直平移。

这一块**整区替换**，且**只做 em 对齐**：

| 项目 | 处理 |
|---|---|
| 码位 | U+2500–257F 全部 128 个，顶掉 Gowun 的 68 个、补上缺的 60 个 |
| `advance` | 强制等于 em（1000），网格才对得上 |
| 单位换算 | 两边 upem 都是 1000，系数 1.0；upem 不同则按同一系数换算（em 换 em，不是缩放）|
| 落位 | 只平移 `dy = −30`（源 em 中心 380 → 成品 em 中心 350），`dx = 0`（x 本来就对齐 0…1000）|
| 字形本体 | 照源设计：只做上面这一次平移换算，轮廓、笔画粗细、字身位置都用源字体的；画错了改源，不在这里修 |
| 参数来源 | `dy` / `scale` 是开发时量好写进 `build.py` 常量 `LXGW_SYMTAB` 的**定值**，构建时只读取并执行一次 `Transform(scale, 0, 0, scale, 0, dy)`，不在构建期重推；只有源字体换版（upem 变了）才需要重新定值，届时构建会直接报错 |
| 落地实测 | 128/128 覆盖、`advance` 全 1000、带心 350（横）/ 500（竖）、出界 0；逐字 bbox 与源严格差 −30，0/128 偏差 |

验收用 `.trae/coverage/verify_symtab_spec.py`（规格：覆盖、字宽、带心、出界）与 `verify_symtab_junctions.py`（连通性）:规格全过。连通性在**某些字号**下会报「双线表 8 块（应 5）」「`│╿│` 2 块」——这是跨字贴边对缝在特定像素相位下的一像素浅缝，不是几何缺口：源字体本身在 em = 80/96/128/192/288 也报同类结果（`.trae/coverage/sweep_symtab_phases.py` 逐号扫描对比），且 pathops 竖切实测 ╿/╽/┿ 在源与成品都是单轮廓连续。LXGW 的墨迹严格止于 em 边（无绘制余量），跨字必然是对缝；本方案不做外扩，故接受这一取舍。

**曾经用过 ChillKai 制表符（已废除）**：早期版本从 ChillKai 取字，做「统一缩放 1.000 → 带心对齐 350/500 → 裁剪 996 → 截面归一 → 贴边外扩 10」。后来查明 ChillKai 的制表符 128 字与 TW-Kai（全字库正楷体）点集 100% 一致，即整区搬来，其中若干字本身画错（如 `╴`），靠归一/外扩只能掩盖不能修好，因此整块废弃。`CHILLKAI_SYMTAB` 常量与 `--chillkai-symtab` 开关仍留在代码里作对照，默认关闭。

也曾尝试**纯 Python 从零重绘**（细线 32 / 粗线双线 3×32、格点取偶、绕 500×500 中心旋转拼接、斜线保留方框直角），产物几何自检通过，但因源字体存在错字、方案整体被否决，`src/FulinSemiFang/symtab.py` 已删除，计划留档于 `.trae/plans/symtab-redraw.md`。

## 上游字重与斜体统计

| 上游字体 | 字重数 | 字重清单 | 斜体数 |
|---|---|---|---|
| Zhuque Fangsong（朱雀仿宋） | 1 | Regular（仅此一个） | 0 |
| Gowun-Batang | 2 | Regular、Bold | 0 |
| Simonetta | 4 | Regular、Italic、Black(900)、BlackItalic | 2 |
| STIX Two Math | 1 | Regular | 0 |

统计依据：

- `external/zhuque/src/ZhuqueFangsong.glyphspackage/fontinfo.plist`：`fontMaster` 仅一个 master（`id = m01; name = Regular`），无 `instances`，即上游只发布 Regular 单字重（预览测试版，versionMinor 212）。
- `external/Gowun-Batang/sources/GowunBatang.glyphs`：`instances` 段仅 Regular（`interpolationWeight = 60`）与 Bold（`interpolationWeight = 95; weightClass = Bold`），无 `isItalic`/`italicAngle`/`linkStyle`；导出目录 `fonts/ttf` 只有这两个 TTF。
- `external/simonetta/METADATA.json`：`fonts` 段四项 —— Regular、Italic、Black、BlackItalic。
- `external/stixfonts/source/STIXTwoMath.ufo/fontinfo.plist`：只有一个 master（Regular），无斜体；数学字体按 OpenType MATH 的用法只出单一字重。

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

- **路径门禁**：`src/FulinSemiFang/**`、`src/FontCompiler/**`、本 workflow 与 `setup-font-build`、`external/stixfonts` 与 `external/stixfonts/**`、以及 `external/zhuque`、`external/Gowun-Batang`、`external/Alegreya`、`external/fontmake`、`external/glyphsLib`、`external/LxgwWenKai`。只改文档、样张、日志不触发。`external/simonetta` 已退出默认链路，不再触发。
- **子模块门禁**：checkout 后 sparse-checkout 只取 `Gowun-Batang` 的 `sources/GowunBatang.zip` 与 `OFL.txt`（`fonts/ttf/` 不再进工作区）、`LxgwWenKai` 的 `fonts/TTF/LXGWWenKai-Regular.ttf` 与 `OFL.txt`、`stixfonts` 的 `source/STIXTwoMath.ufo/` 与 `OFL.txt`，并断言 `ZhuqueFangsong.glyphspackage`、`GowunBatang.zip`、`Alegreya/OFL.txt`、`LXGWWenKai-Regular.ttf`（> 2000 万字节）、`source/STIXTwoMath.ufo/fontinfo.plist`、`source/STIXTwoMath.ufo/glyphs/contents.plist`、`stixfonts/OFL.txt` 存在。
- **采纳门禁**：先断言 `build/inputs/GowunBatang-Regular.ttf` 与 `build/inputs/STIXTwoMath.ttf` 存在（证明 donor 与 STIX 都是本次源码编译产物、不是上游成品），再用与构建相同的 `is_donor_glyph()` 与 `_donor_scale()` 从源重算（不写死 1,227 与 0.9422），逐个比对成品中采纳码位的 `advance`/`lsb`/`xMin`、断言 `glyf` 指令为 0、U+3000 为 1000，并检查不存在「源采纳、目标非采纳」的 GSUB 映射（STIX 区除 ∂ 外已在采纳阶段被视作非 Gowun）。
- **STIX 门禁**：U+2200–22FF 覆盖 256/256；∂ 不是 `.stix`、其余 255 个都是 `.stix`；从 ∣ 反解出 `gate_scale` 与 `gate_dy` 后，整区逐字 `bbox` 与 `STIX bbox × gate_scale + gate_dy` 的偏差 ≤ 2；− 与 + 的中心差 ≤ 4；∑ 顶边高于汉字体高；∣ 体高与汉字体高持平（±2）。构建日志必须出现「从源码编译 STIX Two Math（UFO）」与「数学符号：U+2200–22FF 整区换 STIX Two Math 255 个」。
- **制表符门禁**：128 个齐全、字宽 1000、横笔 y 中心在 em 中心、竖笔 x 中心在半 em，且构建日志必须出现「制表符：从 LXGW WenKai 引入 128 个」。
- **注音符号门禁**：U+3005 与 U+3105–3129 共 38 个齐全、字形名以 `.chillkai` 结尾、字宽等于 `ZHUYIN_ADVANCE`（708）；逐字比对成品 bbox 与「ChillKai bbox × `CHILLKAI_ZHUYIN_FIT` → 字宽居中后的变换」偏差 ≤ 2；参照字常的墨迹高度须仍为 928（±2）。
- **西文附标字宽**：并入采纳门禁。`GOWUN_ACCENTS` 那 15 个码位逐个按墨迹宽度复算 `accent_advance_for(ink)`，核对字宽与之相等、`lsb` == `xMin`、墨迹中心与框中心相差 ≤ 2。ˊ ˋ 由基底复合字改造而来、不在采纳清单里，这条循环单独覆盖它们。
- **序号门禁**：U+2488–249B 共 20 个齐全，且只允许一个来源（`.composed` / `.chillkai` / `.stixenum` 三选一，混用即报错）。`.composed` 分支按码位复算部件序列，核对字宽 == 部件 advance 之和、墨迹左右边界 == 首尾部件位置（±2），并在同一步里校验 🄀–🄊（U+1F100–1F10A）11 个码位同样由拼装提供、度量一致；`.chillkai` 分支核对字宽 == 全角、墨迹居中于整格；`.stixenum` 分支核对字宽 == `round(源 advance × ENCLOSED_FIT.scale)`、成品 bbox 与「STIX bbox × ENCLOSED_FIT」偏差 ≤ 2、成品数字 1 的墨迹高等于定标记录的 660（±2）。
- **带圈数字门禁**：⓵–⓾（U+24F5–24FE）10 个齐全、字形名以 `.chillkai` 结尾、字宽 == 全角、墨迹居中（±2）。
- **带括号汉字数字门禁**：㈠–㈩（U+3220–3229）10 个齐全、字形名以 `.ideoparen` 结尾、字宽等于 ⑴ 的 1036、整字墨迹框与 ⑴ 一致（±2）、每个字形轮廓数不少于 3（两条括号 + 汉字本身）。
- **带圈汉字数字门禁**：㊀–㊉（U+3280–3289）10 个齐全、字形名以 `.ideocircle` 结尾、字宽等于 ① 的 1036、整字墨迹框与 ① 一致（±2）、每个字形轮廓数不少于 3，并逐字复算汉字墨迹四角到圆心的距离，全部 ≤ 内圆半径。
- **发版模型**：PR 只构建与跑门禁；`main` push 与手动触发才发版。发版标题 `FulinSemiFang YYYY-MM-DDThh:mm:ssZ`（UTC），tag 为 `fulinsemifang-YYYYMMDDThhmmssZ`，时间戳在流程第一步生成。
- **发版资产**：只有 `FulinSemiFang-Regular.zip`（内含成品 TTF）。许可原文 staging 到 `dist/licenses/`，STIX Two Math 用 `external/stixfonts/OFL.txt`。
- **并发**：`cancel-in-progress: false`，避免发版中途被取消。