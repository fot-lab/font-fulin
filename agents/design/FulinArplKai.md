# FulinArplKai — 设计与许可

## 文档说明

本文档是 `src/FulinArplKai` 的设计文档，分两部分：

- **设计与实现**：产物是什么、基底与 donor 怎么取、对齐口径是什么、池与面怎么组织、CI 怎么跑、怎么验收。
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

`src/FulinArplKai` 产出一个 TrueType Collection（TTC），面向同一套楷体的地区规范，提供若干混合面：**以 AR PL UKai 为基底，TW-Kai 作为 donor 提供替换与补充**。

| 角色 | 来源 | 职责 |
| --- | --- | --- |
| 基底（base） | AR PL UKai CN / HK / TW（`ukai.ttc` 面 0–2） | 决定整池的字面尺度、字身高度、基线与外框度量；混合面的主体轮廓 |
| Donor | TW-Kai（`TW-Kai.ttf`） | ① 补充 UKai 未覆盖的码位；② 按配置替换指定码位的基底轮廓。扩展平面字形（Ext-B / Ext-G）另立独立 Ext 面；Plus 暂未接入 |

混合面的定位：

- **SC-CN**：基底取 UKai CN 面，donor 取自 TW-Kai。
- **TC-HK**：基底取 UKai HK 面，donor 取自 TW-Kai。
- **TC-TW**：基底取 UKai TW 面，donor 取自 TW-Kai。

三面共用一份 glyf 池，各自一张 cmap 与 `name`，差别只在基底地区面选择与覆盖项。

这样定的理由：

- 整池的尺度、基线与行高由基底（UKai）统一决定，donor 字形在入池前先归一化到基底的 1024 em 字面框并做中心对齐，同一面内混排时行高与字位一致。
- 补充优先服务覆盖面：UKai cmap 未收录、TW-Kai 已有的码位，由 donor 补齐；替换由配置显式列举，不做跨源自动合并。
- 配置与代码解耦：加一个补充字或替换字只改 conf，不动构建代码。

## 输入与来源

### 输入字体

| 文件 | 角色 | 字体家族 | 字形数 | cmap 码位 | UPM | 平面 |
| --- | --- | --- | --- | --- | --- | --- |
| `ukai.ttc`（4 面） | 基底 | AR PL UKai CN / HK / TW / TW MBE | 每面 26,772 | 23,873 / 26,444 / 24,133 / 24,090 | 1024 | BMP |
| `TW-Kai.ttf` | Donor | TW-Kai | 39,211 | 39,206 | 1024 | BMP |
| `TW-Kai-Ext-B.ttf` | Ext 独立面 | TW-Kai-Ext-B | 49,153 | 49,152（平面 2 共 49,051） | 1024 | 2 |
| `TW-Kai-Ext-G.ttf` | Ext 独立面 | TW-Kai-Ext-G | 2,120 | 2,117（平面 3 共 2,016） | 1024 | 3 |
| `TW-Kai-Plus.ttf` | 暂未接入 | TW-Kai-Plus | 21,621 | 21,618（平面 15 共 21,517） | 1024 | PUA-B |

四个 CNS 文件的 `fsType` 均为 0，`OS/2` 版本 3–4，vendor 为 `CMEX`，都带 `vhea`/`vmtx`；`TW-Kai.ttf` 另带 `GSUB`/`GPOS`/`GDEF`。UKai 四面带 `GSUB`/`GPOS`/`GDEF`/`VORG`/`vhea`/`vmtx`。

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

workflow 调用 `python src/FulinArplKai/fetch_assets.py --only Fonts_Kai.zip --dest tmp/cns11643/extract`（`PYTHONPATH=src`）。

- `--only` 命中即下载，未命中的行打印 `skip`，不算失败。
- 下载后断言 `TW-Kai.ttf` 与 `ukai.ttc` 就位；UKai 压缩包从 `external/CJKUnifontsArphic/fonts-arphic-ukai.zip` 直接解压到同一 `extract/` 目录，不改 `external/`。
- **不进 git**：下载与解压目标固定在 `tmp/cns11643/`，`tmp/` 已在 `.gitignore`。
- 链接清单在 `fonts-cns11643-links.txt`，由 `links.py` 在 CI 环境按 `GITHUB_REPOSITORY` 解析为完整 URL，不写死 owner。

### 本地路径

- 解压输入固定在 `tmp/cns11643/extract/`：`TW-Kai.ttf`、`TW-Kai-Ext-B.ttf`、`TW-Kai-Ext-G.ttf`、`TW-Kai-Plus.ttf` 与 `ukai.ttc`；构建脚本只认这一个目录，可用 `--tw-kai` / `--ukai` / `--ext-b` / `--ext-g` 分别覆盖。
- UKai 压缩包在 `external/CJKUnifontsArphic/fonts-arphic-ukai.zip`，由 `fetch_assets.py` 解压到 `extract/`，不改 `external/`。
- 中间产物（池 TTF、校验报告）与成品 TTC 一律落在 `tmp/arplkai/`（`--output-dir`，默认 `tmp/arplkai/dist`），不往 git 工作区放中间文件。

## 实测基线

