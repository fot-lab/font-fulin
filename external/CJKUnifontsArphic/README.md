# CJKUnifonts / Arphic Public License（外部资料存档）

本目录保存 freedesktop.org Wiki 上 **CJKUnifonts** 项目及相关 **Arphic Public License** 页面的离线快照，供后续字体工程（Fulin 系列拼接、字形覆盖与授权合规核对）随时查阅。

- 来源：freedesktop.org Wiki（静态页面，最后编辑时间 2013-05-18）
- 抓取日期：2026-12-04
- 许可说明：页面文本与其中提到的字体（AR PL UMing / AR PL UKai 等）适用 **Arphic Public License**，详见下文第 4 个文件

## 打包产物（fonts-arphic-*.zip）

由 Debian 上游源码包 `fonts-arphic-uming_0.2.20080216.2.orig.tar.bz2` / `fonts-arphic-ukai_0.2.20080216.2.orig.tar.bz2` 重新打包，只保留字体本体与许可证文本，去掉了 `.svn` 目录及各类 conf / README / PDF 等安装辅助文件。

结构（两个 zip 相同）：

```
<uming|ukai>.ttc                      # 字体放在根目录
license/big5/ARPHICPL.TXT
license/english/ARPHICPL.TXT
license/gb/ARPHICPL.TXT
license/zh_CN.utf-8|UTF-8/ARPHICPL.txt
license/zh_TW.utf-8|UTF-8/ARPHICPL.txt
```

- 上游该版本只提供 TrueType Collection（`.ttc`），源码包内**没有单独的 `.ttf`**；按需求原样保留 `.ttc`，未做拆分或格式转换。
- 语言子目录名沿用上游原始大小写（uming 包为小写 `*.utf-8`，ukai 包为大写 `*.UTF-8`）。
- 打包为可复现 zip：所有条目时间戳固定为 1980-01-01、权限固定 0644、`create_system=FAT`，不含本机路径、用户名等任何环境信息。

| zip | 大小 | SHA-256 |
| --- | --- | --- |
| fonts-arphic-uming.zip | 10,263,865 B | `CA122E3396FAA57FA2FFBCFDF1EBEA3691A953251ECAC3E7028D24804A6B81AF` |
| fonts-arphic-ukai.zip | 9,913,969 B | `79ADCFDAAD3EAB89BAC70E76AF684359CC87D1D1F3CD7BD295CB0DA5F37FCFF6` |

## 文件清单

文件名规则：从域名开始，去掉协议前缀，用下划线替代斜杠。

| 本地文件 | 原始 URL |
| --- | --- |
| `wiki.freedesktop.org_Software_CJKUnifonts.html` | https://wiki.freedesktop.org/Software/CJKUnifonts/ |
| `wiki.freedesktop.org_Software_CJKUnifonts_Description.html` | https://wiki.freedesktop.org/Software/CJKUnifonts/Description/ |
| `wiki.freedesktop.org_Software_CJKUnifonts_Download.html` | https://wiki.freedesktop.org/Software/CJKUnifonts/Download/ |
| `wiki.freedesktop.org_Arphic_Public_License.html` | https://wiki.freedesktop.org/Arphic_Public_License/ |

## 页面内容摘要

### 1. CJKUnifonts（项目主页）

<https://wiki.freedesktop.org/Software/CJKUnifonts/>

- 项目目标：提供一套完整规模的 CJK Unicode TrueType 字体，覆盖 Unicode 第 0 平面（BMP）与第 2 平面内的全部 CJK 字符；以滚动发布方式不断增补字形。
- 子项目：Minnan IM（台式闽南语输入法）、Hakka IM（台式客家话输入法）、CID 字体开发（供 OpenVanilla 等使用）。
- 关键时间线：2005-11 首版 0.1-1；2005-08 启用 cjkunifonts.info 域名与 IRC 频道；2008-02-16 发布 **0.2.20080216.1**（最后版本，含较大改动，需先读 Changelog）。
- 主要页面入口：Description（项目详述）、Download（下载区）、Resources（支持与资源）、Xdelta（已废弃的增量补丁说明）、各字体 Changelog。
- 列出项目负责人 Arne Götje（高盛華）及贡献者名单。

### 2. Description（项目详述）

<https://wiki.freedesktop.org/Software/CJKUnifonts/Description/>

- 立项动因：东亚主流语言（普通话、日、韩）支持较好，但台湾闽南语、客家语等少数语言缺乏免费字体与输入法；商业方案各自造标准，导致文档互不兼容。
- 具体目标：
  - 制作一套包含闽南语、客家语全部所需字符的免费 TrueType 字体；
  - 对 Unicode 尚未收录的字符：先识别缺失字符并提交 Unicode，收录前用 **IDS（Ideographic Description Sequences，表意文字描述序列）** 描述字形；
  - 制作可在 Windows / Linux / macOS 等系统使用的输入法，支持注音、通用拼音、POJ（白话字）等输入与输出形式，并可查词典实现自动补全与选词。
- 强调与词典作者、研究者合作以保证用字正确，为教学与书面交流提供统一的字符、词汇与输入基础。

