# 本地构建产物约定

本地构建与 CI 分离：CI 工作流把发布文件放在 `dist/`；在本机执行构建时，产物统一落到 `build/`、`log/`、`tmp/` 三个目录，避免污染源码目录，也便于中断后复查和复用。

三个目录各管一件事，**不按"都是临时文件"笼统处理**：

| 目录 | 一句话职责 | 判断依据（谁消费它） |
| --- | --- | --- |
| `build/` | 可复用产物与中间件 | 下一次构建会读它 |
| `log/` | 可读的构建记录 | 人要看它：排查、取证、比对 |
| `tmp/` | 一次性试验现场 | 除本次试验外没人再用，可整体删除 |

同一份内容只存一处：`build/work/` 里的中间产物不在 `log/` 再存副本，日志中写路径即可。

## 一、`build/`：可复用产物与中间件

**内容类型**

- 外部成品输入（下载/解压得到、但不想每次重新获取的 TTF，如 `ChillKai.ttf`）。
- 抽取产物（从成品字体中流式抽出的子集，如中文字基、西文捐赠者、Hangul 子集）。
- 编译基底与编译中间件（Glyphs → UFO、`.designspace`、`masters.json`、骨架等）。
- 最终合并出的 TTF。

**判断标准**

- 删除它不会让构建结果改变，只会让构建变慢——属于 `build/`。
- 会被构建脚本自动读取并跳过对应阶段——属于 `build/`。
- 脚本只写入、不读取，且下次构建会重新产生——不属于 `build/`。

**写入方**：`--output-dir`（最终 TTF）、`--work-dir`（FulinScriptKai 中间件）、`--work-root`（FulinSemiFang 中间件）、`--base`（预编译基底）。

**生命周期**：跨多次构建保留；源文件未变化（mtime 不早于产物）时复用，强制重建靠删除对应文件，不改内容。

**其他**：已由 `.gitignore` 的 `build/` 忽略，不提交；不手工编辑其中的中间产物。

## 二、`log/`：可读的构建记录

**内容类型**

- 构建日志（`--log-file` 或 `Tee-Object` 落盘），含各阶段耗时与峰值内存。
- 结构化记录：覆盖率/码位清单 JSON、逐字形比对结果、产物对照报告、校验结论。

**判断标准**

- 纯文本或结构化数据，供人阅读和判断——属于 `log/`。
- 体积大、二进制、且构建脚本会回读（TTF、UFO、JPEG、zip）——**不属于** `log/`，应放 `build/` 或 `tmp/`。
- `log/` 是只读消费：没有脚本把它当输入；工具产出的判定数据由人看。

**写入方**：`--log-file`、工具脚本的 `--json`/`--out` 参数、PowerShell `Tee-Object`。

**命名与布局**：按字体分目录 `log/<字体>/`；文件名带用途，多次运行时再加时间，例如 `local-build.log`、`local-build-20261203-0955.log`、`scriptkai-coverage.json`。

**生命周期**：长期保留（文本体积小）；保留失败现场，直到确认无用。

**其他**：已由 `.gitignore` 的 `log/` 忽略，不提交。

## 三、`tmp/`：一次性试验现场

**内容类型**

- 真实字体编译测试、参数试跑、算法对照（流式 vs 非流式）的输出。
- 试验期间产生的一次性脚本输出、临时 JSON/TXT、比对用的多版本 TTF。

**判断标准**

- 只有本次试验需要，结论记录后即可整体删除——属于 `tmp/`。
- 试验中被后续构建复用的产物，提升到 `build/`；有结论价值的记录，写到 `log/` 或 `agents/` 文档。
- 不允许把试验产物写进 `build/` 的正式字体目录。

**命名**：`tmp/<试验名>/`，试验名用"字体 + 用途"，如 `tmp/scriptkai-smoke/`、`tmp/semifang-real/dist-stream3/`；多次对照用子目录区分版本。

**生命周期**：结项即可整目录删除；不跨任务当作缓存使用。

**其他**：已由 `.gitignore` 的 `tmp/` 忽略，不提交。

## 四、不归这三个目录管的内容

