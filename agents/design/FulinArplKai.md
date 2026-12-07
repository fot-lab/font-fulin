# FulinArplKai — 设计与许可

## 文档说明

本文档是 `src/FulinArplKai` 的设计文档，分两部分：

- **设计与实现**：产物是什么、面怎么切、来源怎么取、CI 怎么跑、怎么验收。
- **许可与合规**：ARPHIC PUBLIC LICENSE 1999 与 OGDL 1.0 的条款分析，以及本产物为何这样分发。

两部分有意放在同一份文档里：面划分与分发方式互为因果，拆开容易自相矛盾。

## 引用与本地留档

外部引用：

- https://spdx.org/licenses/Arphic-1999.html
- https://data.gov.tw/license

本地留存的许可原文，作为许可判断的依据：

- `src/FulinArplKai/ARPHIC_PUBLIC_LICENSE_1999.TXT`（ARPHIC PUBLIC LICENSE，Copyright (C) 1999 Arphic Technology Co., Ltd.）
- `src/FulinArplKai/OGDL_TW_LICENSE_1.0.TXT`（Open Government Data License, version 1.0）

远程资产清单：

- `src/FulinArplKai/fonts-cns11643-links.txt`（相对路径，供 CI 解析，见「links 文件的语义与解析」）

> 许可部分是工程侧的条款解读，不是法律意见；正式对外分发前建议由法务复核。

## 目标

`src/FulinArplKai` 产出一个 TrueType Collection（TTC），把同一套楷体的多种地区字形规范装进一个文件，由使用者在字体选择器里按偏好挑面：

| 选择 | 字形规范 | 来源 |
| --- | --- | --- |
| CN | 中国大陆 | AR PL UKai CN |
| HK | 香港 | AR PL UKai HK |
| TW | 台湾 | AR PL UKai TW |
| TW MBE | 台湾（Big5 相容写法） | AR PL UKai TW MBE |
| CNS11643 | 全字库正楷体（CNS 11643 标准字形，覆盖 3.9 万 BMP 码位） | TW-Kai |

**这是聚合，不是合并。** 面与面之间不做字形互补：不给 UKai 补缺字，不从 TW-Kai 抽字形，不做跨源度量对齐，不改任何 `glyf`/`hmtx`/`cmap`/布局表。每一面都是上游字体的原样搬运，TTC 只承担「一个文件、多个可选面」的容器职责。

这样定的理由：

- 目标是「选择」而不是「覆盖」。补字会把两种设计混进同一面，反而破坏选面的意义——选 CN 就该得到一整套 CN 规范的楷体。
- 不改字体表，面内一致性天然成立，验收可以退化为「与源逐项相同」的机械比对，不需要任何主观判断。
- 许可上更干净：字形与映射内容原样复制，不触发「改字形」带来的额外义务；唯一改动是把 `cmap` 的工具性子表裁到只剩格式 4/12，义务限于改动声明（详见许可部分）。

## 输入与来源

### 输入字体

| 文件 | 来源 | 字体家族 | 字形数 | cmap 码位 | UPM | 平面 |
| --- | --- | --- | --- | --- | --- | --- |
| `ukai.ttc`（4 面） | `external/CJKUnifontsArphic/fonts-arphic-ukai.zip` | AR PL UKai CN / HK / TW / TW MBE | 每面 26,772 | 23,873 / 26,444 / 24,133 / 24,090 | 1024 | BMP |
| `TW-Kai.ttf` | `Fonts_Kai.zip` | TW-Kai | 39,211 | 39,206 | 1024 | BMP |
| `TW-Kai-Ext-B.ttf` | `Fonts_Kai.zip` | TW-Kai-Ext-B | 49,153 | 49,152（平面 2 共 49,051） | 1024 | 2 |
| `TW-Kai-Ext-G.ttf` | `Fonts_Kai.zip` | TW-Kai-Ext-G | 2,120 | 2,117（平面 3 共 2,016） | 1024 | 3 |
| `TW-Kai-Plus.ttf` | `Fonts_Kai.zip` | TW-Kai-Plus | 21,621 | 21,618（平面 15 共 21,517） | 1024 | PUA-B |

四个 CNS 文件的 `fsType` 均为 0，`OS/2` 版本 3–4，vendor 为 `CMEX`，都带 `vhea`/`vmtx`；`TW-Kai.ttf` 另带 `GSUB`/`GPOS`/`GDEF`。UKai 四面带 `GSUB`/`GPOS`/`GDEF`/`VORG`/`vhea`/`vmtx`。

`Fonts_Kai.zip` 里另有 `Fonts_Sung.zip` 同构的同族宋体，本项目不使用；links 文件里同时列出它，是为了让未来的宋体项目复用同一份清单。

### links 文件的语义与解析

`src/FulinArplKai/fonts-cns11643-links.txt` 只有两行相对路径：

```
../releases/download/cns11643-20261204T043850Z/Fonts_Kai.zip
../releases/download/cns11643-20261204T043850Z/Fonts_Sung.zip
```

语义：相对「本仓库首页 URL」。`../` 表示回到仓库根，因此 `../releases/download/<tag>/<asset>` 解析为 `https://github.com/<owner>/<repo>/releases/download/<tag>/<asset>`。

GitHub 的实际路由是 `releases`（复数），links 文件写的也是 `releases`，解析器按复数校验，不做单数兼容。

解析规则：

1. 逐行读取，去空行与 `#` 注释，去首尾空白；
2. 校验 `^(?:\.\./)+releases/download/[A-Za-z0-9._-]+/[^/]+$`，不匹配即报错，不猜、不兜底；
3. 反复剥掉前导 `../`，拼到仓库基址上；
4. 断言结果为 `https://github.com/<owner>/<repo>/releases/download/...`。

仓库基址按优先级自动判断，不写死：

1. CI：`GITHUB_REPOSITORY` → `https://github.com/$GITHUB_REPOSITORY`；
2. 本地：`git remote get-url origin`，解析 `github.com[:/]<owner>/<repo>`（兼容 `git@` 与 `https://`）；
3. 都取不到 → 报错退出。

这样 fork 到别的 owner 或迁移仓库都无需改文件。

### CI 下载

workflow 调用 `python src/FulinArplKai/fetch_assets.py --links src/FulinArplKai/fonts-cns11643-links.txt --dest build/downloads/cns11643 --only Fonts_Kai.zip`。

- `--only` 命中即下载，未命中的行打印 `skip`，不算失败。
- 下载后三道校验，任一失败即退出：体积 > 1 MB 且 `zipfile` 能读出目录（排除 HTML 错误页与截断）；若同 tag 下取得到 `SHA256SUMS.txt`（`font-cns11643.yml` 发布时生成）则按其校验，取不到只告警；断言包内 `TW-Kai.ttf`、`TW-Kai-Plus.ttf`、`TW-Kai-Ext-B.ttf`、`TW-Kai-Ext-G.ttf` 齐全。
- **不进 git**：下载目标固定在 `build/downloads/`，`build/` 已在 `.gitignore`。
- **缓存**：`actions/cache` 以 `cns11643-<tag>` 为 key 缓存该目录，tag 从 links 文件里解析，不手写。

### 本地路径

- 工作目录固定为 `tmp/cns11643/`，现有 `Fonts_Kai.zip`（57,346,623 B）、`Fonts_Sung.zip`（61,919,444 B）与 `extract/`（已解压的四个 TW 楷/宋 TTF 与 `ukai.ttc`）。
- 目录名统一为 `cns11643`，此前的拼写错误不再保留回退路径，构建脚本只认这一个名字。
- 输入定位顺序，全部可用 `--cns-dir` 覆盖：`--cns-dir` → `tmp/cns11643` → `build/downloads/cns11643`。
- UKai 侧直接读 `external/CJKUnifontsArphic/fonts-arphic-ukai.zip` 内的 `ukai.ttc`，解到 `build/work/FulinArplKai/inputs/`，不改 `external/`。
- 解压与试跑一律落在 `tmp/` 或 `build/` 内，不往 git 工作区放中间文件。

