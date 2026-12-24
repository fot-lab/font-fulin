# 在本地复跑 workflow 门禁：`verify_workflow_gates.py`

## 要回答的问题

「改完构建脚本，CI 里那几道门禁还认不认新产物」。门禁以 `python - <<'PY'` 内嵌在 workflow
的步骤里，逐段复制粘贴、把 `dist/` 改成这次的产物目录、再一段段跑，是这件事此前的全部工作量；
漏改一处路径就会拿旧产物判新代码，判通过也没意义。

## 判据

抽取规则只看两件事：

1. 步骤头 `- name: …` 决定脚本属于哪一步、落到哪个文件；
2. 正文以 `python - <<'PY'` 开头、以顶格 `PY` 结束，中间的行按 heredoc 缩进原样回退后落盘。

抽取范围只有这两处，YAML 里其它 shell 行（`mkdir`、`actions/…`、`cp`、`grep` 断言）留在 CI 侧执行，因此「步骤里有 shell
前置动作」的片段在本机跑会失败——这是脚本文本依赖，不是门禁逻辑不成立，用 `--step` 避开或
先手工把那一步的 shell 动作做掉。

替换规则 `--replace OLD=NEW` 逐条做字符串替换，`OLD` 允许只有目录名（如 `dist=tmp/digit-unify/dist`），
落盘前替换，抽出的脚本仍是「改过路径」的版本，便于复查。

退出码：任一片段非零即整体非零，可直接串进本地脚本。

## 用法

```bash
# 复跑 semifang 全部门禁，产物指向本地这次构建
.venv/Scripts/python.exe src/ToolAnalyze/verify_workflow_gates.py \
    .github/workflows/fulin-semifang.yml \
    --replace dist=tmp/digit-unify/dist

# 只跑含 "Verify" 的步骤
.venv/Scripts/python.exe src/ToolAnalyze/verify_workflow_gates.py \
    .github/workflows/fulin-semifang.yml --step Verify \
    --replace dist=tmp/digit-unify/dist

# 指定仓库根的 cwd 与 PYTHONPATH（默认 cwd 由 workflow 路径上溯两级得到，PYTHONPATH=src）
.venv/Scripts/python.exe src/ToolAnalyze/verify_workflow_gates.py \
    .github/workflows/fulin-cns11643.yml --cwd . --pythonpath src
```

`--out-dir` 换落盘目录（默认 `tmp/gates/<workflow 名>/`），`--python` 换解释器，
`--step` 可重复、按子串匹配。

## 输出

每段一行 `[通过]/[失败] 步骤名：片段最后一行输出`；末行给总段数与失败段数。失败时打印的是
stderr 最后一行，完整 traceback 在落盘的脚本里重跑可见。

## 边界

- **只处理 `python - <<'PY'` 形式的片段**：`python -c`、`python some_script.py`、以及
  `shell: python` 的写法都不抽。新增门禁请沿用 heredoc 写法。
- **依赖前序步骤产物的片段跑不通**：下载 artifact、`mkdir`、`cp` 许可原文这类动作不在本工具范围，
  例如 semifang 的「Pack release assets」需要先建目录，本机会报文件不存在。
- **替换是纯文本**：同名字符串在脚本里出现在多处会一起被换；需要精确控制时改用 `--step` 分段跑。
- **环境变量只给最小集**（`PYTHONPATH`、`PYTHONIOENCODING`、`PATH`、`SYSTEMROOT`、`HOME`），
  门禁脚本里读其它 CI 变量的部分本机取不到。

## 实测

FulinSemiFang 数字字宽统一后（产物 `tmp/digit-unify/dist/FulinSemiFang-Regular.ttf`）：

```bash
.venv/Scripts/python.exe src/ToolAnalyze/verify_workflow_gates.py \
    .github/workflows/fulin-semifang.yml --replace dist=tmp/digit-unify/dist --step Verify
```

8 段全部通过，含采纳门禁（`1113 个 Gowun 非韩文字形，字宽 = Gowun × 0.9422，数字统一 509`）、
同源冻结、注音、序号、带括号与带圈汉字数字、符号定高。
