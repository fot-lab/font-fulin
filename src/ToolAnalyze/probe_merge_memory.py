"""测量 FulinSemiFang build_weight 各阶段的峰值工作集。

阶段：打开 base/donor -> 计算韩文码位 -> subset donor -> Merger.merge -> save。
只读取成品 TTF，产物不做落盘（save 到 tmp 路径后删除）。
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "src" / "FulinSemiFang"))

from fontTools.ttLib import TTFont  # noqa: E402

from FontCompiler.memory import peak_working_set_mb  # noqa: E402
from FulinSemiFang.build import hangul_codepoints, subset_donor  # noqa: E402
from fontTools.merge import Merger, Options  # noqa: E402

BASE = ROOT / "tmp/semifang-real/dist-patch/FulinSemiFang-Regular.ttf"
DONOR = ROOT / "external/Gowun-Batang/fonts/ttf/GowunBatang-Regular.ttf"
OUT = ROOT / "tmp/semifang-real/probe-merge-out.ttf"


def mark(stage: str, started: float) -> None:
    print(
        f"{stage:<28} step={time.perf_counter() - started:6.1f}s "
        f"peak={peak_working_set_mb()}MB",
        flush=True,
    )


def main() -> None:
    started = time.perf_counter()
    print("baseline", peak_working_set_mb(), flush=True)
    base = TTFont(BASE)
    donor = TTFont(DONOR)
    mark("after open TTFont", started)

    codepoints = hangul_codepoints(base, donor)
    mark("after hangul_codepoints", started)
    subset_donor(donor, codepoints)
    mark("after subset_donor", started)

    merged = Merger(options=Options(drop_tables=["DSIG"])).merge([base, donor])
    mark("after Merger.merge", started)

    merged.save(OUT)
    mark("after save", started)

    base.close()
    donor.close()
    OUT.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