以下数字为本机对实际文件所做的一次性探测结果，用于确定基底尺度、donor 对齐口径与体积预算。

### UKai 四面是「一份轮廓、四份 cmap」

- 四个面 `maxp.numGlyphs` 都是 26,772，`getGlyphOrder()` 逐面比对完全一致。
- 地区差异不靠不同字形集，而靠命名与 cmap 选择：`U+9AA8` 在 CN 面映射 `uni9AA8.C`、HK 面映射 `uni9AA8.JKH`、TW 与 TW MBE 都映射 `uni9AA8.TV`；四套变体同时存在于同一份 `glyf` 里。
- 结论：UKai 本身就是标准的「共享轮廓、独立 cmap」TTC，基底可以沿用这一结构；混合面从对应 UKai 面取 cmap 选择，轮廓池在四面间共享一份。

### TTC 表共享实测

对 `ukai.ttc` 做「读 4 面 → 写回」实测（fontTools 4.69.1）：

| 保存方式 | 体积 | 耗时 |
| --- | --- | --- |
| `shareTables=False` | 67.3 MB | 1.3 s |
| `shareTables=True` | 17.2 MB | 0.4 s |
| 原始文件 | 17.2 MB | — |

`TTCollection.save(shareTables=True)` 按表内容摘要去重，四份相同的 `glyf` 只写一次，结果与上游文件体积一致。基底四个 UKai 面因此只付一份轮廓成本。

### 度量对照（基底 = UKai）

| 指标 | UKai（TW 面） | TW-Kai |
| --- | --- | --- |
| `head.unitsPerEm` | 1024 | 1024 |
| 汉字字面高中位（U+4E00–9FFF） | 869 | 849 |
| 字面上缘中位 | 831 | 722.5 |
| 字面下缘中位 | −40 | −129 |
| `hhea` 上升/下降/行距 | 997 / −133 / 6 | 820 / −204 / 0 |
| `OS/2` typo 上升/下降 | 900 / −124 | 820 / −204 |
| CJK 步进 | 1024 | 1024 |

两侧 UPM 相同、advanceWidth 众数都是 1024（水平排版密度一致），纵向差异显著：TW-Kai 整体基线更低、行高更大。**混合面的外框与行高以 UKai 为准**：donor 轮廓先归一化到 UKai 字面框，再落入 UKai 的 `hhea` / `OS/2` / `vhea` 裁剪框（见「混合面的流水线」）。

`probe_glyph_height.py` 对全局 bbox mean 的实测：

| 指标 | UKai（TW 面 mean） | TW-Kai mean |
| --- | --- | --- |
| yMin（baseline 以下最深） | −28.6 | −92.0 |
| yMax（baseline 以上最高） | +818.2 | +682.4 |
| bbox 高度（yMax−yMin） | 846.8 | 774.4 |
| bbox 宽度（xMax−xMin） | 842.1 | 757.0 |
| 轮廓中心 y | +394.8 | +295.2 |
| 轮廓中心 x | +502.0 | +510.6 |

## 对齐口径（基底 UKai，donor TW-Kai）

对齐是本产品唯一的定值判据：donor 字形入池前，必须在 1024 em 空间内与基底对应字的字面框重合。墨掩码/XOR 能量只作诊断排序参考，不替代字面框重合判定。

### 坐标与术语

- 两侧轮廓极值统一到 1024 em 空间（`glyph_outline.GlyphBounds.normalized()`）。
- 宽度 = xmax − xmin；高度 = ymax − ymin。
- 宽度中心 `center_x = (xmin + xmax) / 2`；高度中心 `center_y = (ymin + ymax) / 2`（字身中点，不是基线、不是字宽中点）。
- 变换只有一条式子：`x' = x·s + dx`，`y' = y·s + dy`；scale 绕字形原点，y 向上，基线 y=0。
- 参考 `B` = UKai 基底字；源 `A` = TW-Kai donor 字。

### 阶段一：归一化（定值主口径）

纯比例与加减，不夹任何边界：

```
s0 = B.height / A.height              # 只按高度比，不取宽度比；宽度随比例等比缩放
dx = B.center_x − s0 · A.center_x    # 宽度中心对齐
dy = B.center_y − s0 · A.center_y     # 高度中心对齐
```

未夹边界时，高差 / 顶差 / 底差 / 中心 x 差 / 中心 y 差由构造性恒等于 0（仅整数取整误差）。归一化阶段不允许出现 clamp。

### 阶段二：二次匹配校准（相对 ±15% 带宽，只在这一步施加）

1. **scale 倍率**：归一化比例 `s0`，二次校准倍率 `k ∈ [0.85, 1.15]`，有效 `s = s0·k`（不设固定绝对 scale 上下限）。
2. **中心口径（缩放后重解中心）**：夹住 scale 后，必须按新的 `s` 重新解中心平移——
   ```
   dx = B.center_x − s · A.center_x
   dy = B.center_y − s · A.center_y
   ```
   中心对齐优先于保留归一化平移量；缩放系数一旦变化，中心平移必须用新系数重算，不得沿用旧平移量。
