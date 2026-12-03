# FulinSemiFang 字体：zhuque 中文 + zhuque (Alegreya) 西文 + Gowun-Batang 韩文

zhuque 朱雀仿宋（SIL OFL 1.1）已包含 Alegrya（SIL OFL 1.1）作为西文字符。

Gowun-Batang 고무바탕（SIL OFL 1.1）为韩文字符

FulinSemiFang 字体采用 zhuque 中文 + zhuque 西文 + Gowun-Batang 补充韩文字符。

## 上游字重与斜体统计

| 上游字体 | 字重数 | 字重清单 | 斜体数 |
|---|---|---|---|
| Zhuque Fangsong（朱雀仿宋） | 1 | Regular（仅此一个） | 0 |
| Gowun-Batang | 2 | Regular、Bold | 0 |

统计依据：

- `external/zhuque/src/ZhuqueFangsong.glyphspackage/fontinfo.plist`：`fontMaster` 仅一个 master（`id = m01; name = Regular`），整个 fontinfo 中不存在 `instances` 定义，即上游只发布 Regular 单字重（预览测试版，versionMinor 212）。
- `external/Gowun-Batang/sources/GowunBatang.glyphs`：`instances` 段仅两项 —— Regular（`interpolationWeight = 60`）与 Bold（`interpolationWeight = 95; weightClass = Bold`）；文件中无 `isItalic`、`italicAngle`、`linkStyle` 等斜体标记。导出目录 `fonts/ttf` 同样只有 `GowunBatang-Regular.ttf` 与 `GowunBatang-Bold.ttf`（二者宽度均为 `interpolationWidth = 5`，只有单一宽度）。

## 结论：FulinSemiFang 只做 Regular

由于 zhuque 上游只有 Regular 一个字重、且不提供任何斜体，FulinSemiFang 作为以 zhuque 为主体的拼凑字体，同样只制作 Regular 单一字重，不设 Bold、Light 等其它字重，也不提供斜体。

Gowun-Batang 虽有 Bold，但为保持中、西、韩三部分字重一一对应、避免出现「中文无粗体而韩文有粗体」的混排不一致，韩文部分也只取 Gowun-Batang Regular 参与拼凑。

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