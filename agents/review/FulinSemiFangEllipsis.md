# FulinSemiFang 省略号：两个码位、两套设计

- 对象：`src/FulinSemiFang/build.py` 的 `_clone_glyph_for_codepoint()` 与重绘流程，码位 U+2026（…）、U+22EF（⋯）
- 对照字体：Zhuque Fangsong 基底与 Gowun-Batang Regular（构建时经 `--base` / `--regular` 传入，UPM 1000）
- 成品样本：双锚点规则构建出的 FulinSemiFang（2026-12-10，25,729 个字形）
- 单位：font unit，UPM 1000

---

## 一、结论

Zhuque 让 U+2026 与 U+22EF 共用同一个字形 `ellipsis`，一套中部省略号供两个码位使用；Gowun 是两个独立设计（基线省略号 + 中部省略号）。全面采纳 Gowun 字形后两个码位抢同一个字形槽，后写的会覆盖先写的，因此构建时把冲突的一方克隆成 `ellipsis.uni22EF` 并单独改 cmap。成品里 U+2026 是 Gowun 的基线省略号（−50…54），U+22EF 是 Gowun 的中部省略号（271…374），两者互不干扰，共用 `scale` 与拉丁锚点即可，不需要第三个锚点。

## 二、三个来源的实测

| 字体 | 码位 | 字形名 | yMin…yMax | xMin…xMax | 字宽 |
|---|---|---|---|---|---|
| zhuque | U+2026 | `ellipsis` | 288…407 | 107…892 | 1000 |
| zhuque | U+22EF | `ellipsis`（同上） | 288…407 | 107…892 | 1000 |
| zhuque | —（无码位引用） | `ellipsis.lower` | −12…107 | 93…632 | 658 |
| Gowun | U+2026 | `ellipsis` | 40…150 | 100…800 | 900 |
| Gowun | U+22EF | `uni22EF` | 380…490 | 100…800 | 900 |
| 成品 | U+2026 | `ellipsis` | −50…54 | 94…754 | 848 |
| 成品 | U+22EF | `ellipsis.uni22EF` | 271…374 | 94…754 | 848 |

Gowun 自身基线在 +80（平底拉丁字母 yMin 中位），换算成「相对基线」后：U+2026 为 −40…+70，U+22EF 为 +300…+410。也就是说 Gowun 的 `…` 是坐在基线上的西文省略号，`⋯` 才是抬高到字面中部的那个。

成品两行的数字来自同一套参数：`scale = 0.942214`、拉丁锚点 `dy = −87.377`。验算 U+2026：40 × 0.942214 − 87.377 = −49.7，150 × 0.942214 − 87.377 = 53.9；U+22EF：380 × 0.942214 − 87.377 = 270.6，490 × 0.942214 − 87.377 = 374.3。

## 三、前因：一个字形槽承载两个码位

Zhuque 把 `…` 与 `⋯` 都映射到 `ellipsis`，字形画在字面中部（288…407），字宽 1000。这是「用一个中部省略号同时表示横排与竖排省略」的简化做法，中文正文里连打的「……」也就落在中部。

Gowun 保持两套：`ellipsis` 贴基线、`uni22EF` 居中。合并时两个码位都要写回基底，而基底的 cmap 让它们指向同一个字形名 `ellipsis`：第一个码位写入后，第二个码位把同一槽重新绘制，于是前一个设计消失。

第一次全面采纳 Gowun 的构建（2026-12-10）实测到了这个覆盖：U+2026 先落在 18…122（Gowun 基线省略号经过汉字锚点后的位置），随后被 U+22EF 的设计顶掉，变成 339…442。记录见 `agents/design/FulinSemiFang.md` 的字形冲突段。

测量上还有一个容易踩空的地方：拿 U+2026 的 bbox 去和 zhuque 的 `ellipsis`（288…407）比较，会得出「U+2026 的 dy* 高达 +258、该走汉字锚点」的结论。这个结论反映的是「zhuque 用中部字形表示 `…`」这件事，不是 U+2026 自身的基线归属；两个字体对同一码位用了不同设计时，bbox 直接比对不成立。

## 四、处理方式

`apply_donor_transform()` 的 `redraw()` 里维护 `claimed: dict[str, str]`，记录每个目标字形名第一次被哪个 Gowun 字形认领：

1. 目标名未被认领，或认领者与当前码位的 Gowun 字形同名 → 原地写入；
2. 目标名已被另一个 Gowun 字形认领 → 调 `_clone_glyph_for_codepoint()`，克隆字形名、追加进 glyph order、复制 `glyf`/`hmtx` 条目，并且只把**当前码位**的 cmap 指向新名。

克隆命名规则：`f"{共享名}.{Gowun 字形名}"`，Gowun 字形名与共享名相同时退化为 `f"{共享名}.u{码位}"`，重名则继续追加 `.1`。其余按字形名引用的 GSUB 替换继续指向原字形，不受影响。

按采纳集的排序，U+2026 先认领，保留 `ellipsis`；U+22EF 克隆为 `ellipsis.uni22EF`。成品的字形表因此多出 1 个字形（25,072 → 25,718，另一部分增量来自采纳范围扩大）。

## 五、现状与观感

- U+2026 走拉丁锚点，落在 −50…54，与拉丁正文的基线一致；字宽 848（Gowun 900 × 0.942214）。
- U+22EF 同样走拉丁锚点，落在 271…374 —— Gowun 本来就把 `⋯` 画在字面中部，拉丁锚点下依然是中部，与汉字中部（约 300…400）接近。
- zhuque 原来的 288…407 中部字形不再被任何码位引用，`ellipsis` 这个名字现在装的是 Gowun 的基线设计。
- 中文正文里敲两个 U+2026（「……」）得到基线上的六个点，与西文省略号同一高度；需要中部省略时用 U+22EF。
- zhuque 的 `ellipsis.lower`（`period` 复合，adv 658）仍留在字形表，没有 cmap 引用、也没有 GSUB 规则指向它；它的组件 `period` 已被 Gowun 的句点替换，所以它的墨迹随之落在 −50…54。

宽度的差别值得记一笔：zhuque 的省略号在 1000 字宽里点距较松，Gowun 的 900 字宽缩到 848 后更紧，混排时省略号占位比 zhuque 原版窄 152 单位。

## 六、复核方法

三个字体文件依次填进 `$Base`（Zhuque 基底）、`$Donor`（Gowun Regular）、`$Merged`（构建出的成品）即可复算：

```powershell
# 1. 看三个来源的落点
& python -c @'
from fontTools.ttLib import TTFont
import sys
for path in sys.argv[1:]:
    f = TTFont(path, lazy=True); cm = f.getBestCmap(); g = f["glyf"]
    print(path)
    for cp in (0x2026, 0x22EF):
        n = cm.get(cp); gl = g[n]; gl.recalcBounds(g)
        print(f"  U+{cp:04X} {n:<20} {gl.yMin}..{gl.yMax} adv={f['hmtx'][n][0]}")
'@ $Base $Donor $Merged

# 2. 出样张
python src\FontRender\render.py --text-file $Text --font $Merged --font-size 14 --output-dir $Out --name dual-anchor
```

样张里带 `…` 与 `"` 的那一行可以直接对比省略号、引号与字母的纵向位置。
