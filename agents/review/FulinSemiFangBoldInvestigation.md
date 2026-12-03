# FulinSemiFang 的「Bold」到底是不是真 Bold（调研报告）

调查日期：2026-12-03
范围：只读调查，未修改任何源码、子模块或构建产物。重建验证产物写入 `tmp/`（已被 `.gitignore` 忽略）。

## 结论摘要

**除韩文以外，FulinSemiFang-Bold 是「假 Bold」：中文、西文、假名、数字的轮廓与 Regular 逐点完全相同，只是在 `name` 表里被改名为 Bold、`usWeightClass` 写成 700、`macStyle` 置了 bold 位。真正加粗的只有韩文（来自 Gowun-Batang Bold）。**

逐条回答本次提出的四个问题：

| 问题 | 结论 |
|---|---|
| 我们的 Bold 真的有 bold 吗？ | 没有。汉字 11,009/11,009、西文 52/52、假名 181/181 与 Regular 的轮廓逐点一致；只有 11,172 个韩文音节不同。 |
| zhuque 上游支持 bold 吗？ | 不支持。上游只有 1 个 Regular master，`fontinfo.plist` 中没有任何 `instances`、没有斜体；调查问卷里 19% 用户希望加粗，但上游至今未发布 Bold。 |
| 我们的 bold 是怎么做的？ | 用同一份 Zhuque Regular 基底，两次 `append_ttf`：Regular 追加 Gowun Regular 韩文，Bold 追加 Gowun Bold 韩文；两次都只改 `name`/`macStyle`/`usWeightClass`，不对中文与西文做任何描边、偏移或插值。 |
| 是不是虚假的 bold？ | 是。对中文与西文而言是纯粹的「改名 Bold」，属于典型的假粗体；唯一的真实粗细差异在韩文。 |

补充：Bold 目前不进 Release（`.github/workflows/fulin-semifang.yml` 只打包 `FulinSemiFang-Regular.ttf`），所以普通用户拿不到它；它只存在于构建 artifact 与本地 `build/` 目录。

## 调查方法

1. 读上游源：`external/zhuque/src/ZhuqueFangsong.glyphspackage/fontinfo.plist`（master/instance 定义）、zhuque 问卷与 README。
2. 读构建代码：`src/FulinSemiFang/build.py`、`src/FontCompiler/merge.py`、`.github/workflows/fulin-semifang.yml`。
3. 逐字形实测：对 `build/` 中现有产物（2026-12-03 10:09 生成），按 Unicode 区块比对 Regular 与 Bold 的轮廓签名（简单字形取 contours/endPts/flags/coordinates，复合字形取组件与变换）。
4. 因为现有产物早于当天 Simonetta 数字改动（`build.py` 14:29 修改、相关提交 17:40），另用当前源码 + 现有基底重建一份到 `tmp/build_current/`（`--base build/work/FulinSemiFang/inputs/ZhuqueFangsong.ttf`，耗时 120 s）复测，避免拿旧产物当现状。
5. 韩文来源核对：把 Bold/Regular 的韩文轮廓分别与 `GowunBatang-Bold-hangul.ttf`、`GowunBatang-Regular-hangul.ttf` 比对。
6. 元数据核查：`name` 1/2/4/6/16/17、`OS/2.usWeightClass`、`OS/2.fsSelection`、`OS/2.panose.bWeight`、`head.macStyle`、`head.fontRevision`、`GSUB` 特性标签。

复跑脚本（均在 `tmp/`，只读分析）：
`tmp/investigate_bold.py`、`tmp/investigate_bold2.py`、`tmp/investigate_bold3.py`、`tmp/investigate_bold_current.py`、`tmp/han_vs_base.py`、`tmp/meta_check.py`。

## 证据一：zhuque 上游只有 Regular，没有 Bold