## 实测基线

以下数字为 2026-12-04 在本机对实际文件所做的一次性探测结果，用于确定面划分与体积预算。

### UKai 四面是「一份轮廓、四份 cmap」

- 四个面 `maxp.numGlyphs` 都是 26,772，`getGlyphOrder()` 逐面比对完全一致。
- 地区差异不靠不同字形集，而靠命名与 cmap 选择：`U+9AA8` 在 CN 面映射 `uni9AA8.C`、HK 面映射 `uni9AA8.JKH`、TW 与 TW MBE 都映射 `uni9AA8.TV`；四套变体同时存在于同一份 `glyf` 里。
- 结论：UKai 本身就是标准的「共享轮廓、独立 cmap」TTC，本项目四个 UKai 面可以原样沿用这一结构，不必也不应改写字形。

池与面的对应关系如下。池只有两份（`glyf` 各一份），面有五份（各自一份 `cmap`，PostScript 名见括号）：

| 池glyf名 | 面cmap名 |
| --- | --- |
| AR PL UKai | AR PL UKai CN（`UKaiCN`） |
| AR PL UKai | AR PL UKai HK（`UKaiHK`） |
| AR PL UKai | AR PL UKai TW（`UKaiTW`） |
| AR PL UKai | AR PL UKai TW MBE（`UKaiTWMBE`） |
| TW-Kai | TW-Kai（`TW-Kai-98_1`） |

### TTC 表共享实测

对 `ukai.ttc` 做「读 4 面 → 写回」实测（fontTools 4.69.1）：

| 保存方式 | 体积 | 耗时 |
| --- | --- | --- |
| `shareTables=False` | 67.3 MB | 1.3 s |
| `shareTables=True` | 17.2 MB | 0.4 s |
| 原始文件 | 17.2 MB | — |

`TTCollection.save(shareTables=True)` 按表内容摘要去重，四份相同的 `glyf` 只写一次，结果与上游文件体积一致。四个 UKai 面因此只付一份轮廓成本。

不同来源的面（UKai 与 TW-Kai）轮廓本来就不同，无法共享，这部分体积是必然支出。

### 度量差异

| 指标 | UKai（TW 面） | TW-Kai |
| --- | --- | --- |
| `head.unitsPerEm` | 1024 | 1024 |
| 汉字字面高中位（U+4E00–9FFF） | 869 | 849 |
| 字面上缘中位 | 831 | 722.5 |
| 字面下缘中位 | −40 | −129 |
| `hhea` 上升/下降/行距 | 997 / −133 / 6 | 820 / −204 / 0 |
| `OS/2` typo 上升/下降 | 900 / −124 | 820 / −204 |
| CJK 步进 | 1024 | 1024 |

两侧 UPM 相同、advanceWidth 众数都是 1024（水平排版密度一致），但纵向差异显著：TW-Kai 整体基线更低、行高更大。`probe_glyph_height.py` 对全局 bbox mean 的实测：

| 指标 | UKai（TW 面 mean） | TW-Kai mean | 原始差 |
| --- | --- | --- | --- |
| yMin（baseline 以下最深） | −28.6 | −92.0 | TW-Kai 深 63 |
| yMax（baseline 以上最高） | +818.2 | +682.4 | UKai 高 136 |
| bbox 高度（yMax−yMin） | 846.8 | 774.4 | UKai 整体大 72 |
| bbox 宽度（xMax−xMin） | 842.1 | 757.0 | UKai 宽 85 |
| 轮廓中心 y | +394.8 | +295.2 | UKai 中心上飘 100 |
| 轮廓中心 x | +502.0 | +510.6 | 几乎重合（差 8.6） |
| `hhea` ascent / descent | 997 / −133 | 820 / −204 | |
| `OS/2` typo ascender / descender | 900 / −124 | 820 / −204 | |

变换参数标定：2026-12-07 重标。旧版按全局 mean bbox 推得 scale=0.914434、shift=(+51.51, −65.78)，但全局 mean 被 UKai 上伸/下伸离群字形拉偏（见上表 yMin/yMax）；在代表常用字上实测旧参数把 donor 多缩了约 8.6%（高度残差 −53.5、宽度 −54.8 units），即肉眼可见的「UKai 字偏小」主因。

改用 19 个代表常用字（永勇国维安盛泰黑虎佛学字华華靈鳳寶龍龙）直接读矢量 bbox 极值（不栅格渲染）重标：

```
高度比 TW/UK  mean=0.9748（median 0.9744）
宽度比 TW/UK  mean=0.9793（median 0.9817）
→ CJK 以字面高度为主要对齐轴，取等比例 scale=(0.9748, 0.9748)
center 对齐：dx = cx_TW − cx_UK·scale = +9.64
              dy = cy_TW − cy_UK·scale = −92.93
```

残差（变换后 UK − TW，mean，units）：高度 +0.5、宽度 −4.5、中心 x/y ≈ 0、上下沿 ±0.3。三份 donor 面（CN/HK/TW）实测指标完全一致，全局共用一套基准参数；30 个覆盖字在基准参数下均未超出 TW-Kai 外框（`hhea` ascent 820 / descent −204）。

**逐字微调**：UKai 内部各字大小/基线并不一致，全局参数只能压掉均值偏差，单字仍有 ±10% 级偏差。conf 支持逐字追加两个参数：`scale=`（等比系数，乘到全局 scale 上，缺省 1.0）、`dy=`（纵向平移量，加到全局 dy 上，缺省 0）。数值按各字两侧轮廓 bbox 实测——高度比定系数、纵向居中定 dy——写入三份 conf，可手工微调。逐字变换后的轮廓坐标与 LSB 先四舍五入为整型，避免 hhea 整型度量打包报错。

除 UKai donor 外，conf 同样支持对 TW-Kai 基底字做逐字调校：行首角色前缀 `base`（缺省 `ukai`），基底字保留原轮廓，`scale=` 直接乘到原轮廓、`dy=` 直接加到原轮廓 y 上，参数口径与 donor 一致。首批为 45 个囗围框字（因困囯围囲园圆囵国图囹固囿圃圄圈圉圊圌圐圑圙圚圛圜圝圞团囤囫囬圍園圓團圖國圀圁圂囶囷囸囻囼），按同批常用字中位字高/中心实测；`囬` 为嵌套方框、天然偏矮，只微移不放大。

**聚合面（默认五面）不处理这个差异**——它只在「同一行里混用两个面」时才暴露，聚合方案的前提就是「一次只用一个面」，发行说明里写明换面会改变行高与字形位置。**混合面（SC-CN / TC-HK / TC-TW）必须处理这个差异**——UKai 覆盖字和 TW-Kai 基底字在同一面、同一行、同一个 cmap 里，行高只能取一套，所以 UKai 轮廓先缩放平移再导入，外框统一用 TW-Kai 的 `hhea` / `OS/2` / `vhea` 度量（见下「混合面的流水线」）。

## 面清单

### 默认五面

| 序号 | 家族名 | 来源面 | 字形数 | cmap | 说明 |
| --- | --- | --- | --- | --- | --- |
| 0 | `AR PL UKai CN` | `ukai.ttc` 面 0 | 26,772 | 23,873 | 默认面，老客户端只认第 0 面 |
| 1 | `AR PL UKai HK` | `ukai.ttc` 面 1 | 26,772 | 26,444 | |
| 2 | `AR PL UKai TW` | `ukai.ttc` 面 2 | 26,772 | 24,133 | |
| 3 | `AR PL UKai TW MBE` | `ukai.ttc` 面 3 | 26,772 | 24,090 | |
| 4 | `TW-Kai` | `TW-Kai.ttf` | 39,211 | 39,206 | CNS 11643 标准字形，覆盖最全 |

