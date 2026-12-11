# GitHub Action / Workflow 组件职责边界

本文约定 `font-fulin` 的 CI 构建链路如何分块：谁 checkout 什么、谁应用补丁、谁只做校验、失败时由谁退出。目标是让每个环节只有一个负责人，避免「所有子模块全量拉取」和「补丁到处重贴」。

## 为什么要分块

- 本地 composite action（`./.github/actions/setup-font-build`）是被 `uses` 时才加载的，**调用它的 job 必须已经有工作区**。因此主仓库 checkout 不能放在组件内部，必须由各 workflow 先执行。
- `external/` 下子模块很多，但每个字体只依赖少数几个。全量 `submodules: recursive` 会拉取无关字体与工具链，慢且容易因无关子模块失败而拖垮构建。
- 上游 patch 必须有唯一写入方。组件负责应用，字体 workflow 只做只读校验；校验失败直接退出，不在 workflow 侧兜底重贴。

## 分层与负责人

| 层级 | 载体 | 负责 | 不负责 |
| --- | --- | --- | --- |
| 调用方 workflow | `.github/workflows/*.yml` | 主仓库 checkout、版本号、构建、许可证、产物上传/发布 | Python 环境、补丁应用、字体子模块之外的依赖 |
| 复用组件 | `.github/actions/setup-font-build/action.yml` | Python 工具链、通用依赖、`fontmake`/`glyphsLib` 的选择性 checkout 与 patch 应用 | 主仓库 checkout、任何字体子模块、构建与发布 |
| 字体子模块步骤 | 各 workflow 内的 `git submodule update` 步骤 | 只初始化该字体真正需要的 `external/*`，并断言关键路径存在 | `fontmake`/`glyphsLib`、补丁应用 |
| FontCompiler | `src/FontCompiler/` | patch 清单、`apply_patches` / `verify_patches` 的实现、构建管线 | 决定 CI 拉哪些仓库、何时失败退出 |

## 硬性执行顺序

以 FulinSemiFang 为例：

1. `actions/checkout@v4`：`submodules: false`，只取主仓库。
2. `uses: ./.github/actions/setup-font-build`：装 Python 与依赖；`install-glyph-compile: true` 时初始化 `external/fontmake`、`external/glyphsLib`，并应用 patch。
3. 字体 workflow 自己初始化 `external/zhuque`、`external/Gowun-Batang`、`external/Alegreya`，并检查关键路径。
4. `verify_patches()`：只读校验，失败即退出。
5. 调用 `src/FulinSemiFang/build.py` 构建。

约束：

- 第 1 步必须最先执行，否则本地 action 无法被加载。
- 第 2 步与第 3 步之间没有依赖，先后都可；但两者都必须在第 5 步之前完成。
- 第 4 步必须在第 2 步之后；它校验的是组件刚应用的补丁。
- 不允许把第 2 步放到第 3 步之后来「顺便」拉字体子模块——组件不负责字体，workflow 也不负责 fontmake/glyphsLib。

## 职责矩阵

| 事项 | 负责人 | 说明 |
| --- | --- | --- |
| 主仓库 checkout | 各 workflow | `fetch-depth: 1`、`submodules: false` |
| Python / pip 基础环境 | 复用组件 | `fonttools` 始终安装 |
| `fontmake`/`glyphsLib` 子模块 | 复用组件 | 仅 `install-glyph-compile: true` 时 |
| patch 应用（写） | 复用组件 | `apply_patches(require=True)`，缺失即报错 |
| patch 校验（读） | 字体 workflow | `verify_patches()`，失败即退出 |
| 字体子模块 checkout | 字体 workflow | 只 init 自己需要的路径 |
| 字体路径断言 | 字体 workflow | 用 `test -f/-d` 检查构建输入 |
| 版本号 / 构建 / 许可证 / artifact | 字体 workflow | 组件不参与 |
| patch 清单与算法 | `src/FontCompiler` | `PATCHES`、`patch_utils.py` |

## 失败语义

- 所有门禁都是硬失败：步骤返回非 0 即 job 失败，不用 `|| true`、不设 `continue-on-error`。
- 组件内：
  - 子模块 init 失败或 `Lib/` 不存在 → 步骤失败。
  - `apply_patches(require=True)` 发现子模块或 patch 缺失 → 抛错，步骤失败。
- 字体 workflow 内：
  - 字体子模块路径断言失败 → 步骤失败。
  - `verify_patches()` 发现任一 patch 未应用 → 抛 `RuntimeError`，步骤失败。
- **不兜底**：校验失败后不执行 `git apply`、不执行 `git checkout --` 还原、不重试。失败现场（日志与工作区）原样保留给人工判断。
- `upload-artifact` 使用 `if-no-files-found: error`，构建静默失败也要暴露。

## `install-glyph-compile` 语义

| 值 | 适用 | 行为 |
| --- | --- | --- |
| `true`（默认） | 需要编译 `.glyphs` / `.glyphspackage` 的字体（如 FulinSemiFang） | 初始化 `external/fontmake`、`external/glyphsLib`；安装 `fontmake skia-pathops`；应用 patch |
| `false` | 只做 TTF 抽取 + 合并（如 FulinScriptKai） | 不初始化上述两个子模块；不安装 Glyphs 编译依赖；不应用 patch |

`false` 时组件仍安装 `fonttools`，因此只依赖 `TTFont` 的构建脚本可以直接使用。