- `fontinfo.plist` 的 `fontMaster` 段只有一项：`id = m01; name = Regular`（第 1979–2053 行附近），`unitsPerEm = 1000`。
- 全文检索 `instances =` 命中 0 次，即没有任何导出实例定义；因此不存在 Bold、Light 等插值实例，也不存在 `italicAngle`/`linkStyle` 之类的斜体声明。
- 上游 README/问卷：第 12 题「如何改进朱雀仿宋的粗细」中 41.67% 选择「维持现状」、15.28% 选「加粗 1 档」、4.17% 选「加粗 2 档」——加粗是社区诉求，但上游没有任何已发布的 Bold 字形可供取用。

结论：**不存在可以从 zhuque 直接拿来的 Bold 字形。** 若要做中文粗体，只能自行合成（描边/偏移/可变插值）或等上游出 Bold。

## 证据二：代码里 Bold 是怎么「做」的

`src/FulinSemiFang/build.py`：

- 基底只编译一次：`compile_zhuque_base()` 产出 `build/work/FulinSemiFang/inputs/ZhuqueFangsong.ttf`（Zhuque Regular）；随后 **Regular 与 Bold 共用这同一个 `base_path`**（`main()` 中 `for style, donor_path in (("Regular", args.regular), ("Bold", args.bold))`，第 416 行）。
- 两个样式的差别只有两处：
  1. donor 用哪一份 Gowun：Regular → `GowunBatang-Regular.ttf`，Bold → `GowunBatang-Bold.ttf`；且 donor 只抽取 **Hangul 码位**（`_collect_hangul_codepoints` 按五个 Hangul 区间过滤，第 182–188 行），西文/标点/符号一概不取。
  2. `set_metadata()`（第 231–256 行）改 `name`、`head.macStyle`（Bold 置 `0x01`）、`OS/2.usWeightClass`（700）。
- 数字：`digit_source = simonetta_ttf if style == "Regular" else None`，日志明确写「Bold 暂不替换数字：Simonetta 没有与 700 匹配的数字来源」（第 421–423 行）。即 **Bold 的数字退回 Alegreya 旧数字**，与 Regular 的 Simonetta 数字不同。
- 没有任何描边/偏移/加粗代码：`append_ttf`（`src/FontCompiler/merge.py`）对基底只做「追加字形 + 更新 hmtx/vmtx/cmap/post/maxp/head 边界」，不触碰已有字形轮廓；中文与西文全部是基底原样。

结论：Bold 的实现 = **同一份 Regular 轮廓 + 换一套韩文 + 改元数据**，没有对中文/西文做任何加粗处理。

## 证据三：逐字形实测（当前源码重建）

重建产物：`tmp/build_current/FulinSemiFang-Regular.ttf`（17,513,376 B）、`tmp/build_current/FulinSemiFang-Bold.ttf`（17,262,692 B），两者 `maxp.numGlyphs` 都是 **25,072**（字形数量完全相同，说明没有为粗体新增任何字形）。

| 字符类别 | 比对码位数 | 轮廓相同 | 轮廓不同 | 说明 |
|---|---|---|---|---|
| 拉丁大写 A–Z | 26 | 26 | 0 | 与 Regular 完全一致 |
| 拉丁小写 a–z | 26 | 26 | 0 | 与 Regular 完全一致 |
| 阿拉伯数字 0–9 | 10 | 0 | 10 | Regular 是 Simonetta（上缘 646–695），Bold 是 Alegreya（上缘 590–631） |
| 汉字 U+4E00–9FFF | 11,009 | 11,009 | 0 | 与 Regular 逐点一致 |
| 日文假名 | 181 | 181 | 0 | 与 Regular 逐点一致 |
| 韩文音节 U+AC00–D7A3 | 11,172 | 0 | 11,172 | 与 Regular 不同（Gowun Bold） |

全局：同名 25,072 个字形中，轮廓相同 **13,797**，不同 **11,275**（其中韩文音节 11,172，其余 103 个为韩文 Jamo/组件类字形）。