面顺序固定为 CN、HK、TW、TW MBE、CNS11643，不可调换——第 0 面决定老应用打开文件时看到什么。

### 可选扩展面

`--planes extb,extg,plus` 追加以下面，默认关闭：

| 家族名 | 来源 | 字形数 | cmap | 平面 |
| --- | --- | --- | --- | --- |
| `TW-Kai-Ext-B` | `TW-Kai-Ext-B.ttf` | 49,153 | 49,152 | 2 |
| `TW-Kai-Ext-G` | `TW-Kai-Ext-G.ttf` | 2,120 | 2,117 | 3 |
| `TW-Kai-Plus` | `TW-Kai-Plus.ttf` | 21,621 | 21,618 | 15（PUA-B） |

默认关闭的理由：三者覆盖的是扩展平面与私用区，正常文本几乎用不到，却会带来 71 MB 体积；需要时再开。

### 单面上限

TrueType 的 `maxp.numGlyphs` 是 `uint16`，单面硬上限 65,535 字形。

- 本项目所有面都远低于该值，无需拆分。
- 也正因为此，`TW-Kai`（39,211）与 `TW-Kai-Ext-B`（49,153）**不能**合成一个面——合并后 88,364 会溢出、字体直接损坏。它们只能各占一面，这也再次说明「聚合而不合并」是唯一可行路线。

### 三个混合面：SC-CN、TC-HK、TC-TW

除默认五面之外，本包还提供三个混合面，命名已定：`SC-CN`、`TC-HK`、`TC-TW`。它们不改变任何上游字体的字形，只把两类字形放进同一份池、再各配一张 cmap。

**取字规则**：统一从 `TW-Kai` 取字，conf 列出的码位改从 `AR PL UKai` 取。当前清单分两组：

- **及声旁系列（25 字）**：`及` U+53CA，以及含及组件的形声字——`级` U+7EA7、`級` U+7D1A、`极` U+6781、`汲` U+6C72、`吸` U+5438、`圾` U+573E、`岌` U+5C8C、`笈` U+7B08、`伋` U+4F0B、`彶` U+5F76、`昅` U+6605、`衱` U+8871、`钑` U+9491、`鏶` U+93F6、`鈒` U+9212、`岋` U+5C8B、`趿` U+8DBF、`扱` U+6271、`忣` U+5FE3、`砐` U+7810、`觙` U+89D9、`靸` U+9778、`馺` U+99BA、`芨` U+82A8。
- **其余特例**：`充` U+5145、`关` U+5173、`永` U+6C38、`虎` U+864E、`华` U+534E。
- **基底调校（`base` 角色，45 字）**：保留 TW-Kai 原轮廓，仅按逐字 `scale`/`dy` 缩放平移，覆盖与 `国` 同类的囗围框字（清单见各 conf base 段）。

候选判定：以「及」为声旁/组件的形声字为准，码位须同时存在于 `TW-Kai` 与 UKai 四个面；`雭` U+96ED、`訯` U+8A2F、`魥` U+9B65 仅 `TW-Kai` 有、UKai 缺，不列入；`急` U+6025 虽字形含及部件，但不作为及声旁字，保留 TW-Kai 基底。已实测：清单内各字在 `TW-Kai` 与 UKai 四面中字形名完全相同，导入时必须重命名，否则会覆盖池里的同名字形。

**配置与代码解耦**：每个面一份配置，放在 `src/FulinArplKai/` 下：

```
cmap_SC-CN_from_UKai.conf
cmap_TC-HK_from_UKai.conf
cmap_TC-TW_from_UKai.conf
```

格式极简：`#` 开头为注释，`key = value` 只认 `ukai_face`（`CN` / `HK` / `TW` / `TWMBE`，缺省按面名推断），其余每行一个字符或 `U+XXXX`。行首角色前缀 `ukai`（缺省）改取 UKai 轮廓，`base` 保留 TW-Kai 原轮廓仅做调校；两类行都可带 `scale=` / `dy=` 逐字参数。加一个字只需改 conf，不动代码。

**产物结构**：一个 glyf 池 + 三张 cmap，打成一个 TTC。池 = `TW-Kai` 全部 39,211 个字形（顺序原样保留）+ 从 UKai 追加的覆盖字形与基底调校副本（改名后追加在末尾，GID 由 39,211 起）。三面共用这份池，只差 `cmap` 与 `name`，体积只比单面 `TW-Kai` 多出追加字形的轮廓。

**去重是必要的，不是优化**：UKai 四面共用一份 `glyf`，而三个面各取一次同一字形，机械实现会得到多份内容完全相同的副本。故按轮廓指纹（`glyph.compile` 的 SHA-1）复用池内副本；指纹相同但逐字参数不同时告警并沿用首份。2026-12-07 重建：三面各 75 个调校码位（30 个 UKai + 45 个基底调校），去重后池为 39,286 字形，三面 `cmap` 指向同一批 `.ukai` / `.twkai-tune` 字形。

**一个必须记录的实测事实**：UKai 四个面共用同一份 `glyf`，清单内各字在四面都指向同名同轮廓的字形，所以「SC-CN 取 CN 面、TC-HK 取 HK 面、TC-TW 取 TW 面」当前得到的轮廓**完全一致**。三面的差别目前只在名称，以及 conf 预留的分化能力；一旦 conf 里换成有地区变体的字（如 `骨` 的 `.C` / `.JKH` / `.TV`），差异会自然出现，不需要改代码。

**首次构建实测**（2026-12-04，`tmp/arplkai/dist/`）：

| 项目 | 结果 |
| --- | --- |
| 池 | 39,214 字形，36.7 MB |
| 面数 | 3（SC-CN / TC-HK / TC-TW） |
| 每面 cmap | 39,206 码位，子表仅 `(0,3)fmt4` 与 `(3,1)fmt4` |
| TTC 体积 | 36.7 MB（与池同量级，`shareTables=True` 生效） |
| 覆盖字校验 | 三面的 `U+53CA` / `U+5145` / `U+5173` 均指向 UKai 副本，且轮廓与 `TW-Kai` 原字形不同 |
| 未覆盖码位 | 三面各 0 处变化，与 `TW-Kai` 逐码位一致 |
| 耗时 | 约 195 秒（含逐面 `glyf` 解压与校验） |

**许可**：这一池里 ARPL 字形与 OGDL 字形同处一张 `glyf`，属对 ARPL 字体的修改与再分发。按「本项目的发布方案」，整包以 ARPL 1999 发布，NOTICE 中逐字形说明哪些覆盖字来自 Arphic；这一点与默认五面的处理一致，不另起一套许可标识。

**留作以后回答的问题：输出时是否裁剪池**。池以 `TW-Kai` 全量为基底，39,211 个字形里被 `cmap` 用到的可能只是一部分（`TW-Kai` 自身就有 5 个未映射字形）。要不要在写出前删掉无引用字形、重排 GID，两个方向各有代价：

- 裁：体积能下降，但 GID 与上游不再对应，字形级比对与排错变难，重排逻辑必须可复现。
- 不裁：产物可与上游逐字形对照，验收最简单，但要背着完整轮廓。

此问题**不影响当前实现**，先按「不裁」落地，等体积预算紧张时再议。

**待决清单**：

- 三面各自的 cmap 覆盖范围是否要分化：目前三面码位集合相同，若将来 SC-CN 只收简体、TC-* 只收繁体，需要引入码位区间或字典，属于 conf 的扩展。
- 行高取谁：两侧 UPM 同为 1024，纵向基线差 89 单位；混合面内两套字形并存，行高只能取一套，暂沿用 `TW-Kai`。
- 是否随默认五面一起发：三个面增量很小（三个字形 + 三张 cmap），倾向默认包含。

## 面内不改写原则

每一面在进入 TTC 时保持上游原样，具体包括：