| 路径 | 归属 | 说明 |
| --- | --- | --- |
| `dist/` | CI / 发布 | 本地构建不要写 `dist/`，避免与发布产物混淆 |
| `external/` | 只读输入 | 子模块内容，构建脚本只读不改 |
| `src/` | 源码 | 不放任何生成物（`__pycache__` 除外，已被忽略） |
| `.venv/` | 环境 | 不与产物混用 |

## 五、推荐布局

```text
build/
  inputs/                       # 可选：需要缓存的外部成品输入（如 ChillKai.ttf）
  work/
    FulinScriptKai/
      ChillKai-Chinese.ttf      # 中文抽取产物
      Cooper-Western.ttf        # 西文抽取产物
    FulinSemiFang/
      inputs/
        ZhuqueFangsong.ttf      # FontCompiler 编译出的基底
      donors/
        GowunBatang-Regular-hangul.ttf
      zhuque-work/
        ZhuqueFangsong.designspace
        masters.json
        masters/*.ufo
  FulinScriptKai/
    FulinScriptKai-Regular.ttf
  FulinSemiFang/
    FulinSemiFang-Regular.ttf
log/
  FulinScriptKai/local-build.log
  FulinSemiFang/local-build.log
tmp/
  scriptkai-smoke/              # 一次性试验
  semifang-real/dist-stream3/   # 对照产物
```

## 六、参数与目录的对应

| 字体 | 参数 | 本地建议值 | 落入 |
| --- | --- | --- | --- |
| FulinScriptKai | `--output-dir` | `build/FulinScriptKai` | 最终 TTF |
| | `--work-dir` | `build/work/FulinScriptKai` | 抽取产物 |
| | `--log-file` | `log/FulinScriptKai/local-build.log` | 日志 |
| FulinSemiFang | `--output-dir` | `build/FulinSemiFang` | 最终 TTF |
| | `--work-root` | `build/work/FulinSemiFang` | 基底、donor、FontCompiler 工作区 |
| | `--base` | 可选，指向 `build/work/FulinSemiFang/inputs/ZhuqueFangsong.ttf` | 跳过编译 |
| | `--log-file` | `log/FulinSemiFang/local-build.log` | 日志 |

注意默认值：FulinScriptKai 的 `--work-dir` 默认是 `<output-dir>/work`；FulinSemiFang 的 `--work-root` 默认是 `build`（CI 就用默认值，中间件因此落在 `build/inputs/`、`build/donors/`、`build/zhuque-work/`）。本地务必显式传 `--work-dir` / `--work-root`，把每个字体的中间件收在 `build/work/<字体>/` 下，避免多字体互相覆盖。

## 七、各字体产物清单

**FulinScriptKai**

- `build/work/FulinScriptKai/ChillKai-Chinese.ttf`：ChillKai 剔除西文码位后的中文基底；`ChillKai.ttf` 或 `Cooper.ttf` 更新后重建。
- `build/work/FulinScriptKai/Cooper-Western.ttf`：Cooper 的西文子集（统一 UPEM、补垂直度量）；同上。
- `build/FulinScriptKai/FulinScriptKai-Regular.ttf`：最终 TTF，每次都重新合并生成。

**FulinSemiFang**

- `build/work/FulinSemiFang/inputs/ZhuqueFangsong.ttf`：由 `.glyphspackage` 编译出的基底；`--base` 可替换为外部预编译 TTF。
- `build/work/FulinSemiFang/zhuque-work/`：FontCompiler 的阶段产物（`masters.json`、designspace、`masters/*.ufo`）；`masters.json` 记录源路径与 mtime，源未变则复用 UFO。
- `build/work/FulinSemiFang/inputs/GowunBatang.glyphs`：由 `external/Gowun-Batang/sources/GowunBatang.zip` 解压出的 Gowun 源（114 MB，源 zip 未变则复用）。
- `build/work/FulinSemiFang/inputs/GowunBatang-Regular.ttf`：由上述源码编译出的 Regular 实例，作为 donor；`--regular` 可替换为现成 TTF。
- `build/work/FulinSemiFang/gowun-work/`：Gowun 编译的阶段产物（同 zhuque，`masters.json` 里带 `instance` 字段，换实例会重编）。
- `build/work/FulinSemiFang/donors/GowunBatang-Regular-adopted.ttf`：donor 子集（韩文 + 全部采纳码位），旁边 `.stamp.json` 记录 donor 与基底的路径、字节数。
- `build/FulinSemiFang/FulinSemiFang-Regular.ttf`：最终 TTF。上游 Zhuque 只有 Regular，构建只产出这一款，不生成 Bold。