汉字与 zhuque 基底的核对（`tmp/han_vs_base.py`）：

- Regular 汉字 vs Zhuque 基底：11,009 个码位，轮廓一致 **11,009**。
- Bold 汉字 vs Zhuque 基底：11,009 个码位，轮廓一致 **11,009**。

即 Bold 的汉字不是「近似 Regular」，而是与基底逐点完全相同。字宽也一致（汉字全部 1000）。

典型单字（Regular / Bold 的 bbox 完全相同）：

| 字 | Regular bbox | Bold bbox |
|---|---|---|
| 中 U+4E2D | (150,−121,879,817) | (150,−121,879,817) |
| 一 U+4E00 | (78,313,907,435) | (78,313,907,435) |
| 永 U+6C38 | (34,−132,964,791) | (34,−132,964,791) |
| H U+0048 | (58,−12,697,646) | (58,−12,697,646) |
| A U+0041 | (−15,−10,594,649) | (−15,−10,594,649) |

数字对照（同为 U+0030–U+0039）：

| 码位 | Regular 上缘 / 宽 | Bold 上缘 / 宽 | Simonetta 换算目标 |
|---|---|---|---|
| 0 | 659 / 537 | 598 / 533 | 659 / 537 |
| 1 | 659 / 314 | 598 / 354 | 659 / 314 |
| 5 | 695 / 441 | 631 / 420 | 695 / 441 |
| 7 | 646 / 410 | 590 / 420 | 646 / 410 |

Bold 的数字不是「更粗」，而是换回了字体更矮的 Alegreya 旧数字；把它与 Regular 混排会出现基线/上缘跳动。

## 证据四：只有韩文是真 Bold，且来源可证

- Bold 韩文 ← `GowunBatang-Bold-hangul.ttf`：抽 200 个韩文音节，轮廓一致 200/200。
- Bold 韩文 ← `GowunBatang-Regular-hangul.ttf`：一致 0/200（排除误取）。
- Regular 韩文 ← Gowun Regular：200/200；Regular 韩文 ← Gowun Bold：0/200。
- Gowun 自身 Regular vs Bold：抽 200 个音节，轮廓 200/200 不同、字宽 87/200 不同——「가」Regular bbox (33,−22,895,855) adv 910，Bold bbox (34,−30,910,870) adv 920。

所以 Bold 的唯一真实粗细变化来自 Gowun-Batang Bold 的韩文；笔画确实更粗、字面稍大。

## 证据五：元数据也不自洽

| 字段 | Regular | Bold | 说明 |
|---|---|---|---|
| `name` ID 2 / 4 / 6 | Regular / FulinSemiFang Regular / FulinSemiFang-Regular | Bold / FulinSemiFang Bold / FulinSemiFang-Bold | 只有名字变了 |
| `OS/2.usWeightClass` | 400 | 700 | 声明 700 |
| `head.macStyle` | 0 | 1 | 置了 bold 位 |
| `OS/2.fsSelection` | 0x0040（REGULAR 位） | **0x0040（REGULAR 位仍然置位）** | Bold 未置 `0x20`（BOLD 位），也未清掉 REGULAR 位——自相矛盾 |
| `OS/2.panose.bWeight` | 5 | **5** | 未改，仍是 Regular 的粗细等级 |
| `head.fontRevision` | 0.001007080078125 | 0.001007080078125 | 与 Regular 共用版本号 |
| `hhea` ascent/descent | 1050 / −150 | 1050 / −150 | 未按粗体调整 |
| `GSUB` 特性标签 | 26 个，无 `bold` | 26 个，无 `bold` | 无任何粗体相关特性 |

`fsSelection` 保持 REGULAR 位、`panose.bWeight` 未改，会进一步加重「只改了个名字」的判断；不同系统/应用分别按 `name`、`usWeightClass` 或 `fsSelection` 判定字重，行为可能不一致（有的认成 Bold，有的仍显示 Regular 样式）。