| 表 | 处理 |
| --- | --- |
| `glyf` / `loca` / `hmtx` / `vmtx` | 原样，不改坐标、不改字宽 |
| `cmap` | **唯一例外**：只保留格式 4 与格式 12 的子表，其余子表一律丢弃（见下） |
| `head`（`unitsPerEm`、包围盒）/ `hhea` / `OS/2` / `vhea` | 原样，不做跨源对齐 |
| `GSUB` / `GPOS` / `GDEF` / `VORG` | 原样保留，不做合并或裁剪 |
| `post` | 原样（UKai 与 TW-Kai 都是 format 2，字形名保留） |
| `cvt ` / `fpgm` / `prep` / `gasp` / `FFTM` | 原样 |
| `name` | 默认原样，见「命名的两条路线」 |

不改写带来两个直接好处：验收可以机械比对（逐面与源完全一致），许可上除 `cmap` 子表裁剪外不构成修改（详见许可部分）。`cmap` 的子表裁剪是唯一破例，单列如下。

### cmap 子表口径

**支持范围只有两种格式：格式 4（`cmap_format_4`）与格式 12（`cmap_format_12`）。其余格式——格式 0、格式 6、格式 14，以及任何平台专用的兜底子表——一律放弃支持，构建时直接丢弃，不保留、不转写、不做兼容。**

理由：

- 格式 4 表示 BMP（≤ U+FFFF），格式 12 表示全码位，两者的并集已覆盖本产物的全部码位。其余格式不提供任何独有内容。
- 格式 6（Mac Roman，本产物里只有 213–227 条）与格式 0（平台专用字节编码）在内容上是格式 4 的极小子集。留着它们不会增加覆盖面，却会让「某个引擎挑了哪张表」变成不可预测的行为——TW-Kai 面如果被 Mac 引擎选中格式 6，可用字数会从 39,206 掉到 227。
- 格式 14 是变体序列表（Unicode Variation Sequences）。历史产物里出现过一张**条目数为 0** 的空格式 14，纯属噪声，没有任何作用。

各面现状与裁剪结果：

| 面 | 源子表 | 裁剪后 |
| --- | --- | --- |
| AR PL UKai CN / HK / TW / TW MBE | (0,3) fmt4、(0,4) fmt12、**(1,0) fmt6**、(3,1) fmt4、(3,10) fmt12 | 4 张：fmt4 ×2 + fmt12 ×2 |
| TW-Kai | (0,3) fmt4、**(1,0) fmt6**、(3,1) fmt4 | 2 张：fmt4 ×2（码位全在 BMP，源本来就没有 fmt12） |
| TW-Kai-Ext-B | (0,3) fmt4、(0,4) fmt12、(3,1) fmt4、(3,10) fmt12 | 4 张，无裁剪 |
| TW-Kai-Ext-G | (0,3) fmt4、(0,4) fmt12、**(1,0) fmt0**、(3,1) fmt4、(3,10) fmt12 | 4 张 |
| TW-Kai-Plus | (0,3) fmt4、(0,4) fmt12、**(1,0) fmt0**、(3,1) fmt4、(3,10) fmt12 | 4 张 |

口径细则：

1. **只裁剪，不新增**。TW-Kai 面没有格式 12，就保持没有；不为了「五个面结构统一」去合成一张格式 12。
2. **不补齐、不转写**。被丢弃的子表内容不迁移到保留的子表里（格式 6 的 213 条本来就都在格式 4 中）。
3. **映射内容零改动**。保留的子表逐条原样，不增删任何码位、不改任何 GID 指向。
4. **构建后断言**：每面 `cmap` 子表格式集合 ⊆ {4, 12}，且至少一张格式 4；违反即失败。
5. **发行说明写明**：本字体不支持 Mac Roman（格式 6）与平台专用字节编码（格式 0），旧 Mac 软件请改用支持格式 4 的排版程序。

对许可定性的一处影响：删表不是「原样复制」，属于对字体文件的修改。ARPL 面因此落入修改条款（需逐面声明改动内容、整体以 ARPL 公开放置），OGDL 面则仍需署名。这只涉及 `cmap` 表，不动字形池，也不改变「聚合而非合并」的整体结论（见许可部分）。

## 命名的两条路线

同一份 TTC 要装五到八个面，家族名怎么定有两种做法，两者在许可上差别很大。

### 路线 A：保留上游家族名（默认）

面名就是 `AR PL UKai CN` / `HK` / `TW` / `TW MBE` / `TW-Kai`，`name` 表一个字不改。

- **优点**：面即原字体，权利边界清晰；验收可断言「与源完全一致」；不触发 ARPL 的修改条款。
- **代价**：文件里的家族名不统一（四个 `AR PL UKai *` 加一个 `TW-Kai`），产品名 `FulinArplKai` 只体现在文件名与发行说明上；`TW-Kai` 这一面不会显示成「CNS11643」。

### 路线 B：统一改名为 FulinArplKai 系列（`--rename-family`）

面名改为 `FulinArplKai CN` / `HK` / `TW` / `TW MBE` / `CNS11643`，PostScript 名 `FulinArplKai-CN` 等。

- **优点**：五面在字体选择器里成组出现，产品识别度好，「CNS11643」这一选择名副其实。
- **代价**：ARPL 明文把「更改字体名」列为修改方式，一旦改名，整包就被认定为衍生作品，必须整体按 ARPL 分发、逐文件留改动声明、把修改成果整体公开（见许可部分的条件清单）。

默认取路线 A。若日后要改成 B，改动只涉及 `name` 表重写，许可义务已在许可部分列全，不需要重新论证。

## 构建流水线

`src/FulinArplKai/build.py` 只做「解包—装载—写容器—校验」，不引入 fontmake、不做 UFO 往返、不调用 `FontCompiler` 的抽取/合并。

| 阶段 | 动作 | 产物 |
| --- | --- | --- |
| 准备 | 从 `Fonts_Kai.zip` 解出四个 TW 字体、从 `fonts-arphic-ukai.zip` 解出 `ukai.ttc`，落到 `build/work/FulinArplKai/inputs/`；按 mtime 判缓存 | 输入就位 |
| 装载 | `TTCollection(ukai.ttc)` 取面 0–3，`TTFont(TW-Kai.ttf)` 取面 4；按面的需要再读扩展字体 | 面对象列表 |
| 裁剪 cmap 子表 | 逐面删除格式不为 4/12 的 `cmap` 子表（UKai 去格式 6、TW-Kai 去格式 6、Ext-G/Plus 去格式 0），其余子表原样保留 | 面对象列表 |
| 改名（可选） | 路线 B 时重写每面的 `name`（1/2/3/4/6/16/17），不动其他表 | 面对象列表 |
| 写容器 | `TTCollection(faces).save(out, shareTables=True)`，先写 `.ttc.tmp` 再 `os.replace` | `FulinArplKai.ttc` |
| 校验 | 逐面与源比对 + 结构断言（见验收） | 通过/失败 |

实现要点：

- **读源 ttc 用 `fontNumber`**：`TTFont("ukai.ttc", fontNumber=n)` 逐面读，不要用 `TTCollection` 整体改成列表再写，避免顺序错乱。
- **必须开 `shareTables=True`**：否则四个 UKai 面写出 67.3 MB 而不是 17.2 MB（实测）。
- **裁剪只动 `cmap` 的子表列表**：原地 `del font["cmap"].tables[i]`，不要重建表、不要重排映射，否则等于改写了映射内容，验收的机械化比对就失效了。
- **不改 `head.modified`**：原样保留上游时间戳，产物才可复现。
- **文件名而非家族名承载产品身份**：`FulinArplKai.ttc`；路线 A 下这是唯一的统一标识，发行说明里必须给出面到地区规范的对照表。

### 混合面的流水线

三个混合面走另一条链，与上面的「聚合」链并行，共用同一批输入：