3. **位移带宽**：`|dx|`、`|dy|` 统一夹到 `±15% × max(归一化字宽, 归一化字高)`（取宽/高中更大者，窄字/编字不因窄宽被过度收紧）。

### 拍板与回退（85% / 15%）

- 归一残差 `R0`：高差/顶差/底差/中心 x 差/中心 y 差的最大绝对值（`Residuals.max_mag`）。
- 校准残差 `R1`：二次校准参数下的同口径最大残差。
- **采纳二次校准值** ⇔ `R1 ≤ 15% · R0`，即相对归一残差降低 ≥ 85%；达不到则放弃二次校准值，直接取阶段一归一化数值作为提议值。
- 归一化未夹边界时 `R0` 构造性为 0：此时只要校准值残差不为 0 即视为未达标，回退归一值，避免二次校准把字面框拉偏。

### 落地取整

- 变换后的轮廓坐标、bbox、`hmtx` LSB 先四舍五入为整型，避免 hhea 整型度量打包报错。
- 复合字形先 `deepcopy` + `composite.expand` + `recalcBounds`，再对展开后的轮廓点做仿射变换。
- 逐字 `scale` / `dx` / `dy` 可在 conf 覆盖归一化基准；缺省即走阶段一归一化数值。

## 面清单

### 混合面（主产物）

| 序号 | 家族名 | 基底来源 | Donor 来源 | 说明 |
| --- | --- | --- | --- | --- |
| 0 | `FulinArplKai SC-CN` | `ukai.ttc` 面 0（CN） | `TW-Kai.ttf` | 简体中文场景 |
| 1 | `FulinArplKai TC-HK` | `ukai.ttc` 面 1（HK） | `TW-Kai.ttf` | 香港字形规范 |
| 2 | `FulinArplKai TC-TW` | `ukai.ttc` 面 2（TW） | `TW-Kai.ttf` | 台湾字形规范 |

面顺序固定为 SC-CN、TC-HK、TC-TW；第 0 面决定老应用打开文件时看到什么。

### 可选扩展面（Ext 独立面）

除三个混合面外，可把 Ext-B 与 Ext-G 合并为一个独立 `Ext` 面追加到 TTC 末尾；`--no-ext` 跳过该面（只出三个混合面）。`TW-Kai-Plus`（PUA-B）当前未接入构建。

| 家族名 | 来源 | 字形数 | cmap | 平面 |
| --- | --- | --- | --- | --- |
| `TW-Kai-Ext-B` | `TW-Kai-Ext-B.ttf` | 49,153 | 49,152 | 2 |
| `TW-Kai-Ext-G` | `TW-Kai-Ext-G.ttf` | 2,120 | 2,117 | 3 |
| `TW-Kai-Plus` | `TW-Kai-Plus.ttf` | 21,621 | 21,618 | 15（PUA-B，未接入） |

扩展平面 donor 暂不入 BMP 混合池；Ext 面覆盖扩展平面与私用区，正常文本几乎用不到，需要时再开。

### 单面上限

TrueType 的 `maxp.numGlyphs` 是 `uint16`，单面硬上限 65,535 字形。本项目所有面都应远低于该值；扩展面若与 BMP 合池必须先核算总数，溢出即损坏字体，只能分面放置。

## 取字规则与配置

### 取字规则

- **补充（infill）**：基底 UKai cmap 未收录、TW-Kai 已有的码位，由 donor 取字补入池内，入池前按「对齐口径」归一化到 UKai 字面框。
- **替换（replace）**：conf 显式列举的码位，基底不用 UKai 轮廓，改取 TW-Kai 轮廓；候选码位须同时存在于两侧，入池前同样走归一化与校准。
- **基底调校（base tune）**：池内 UKai 基底字可复制一份调校副本，按逐字 `scale` / `dx` / `dy` 缩放平移，不引入 donor 轮廓。
- 替换与补充清单以 conf 为准；不做跨源自动互补，不自动改未列出码位的轮廓。

### 配置与代码解耦

默认模型：**未列入 conf 的码位一律走 UKai 兜底**（取本面 UKai 地区面的对应轮廓），conf 只承载需要特殊调整的字。TW-Kai 只有一个面，donor 配置三面共用一份，放在 `src/FulinArplKai/` 下：

```
donor.conf
```

格式极简：`#` 开头为注释，其余每行一个字符或 `U+XXXX`。行首角色前缀：

- `base`：基底调校行，源为池内 UKai 兜底字形，逐字 `scale=` / `dx=` / `dy=` 缩放平移，不换来源。
- `TWK`：donor 替换/补充行，源为 TW-Kai（单一来源，三面共用），追加轮廓到池内；参数缺省走归一化基准，可逐字覆盖 `scale=` / `dx=` / `dy=`。

两类行都可带逐字参数：`scale=` 等比系数（乘到归一化比例上，缺省 1.0）、`dx=` 水平平移、`dy=` 纵向平移（字体坐标 y 向上，缺省 0）。加一个字只需改 conf，不动代码。

### 产物结构

一个 glyf 池 + 三张 cmap，打成一个 TTC：