### 3. Download（下载区）

<https://wiki.freedesktop.org/Software/CJKUnifonts/Download/>

- 最新版本：**0.2.20080216.1**；许可：Arphic Public License。
- 两套字体：**AR PL UMing**（明体）与 **AR PL UKai**（楷体）。

| 指标 | AR PL UMing | AR PL UKai |
| --- | --- | --- |
| 文件大小 | 116 MB (sfd) / 21 MB (ttc) | 96 MB (sfd) / 17 MB (ttc) |
| 字形总数 | 27,120 | 26,769 |
| 码位数 | 24,128 | 23,768 |

- 版本要点：
  - 自 0.0.20050501-1 起，明体内含 Firefly 的 11–16 px 点阵字（仅覆盖 Big5 与 GB2312）；
  - 自 0.2.20080216 起改为以 **TrueType Collection（.ttc）** 分发，xdelta 增量补丁因此废弃；
  - 同一版本开始提供 **CN / HK / TW / TW MBE** 四种字形风格（各地区习惯字形不同），JP / KR / VM 风格后续补齐，当时仅少量字形可用，属测试性质。
- 已知问题：部分软件无法正确从 .ttc 中选择所需字面（例如 imlib2，已有补丁）。
- 提供各版本的 Tarball 与 deb 包下载入口（按地区分 DE / TW / UK / US 分支）。

### 3.1 源码包直链（Debian 归档）

wiki 上的 Tarball 入口不稳定或已失效，下面两个是 Debian `ftp.debian.org` 上保留的 **0.2.20080216.2** 上游源码包（比 wiki 上的 0.2.20080216.1 多一次修订），可直接下载：

| 字体包 | 直链 |
| --- | --- |
| fonts-arphic-uming（AR PL UMing 明体） | https://ftp.debian.org/debian/pool/main/f/fonts-arphic-uming/fonts-arphic-uming_0.2.20080216.2.orig.tar.bz2 |
| fonts-arphic-ukai（AR PL UKai 楷体） | https://ftp.debian.org/debian/pool/main/f/fonts-arphic-ukai/fonts-arphic-ukai_0.2.20080216.2.orig.tar.bz2 |

说明：

- `orig.tar.bz2` 是打包前的上游原始发行包，解压后即为该版本的字体源码（.sfd/.ttc 等），不含 Debian 的补丁与打包脚本；对应发行版的 `debian/` 补丁需另取 `.debian.tar.xz`。
- Debian 自 0.2.20080216.2 起包名由 `ttf-arphic-*` 改为 `fonts-arphic-*`，上一版 0.2.20080216.1 的旧包名在 Ubuntu 归档中，且 `us.archive.ubuntu.com` 上的旧路径 2026-12-04 实测已返回 404。
- 包里的字体仍受 **Arphic Public License** 约束，取用与再分发时按第 4 节履行义务（保留 `ARPHICPL.TXT`、标注修改、修改成果自由可得）。

### 4. Arphic Public License（文泉驿/文鼎公眾授權）

<https://wiki.freedesktop.org/Arphic_Public_License/>

- 版权：Copyright (C) 1999 Arphic Technology Co., Ltd.（台北），许可证文本可原样复制分发，但**禁止修改文本本身**。
- 适用字体（"Font"）：AR PL Mingti2L Big5、AR PL KaitiM Big5（Big5 字符集）、AR PL SungtiL GB、AR PL KaitiM GB（GB 字符集），以及经由修改字形、重排字形、转换格式、改字体名、增删字符等产生的**衍生字体**。
- 核心条款：
  1. **复制与分发**：可任意介质原样复制分发，但必须保留未改动的许可证文件 `ARPHICPL.TXT`；
  2. **修改**：允许任何修改并分发，但须 (a) 在每个修改文件中显著注明改动内容与时间；(b) 将修改成果整体以本许可向第三方自由提供；(c) 若字体运行时会交互读取命令，须显示版权声明、免责声明及获取本许可的途径；
  3. **条件延续（Condition Subsequent）**：超出本许可的复制、修改、再许可或分发行为，将自动追溯性失效授权；
  4. **接受与自动接收**：分发即视为接受许可，接收者自动获得同一许可；
  5. **矛盾条款**：若因判决或专利等原因无法同时满足本许可与其他义务，则不得分发该字体；
  6. **免责**：字体按 "AS IS" 提供，无任何明示或默示担保；对使用或无法使用字体造成的直接、间接、附带、后果性等损害不承担责任。

## 使用提示

- 这些 HTML 为**原始页面快照**，页面样式表以相对路径 `../../style.css` 引用，因此离线打开时无排版样式（显示为纯文本流），正文内容完整可读；如需还原样式，可另行抓取 `https://wiki.freedesktop.org/style.css` 并按原路径层级放置。
- 页面内的超链接仍指向在线 wiki，离线状态下点击会跳转外网。
- 若将 UMing / UKai 或其衍生字形并入本项目字体，需按 Arphic Public License 履行第 2 条义务（保留 `ARPHICPL.TXT`、标注修改、修改成果自由可得）。