| 阶段 | 动作 | 产物 |
| --- | --- | --- |
| 读配置 | 逐面读 `cmap_<face>_from_UKai.conf`，得到 `ukai_face` 与码位表 | 三份配置对象 |
| 基底改名 | `TW-Kai.ttf` 整体加 `.twkai` 后缀，同步 `glyf` / `hmtx` / `vmtx` / `cmap` / `post`（post `format 2.0` 必须重建 `names` 与 `glyphNameIndex`，否则 fontTools compile 时新旧叠加溢出 unsigned short） | 改名后的基底字体 |
| 建池 | 基底直接进池；按配置从 `ukai.ttc` 对应面取字形，追加 `.ukai` 后缀（**变换前**先 deep copy + composite.expand，再对轮廓点做仿射变换：全局 `sx=sy=0.9748, shift=(+9.64, −92.93)`，逐字再叠 conf 里的 `scale` 系数与 `dy` 平移；坐标与 bbox、`hmtx` LSB 取整）；`base` 角色码位以池内基底字形为源复制 `.twkai-tune` 副本，叠逐字 `scale`/`dy`（无全局变换）；按轮廓指纹去重 | `work/FulinArplKai-pool.ttf`（39,286 字形） |
| 溢出检测与外框对齐 | 从 TW-Kai 读 `hhea.ascent=820` / `descent=−204` 作为裁剪框，检查 pool 里所有 `.ukai` 与 `.twkai-tune` 后缀字形是否 `yMin < descent` 或 `yMax > ascent`；**有溢出** → `logger.warning` 只报告、不改任何表，等用户决定；**无溢出** → `_align_metrics()` 把 TW-Kai 的 `hhea` / `vhea` / `OS/2` / `head.xMin.xMax.yMin.yMax` 复制到 pool | 安全则 pool 外框与 TW-Kai 一致 |
| 建面 | 逐面读池、用池内 `cmap` 叠加覆盖项后**重建** cmap（仅 fmt4/fmt12）、写 `name` | 面对象 |
| 写容器 | 同上，`shareTables=True` | `FulinArplKai.ttc` |
| 校验 | 面名、子表格式、覆盖码位指向、未覆盖码位零变化、外框度量与 TW-Kai 一致 | `work/verify-report.json` |

与聚合链的三处差别：**cmap 是重建而非裁剪**（因为要改指向）；**`glyf` 会变**（追加了变换后的字形 + 整体改名），所以「面内不改写」对这三个面不适用；**面名由本项目命名**（`FulinArplKai SC-CN` 等），不再沿用上游名。

**外框统一的设计决策**：
- **基准**：始终以 TW-Kai 的 `hhea` / `OS/2` / `vhea` 为最终外框（基底来自 TW-Kai，UKai 覆盖字与基底调校字均为少量追加副本）。
- **变换在 glyf 层做**，不碰度量表本身——pool 的 `hhea` 直接继承 TW-Kai 的 ascent/descent，排版引擎渲染 UKai 覆盖字时按 TW-Kai 行高框定位，变换后的轮廓点只要落在 `[descent, ascent]` 内就不会被裁。
- **溢出安全策略**：先检测、再决定。检测到溢出时只 `logger.warning`，打印最严重的前 20 个字形名与超出量，不做任何 glyf/度量/变换参数的自动调整，留给用户改 conf 换字、或重新推导变换参数、或接受溢出扩大外框。
- **楷体单字偏差可接受**：楷体作为仿手写体，每个字轮廓本就不一样；变换参数从全局 39k TW-Kai vs 24k UKai 的 mean bbox 推出来，不可能让每个字都完全对齐。实测变换后三个字的 center_y 偏差约 +10~+25 units，在 upem 1024 里占比 <2.5%，视觉上不会有明显「飘」的感觉。

**改名（`.twkai` / `.ukai`）的必须处理 post 表**：fontTools 4.69.1 的 `encode_format_2_0` 会**忽略** decode 时存的 `glyphNameIndex` / `names`，从 `ttFont.getGlyphOrder()` 重新构建。如果只改了 glyphOrder 和 glyf 没清 post 的旧状态，新旧名称叠加会导致 index 溢出 unsigned short（设计文档实测 `OverflowError: unsigned short is greater than maximum`）。必须在 rename 末尾清 `post.extraNames = []`、`post.mapping = {}`、`post.glyphNameIndex = None`、`post.names = None`、设 `post.formatType = 2.0`，让 compile 时从零重建。

命令行：

```
python src/FulinArplKai/build.py --output-dir tmp/arplkai/dist
```

`--faces` 可选子集，`--conf-dir` 可指向别的配置目录（便于试验不同取字规则而不改仓库）。

## 工具缺口与补充

聚合方案下工具需求比合并方案小得多，但仍有三处必须补，否则无法验收。

### 按面统计覆盖

`probe_coverage.py` 对 `.ttc` 会把所有面的 cmap 合并成并集（`coverage_core.py` 的 `_read_font_binary` 遍历全部面后累加），本项目五到八个面的覆盖会糊成一团，无法回答「CN 面到底多少字」。

- 改法：给 `coverage_core.read_codepoints` 与 `probe_coverage.py` 增加 `--face N`（默认 `all`，保持现有并集行为不变），`--face` 时只统计指定面，并同时打印该面 `name` ID 1 与**每张 `cmap` 子表的 (platformID, platEncID, format, 条目数)**。
- 打印子表构成是必须项，不是加分项：同一面里格式 4 与格式 12 的条目数本来就不相等（UKai 面 22,072 对 23,873），不标出取的是哪张，读数字的人会以为在看两个不同版本的字体。
- 兼容性：不加参数时行为与现在完全一致。

### 按面比对产物

`compare_build_outputs.py` 目前只吃两个单字体文件（字形顺序、`cmap`、`glyf` 坐标/端点/flags、`hhea` 五项、`upem`），正好是本项目需要的检查项，但读不了 TTC 的指定面。

- 改法：同样加 `--face N`，使它能回答「产物第 0 面与 `ukai.ttc` 第 0 面是否一致」。
- 这是本方案的核心验收手段：改了没改，靠它判定，不靠肉眼。

### TTC 结构断言

新增 `verify_ttc_faces.py`：

- 逐面输出 `name`、`numGlyphs`、`cmap` 数、`unitsPerEm`；
- 断言四个 UKai 面的 `glyf`/`loca`/`hmtx` 在 TTC 中指向同一偏移（共享真的生效）；
- 断言 `numGlyphs ≤ 65535`、组件名全部可解析、`post` 格式与字形数匹配。

不改 `compare_build_outputs.py` 的既有语义，不复用 `probe_merge_memory.py` 之外的探针。

## CI

按 `.github` 既有约定新增 `.github/workflows/fulin-arplkai.yml`。

- **触发路径**：`src/FulinArplKai/**`、`.github/workflows/fulin-arplkai.yml`、`.github/actions/setup-font-build/**`、`external/CJKUnifontsArphic/**`。PR 只构建，`main` push 与 `workflow_dispatch` 才发版。
- **组件**：`uses: ./.github/actions/setup-font-build`，`install-glyph-compile: false`——只读现成 sfnt，不需要 fontmake/glyphsLib，也就不需要 `verify_patches()`。
- **子模块**：`git submodule update --init --depth 1 -- external/CJKUnifontsArphic`，随后断言 `fonts-arphic-ukai.zip` 存在。
- **下载**：`fetch_assets.py` + cache（见「CI 下载」）。
- **构建**：`python src/FulinArplKai/build.py --output-dir dist --work-dir build/work/FulinArplKai`。
- **门禁**：`verify_ttc_faces.py` 与逐面 `compare_build_outputs.py --face N`，失败即退出。
- **打包**：`FulinArplKai.ttc.zip`，只含 ttc；`dist/licenses/` 只进 artifact，不进 Release。
- **发版**：tag `fulinarplkai-YYYYMMDDThhmmssZ`，标题 `FulinArplKai YYYY-MM-DDThh:mm:ssZ`，时间戳在第一步生成、全程复用；`cancel-in-progress: false`。
- **不新增整体构建 workflow**，遵守「一个字体一个 workflow」。