## 八、运行示例

FulinScriptKai：

```powershell
python src/FulinScriptKai/build.py `
  --chillkai build/inputs/ChillKai.ttf `
  --cooper external/Cooper/fonts/ttf/Cooper-Regular.ttf `
  --output-dir build/FulinScriptKai `
  --work-dir build/work/FulinScriptKai `
  --batch-size 500 `
  --version 0.1.0 `
  --log-file log/FulinScriptKai/local-build.log
```

FulinSemiFang：

```powershell
python src/FulinSemiFang/build.py `
  --zhuque external/zhuque/src/ZhuqueFangsong.glyphspackage `
  --gowun-source external/Gowun-Batang/sources/GowunBatang.zip `
  --gowun-instance Regular `
  --output-dir build/FulinSemiFang `
  --work-root build/work/FulinSemiFang `
  --batch-size 500 `
  --version 0.1.0 `
  --log-file log/FulinSemiFang/local-build.log
```

Gowun 侧从 zip 里的 Glyphs 源编译 Regular 实例（首次约 13 分钟：Glyphs→UFO 约 3.5 分钟、子进程峰值内存约 150 MB——单文件 `.glyphs` 现在也走流式，见 `.trae/semifang-symbols/record.md` 第 12 节），之后命中缓存；只想快速比对时可改传 `--regular <现成 GowunBatang-Regular.ttf>` 跳过编译，但正式产物与 CI 一律走源码。

数学运算符区默认从 `external/stixfonts/source/STIXTwoMath.ufo` 编译（首次约 33 秒，之后按 mtime 命中 `build/.../inputs/STIXTwoMath.ttf`），不需要额外传参；`--no-stix-math` 可关掉这一块做对照。

`--base` / `--regular` 同时给出才是"整条链路 TTF 直抽"，只用于试参数；正常构建只传 `--zhuque` 与 `--gowun-source`，构建完成后才用 `extract_ttf` + `append_ttf` 做成品合并（这一步是合并，不是取成品）。

需要多份日志时，在 `--log-file` 上带时间戳（如 `local-build-20261203-0955.log`），不要用 `>` 重定向覆盖既有日志。

## 九、真实字体测试

- 输出、对照版本、临时数据全部写 `tmp/<试验名>/`，不碰 `build/` 的正式目录。
- 日志与判定数据写 `log/<字体>/`，文件名标明试验用途；需要长期保留的结论同时写进 `agents/`。
- 试验完成后可整目录删除 `tmp/<试验名>/`；只有需要被后续构建复用的产物才提升进 `build/`。

## 十、规则

- `build/`、`log/`、`tmp/` 中的生成物一律不提交，三者均已由 `.gitignore` 忽略（`build/` 于 2026-12 补充）；提交前 `git status` 应看不到这三个目录。
- 不手工编辑 `build/work/` 中的中间产物；要改变结果就删掉对应文件重新执行构建。
- 构建脚本只在对应目录内创建文件，不覆盖 `external/` 子模块与 `src/` 源码。
- 本地构建失败时保留 `log/` 与 `build/work/` 现场，便于按阶段定位；确认无用后再清理。
- 清理优先级：`tmp/` 可随时整体删；删 `build/work/<字体>/` 只会触发该字体重新抽取/编译；删 `build/<字体>/` 只会触发重新合并。

## 十一、常见错误

- 把试验产物直接写进 `build/FulinSemiFang/`，被下一次正式构建误当作成品。
- 把 TTF、JPEG、zip 等二进制塞进 `log/`（`log/` 只放文本与结构化记录）。
- 本地沿用默认 `--work-root build`，导致多个字体的中间件混在 `build/` 顶层。
- 日志用 `>` 覆盖写，丢掉上一次失败现场。
- 未传 `--work-dir`，让抽取产物落进 `build/FulinSemiFang/work/` 这类与布局不一致的位置。