- 池 = UKai 第 0 面全量轮廓（顺序原样保留，加基底后缀 `.ukai`）+ donor 追加的补充/替换字形（追加在末尾，GID 接续）+ 基底调校副本；各面地区差异只在 cmap 层按对应 UKai 面选择。
- 三面共用这份池，只差 `cmap` 与 `name`，体积只比单面 UKai 多出追加字形的轮廓。
- 去重按轮廓指纹（`glyph.compile` 的 SHA-1）：同一 donor 轮廓被三面重复取用时只保留一份；指纹相同但逐字参数不同时告警并沿用首份。

### 池与面的实测事实

- UKai 四面共用同一份 `glyf`，基底地区选择在 cmap 层完成；三面分别按对应 UKai 面的 cmap 选基底字形，地区差异由 UKai 自身变体名（`.C` / `.JKH` / `.TV`）承载。
- donor 取自 TW-Kai 单一份轮廓，三面共享追加副本。

### 圆圈数字

①–⑳（U+2460–U+2473）走 UKai 兜底，二十个字形的墨迹框完全一致：990×990，中心 (512, 373)，即 xMin 17 / yMin −122 / xMax 1007 / yMax 868。

UKai 没有对应的另外三组，由 TW-Kai 补充：⓫–⓴（U+24EB–U+24F4）、⓵–⓾（U+24F5–U+24FE）、⓿（U+24FF）。这三组在 TW-Kai 里的外圈明显小一圈，分两组尺寸：

| 分组 | 源框 | 中心 | 平均直径 | scale | dx | dy | 落点框 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ⓫–⓴、⓿ | 701×702 | (511.5, 309) | 701.5 | 1.411262 | −209.860 | −63.078 | 17 / −122 / 1007 / 868 |
| ⓵–⓾ | 768×769 | (512, 310.5) | 768.5 | 1.288224 | −147.571 | −27.044 | 17 / −122 / 1007 / 868 |

取值方式：`scale = 990 / 平均直径`，`dx` / `dy` = 参考中心 − 缩放后中心，即把外圈直径与中心同时对齐到 ①–⑳。参数逐行写在 `donor.conf` 的 `TWK` 行里，走与其它 donor 字相同的入池路径。

落盘实测：三个混合面各有 21 个字形，墨迹框全部为 17 / −122 / 1007 / 868，与 ①–⑳ 同框；字宽保持 1024。缩放同步放大了笔画粗细，外圈尺寸与 UKai 一致而笔形沿用 TW-Kai。

## 构建流水线

`src/FulinArplKai/build.py` 只做「解包—装载—建池—写容器—校验」，不引入 fontmake、不做 UFO 往返、不调用 `FontCompiler` 的抽取/合并。

### 池构建链

| 阶段 | 动作 | 产物 |
| --- | --- | --- |
| 准备 | `fetch_assets.py` 从 `Fonts_Kai.zip` 解出 TW-Kai 与扩展字体、从 `fonts-arphic-ukai.zip` 解出 `ukai.ttc`，落到 `tmp/cns11643/extract/` | 输入就位 |
| 读配置 | 读共用 `donor.conf`，得到补充/替换码位与逐字参数；未列出码位走 UKai 兜底 | 一份配置对象，三面共用 |
| 基底进池 | UKai 第 0 面整体加基底后缀，同步 `glyf` / `hmtx` / `vmtx` / `cmap` / `post`；基底轮廓不改坐标 | 基底字体 |
| Donor 入池 | 按配置从 `TW-Kai.ttf` 取字形，追加 donor 后缀 `.twk`；变换前先 `deepcopy` + `composite.expand`，按「对齐口径」做归一化与二次校准（scale / dx / dy），同步轮廓坐标、bbox 与 `hmtx` LSB 取整 | 追加 donor 字形 |
| 基底调校 | `base` 角色码位以池内基底字形为源，原地变换；参数不同时另开 `.ukai-tune` 调校副本，叠逐字 `scale` / `dx` / `dy`（无全局变换） | 调校副本 |
| 去重 | 按轮廓指纹跨面复用池内副本；同指纹不同参数告警 | 去重后的池 |
| 溢出检测与外框对齐 | 以 UKai `hhea.ascent=997` / `descent=−133` 为裁剪框，检查追加字形是否 `yMin < descent` 或 `yMax > ascent`；**有溢出** → `logger.warning` 只报告、不改任何表，等用户决定；**无溢出** → `_align_metrics()` 把 UKai 的 `hhea` / `vhea` / `OS/2` / `head` 度量复制到 pool | 安全则 pool 外框与 UKai 一致 |
| 建面 | 逐面读池，以该面 UKai 基底 cmap（`base_map`）为兜底映射，叠加 donor/调校 override 后**重建** cmap（仅 fmt4/fmt12）、写 `name` | 面对象 |
| 写容器 | `TTCollection(faces).save(out, shareTables=True)`，先写 `.ttc.tmp` 再 `os.replace` | `FulinArplKai.ttc` |
| 校验 | 面名、子表格式、补充/替换码位指向、未覆盖码位零变化、外框度量与 UKai 一致 | `work/verify-report.json` |

### 外框统一的设计决策