## 验收与门禁不变量

| 编号 | 不变量 |
| --- | --- |
| 面数 | 默认 5，顺序为 CN、HK、TW、TW MBE、CNS11643；`--planes` 追加的扩展面排在后面 |
| 字形数 | 每面 `numGlyphs` 与源逐面相等：26,772 / 26,772 / 26,772 / 26,772 / 39,211 |
| 码位 | 每面 `getBestCmap()`（即格式 12 或格式 4）与源逐码位相同，不多不少；各面保留的子表按「cmap 子表口径」裁剪 |
| 轮廓 | 抽样 200 字（覆盖 URO、Ext-A、西文、符号）坐标、端点数、`hmtx` 字宽与源相同 |
| 度量 | 每面 `unitsPerEm`、`hhea` 五项、`OS/2` typo/win 度量与源相同 |
| 表 | 每面除 `cmap` 子表裁剪外，表集合与源相同（不新增、不丢失 `GSUB`/`GPOS`/`GDEF`/`VORG`） |
| 子表格式 | 每面 `cmap` 子表格式 ∈ {4, 12}，且至少一张格式 4；无格式 0/6/14 |
| 共享 | 四个 UKai 面 `glyf`/`loca`/`hmtx` 在 TTC 中偏移相同 |
| 上限 | 所有面 `numGlyphs ≤ 65535` |
| 存在性 | 第 0 面为 `AR PL UKai CN`（路线 A）或 `FulinArplKai CN`（路线 B） |
| 许可 | 随包 `ARPHICPL.TXT` 与 `external/CJKUnifontsArphic/LICENSE.TXT` 字节一致；OGDL 归属声明存在 |
| 可复现 | 同输入两次构建，`ttc` 逐字节一致 |
| 体积 | `ttc` ≤ 各面源文件体积之和 × 1.05（共享生效的间接体现） |

前八项由 `verify_ttc_faces.py` 与 `compare_build_outputs.py --face` 自动断言；许可项在 CI 步骤里比对；体积项防止 `shareTables` 被误关。

## 体积预算

按源文件实测体积直接相加（UKai 四面共享后计一份）：

| 组成 | 体积 |
| --- | --- |
| UKai 四面（共享轮廓） | 17.2 MB |
| TW-Kai | 36.7 MB |
| 默认五面合计 | **约 53.9 MB** |
| 加 Ext-B | +46.0 MB |
| 加 Ext-G | +2.1 MB |
| 加 Plus | +23.0 MB |
| 全开 8 面 | 约 125 MB |

内存：`TTCollection.save` 会把每个面的表编译一遍，峰值预计 0.8–1.5 GB，GitHub runner 与开发机都可承受。

Release 资产只有一个 zip；`glyf` 压缩率约 50%，默认五面预计 28–32 MB，全开约 60 MB。

## 风险与待决

| 项 | 说明 | 处置 |
| --- | --- | --- |
| 只认第 0 面的老客户端 | 部分旧应用、某些嵌入式排版引擎只取 TTC 第一个面，看不到其余四个选择 | 第 0 面固定为 CN（使用面最广），并在发行说明里明确「五面需客户端支持 TTC 选面」 |
| 去掉格式 6 后旧 Mac 软件掉字 | 只保留格式 4/12，Mac Roman 路径不再可用；UKai 源格式 6 有 213 条、TW-Kai 227 条 | 已在发行说明写明不支持 Mac Roman；受影响的都是 BMP 内字符，改走格式 4 即可正常显示 |
| 三个混合面的溢出风险 | UKai 轮廓变换后若超出 TW-Kai 的 `hhea.ascent` 或 `descent`，覆盖字会被裁掉 | `build.py` 在落盘前先跑溢出检测（`check_overflow.py` 同源逻辑）；有溢出只告警不改表，等用户决定。当前变换参数（`sx=sy=0.9748, shift=(+9.64, −92.93)`）下覆盖字全部安全 |
| 行高不一致（聚合面） | 默认五面的 UKai 与 TW-Kai 差 100 单位以上，换面会改变行距 | 不改字体，改为在说明里要求「同一文稿固定一面，不跨面混排」。混合面已内建 UKai 变换 + TW-Kai 外框，不适用此条款 |
| 家族名不统一（路线 A） | 选择器里出现 `AR PL UKai *` 与 `TW-Kai` 两种命名 | 接受；需要统一时切路线 B，但会转入衍生作品义务 |
| 扩展面默认缺失 | 平面 2/3/15 的字不在默认产物里 | 用 `--planes` 显式开启；在发行说明注明覆盖范围 |
| `Fonts_Sung.zip` 未被使用 | links 里存在但本项目不消费 | 保留给未来的宋体项目，`--only` 白名单避免误下 |
| 上游 tag 固定 | links 指向具体 tag，CNS 数据更新需人工改 tag | 改 links 即触发重建，不做构建期自动追新 |

## 实施顺序

已完成（三个混合面）：

- 配置格式与解析：三份 `cmap_<face>_from_UKai.conf`，`ukai_face` + 码位行。
- 基底改名：TW-Kai 加 `.twkai` 后缀，glyf/hmtx/vmtx/cmap/post 同步；post `format 2.0` 清旧状态让 fontTools 从零重建。
- 池构建：基底进池；UKai 覆盖字 deep copy + composite.expand + 仿射变换 `sx=sy=0.9748, shift=(+9.64, −92.93)`，同步 bbox 和 `hmtx` LSB；按轮廓指纹跨面去重。
- 溢出检测与外框对齐：从 TW-Kai 读 `hhea.ascent=820` / `descent=−204` 为裁剪框；当前三个覆盖字全部在框内（yMin range [−80..−9], yMax range [655..712]）；`_align_metrics()` 把 TW-Kai 的 hhea/vhea/OS/2/head 复制到 pool。
- 面构建：`cmap` 重建（仅 fmt4/fmt12）、`name` 重写。
- 打包与校验：`TTCollection.save(shareTables=True)`，读回报告落到 `work/verify-report.json`。三面各 195 秒，校验全绿。
- 诊断工具：`src/ToolAnalyze/probe_glyph_height.py`（bbox y/x/advance/LSB/RSB 全套统计 + 两字体差值对比）、`check_overflow.py`（donor 后缀字形 vs baseline hhea 外框溢出报告）；`src/FontRender/render_compare.py`（baseline 对齐渲染 + overlay + 灰度残差 + 多行）。

未开始：

1. `src/FulinArplKai/links.py`：解析与仓库基址推断，配三条单测（`GITHUB_REPOSITORY`、`git@` remote、无 remote 报错）。
2. `src/FulinArplKai/fetch_assets.py`：下载、校验、`--only` 白名单；本地跑一次确认能取到 57 MB 资产。
3. 把默认五面接进同一条链：现在 `build.py` 只产三个混合面，五面聚合仍是设计。
4. `.github/workflows/fulin-arplkai.yml` 与首次发版。
5. 补齐 `dist/licenses/` 与 `NOTICE`，逐条对照许可部分的条件清单复查。

## 许可分析

许可部分回答三个问题：能不能把这些字体的面装进同一个文件分发；装在一起之后每一面适用什么许可；对外分发必须做哪些声明。

### 本项目的发布方案

鉴于上述条款的分析，**本项目将以 ARPHIC PUBLIC LICENSE 1999 发布本款字体**。整个 TTC（含全部面，不论是 ARPL 来源还是 OGDL 来源）对外只有一份许可声明，即 ARPL 1999。