## 字体子模块的选择性 checkout

统一写法：

```bash
git submodule update --init --depth 1 -- \
  external/zhuque \
  external/Gowun-Batang \
  external/Alegreya
```

- 只更新显式列出的路径，`external/` 下其他子模块保持未初始化。
- 不使用 `--recursive`，不依赖 `actions/checkout` 的 `submodules` 选项。
- 子模块 URL 由 `.gitmodules` 解析，无需在 workflow 里重复写仓库地址。
- 若未来主仓库改用 sparse-checkout，稀疏范围必须包含 `external/` 与对应子模块路径，否则 `git submodule update` 找不到路径。

### 子模块内部的 sparse-checkout

子模块拉下来后，如果某个字体只需要其中一小部分，就在该子模块内再收一次稀疏范围。Gowun-Batang 与 stixfonts 这么做（LxgwWenKai 只取 Regular 那一个 TTF 与授权原文，同理）：

```bash
git -C external/Gowun-Batang sparse-checkout set --no-cone '/sources/GowunBatang.zip' '/OFL.txt'
test -f external/Gowun-Batang/sources/GowunBatang.zip
test ! -e external/Gowun-Batang/fonts/ttf/GowunBatang-Regular.ttf
git -C external/stixfonts sparse-checkout set --no-cone '/source/STIXTwoMath.ufo/' '/OFL.txt'
test -f external/stixfonts/source/STIXTwoMath.ufo/fontinfo.plist
```

- 半方体只取 zip 形式的源码与授权：`sources/GowunBatang.zip`（14 MB，内含 `GowunBatang.glyphs` 114 MB）在构建时解压后编译 Regular 实例；`fonts/ttf/` 下的公开成品不再进工作区（断言它不存在）。
- STIX Two Math 的稀疏范围是 UFO 源码目录与授权：`source/STIXTwoMath.ufo/`（约 11.6 MB）在构建时编成 `STIXTwoMath.ttf`。
- 用 `--no-cone` 是为了能同时表达目录内的单个文件（`sources/GowunBatang.zip`）与根文件（`OFL.txt`）；cone 模式只接受目录。
- 稀疏范围写在 `git submodule update` 之后，并断言成品 TTF 确实不存在，避免某次改动让成品悄悄回到链路里。
- 注意：这是工作区裁剪，不是浅克隆裁剪；`.git` 里仍会存该子模块的完整对象（含 zip 与解压前的源）。需要连带宽一起省时再考虑 `--filter=blob:none`。

## 新增字体 workflow 的最小清单

1. `actions/checkout@v4`，`submodules: false`。
2. `uses: ./.github/actions/setup-font-build`，按需要设置 `install-glyph-compile`。
3. `git submodule update --init --depth 1 -- <本字体路径...>`。
4. 对构建真正读取的文件/目录做 `test -f` / `test -d` 断言。
5. 若使用 Glyphs 编译，调用 `verify_patches()`；否则跳过。
6. 调用对应 `src/<字体>/build.py`，显式传输入路径与 `--output-dir dist`；签名类字体还要传 `--log-file`，让"是否真的走了源码编译"可以被断言。
7. 若该字体要求源码构建（如 FulinSemiFang），加一步 `Assert the product really came from source`：源已解包、`build/inputs/*.ttf` 是本次编出来的、日志里有源码编译与流式加载记录、没有 `--base` / `--regular` 回退痕迹。
8. 收集许可证到 `dist/licenses/`。
9. `upload-artifact`，失败即报错。

## 反模式

- 在组件里 checkout 主仓库或全部字体子模块。
- 在 workflow 里 `git submodule update --init --recursive` 或再初始化 `external/fontmake` / `external/glyphsLib`。
- 组件应用 patch 后，workflow 又调用 `apply_patches()` 重贴。
- 用 `try/except` 吞掉 `verify_patches()` 的错误，或在校验失败后改为宽松应用。
- 用 `git checkout --`、`git reset --hard` 清理子模块工作树来「让流程继续」。
- 假设当前目录一定是仓库根却未 `cd` 或未用仓库根路径；构建脚本本身应基于仓库根解析默认路径。

## 边界说明

- `src/FontCompiler/paths.py` 在本地运行时会调用 `apply_patches()`，用于开发者直接跑构建时的便利；CI 中补丁已由组件应用，该调用是幂等 no-op。**CI 的补丁门禁是 workflow 的 `verify_patches()`，不是运行期自动应用。**
- 每个字体一个 workflow（`fulin-semifang.yml`、`fulin-scriptkai.yml`、`font-cns11643.yml`），各自负责自己的构建与发版；**没有**跨字体的整体构建 workflow，也不要再新建一个把所有字体一起 build + release 的入口。多个字体之间只共享 `.github/actions/setup-font-build` 与 `src/FontCompiler`，不复用整体构建。
- 修改 patch 集合时，必须同时更新 `src/FontCompiler/patch_utils.py` 的 `PATCHES`、组件行为与本文档，避免「清单里有、CI 没校验」。

## 相关文件

- `.github/actions/setup-font-build/action.yml`
- `.github/workflows/fulin-semifang.yml`
- `.github/workflows/fulin-scriptkai.yml`
- `.github/workflows/font-cns11643.yml`
- `src/FontCompiler/patch_utils.py`
- `agents/struct/UpstreamPatchPolicy.md`