- **基准**：始终以 UKai 的 `hhea` / `OS/2` / `vhea` 为最终外框（基底来自 UKai，donor 追加字形落入同一裁剪框）。
- **变换在 glyf 层做**，不碰度量表本身——pool 的 `hhea` 直接继承 UKai 的 ascent/descent，排版引擎渲染 donor 字时按 UKai 行高框定位，变换后的轮廓点只要落在 `[descent, ascent]` 内就不会被裁。
- **溢出安全策略**：先检测、再决定。检测到溢出时只 `logger.warning`，打印最严重的前 20 个字形名与超出量，不做任何 glyf/度量/变换参数的自动调整，留给用户改 conf 换字、重新推导变换参数、或接受溢出扩大外框。
- **楷体单字偏差可接受**：楷体作为仿手写体，每个字轮廓本就不一样；对齐口径压掉的是均值尺度与字身中位偏差，不要求每个字完全重合。

### post 表改名必须清旧状态

fontTools 4.69.1 的 `encode_format_2_0` 会忽略 decode 时存的 `glyphNameIndex` / `names`，从 `ttFont.getGlyphOrder()` 重新构建。如果只改了 glyphOrder 和 glyf 没清 post 的旧状态，新旧名称叠加会导致 index 溢出 unsigned short。必须在 rename 末尾清 `post.extraNames = []`、`post.mapping = {}`、`post.glyphNameIndex = None`、`post.names = None`，设 `post.formatType = 2.0`，让 compile 时从零重建。

### 实现要点

- **读源 ttc 用 `fontNumber`**：`TTFont("ukai.ttc", fontNumber=n)` 逐面读，不要用 `TTCollection` 整体改成列表再写，避免顺序错乱。
- **必须开 `shareTables=True`**：否则四个 UKai 面写出 67.3 MB 而不是 17.2 MB（实测）。
- **cmap 是重建而非裁剪**：混合面要改指向，保留的子表只写格式 4/12；不重建映射表、不迁移被丢弃子表的内容。
- **不改 `head.modified`**：原样保留上游时间戳，产物才可复现。
- **文件名而非家族名承载产品身份**：`FulinArplKai.ttc`；发行说明里必须给出面到地区规范的对照表。

命令行（`src/FulinArplKai/build.py`）：

```
python src/FulinArplKai/build.py [选项]
```

| 参数 | 作用 | 默认 |
| --- | --- | --- |
| `--faces` | 参与构建的面，逗号分隔 | `SC-CN,TC-HK,TC-TW` |
| `--conf-dir` | `donor.conf` 所在目录 | `src/FulinArplKai/` |
| `--output-dir` | 成品 TTC 输出目录 | `tmp/arplkai/dist` |
| `--work-dir` | 池 TTF / 校验报告目录 | `<output-dir>/work` |
| `--no-ext` | 跳过 Ext 独立面（只出三个混合面） | 关闭，默认含 Ext 面 |
| `--tw-kai` | donor 源 `TW-Kai.ttf` | `tmp/cns11643/extract/TW-Kai.ttf` |
| `--ukai` | 基底源 `ukai.ttc` | `tmp/cns11643/extract/ukai.ttc` |
| `--ext-b` / `--ext-g` | Ext 独立面源 | `tmp/cns11643/extract/` 下对应 TTF |
| `--log-file` | 日志落盘路径 | 仅控制台输出 |
| `-v` / `--verbose` | DEBUG 级别日志 | 关闭 |

产物：`<output-dir>/FulinArplKai.ttc`；`<work-dir>/FulinArplKai-pool.ttf`；`<work-dir>/verify-report.json`。

## 工具链复用

计算底座与诊断工具复用 `tmp/arplkai/tune/` 既有脚本，不重写几何计算：

| 模块 | 职责 |
| --- | --- |
| `normalize.py` | 唯一计算模块：归一化 `normalize()`、相对带宽 `apply_limits()`、85%/15% 拍板 `choose_fit()`、残差 `transform_residuals()` / `Residuals` |
| `glyph_outline.py` | 读 glyf 极值/中心/字宽；复合字形 expand + recalcBounds；`normalized()` 归到 1024；不直接读 glyf 原始 yMax/yMin |
| `bitmap_match.py` | 墨掩码渲染、原点锚点、墨迹居中；XOR 仅作诊断排序参考，不定值 |
| `review_sheet.py` | 三行制参考 / 变换 / 叠加叠图 |
| `claim_table.py` | 锁与看板同步；表与锁不一致以锁为准 |
| `check_caps.py` / `audit_scale.py` | 超限与尺度审计门禁 |
| `fine_fit.py` / `fit_at_scale.py` / `refit_bbox_base.py` / `compare_scales.py` | 二次校准候选与对照评估 |
| `promote_conf.py` / `eval_conf.py` / `make_proposal.py` | 提案定值、conf 合流与评估 |
| `region_chars.py` / `run_match.py` / `run_match_split.py` / `rebuild_debug.py` | 分区取字、批量匹配与重建调试 |

## 面内表处理口径