## 现状与影响

- **不发布**：CI 只把 `FulinSemiFang-Regular.ttf` 打包进 `FulinSemiFang-Regular.zip` 并发 Release；Bold 仅存在于 workflow artifact 与本地 `build/FulinSemiFang/FulinSemiFang-Bold.ttf`。
- **文档与代码不一致**：`agents/design/FulinSemiFang.md`（141–145 行）明确结论「只做 Regular，不设 Bold」，但 `build.py` 仍会生成 Bold，README 构建命令也传 `--bold`。文档描述的是「设计决策」，代码实际是「顺手产出」。
- 若哪天把 Bold 发出去，会得到一个中文/西文完全不变粗、只有韩文变粗、数字反而更矮的字体：标题层级失效、中韩混排字重断层、与 Regular 数字跳变。这对外部用户是明确的「假粗体」体验。
- 若只是内部占位产物，本身无害，但建议不要让名字带 `Bold` 的文件流入分发渠道。

## 如果要做「真 Bold」，可选的路线（仅建议，本次不实施）

1. **自合成粗体**：对基底所有非韩文字形做轮廓外扩（如 fontTools `FilterPen`/`OffsetPen`、`pathops` 的 offset，或多次平移叠加），笔画加粗、字宽按比例回收。代价：圆角与尖锐处会变形，仿宋细节易失真，需要逐字回归。
2. **可变/插值**：zhuque 上游只有 1 个 master，无插值轴可用；必须先有第二个更粗的 master，等于等上游。
3. **维持现状但去掉 Bold**：既然只有 Regular 是真实字重，最省事且最诚实的做法是把 Bold 产物从构建与文档中移除，避免「有 Bold 文件但不是 Bold」的混淆。
4. **分而治之**：如确需中文粗体，也可考虑给中文单独用一款已有的真粗仿宋/宋体做混排，但这会破坏「朱雀仿宋为主体」的设计前提。

## 后续处置（2026-12-03，代码已修正）

调研结论确认后，已按「既然没有 bold 就不要构建 bold」修正代码，本报告保留为调查时的事实记录：

- `src/FulinSemiFang/build.py`：移除 `--bold` 参数、`DEFAULT_GOWUN_BOLD` 常量与 Bold 循环分支；只构建 `FulinSemiFang-Regular.ttf`，`set_metadata` 固定写 Regular（清 `macStyle` bold 位、`usWeightClass=400`）。
- `README.md`、`agents/action/LocalBuild.md`：构建命令去掉 `--bold`，产物清单只留 Regular。
- `.github/workflows/fulin-semifang.yml`：构建步骤去掉 `--bold`；旧的跨字体整体构建 `build.yml` 已删除（与「每个字体一个 workflow、不复用整体构建」的口径冲突）。
- `agents/design/FulinSemiFang.md`：落地步骤与发版说明同步为「只产出 Regular，不生成 Bold」。
- 历史文档 `agents/review/GlyphsObjectTreeMemory.md` 中「Regular + Bold 比对 PASS」一句保留原样，那是当时构建确实产出两份产物时的验证记录。

## 附：关键代码位置

- `src/FulinSemiFang/build.py:416-434`：Regular/Bold 共用同一 base，仅换 donor 与 metadata。
- `src/FulinSemiFang/build.py:231-256`：`set_metadata()` 只改 name/macStyle/usWeightClass。
- `src/FulinSemiFang/build.py:421-423`：Bold 不替换数字。
- `src/FontCompiler/merge.py:83-180`：`append_ttf` 只追加 donor 字形、更新表与边界，不改基底轮廓。
- `${repo}/build/FulinSemiFang/FulinSemiFang-Bold.ttf`：现有产物（2026-12-03 10:09，早于 Simonetta 数字改动）。
- `.github/workflows/fulin-semifang.yml:201-217`：只打包 Regular 发版。
