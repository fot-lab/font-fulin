# FulinSemiFang 字体：zhuque 中文 + zhuque (Alegreya) 西文 + Gowun-Batang 韩文

zhuque 朱雀仿宋（SIL OFL 1.1）已包含 Alegrya（SIL OFL 1.1）作为西文字符。

Gowun-Batang 고무바탕（SIL OFL 1.1）为西文字符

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