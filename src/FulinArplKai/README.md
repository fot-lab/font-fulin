# FulinArplKai

FulinArplKai 是一款中文楷体混合字体，以 AR PL UKai 为基底：默认码位全部走 UKai
对应地区面轮廓，`donor.conf` 中列出的特殊调整字才改取 TW-Kai 作为 donor（替换或补充），
`base` 角色列出的字对 UKai 兜底轮廓做逐字 `scale` / `dx` / `dy` 调校。donor 轮廓先
归一化到 UKai 字面框（1024 em、双中心对齐）再入池，外框与行高以 UKai 为准。

三面（SC-CN / TC-HK / TC-TW）共用这一份 `donor.conf`；未列出的码位一律走 UKai 兜底。

## 圆圈数字

①–⑳（U+2460–U+2473）来自 UKai 兜底，墨迹框 990×990、中心 (512, 373)。⓫–⓴、⓵–⓾、⓿
（U+24EB–U+24FF）在 UKai 中没有对应字形，由 TW-Kai 补充，并按 `donor.conf` 中的逐组
`scale` / `dx` / `dy` 缩放到 ①–⑳ 的同一墨迹框：`scale = 990 / 平均直径`，`dx` / `dy` 取
参考中心与缩放后中心之差。落盘后这 21 个字形的框均为 xMin 17 / yMin −122 / xMax 1007 /
yMax 868，字宽 1024。

## 上游来源与署名

| 内容 | 来源 | 版权 | 许可 |
| --- | --- | --- | --- |
| 基底（兜底字形） | AR PL UKai CN / HK / TW | Copyright 1999 Arphic Technology Co., Ltd. | ARPHIC PUBLIC LICENSE 1999 |
| donor 替换/补充字 | TW-Kai（CNS 11643 全字库） | 中华民国（台湾）行政院 | Open Government Data License v1.0 |
| 基底调校字 | AR PL UKai（逐字缩放/平移副本） | Copyright 1999 Arphic Technology Co., Ltd. | ARPHIC PUBLIC LICENSE 1999 |

AR PL UKai 原始来源：CJKUnifonts Arphic 字体套件
<https://www.freedesktop.org/wiki/Software/CJKUnifonts/>

TW-Kai 原始来源：全字庫開放下載伺服器
<https://data.cns11643.gov.tw/opendata>
授权条款：政府資料開放授權條款第 1 版（OGDL 1.0）
<https://data.gov.tw/license>

## 许可

本字体包以 **ARPHIC PUBLIC LICENSE 1999** 发布。
详见随包 `LICENSE.TXT`（即 ARPHIC PUBLIC LICENSE 1999 原文）。

TW-Kai 原始上依 OGDL 1.0 提供，本产物凭其再许可权并入 ARPL 发布，
著作权归属不变；来源声明与署名义务继续有效。
