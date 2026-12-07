# FulinArplKai

FulinArplKai 是一款中文楷体混合字体，以 CNS 11643 全字库标准楷体（TW-Kai）
为基底：conf 中 `ukai` 角色列出的码位（及声旁系列 25 字 + 充/关/永/虎/华）改取
AR PL UKai 对应地区面的轮廓；`base` 角色列出的 45 个囗围框字保留 TW-Kai 原轮廓，
按逐字 `scale`/`dy` 调校。两类均做等比例缩放 + 平移，外框统一对齐 TW-Kai hhea。
完整码位见三份 `cmap_<face>_from_UKai.conf`。

## 上游来源与署名

| 内容 | 来源 | 版权 | 许可 |
| --- | --- | --- | --- |
| 基底（全部字形） | TW-Kai（CNS 11643 全字库） | 中华民国（台湾）行政院 | Open Government Data License v1.0 |
| 覆盖字（及声旁 25 字 + 充/关/永/虎/华） | AR PL UKai CN / HK / TW | Copyright 1999 Arphic Technology Co., Ltd. | ARPHIC PUBLIC LICENSE 1999 |
| 基底调校字（45 个囗围框字） | TW-Kai（逐字缩放/平移副本） | 中华民国（台湾）行政院 | Open Government Data License v1.0 |

TW-Kai 原始来源：全字庫開放下載伺服器
<https://data.cns11643.gov.tw/opendata>
授权条款：政府資料開放授權條款第 1 版（OGDL 1.0）
<https://data.gov.tw/license>

AR PL UKai 原始来源：CJKUnifonts Arphic 字体套件
<https://www.freedesktop.org/wiki/Software/CJKUnifonts/>

## 许可

本字体包以 **ARPHIC PUBLIC LICENSE 1999** 发布。
详见随包 `LICENSE.TXT`（即 ARPHIC PUBLIC LICENSE 1999 原文）。

TW-Kai 原始上依 OGDL 1.0 提供，本产物凭其再许可权并入 ARPL 发布，
著作权归属不变；来源声明与署名义务继续有效。
