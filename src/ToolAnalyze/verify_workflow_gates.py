#!/usr/bin/env python3
"""把 workflow 里各门禁步骤内嵌的 python 片段抽出来，在本机逐个跑一遍。

CI 门禁写在 YAML 的 ``python - <<'PY'`` 里，只有在 GitHub 上跑才看得到结果。改完构建
脚本想知道「这些门禁还认不认新产物」时，常见做法是推上去等 CI，或者手工复制粘贴每一
段脚本。这个工具把片段按步骤抽到磁盘上，替换产物路径后在本地执行，逐条给通过 / 失败。

抽取只看两件事：步骤名（``- name:``）与 ``python - <<'PY'`` … ``PY`` 之间的正文，因此
YAML 里其它 shell 命令不会被执行。

用法：
    # 复跑 semifang 的全部门禁，把 dist/ 指到本地这次构建的产物
    python src/ToolAnalyze/verify_workflow_gates.py .github/workflows/fulin-semifang.yml \
        --replace dist=tmp/digit-unify/dist

    # 只跑采纳门禁那一步
    python src/ToolAnalyze/verify_workflow_gates.py .github/workflows/fulin-semifang.yml \
        --step 采纳 --step "come from Gowun" --replace dist=tmp/digit-unify/dist
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

STEP_PREFIX = re.compile(r"^\s*- name: (.+)$")
HEREDOC_START = "python - <<'PY'"


def collect_blocks(text: str) -> dict[str, list[str]]:
    """按步骤名收集 python 片段正文，保留每个片段的原始缩进。"""
    steps: dict[str, list[str]] = {}
    current: str | None = None
    indent = 0
    in_block = False
    block: list[str] = []

    for raw in text.splitlines():
        match = STEP_PREFIX.match(raw)
        if match and not in_block:
            current = match.group(1).strip()
            steps.setdefault(current, [])
            continue
        if current is None:
            continue
        if not in_block:
            if HEREDOC_START in raw:
                in_block = True
                indent = len(raw) - len(raw.lstrip(" "))
                block = []
            continue
        if raw.strip() == "PY":
            in_block = False
            body = [
                line[indent:] if line.startswith(" " * indent) else line.lstrip()
                for line in block
            ]
            steps[current].append("\n".join(body))
            continue
        block.append(raw)
    return {name: blocks for name, blocks in steps.items() if blocks}


def slug(name: str) -> str:
    cleaned = re.sub(r"[^0-9a-zA-Z]+", "-", name).strip("-").lower()
    return cleaned[:80] or "step"


def apply_replacements(script: str, rules: list[tuple[str, str]]) -> str:
    for old, new in rules:
        script = script.replace(old, new)
    return script


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workflow", type=Path, help="workflow 文件，如 .github/workflows/fulin-semifang.yml")
    parser.add_argument("--step", action="append", default=None,
                        help="只跑步骤名含该子串的步骤，可重复")
    parser.add_argument("--replace", action="append", default=None,
                        help="路径替换 OLD=NEW，可重复；产物路径改指本地目录时用")
    parser.add_argument("--cwd", type=Path, default=None,
                        help="执行片段的工作目录，默认仓库根（workflow 所在路径上溯两级）")
    parser.add_argument("--python", default=sys.executable, help="执行片段的解释器")
    parser.add_argument("--pythonpath", default="src",
                        help="PYTHONPATH，默认 src（片段按仓库内包名 import）")
    parser.add_argument("--out-dir", type=Path, default=None,
                        help="抽出的脚本落盘目录，默认 tmp/gates/<workflow 名>")
    args = parser.parse_args(argv)

    if not args.workflow.is_file():
        print(f"文件不存在：{args.workflow}", file=sys.stderr)
        return 1

    rules: list[tuple[str, str]] = []
    for item in args.replace or []:
        old, _, new = item.partition("=")
        if not old or not new:
            print(f"--replace 需要 OLD=NEW 形式：{item}", file=sys.stderr)
            return 1
        rules.append((old, new))

    workflow_path = args.workflow.resolve()
    cwd = args.cwd or workflow_path.parents[2]
    out_dir = args.out_dir or Path(cwd) / "tmp" / "gates" / workflow_path.stem
    out_dir.mkdir(parents=True, exist_ok=True)

    steps = collect_blocks(workflow_path.read_text(encoding="utf-8"))
    wanted = [name for name in steps if not args.step or any(s in name for s in args.step)]
    if not wanted:
        print("没有匹配的步骤", file=sys.stderr)
        return 1

    env = {
        "PYTHONPATH": args.pythonpath,
        "PYTHONIOENCODING": "utf-8",
        "PATH": os.environ.get("PATH", ""),
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
        "HOME": os.environ.get("HOME", str(Path.home())),
    }

    results: list[tuple[bool, str, str]] = []
    for name in wanted:
        for index, block in enumerate(steps[name]):
            script = apply_replacements(block, rules)
            suffix = f"-{index}" if len(steps[name]) > 1 else ""
            path = out_dir / f"{slug(name)}{suffix}.py"
            path.write_text(script, encoding="utf-8")
            proc = subprocess.run(
                [args.python, str(path)],
                cwd=cwd,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            ok = proc.returncode == 0
            note = ((proc.stdout if ok else proc.stderr).strip().splitlines() or [""])[-1]
            results.append((ok, name, note))

    for ok, name, note in results:
        print(f"[{'通过' if ok else '失败'}] {name}：{note}")
    failed = [r for r in results if not r[0]]
    print(f"共 {len(results)} 段，失败 {len(failed)} 段；脚本留在 {out_dir}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