| 表 | 处理 |
| --- | --- |
| `glyf` / `loca` / `hmtx` / `vmtx` | 基底原样；donor 与调校副本按对齐口径变换后写入 |
| `cmap` | 混合面重建（仅 fmt4/fmt12）；补充/替换码位指向池内对应字形 |
| `head`（`unitsPerEm`、包围盒）/ `hhea` / `OS/2` / `vhea` | 外框与行高继承基底 UKai；裁剪范围随池内 ink 覆盖 |
| `GSUB` / `GPOS` / `GDEF` / `VORG` | 基底保留；donor 不并入其排版特性表 |
| `post` | format 2.0；改名后清旧状态，由 compile 从零重建 |
| `cvt ` / `fpgm` / `prep` / `gasp` / `FFTM` | 基底原样 |
| `name` | 见「命名的两条路线」 |

### cmap 子表口径

**支持范围只有两种格式：格式 4（`cmap_format_4`）与格式 12（`cmap_format_12`）。其余格式——格式 0、格式 6、格式 14，以及任何平台专用的兜底子表——一律放弃支持，构建时直接丢弃，不保留、不转写、不做兼容。**

理由：

- 格式 4 表示 BMP（≤ U+FFFF），格式 12 表示全码位，两者的并集已覆盖本产物的全部码位。其余格式不提供任何独有内容。
- 格式 6（Mac Roman）与格式 0（平台专用字节编码）在内容上是格式 4 的极小子集；留着它们不会增加覆盖面，却会让「某个引擎挑了哪张表」变成不可预测的行为。
- 格式 14 是变体序列表；条目数为 0 的空格式 14 纯属噪声，没有任何作用。

口径细则：

1. **只裁剪，不新增**。基底没有格式 12 就保持没有；不为了「各面结构统一」去合成一张格式 12。
2. **不补齐、不转写**。被丢弃的子表内容不迁移到保留的子表里。
3. **映射内容**：保留的子表逐条原样；重建的子表只写本面配置规定的码位指向。
4. **构建后断言**：每面 `cmap` 子表格式集合 ⊆ {4, 12}，且至少一张格式 4；违反即失败。
5. **发行说明写明**：本字体不支持 Mac Roman（格式 6）与平台专用字节编码（格式 0），旧 Mac 软件请改用支持格式 4 的排版程序。

## 命名的两条路线

同一份 TTC 要装多个面，家族名怎么定有两种做法，两者在许可上差别很大。

### 路线 A：保留上游家族名（默认）

面名沿用 UKai / TW-Kai 上游名，`name` 表一个字不改。

- **优点**：权利边界清晰；不触发 ARPL 的修改条款。
- **代价**：文件里家族名不统一，产品名 `FulinArplKai` 只体现在文件名与发行说明上。

### 路线 B：统一改名为 FulinArplKai 系列（设计备选，代码未实现该开关）

面名改为 `FulinArplKai CN` / `HK` / `TW` 等，PostScript 名 `FulinArplKai-CN` 等。

- **优点**：各面在字体选择器里成组出现，产品识别度好。
- **代价**：ARPL 明文把「更改字体名」列为修改方式，一旦改名，整包就被认定为衍生作品，必须整体按 ARPL 分发、逐文件留改动声明、把修改成果整体公开（见许可部分的条件清单）。

默认取路线 A。若日后要改成 B，改动只涉及 `name` 表重写，许可义务已在许可部分列全，不需要重新论证。

## 验收与门禁不变量

| 编号 | 不变量 |
| --- | --- |
| 面数 | 混合面 3（SC-CN / TC-HK / TC-TW）；未加 `--no-ext` 时 Ext 独立面排在 TTC 末尾 |
| 码位 | 每面 `getBestCmap()` 与配置一致：补充码位指向 donor 副本，替换码位指向 donor 副本，其余码位指向基底；未覆盖码位零变化 |
| 轮廓 | 抽样 200 字（覆盖 URO、Ext-A、西文、符号）坐标、端点数、`hmtx` 字宽与源一致；donor 字落在归一化基准 + ±15% 带宽内 |
| 度量 | 每面 `unitsPerEm`、`hhea` 五项、`OS/2` typo/win 度量与基底 UKai 一致 |
| 表 | 表集合与基底一致；donor 不并入其 GSUB/GPOS/GDEF/VORG |
| 子表格式 | 每面 `cmap` 子表格式 ∈ {4, 12}，且至少一张格式 4；无格式 0/6/14 |
| 共享 | 基底 UKai 轮廓在 TTC 中共享一份 |
| 上限 | 所有面 `numGlyphs ≤ 65535` |
| 存在性 | 第 0 面为 `FulinArplKai SC-CN`（路线 B）或对应基底面（路线 A） |
| 许可 | 随包 `ARPHIC_PUBLIC_LICENSE_1999.TXT` 与 OGDL 归属声明存在 |
| 可复现 | 同输入两次构建，`ttc` 逐字节一致 |
| 体积 | `ttc` ≤ 基底源文件体积 × 1.05 + 追加 donor 轮廓实测体积 |

验收由 `build.py` 内的 `verify()` 读回 TTC 逐面断言，结果写入 `work/verify-report.json`；许可项在 CI 步骤里比对；体积项防止 `shareTables` 被误关。

## 体积预算

