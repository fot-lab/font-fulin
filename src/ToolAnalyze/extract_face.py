#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 TTC / OTC 集合里抽出单个字面，另存为独立字体文件。

只做「取面 + 另存」：不改轮廓、不改 cmap、不做子集化，出来的字面与集合里那一面等价，
方便后续工具（``compare_fonts.py``、``probe_*``、渲染）直接吃单文件。

    .venv/Scripts/python.exe src/ToolAnalyze/extract_face.py \
        Collection.ttc CN tmp/ukai-cn.ttf
    .venv/Scripts/python.exe src/ToolAnalyze/extract_face.py FulinArplKai.ttc 2 out.ttf --list
    .venv/Scripts/python.exe src/ToolAnalyze/extract_face.py A.ttc --list

面用序号或 family 片段指定（``name`` 表 nameID 1 的大小写不敏感包含匹配），片段命中多个
会报错并要求改用序号。``--list`` 只列面，不写文件。

抽完会校验输出首 4 字节不是 ``ttcf``（确实不再是集合），并检查表目录是否 4 字节对齐——
Windows 上有个别工具对未对齐的表目录不友好。

退出码：0 成功；1 找不到面 / 面名有歧义 / 输出仍是集合；2 参数错误。
"""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

from fontTools.ttLib import TTCollection


def table_offsets(path: Path) -> list[tuple[str, int, int]]:
    data = path.read_bytes()
    if data[:4] == b"ttcf":
        raise ValueError("输出仍是集合文件（ttcf），异常")
    n = struct.unpack(">H", data[4:6])[0]
    out = []
    for i in range(n):
        p = 12 + 16 * i
        tag = data[p : p + 4].decode("latin-1")
        off, length = struct.unpack(">II", data[p + 8 : p + 16])
        out.append((tag, off, length))
    return out


def pick_face(coll: TTCollection, spec: str) -> int:
    if spec.isdigit():
        index = int(spec)
        if index >= len(coll.fonts):
            raise ValueError(f"面序号越界：{index}（共 {len(coll.fonts)} 面）")
        return index
    hits = [
        i
        for i, f in enumerate(coll.fonts)
        if spec.lower() in (f["name"].getDebugName(1) or "").lower()
    ]
    if len(hits) != 1:
        raise ValueError(f"面名片段 {spec!r} 命中 {hits or '0 个'}，请改用序号")
    return hits[0]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="从 TTC/OTC 抽出单个字面")
    p.add_argument("src", help="TTC / OTC 文件")
    p.add_argument("spec", nargs="?", help="面序号或 family 片段")
    p.add_argument("dst", nargs="?", help="输出文件（.ttf / .otf）")
    p.add_argument("--list", action="store_true", help="只列面")
    args = p.parse_args(argv)

    try:
        coll = TTCollection(args.src, lazy=False)
    except Exception as exc:  # noqa: BLE001
        print(f"读取失败：{exc}", file=sys.stderr)
        return 2

    print(f"集合面数：{len(coll.fonts)}")
    for i, f in enumerate(coll.fonts):
        print(f"  {i}  {f['name'].getDebugName(1)}")
    if args.list:
        return 0
    if not args.spec or not args.dst:
        print("需要给出面与输出文件（或用 --list 只看面）", file=sys.stderr)
        return 2

    try:
        index = pick_face(coll, args.spec)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    font = coll.fonts[index]
    dst = Path(args.dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    font.save(str(dst))

    glyphs = font["maxp"].numGlyphs
    upem = font["head"].unitsPerEm
    cmap = font.getBestCmap()
    print(f"\n抽出第 {index} 面：{font['name'].getDebugName(1)}")
    print(f"  {glyphs} 字形 / UPM {upem} / cmap {len(cmap)} 码位")
    print(f"输出：{dst}（{dst.stat().st_size / 1e6:.1f} MB）")

    try:
        recs = table_offsets(dst)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    bad = [(tag, off) for tag, off, _ in recs if off % 4]
    print(f"表 {len(recs)} 张；未按 4 字节对齐：{bad or '无'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