**许可范围仅限于 FulinArplKai 这一个字体包**，不涉及 `font-fulin` 仓库中的其他字体。`FulinSemiFang`、`FulinScriptKai` 等各自独立分发，沿用各自的许可与发布方式，不受本包的影响；本包也不反过来受它们的许可约束。仓库是代码与资产的集合，许可按产物的发布单元划分，不按 Git 仓库划分——同一仓库里存在多个互不相干的发布物，是常态，不需要也不应当让其中一个的许可去覆盖其余。

这个决定落在三处，逐条对应上面的条款：

- **为什么可以统一到 ARPL**：ARPL 的聚合条款使装入 TTC 的 OGDL 面不被「传染」；OGDL 明确授予再许可权（可将被授予的著作权再许可他人），因此把 OGDL 面并入 ARPL 发布在授权链上成立，不构成越权再许可。
- **ARPL 面怎么做**：因裁剪 `cmap` 子表已属修改，按修改条款执行——在每个被修改的面中显著声明改动内容与日期，修改成果整体以 ARPL 1999 向第三方自由提供，随包不改动地保留 `ARPHIC_PUBLIC_LICENSE_1999.TXT` 原文。
- **OGDL 面怎么做**：换许可不改变著作权归属。NOTICE 与 `name` 表仍按 OGDL Exhibit 格式保留数据提供机关、数据集全名与版本、来源链接及「依 OGDL 1.0 提供」的说明，人格权条款继续适用；OGDL 原文作为来源材料随包保留，但**不作为整包的许可选项对外宣称**，即不再表述为「双许可择一」。

一句话记法：**对外是 ARPL 单许可，对内（来源与署名）是双来源；范围是 FulinArplKai 一个包，不是整个仓库。**

### 两份许可的关键条款

#### ARPHIC PL 1999（ARPL）

| 条款 | 内容 | 对本项目的影响 |
| --- | --- | --- |
| 定义 | 「Font」含四个原始字体**及其衍生作品**，衍生方式包括修改字形、重排字形、转换格式、**更改字体名**、**在字形表中增删字符** | 路线 A 的面不是衍生作品；路线 B 改名即落入衍生 |
| 复制分发 | 可无限制分发原样副本，但**必须在所有副本中不改动地保留许可文件 ARPHICPL.TXT** | 随包保留许可原文即可，这是路线 A 的全部义务 |
| 修改 | 允许修改并分发，但须：在每个被修改文件中显著声明改了什么、何时改；将修改成果**整体**以本许可向第三方自由提供；若运行时交互需显示版权与无担保公告 | 路线 B 触发全套义务 |
| 修改条末段 | 仅适用于「可合理视为独立作品」的部分；**在存储介质上与他作品简单聚合并不会使其落入本许可** | 这是聚合路线的法理落点 |
| 条件延续 | 除本许可明确授予外，不得复制、修改、**再许可**、分发；违反则权利自动回溯失效 | 不得对 ARPL 面宣传 sublicense |
| 自动接收 | 每次再分发，接收方自动从原始许可方获得许可；**不得对接收方施加任何额外限制** | CNS 面若带额外限制会与本条冲突，需确认其义务属声明性质 |
| 冲突条款 | 若无法**同时**满足本许可与其他义务，则**不得分发该字体** | 署名义务是否属「额外限制」的争点 |

#### OGDL 1.0（OGDL）

| 条款 | 内容 | 对本项目的影响 |
| --- | --- | --- |
| 授权 | 永久、全球、非排他、不可撤销、免版税的著作权许可，可为**任何目的**重制、分发、公开传输、**改编、汇编** | 允许装入 TTC 与再分发 |
| 再许可 | **可以将被授予的著作权再许可给他人** | 授权链上无阻断 |
| 商标专利 | **不授予专利与商标权利** | 不得暗示提供机关背书 |
| 人格权 | 须对第三方**著作人格权**尽合理保护努力 | 保留来源与署名 |
| 归属 | 必须按 Exhibit 做**明示归属声明**；未履行则**授权自始无效（void ab initio）** | 最硬的合规红线，不能省 |
| 兼容 | 与 **CC BY 4.0 兼容** | 可用其成熟实践理解义务边界 |
| 准据法 | 解释与效力适用中华民国（台湾）法律 | 与 ARPL（未约定准据法）存在差异 |

要点：OGDL **不是 copyleft**，没有「衍生须以同许可发布」的要求，唯一实质义务是署名 + 人格权尊重；ARPL 则是**强 copyleft**，但只对「修改」设限，对原样复制分发只要求保留许可文件。

### 聚合与合并的法律定性差异

这是本项目的关键判断，两个方案结论完全不同：

| | 合并（把 CNS 字形写入 AR PL 字形表） | 聚合（把各字体作为独立面装入 TTC） |
| --- | --- | --- |
| 是否构成 ARPL 的修改 | 是，「在字形表中增加字符」是明文列举的衍生方式 | 否，面内所有表原样，TTC 只是容器 |
| 产物定性 | ARPL 定义下的衍生「Font」，整体受 ARPL 约束 | 多个独立作品的集合，逐面保留各自许可 |
| 义务 | 修改留痕 + 整体以 ARPL 公开 + 保留许可文件 | 保留许可文件 + OGDL 署名 |
| 可分离性 | 不适用（合并发生在同一字形表内） | 天然可分（BMP 与平面的边界即面边界） |

本项目采用**聚合**，即上表右列。依据是 ARPL 修改条末段：「mere aggregation of another work not based on the Font with the Font on a volume of a storage or distribution medium does not bring the other work under the scope of this License」。TTC 是容器，每个面是独立的 sfnt，面与面之间没有字形引用、没有表合并，符合该条描述的聚合形态。

需要说明的边界：TTC 毕竟是一个文件，与「一张光盘」不同。若日后需要进一步加固论证，可在发行时同时提供一个分面 zip（每面一个 ttf），使「聚合」不依赖对 TTC 的解释。作为备选，不影响默认方案。

还有一处必须点明的例外：**裁剪 `cmap` 子表（只留格式 4 与格式 12）属于对字体文件的修改**，不在「原样复制」范围内。后果分两侧：

- ARPL 面：落入修改条款，需在文件中声明「删除了 Mac Roman 格式 6 子表」及删除时间，并把修改成果整体以 ARPL 公开放置。由于不涉及字形池、不改变 GID 顺序，义务量很小，但**不能再说「一个字都没动」**。
- TW-Kai 面：OGDL 允许修改，义务仍是署名与人格权尊重，不因删表而加重。

因此准确的表述是：**字形与选择表内容原样，仅 `cmap` 的工具性子表被裁剪**。这也意味着「聚合是否构成修改」不再有争议——删表本身就是修改，论证不必建立在「TTC 算不算聚合」这一解释上；聚合结论仍然成立，因为修改的是各面自身的 `cmap`，不是把 CNS 字形写进 ARPL 的字形表。

### 分发条件

整包以 ARPL 1999 对外发布，范围仅限 FulinArplKai 这一发布单元，据此对外分发必须做到：

1. **保留 ARPL 原文**：随包提供未改动的 `ARPHICPL.TXT`，内容与 `external/CJKUnifontsArphic/LICENSE.TXT` 一致。
2. **OGDL 归属声明**：按 Exhibit 格式写明数据提供机关、年份、数据集全名与版本号、依 OGDL 提供的说明，以及 `https://data.gov.tw/license`。CNS 面对应的 `name` 表 ID 0/13/14 也要承载该信息（元数据，不动字形；与「面内不改写」不冲突，因为该面本就因删 `cmap` 子表落入修改条款）。
3. **不得再许可 ARPL 面**：分发采用「随附许可 + 自动授权」的方式，不对外宣称 sublicense。
4. **商标隔离**：OGDL 不授予商标权，ARPL 也未授予 Arphic 名称使用权；路线 A 沿用上游家族名属于原样分发的一部分，但不得暗示 Arphic 或数据提供机关的额外背书。
5. **人格权**：不得歪曲、割裂原字体与来源的关联。
6. **一份 NOTICE**：声明整包以 ARPL 1999 发布；说明本文件由哪几款字体聚合而成、逐面标注来源与版本，以及各面字形的原始许可（ARPL / OGDL）与署名信息；并声明「各面的 `cmap` 只保留格式 4 与格式 12 子表，其余格式（0/6/14）已删除，删除日期为构建日期」——这一条是把删表行为落到 ARPL 修改条款所要求的改动声明上。
7. **单许可表述**：发行说明、下载页、元数据中只写 ARPL 1999，不写「ARPL 或 OGDL 择一」。OGDL 原文可随包作为来源材料，但不作为可选项呈现。