按源文件实测体积直接相加（UKai 四面共享后计一份）：

| 组成 | 体积 |
| --- | --- |
| UKai 四面（共享轮廓，基底） | 17.2 MB |
| TW-Kai（donor，按实际入池字形计） | 36.7 MB（全量上限，补充/替换入池后按池内轮廓核减） |
| 加 Ext-B | +46.0 MB（Ext 独立面） |
| 加 Ext-G | +2.1 MB（Ext 独立面） |
| 加 Plus | +23.0 MB（暂未接入，不计入默认预算） |

内存：`TTCollection.save` 会把每个面的表编译一遍，峰值预计 0.8–1.5 GB，GitHub runner 与开发机都可承受。Release 资产只有一个 zip；`glyf` 压缩率约 50%，最终体积以首次构建实测为准。

## 风险与待决

| 项 | 说明 | 处置 |
| --- | --- | --- |
| 只认第 0 面的老客户端 | 部分旧应用、某些嵌入式排版引擎只取 TTC 第一个面，看不到其余选择 | 第 0 面固定为 SC-CN，并在发行说明里明确「多面需客户端支持 TTC 选面」 |
| 去掉格式 6 后旧 Mac 软件掉字 | 只保留格式 4/12，Mac Roman 路径不再可用 | 已在发行说明写明不支持 Mac Roman；受影响的都是 BMP 内字符，改走格式 4 即可正常显示 |
| Donor 轮廓溢出 | TW-Kai 轮廓变换后若超出 UKai 的 `hhea.ascent` 或 `descent`，donor 字会被裁掉 | 落盘前先跑溢出检测；有溢出只告警不改表，等用户决定 |
| 行高不一致 | 混合面内 donor 已归一到 UKai 外框；不同面之间换面会改变行距 | 同一文稿固定一面，不跨面混排 |
| 家族名不统一（路线 A） | 选择器里出现两种上游命名 | 接受；需要统一时切路线 B，但会转入衍生作品义务 |
| 扩展面覆盖范围 | 平面 2/3 由 Ext 独立面承载（`--no-ext` 可关闭）；平面 15（Plus）暂未接入 | 在发行说明注明各面覆盖范围；需要 Plus 时再接线 |
| 上游 tag 固定 | links 指向具体 tag，CNS 数据更新需人工改 tag | 改 links 即触发重建，不做构建期自动追新 |

**待决清单**：

- 三面各自的 cmap 覆盖范围是否分化：目前三面码位集合相同，若将来 SC-CN 只收简体、TC-* 只收繁体，需要引入码位区间或字典，属于 conf 的扩展。
- UKai TW MBE 入池：已拍板纳入（第 3 面可用作基底/参考）；当前 `FACE_UKAI_INDEX` 只接 CN/HK/TW，TWMBE 接线待补。
- 扩展平面 donor：暂不入 BMP 混合池；Ext-B / Ext-G 走独立 Ext 面，TW-Kai-Plus（平面 15）当前未接入构建。
- 输出时是否裁剪池：池以 UKai 全量为基底，未被 cmap 引用的字形是否在写出前删除并重排 GID；裁体积但失去与上游逐字形对照，不裁则背着完整轮廓。当前按「不裁」落地，等体积预算紧张时再议。
- donor 替换清单的判据：补充按 UKai 缺字自动生成候选，替换由配置逐字列举；两类清单的复核流程待定稿。

## CI

按 `.github` 既有约定新增 `.github/workflows/fulin-arplkai.yml`。

- **触发路径**：`src/FulinArplKai/**`、`.github/workflows/fulin-arplkai.yml`、`external/CJKUnifontsArphic/**`。PR 只构建，`main` push 与 `workflow_dispatch` 才发版。
- **运行环境**：`actions/setup-python`（Python 3.12）+ `fonttools==4.69.1`；只读现成 sfnt，不接 fontmake/glyphsLib，也不跑 `verify_patches()`。
- **UKai 资产**：`external/CJKUnifontsArphic/` 不是 submodule（`checkout` 设 `submodules: false`），`fonts-arphic-ukai.zip` 随仓库提交，CI 先断言其存在再解压。
- **下载**：`fetch_assets.py` 取 TW-Kai 与扩展字体到 `tmp/cns11643/extract/`（见「CI 下载」）。
- **构建**：`python src/FulinArplKai/build.py --faces SC-CN,TC-HK,TC-TW --output-dir dist`（中间产物落 `dist/work/`）。
- **门禁**：`build.py` 内 `verify()` 读回 TTC 逐面断言并写 `verify-report.json`，失败即退出；许可项在后续步骤比对。
- **打包**：`FulinArplKai.ttc.zip`，只含 ttc；`dist/licenses/` 只进 artifact，不进 Release。
- **发版**：tag `fulinarplkai-YYYYMMDDThhmmssZ`，标题 `FulinArplKai YYYY-MM-DDThh:mm:ssZ`，时间戳在第一步生成、全程复用；`cancel-in-progress: false`。
- **不新增整体构建 workflow**，遵守「一个字体一个 workflow」。

## 许可分析