若切换到路线 B（改名），额外触发：整包按 ARPL 分发、逐面改动声明、修改成果整体公开、随包提供可编辑工程（建议项）。这些条件在「命名的两条路线」中已标注，实施前需重新确认。

### 风险与待核实项

| 风险 | 说明 | 处置 |
| --- | --- | --- |
| 数据集实际许可不确定 | data.gov.tw 平台默认许可是 OGDL 1.0，但个别数据集可另行指定 | 逐个数据集核对页面声明并留存快照 |
| 来源并非政府开放资料 | 若 TW-Kai 实际取自非 OGDL 渠道，OGDL 不适用 | 只采用可追溯到 OGDL 授权来源的版本 |
| 全字库自身双授权 | `Fonts_Kai.zip` 的发行说明标注「政府资料开放授权条款第 1 版 **或** OFL 1.1（二择一）」 | 本项目**选择 OGDL 分支**：OFL 要求衍生以 OFL 发布，与 ARPL 的 copyleft 冲突；OGDL 只要求署名，可与 ARPL 并存 |
| ARPL 冲突条款的保守解释 | 若认为署名义务构成「额外限制」，理论上触发「不得分发」 | 把署名放在独立的 NOTICE 与元数据中，不改动面本身的许可条件；有争议时提交法务 |
| TTC 是否构成聚合 | TTC 是单文件，与「介质聚合」的字面表述有距离 | 保守做法：同时提供分面 zip；并在 NOTICE 中声明面之间独立、无字形引用 |
| 删 `cmap` 子表属修改 | 只留格式 4/12 已构成对每面的修改，ARPL 面因此触发修改条款的公开与改动声明义务，不能再主张「完全未修改」 | NOTICE 逐面写明删除了哪些格式的子表及构建日期；字形池未改，修改范围极小，整体仍以 ARPL 公开 |
| 准据法差异 | ARPL 未约定准据法，OGDL 适用台湾法 | 风险低；整包以 ARPL 发布，OGDL 只作为来源与署名出现在 NOTICE 中 |
| 统一为 ARPL 单许可的接受度 | 以 ARPL 发布含 OGDL 字形的产物，下游可能理解为「CNS 字形也只能按 ARPL 使用」 | NOTICE 中写明来源与原始许可，并说明这是本项目选择的发布方式，不改变著作权归属 |
| 未取得法律意见 | 全部为工程侧条款解读 | 对外发版前由法务确认 |
| 未核验商标 | 未检索 Arphic 与数据提供机关的商标注册状态 | 路线 A 不新增商标使用，风险可控；路线 B 需先查 |

### 方案变更记录

| 日期 | 变更 |
| --- | --- |
| 2026-12-04 | 初始方案为「把 CNS 字形并入 AR PL 字形表、整体按 ARPL 分发」，据此完成合并路线的合规分析 |
| 2026-12-04 | 目标澄清为「在分发时于一个 TTC 内提供多种字形规范选择，而非补字」；方案改为聚合，删除补字、度量对齐与字形合并相关设计，法律定性随之改为「不构成修改」 |
| 2026-12-04 | `cmap` 口径收窄为只支持格式 4 与格式 12 子表，格式 0/6/14 一律删除；因删表属于修改，法律定性由「完全不构成修改」修正为「字形池未改、仅裁剪 `cmap` 工具性子表，ARPL 面落入修改条款」 |
| 2026-12-04 | 记录待定的三个混合面：以 `TW-Kai` 为主、部分取自 `AR PL UKai`，三面各自独立建池、不共享；命名、取字判据、冲突规则、输出时是否裁剪池均为 open question |
| 2026-12-04 | 发布方案拍定：整包以 ARPHIC PUBLIC LICENSE 1999 发布（OGDL 面凭 OGDL 的再许可权并入），对外单许可、来源与署名保持双来源；不再宣称「双许可择一」。许可范围限于 FulinArplKai 字体包，仓库内其他字体各自分发、互不影响 |
| 2026-12-04 | 三个混合面定稿：面名 `SC-CN` / `TC-HK` / `TC-TW`，统一取自 `TW-Kai`，仅 `及`/`充`/`关` 取自 `AR PL UKai`，逐面 conf 解耦；一个池 + 三张 cmap 打包，池 39,214 字形 |
| 2026-12-04 | 发现 UKai 全局 bbox 比 TW-Kai 偏大（高度 mean 差 +72, 宽度差 +85, 轮廓中心 y 上飘 100+ units）。混合面必须在同一行混排两个来源的字形，不能沿用「不处理」的聚合原则 |
| 2026-12-04 | 引入仿射变换：UKai 覆盖字 deep copy → composite.expand → 轮廓点缩放 `sx=sy=0.914434` + center 对齐平移 `(+51.51, −65.78)`。参数从全局 mean bbox 推导，单字偏差 ±25 units 可接受 |
| 2026-12-04 | 外框统一策略拍定：以 TW-Kai `hhea.ascent=820` / `descent=−204` 为裁剪框；先检测、再对齐。检测到溢出时只告警、不改任何表，等用户决定；无溢出才 `_align_metrics()` 把 TW-Kai 的 hhea/vhea/OS/2/head 复制到 pool |
| 2026-12-04 | 字形来源后缀统一为 `.twkai`（基底 TW-Kai 全部）和 `.ukai`（UKai 覆盖字）。改名时必须清 post `format 2.0` 的旧状态（`extraNames` / `mapping` / `glyphNameIndex` / `names` 置 None），否则 fontTools `encode_format_2_0` 新旧叠加溢出 unsigned short |
| 2026-12-07 | 覆盖字从 及/充/关 三字扩到及声旁系列 26 字 + 充/关；三份 conf 各 28 码位，本地构建池 39,239 字形，三面校验通过、未覆盖码位零变化；雭/訯/魥 因 UKai 缺字、急 非及声旁，均未列入 |
| 2026-12-07 | 重标变换参数：旧全局 mean bbox 推得的 0.914434 被上/下伸离群字形拉偏，实测把 donor 多缩约 8.6%；改用 19 个代表常用字直接读矢量极值重标，scale=(0.9748, 0.9748)、center 对齐 shift=(+9.64, −92.93)。另剔除「極」U+6975（右旁为「亟」非「及」）。重建池 39,238 字形，27 个覆盖字无溢出，四面校验通过、未覆盖码位零变化 |
| 2026-12-07 | conf 增加逐字 `scale` 系数与 `dy` 平移量（叠在全局参数之上），按各字 TW/UK 轮廓 bbox 实测写入；特例追加 永 U+6C38、虎 U+864E、华 U+534E。三面各 30 码位，重建池 39,241 字形，30 个覆盖字无溢出，四面校验通过、未覆盖码位零变化；变换坐标/LSB 取整以兼容 hhea 整型度量 |
| 2026-12-07 | conf 增加 `base` 角色：TW-Kai 基底字可保留原轮廓单独调校 `scale`/`dy`，格式与 ukai 一致。关 U+5173、级 U+7EA7 按同批常用字中位字高重标放大；45 个囗围框字（含国 U+56FD）矢量 bbox 实测逐字 scale/dy 入 conf。三面各 75 个调校码位（30 ukai + 45 base），重建池 39,286 字形，75 个追加副本全部在框内，四面校验通过、未覆盖码位零变化 |