许可部分回答三个问题：能不能把这些字体的面装进同一个文件分发；装在一起之后每一面适用什么许可；对外分发必须做哪些声明。

### 本项目的发布方案

**本项目将以 ARPHIC PUBLIC LICENSE 1999 发布本款字体**。整个 TTC（含全部面，不论是 ARPL 来源还是 OGDL 来源）对外只有一份许可声明，即 ARPL 1999。

**许可范围仅限于 FulinArplKai 这一个字体包**，不涉及 `font-fulin` 仓库中的其他字体。`FulinSemiFang`、`FulinScriptKai` 等各自独立分发，沿用各自的许可与发布方式，不受本包的影响；本包也不反过来受它们的许可约束。仓库是代码与资产的集合，许可按产物的发布单元划分，不按 Git 仓库划分。

这个决定落在三处，逐条对应上面的条款：

- **为什么可以统一到 ARPL**：ARPL 的聚合条款使装入 TTC 的 OGDL 面不被「传染」；OGDL 明确授予再许可权（可将被授予的著作权再许可他人），因此把 OGDL 面并入 ARPL 发布在授权链上成立，不构成越权再许可。
- **ARPL 面怎么做**：因裁剪 `cmap` 子表与基底改名已属修改，按修改条款执行——在每个被修改的面中显著声明改动内容与日期，修改成果整体以 ARPL 1999 向第三方自由提供，随包不改动地保留 `ARPHIC_PUBLIC_LICENSE_1999.TXT` 原文。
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

| | 合并（把 donor 字形写入基底字形表） | 聚合（把各字体作为独立面装入 TTC） |
| --- | --- | --- |
| 是否构成 ARPL 的修改 | 是，「在字形表中增加字符」是明文列举的衍生方式 | 否，面内各表独立，TTC 只是容器 |
| 产物定性 | ARPL 定义下的衍生「Font」，整体受 ARPL 约束 | 多个独立作品的集合，逐面保留各自许可 |
| 义务 | 修改留痕 + 整体以 ARPL 公开 + 保留许可文件 | 保留许可文件 + OGDL 署名 |
| 可分离性 | 不适用（合并发生在同一字形表内） | 天然可分（BMP 与平面的边界即面边界） |

混合面把 donor 轮廓追加进同一池并按配置改指向，属于对 ARPL 基底的修改与再分发；按发布方案，整包以 ARPL 1999 公开，NOTICE 逐字形说明哪些码位来自 TW-Kai（OGDL）。TTC 是容器，面之间不做跨源轮廓引用。

需要说明的边界：TTC 毕竟是一个文件，与「一张光盘」不同。若日后需要进一步加固论证，可在发行时同时提供一个分面 zip（每面一个 ttf），使「聚合」不依赖对 TTC 的解释。作为备选，不影响默认方案。

还有一处必须点明的例外：**裁剪 `cmap` 子表（只留格式 4 与格式 12）属于对字体文件的修改**，不在「原样复制」范围内。后果分两侧：

- ARPL 面：落入修改条款，需在文件中声明「删除了 Mac Roman 格式 6 子表」及删除时间，并把修改成果整体以 ARPL 公开放置。由于不涉及轮廓来源替换之外的表结构变更，义务量很小。
- TW-Kai 面：OGDL 允许修改，义务仍是署名与人格权尊重，不因删表而加重。

因此准确的表述是：**池内轮廓按配置追加与替换，仅 `cmap` 的工具性子表被裁剪**；修改范围在 NOTICE 中逐项写明。

### 分发条件

整包以 ARPL 1999 对外发布，范围仅限 FulinArplKai 这一发布单元，据此对外分发必须做到：

1. **保留 ARPL 原文**：随包提供未改动的 `ARPHIC_PUBLIC_LICENSE_1999.TXT`，内容与 `external/CJKUnifontsArphic/LICENSE.TXT` 一致。
2. **OGDL 归属声明**：按 Exhibit 格式写明数据提供机关、年份、数据集全名与版本号、依 OGDL 提供的说明，以及 `https://data.gov.tw/license`。donor 面对应的 `name` 表 ID 0/13/14 也要承载该信息（元数据，不动字形）。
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
| 删 `cmap` 子表属修改 | 只留格式 4/12 已构成对每面的修改，ARPL 面因此触发修改条款的公开与改动声明义务 | NOTICE 逐面写明删除了哪些格式的子表及构建日期；修改范围在 NOTICE 逐项列出 |
| 准据法差异 | ARPL 未约定准据法，OGDL 适用台湾法 | 风险低；整包以 ARPL 发布，OGDL 只作为来源与署名出现在 NOTICE 中 |
| 统一为 ARPL 单许可的接受度 | 以 ARPL 发布含 OGDL 字形的产物，下游可能理解为「CNS 字形也只能按 ARPL 使用」 | NOTICE 中写明来源与原始许可，并说明这是本项目选择的发布方式，不改变著作权归属 |
| 未取得法律意见 | 全部为工程侧条款解读 | 对外发版前由法务确认 |
| 未核验商标 | 未检索 Arphic 与数据提供机关的商标注册状态 | 路线 A 不新增商标使用，风险可控；路线 B 需先查 |
