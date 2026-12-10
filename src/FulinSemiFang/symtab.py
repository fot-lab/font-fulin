"""制表符（U+2500–257F）落位表：数值固定，构建时只查表、不再拟合。

数据从 ChillKai 的 ``external/Chillkai-release/ChillKai/ChillKai.ttf`` 量得，
量法与复现见 ``src/ToolAnalyze/probe_symtab_centers.py``。四条规矩：

1. **统一缩放**。全部 128 个字共用一个缩放系数（现为 1.00000），细线格子
   998×998（量自 ``┼``）与粗线/双线 1000×1000（量自 ``╋`` / ``╬``）之间的
   两单位差，交给第 3 条的裁剪吃掉。不再按线型分套放大：``╼ ╾ ╽ ╿ ┍ ┎`` 这类
   粗细搭接的字形是从两根基笔拼出来的，出发点只有一个放大率，拼出来的粗细过渡
   才不会在接缝处错位；整张表的竖线/横线也才同进退。
   确有个别字需要例外时，写进 :data:`SCALE_OVERRIDES`，不要动主表。
2. **带心一律到 500**。横向带（``─``、``━`` 这种）的 y 中心、竖向带（``│``、
   ``┃``）的 x 中心，按下表移到格子的 500。粗细线要互相接得住，对齐中心比
   对齐包围盒可靠：``━`` 的横带在源文件里比粗线转角厚 11.5 单位，靠自己的 ``dy``
   补回来，接起来才没有台阶。没有带的轴（整格贯穿的线、半臂的长度轴）改为
   把格子对到 0…1000，不去挪它。
3. **裁剪挡位 996，全表共用**。对齐后墨迹最多外溢 2.0 单位（转角的长臂、``╶ ╺``
   的外端），所以统一裁掉 ``[2, 998]`` 以外的部分，再把 996 见方等比例放大回
   1000。细线那 1 单位的内缩也由这一刀补平，所以不需要分套放大。
4. **笔画截面归一到各线型唯一的模数**。源里细线其实有两套：纯细线 30.2/32.2，
   而粗细混线型的细臂、``╴╵╶╷`` 半格按 40 模数画（横 41.2、竖 40.2），直接
   落地会让 ``─┞─`` 那一格的横线厚出 11 单位。:func:`_normalize` 在缩放之后、
   外扩之前把这些细臂削回细线模数，双条也对齐到位；削量关于带心对称，削完
   仍然对 350 / 500。虚线族（``┄┅┆┇┈┉┊┋╌╍╎╏``）不参与，见 :data:`_NO_NORMALIZE`。
   之后 :func:`_clean` 收尾：合并重叠轮廓、把墨迹收进外扩框、丢掉亚单位毛刺
   （源里 ``╗ ╡ ╪`` 是两片重叠墨，重叠处会剩 1 单位厚残片，外扩时跑到格边外）。

``PLACEMENTS[cp] = (sx, sy, dx, dy)``：源字形坐标 → 格子坐标（0…1000，y 自下向上）。
最后一步 :func:`to_font` 把格子坐标落到成品的 em 框 ``−150…850``。
"""

from __future__ import annotations

import pathops
from fontTools.pens.ttGlyphPen import TTGlyphPen

# 格子边长与裁剪挡位。CROP 是全局唯一值：细线、粗线、双线以及所有混线型共用
# 同一个放大率，这样粗细线搭接处不会错位；不要拆成 per-style 的挡位。
CELL = 1000
CROP = 996
PAD = (CELL - CROP) / 2  # = 2.0
CROP_SCALE = CELL / CROP  # = 1.004016

# 成品 em 框（OS/2 sTypoDescender … sTypoAscender）
CELL_BOTTOM = -150
CELL_TOP = 850

# 出格外扩。裁剪只保证「不超过格边」，两字严格对边相接时会被渲染器的 hinting
# 各向内收半个像素，缝就出来了（实测 96/192/384 px 双线表都会断）。所以贴边的
# 墨迹统一再外扩 BLEED，相邻字互相压边。只加长、不加粗，中心不变。
BLEED = 10.0
BAND = 24.0  # 边缘带宽度，须明显大于 BLEED，平移后仍与原墨迹连着

# 源字形坐标 → 格子坐标（0…1000）
PLACEMENTS: dict[int, tuple[float, float, float, float]] = {
    0x2500: ( 1.00000,  1.00000,     1.000,   201.000),  # ─ light|light
    0x2501: ( 1.00000,  1.00000,     0.000,   189.000),  # ━ heavy|heavy
    0x2502: ( 1.00000,  1.00000,     0.000,   200.000),  # │ light|light
    0x2503: ( 1.00000,  1.00000,     0.000,   200.000),  # ┃ heavy|heavy
    0x2504: ( 1.00000,  1.00000,     1.000,   200.500),  # ┄ light|light
    0x2505: ( 1.00000,  1.00000,     0.000,   200.500),  # ┅ heavy|heavy
    0x2506: ( 1.00000,  1.00000,     0.000,   200.000),  # ┆ light|light
    0x2507: ( 1.00000,  1.00000,     0.000,   200.000),  # ┇ heavy|heavy
    0x2508: ( 1.00000,  1.00000,     1.000,   200.500),  # ┈ light|light
    0x2509: ( 1.00000,  1.00000,     0.000,   200.500),  # ┉ heavy|heavy
    0x250A: ( 1.00000,  1.00000,     0.000,   200.000),  # ┊ light|light
    0x250B: ( 1.00000,  1.00000,     0.000,   200.000),  # ┋ heavy|heavy
    0x250C: ( 1.00000,  1.00000,     1.000,   201.000),  # ┌ light|light
    0x250D: ( 1.00000,  1.00000,     0.000,   200.500),  # ┍ light|heavy
    0x250E: ( 1.00000,  1.00000,     0.000,   200.500),  # ┎ heavy|light
    0x250F: ( 1.00000,  1.00000,     0.000,   200.500),  # ┏ heavy|heavy
    0x2510: ( 1.00000,  1.00000,     0.000,   201.000),  # ┐ light|light
    0x2511: ( 1.00000,  1.00000,     0.000,   200.500),  # ┑ light|heavy
    0x2512: ( 1.00000,  1.00000,     0.000,   200.500),  # ┒ heavy|light
    0x2513: ( 1.00000,  1.00000,     0.000,   200.500),  # ┓ heavy|heavy
    0x2514: ( 1.00000,  1.00000,     1.000,   201.000),  # └ light|light
    0x2515: ( 1.00000,  1.00000,     0.000,   200.500),  # ┕ light|heavy
    0x2516: ( 1.00000,  1.00000,     0.000,   200.500),  # ┖ heavy|light
    0x2517: ( 1.00000,  1.00000,     0.000,   200.500),  # ┗ heavy|heavy
    0x2518: ( 1.00000,  1.00000,     0.000,   201.000),  # ┘ light|light
    0x2519: ( 1.00000,  1.00000,     0.000,   200.500),  # ┙ light|heavy
    0x251A: ( 1.00000,  1.00000,     0.000,   200.500),  # ┚ heavy|light
    0x251B: ( 1.00000,  1.00000,     0.000,   200.500),  # ┛ heavy|heavy
    0x251C: ( 1.00000,  1.00000,     1.000,   201.000),  # ├ light|light
    0x251D: ( 1.00000,  1.00000,    -0.750,   200.500),  # ┝ light|heavy
    0x251E: ( 1.00000,  1.00000,     0.000,   200.500),  # ┞ heavy|light
    0x251F: ( 1.00000,  1.00000,     0.000,   200.500),  # ┟ heavy|light
    0x2520: ( 1.00000,  1.00000,     0.000,   200.500),  # ┠ heavy|light
    0x2521: ( 1.00000,  1.00000,     0.000,   200.500),  # ┡ heavy|heavy
    0x2522: ( 1.00000,  1.00000,     0.000,   200.500),  # ┢ heavy|heavy
    0x2523: ( 1.00000,  1.00000,     0.000,   200.500),  # ┣ heavy|heavy
    0x2524: ( 1.00000,  1.00000,     0.000,   201.000),  # ┤ light|light
    0x2525: ( 1.00000,  1.00000,    -0.504,   200.500),  # ┥ light|heavy
    0x2526: ( 1.00000,  1.00000,     0.000,   200.500),  # ┦ heavy|light
    0x2527: ( 1.00000,  1.00000,     0.000,   200.500),  # ┧ heavy|light
    0x2528: ( 1.00000,  1.00000,     0.000,   200.500),  # ┨ heavy|light
    0x2529: ( 1.00000,  1.00000,     0.000,   200.500),  # ┩ heavy|heavy
    0x252A: ( 1.00000,  1.00000,     0.000,   200.500),  # ┪ heavy|heavy
    0x252B: ( 1.00000,  1.00000,     0.000,   200.500),  # ┫ heavy|heavy
    0x252C: ( 1.00000,  1.00000,     0.000,   201.000),  # ┬ light|light
    0x252D: ( 1.00000,  1.00000,     0.000,   200.500),  # ┭ light|heavy
    0x252E: ( 1.00000,  1.00000,     0.000,   200.500),  # ┮ light|heavy
    0x252F: ( 1.00000,  1.00000,     0.000,   200.500),  # ┯ light|heavy
    0x2530: ( 1.00000,  1.00000,     0.500,   200.500),  # ┰ heavy|light
    0x2531: ( 1.00000,  1.00000,     0.000,   200.500),  # ┱ heavy|heavy
    0x2532: ( 1.00000,  1.00000,     0.000,   200.500),  # ┲ heavy|heavy
    0x2533: ( 1.00000,  1.00000,     0.000,   200.500),  # ┳ heavy|heavy
    0x2534: ( 1.00000,  1.00000,     0.000,   201.000),  # ┴ light|light
    0x2535: ( 1.00000,  1.00000,     0.000,   200.500),  # ┵ light|heavy
    0x2536: ( 1.00000,  1.00000,     0.000,   200.500),  # ┶ light|heavy
    0x2537: ( 1.00000,  1.00000,     0.000,   200.500),  # ┷ light|heavy
    0x2538: ( 1.00000,  1.00000,     0.000,   200.500),  # ┸ heavy|light
    0x2539: ( 1.00000,  1.00000,     0.000,   200.500),  # ┹ heavy|heavy
    0x253A: ( 1.00000,  1.00000,     0.000,   200.500),  # ┺ heavy|heavy
    0x253B: ( 1.00000,  1.00000,     0.000,   200.500),  # ┻ heavy|heavy
    0x253C: ( 1.00000,  1.00000,     0.000,   201.000),  # ┼ light|light
    0x253D: ( 1.00000,  1.00000,     0.000,   200.500),  # ┽ light|heavy
    0x253E: ( 1.00000,  1.00000,     0.000,   200.500),  # ┾ light|heavy
    0x253F: ( 1.00000,  1.00000,    -0.250,   200.500),  # ┿ light|heavy
    0x2540: ( 1.00000,  1.00000,     0.000,   200.500),  # ╀ heavy|light
    0x2541: ( 1.00000,  1.00000,     0.000,   200.500),  # ╁ heavy|light
    0x2542: ( 1.00000,  1.00000,     0.500,   200.500),  # ╂ heavy|light
    0x2543: ( 1.00000,  1.00000,     0.000,   200.500),  # ╃ heavy|heavy
    0x2544: ( 1.00000,  1.00000,     0.000,   200.500),  # ╄ heavy|heavy
    0x2545: ( 1.00000,  1.00000,     0.000,   200.500),  # ╅ heavy|heavy
    0x2546: ( 1.00000,  1.00000,     0.000,   200.500),  # ╆ heavy|heavy
    0x2547: ( 1.00000,  1.00000,     0.000,   200.500),  # ╇ heavy|heavy
    0x2548: ( 1.00000,  1.00000,     0.000,   200.500),  # ╈ heavy|heavy
    0x2549: ( 1.00000,  1.00000,     0.500,   200.500),  # ╉ heavy|heavy
    0x254A: ( 1.00000,  1.00000,     0.000,   200.500),  # ╊ heavy|heavy
    0x254B: ( 1.00000,  1.00000,     0.000,   200.500),  # ╋ heavy|heavy
    0x254C: ( 1.00000,  1.00000,     1.000,   200.500),  # ╌ light|light
    0x254D: ( 1.00000,  1.00000,     0.000,   200.500),  # ╍ heavy|heavy
    0x254E: ( 1.00000,  1.00000,     0.000,   200.000),  # ╎ light|light
    0x254F: ( 1.00000,  1.00000,     0.000,   200.000),  # ╏ heavy|heavy
    0x2550: ( 1.00000,  1.00000,     0.000,   201.000),  # ═ double|double
    0x2551: ( 1.00000,  1.00000,     0.000,   200.000),  # ║ double|double
    0x2552: ( 1.00000,  1.00000,     0.000,   200.500),  # ╒ light|double
    0x2553: ( 1.00000,  1.00000,     0.000,   200.500),  # ╓ double|light
    0x2554: ( 1.00000,  1.00000,     0.000,   200.500),  # ╔ double|double
    0x2555: ( 1.00000,  1.00000,     0.500,   200.500),  # ╕ light|double
    0x2556: ( 1.00000,  1.00000,     0.000,   200.500),  # ╖ double|light
    0x2557: ( 1.00000,  1.00000,     0.000,   200.500),  # ╗ double|double
    0x2558: ( 1.00000,  1.00000,     0.000,   200.500),  # ╘ light|double
    0x2559: ( 1.00000,  1.00000,     0.000,   200.500),  # ╙ double|light
    0x255A: ( 1.00000,  1.00000,     0.000,   200.500),  # ╚ double|double
    0x255B: ( 1.00000,  1.00000,     0.000,   200.500),  # ╛ light|double
    0x255C: ( 1.00000,  1.00000,     0.000,   200.500),  # ╜ double|light
    0x255D: ( 1.00000,  1.00000,     0.000,   200.500),  # ╝ double|double
    0x255E: ( 1.00000,  1.00000,     1.000,   201.000),  # ╞ light|double
    0x255F: ( 1.00000,  1.00000,     0.000,   200.500),  # ╟ double|light
    0x2560: ( 1.00000,  1.00000,     0.000,   200.500),  # ╠ double|double
    0x2561: ( 1.00000,  1.00000,     0.000,   201.000),  # ╡ light|double
    0x2562: ( 1.00000,  1.00000,     0.000,   200.500),  # ╢ double|light
    0x2563: ( 1.00000,  1.00000,     0.000,   200.500),  # ╣ double|double
    0x2564: ( 1.00000,  1.00000,     0.000,   200.500),  # ╤ light|double
    0x2565: ( 1.00000,  1.00000,     0.000,   200.500),  # ╥ double|light
    0x2566: ( 1.00000,  1.00000,     0.000,   200.500),  # ╦ double|double
    0x2567: ( 1.00000,  1.00000,     0.000,   200.500),  # ╧ light|double
    0x2568: ( 1.00000,  1.00000,     0.000,   200.500),  # ╨ double|light
    0x2569: ( 1.00000,  1.00000,     0.000,   200.500),  # ╩ double|double
    0x256A: ( 1.00000,  1.00000,     0.000,   201.000),  # ╪ light|double
    0x256B: ( 1.00000,  1.00000,     0.000,   200.500),  # ╫ double|light
    0x256C: ( 1.00000,  1.00000,     0.000,   200.500),  # ╬ double|double
    0x256D: ( 1.00000,  1.00000,    -0.500,   201.500),  # ╭ light|light
    0x256E: ( 1.00000,  1.00000,     0.000,   201.500),  # ╮ light|light
    0x256F: ( 1.00000,  1.00000,     0.000,   201.500),  # ╯ light|light
    0x2570: ( 1.00000,  1.00000,    -1.645,   201.500),  # ╰ light|light
    0x2571: ( 1.00000,  1.00000,     1.000,   200.000),  # ╱ light|light
    0x2572: ( 1.00000,  1.00000,     1.000,   200.000),  # ╲ light|light
    0x2573: ( 1.00000,  1.00000,     0.848,   200.154),  # ╳ double|double
    0x2574: ( 1.00000,  1.00000,     0.000,   638.500),  # ╴ heavy|heavy
    0x2575: ( 1.00000,  1.00000,     0.000,   200.000),  # ╵ light|light
    0x2576: ( 1.00000,  1.00000,     1.000,   200.500),  # ╶ light|light
    0x2577: ( 1.00000,  1.00000,     0.000,   200.000),  # ╷ light|light
    0x2578: ( 1.00000,  1.00000,     0.000,   200.500),  # ╸ heavy|heavy
    0x2579: ( 1.00000,  1.00000,     0.000,   200.000),  # ╹ heavy|heavy
    0x257A: ( 1.00000,  1.00000,     0.000,   200.500),  # ╺ heavy|heavy
    0x257B: ( 1.00000,  1.00000,     0.000,   200.000),  # ╻ heavy|heavy
    0x257C: ( 1.00000,  1.00000,     0.000,   200.500),  # ╼ heavy|heavy
    0x257D: ( 1.00000,  1.00000,     0.000,   200.000),  # ╽ heavy|heavy
    0x257E: ( 1.00000,  1.00000,     0.000,   200.500),  # ╾ heavy|heavy
    0x257F: ( 1.00000,  1.00000,     0.000,   200.000),  # ╿ heavy|heavy
}

# 个别字形的例外参数，格式同 PLACEMENTS 的 (sx, sy, dx, dy)。
# 主表一律统一缩放；只有当某个字确实接不住邻居、而改主表会连累全表时才往这里加，
# 加的时候必须在 agents/design/FulinSemiFang.md 记一句原因与实测数值。
SCALE_OVERRIDES: dict[int, tuple[float, float, float, float]] = {}

# 源字形本身画错的几个：用直笔的半格拼出来。值 = ((借用的直笔码位, 裁剪范围), …)。
# 只在源字形违反自己的线型时用，纯粹为了「接得上」，不改设计：
#   ╴ 源字落在基线下 (−180…−97)、厚 83、横跨 14…986，不是细横左半 → 用 ─ 左半；
#   ╼ ╾ ╽ ╿ 是「细+粗」混线型，源文件整根画成粗线 → 按各自线型各取一半。
_HALF = {
    "left": (0.0, 0.0, 500.0, 1000.0),
    "right": (500.0, 0.0, 1000.0, 1000.0),
    "top": (0.0, 500.0, 1000.0, 1000.0),
    "bottom": (0.0, 0.0, 1000.0, 500.0),
}
PARTS: dict[int, tuple[tuple[int, str], ...]] = {
    0x2574: ((0x2500, "left"),),  # ╴ 细左
    0x257C: ((0x2500, "left"), (0x2501, "right")),  # ╼ 细左 + 粗右
    0x257D: ((0x2502, "top"), (0x2503, "bottom")),  # ╽ 细上 + 粗下
    0x257E: ((0x2501, "left"), (0x2500, "right")),  # ╾ 粗左 + 细右
    0x257F: ((0x2503, "top"), (0x2502, "bottom")),  # ╿ 粗上 + 细下
}

# 源字形「成套尺寸」互相打架的：直接按双线那一套的尺寸重画（坐标为成品 em 框，
# x 0…1000、y −150…850，与 PLACEMENTS 的格子坐标不同）。
#   ═ 源双横条厚 31/30，而双线的转角/十字/虚线一律 40/41 厚（带心同为 350）。
#   不归一的话，每个格边都会出现 9~10 单位的台阶；重画成 290…331 / 370…410，
#   与 ╔ ╦ ╬ 的水平臂完全重合。
_REBUILD: dict[int, tuple[tuple[float, float, float, float], ...]] = {
    0x2550: ((0.0, 290.3, 1000.0, 331.4), (0.0, 369.6, 1000.0, 409.7)),
}

# 笔画截面标准（成品 em 框坐标，字体单位）。四套模数必须各自唯一，否则相接处出台阶：
#   细线  横 334.9…365.1（30.2）、竖 483.9…516.1（32.2）；
#   粗线  横 290.8…409.2、竖 440.8…559.2（均 118.4）；
#   双线  横 290.8…331.4 + 369.6…409.2、竖 440.8…480.9 + 520.1…559.2。
_LIGHT_H = (334.9, 365.1)
_LIGHT_V = (483.9, 516.1)
_HEAVY_H = (290.8, 409.2)
_HEAVY_V = (440.8, 559.2)
_DOUBLE_H = ((290.3, 331.4), (369.6, 409.7))
_DOUBLE_V = ((440.8, 480.9), (520.1, 559.2))

# 源里细线用了两套模数：纯细线（─ │ ├ ┼ ┌ …）是 30.2/32.2，而**粗细混线型的细臂**
# 和 ╴╵╶╷ 半格一律按 40 模数画（横 41.2、竖 40.2）。于是 `─┞─` 这一行里，┞ 那一格
# 的横线会比左右两格厚出 11 单位，就是「转角轻微但可见的对不齐」。
# 这里把 40 模数的细臂削回细线模数：只削该臂外缘、且只在垂直方向没有墨迹的那一侧削，
# 削量关于带心对称，故削完仍然对 350 / 500。
NORMALIZE_STROKES = True

# 虚线族与圆角不参与归一：虚线是单根 40 厚的（╌ ╍ ╎ ╏ 甚至不是双条）、且不与实线
# 搭接；圆角 ╭╮╯╰ 是圆弧设计，臂身本来就在自然变厚。两者都留作单独议题。
_NO_NORMALIZE = (
    set(range(0x2504, 0x250C)) | set(range(0x254C, 0x2550)) | set(range(0x256D, 0x2571))
)

_EDGE_PROBE = {
    "左": (0.0, 0.0, 6.0, 1000.0),
    "右": (994.0, 0.0, 1000.0, 1000.0),
    "下": (-4.0, -150.0, 1004.0, -144.0),
    "上": (-4.0, 844.0, 1004.0, 850.0),
}


def to_font(x: float, y: float) -> tuple[float, float]:
    """格子坐标（0…1000）→ 成品坐标（em 框 −150…850，横向 0…1000）。"""
    return (500 + CROP_SCALE * (x - 500), 350 + CROP_SCALE * (y - 500))


def clip_box() -> tuple[float, float, float, float]:
    """裁剪框（格子坐标）：挡位 996 时是 (2, 2, 998, 998)。"""
    return (PAD, PAD, CELL - PAD, CELL - PAD)


def _rect(x0: float, y0: float, x1: float, y1: float) -> pathops.Path:
    path = pathops.Path()
    pen = path.getPen()
    pen.moveTo((x0, y0))
    pen.lineTo((x1, y0))
    pen.lineTo((x1, y1))
    pen.lineTo((x0, y1))
    pen.closePath()
    return path


def placement(cp: int) -> tuple[float, float, float, float]:
    """该码位的落位参数；SCALE_OVERRIDES 里的字优先。"""
    return SCALE_OVERRIDES.get(cp, PLACEMENTS[cp])


def parts_of(cp: int) -> tuple[tuple[int, tuple[float, float, float, float] | None], ...]:
    """该码位由哪几段直笔拼成，以及每段在格子坐标里要裁的范围。"""
    if cp in PARTS:
        return tuple((base, _HALF[half]) for base, half in PARTS[cp])
    return ((cp, None),)


def _edge_spans(outline: pathops.Path, side: str) -> list[tuple[float, float]]:
    """贴边带内的墨迹区间：左右边返回 y 区间，上下边返回 x 区间（已合并相邻）。"""
    part = pathops.Path()
    pathops.intersection(outline.contours, _rect(*_EDGE_PROBE[side]).contours, part.getPen())
    horiz = side in ("左", "右")
    spans = []
    for contour in part.contours:
        bounds = contour.bounds
        if not bounds:
            continue
        spans.append((bounds[1], bounds[3]) if horiz else (bounds[0], bounds[2]))
    spans.sort()
    merged: list[tuple[float, float]] = []
    for lo, hi in spans:
        if merged and lo - merged[-1][1] < 0.8:
            merged[-1] = (merged[-1][0], hi)
        else:
            merged.append((lo, hi))
    return [m for m in merged if m[1] - m[0] > 0.5]


def _band(side: str, lo: float, hi: float, limit: tuple[float, float]) -> pathops.Path:
    """臂上的一段截面矩形：横臂取「x 限制 × (lo,hi)」，竖臂反之。"""
    if side in ("左", "右"):
        return _rect(limit[0], lo, limit[1], hi)
    return _rect(lo, limit[0], hi, limit[1])


def _clip_stats(outline: pathops.Path, band: pathops.Path, keep: bool) -> pathops.Path:
    out = pathops.Path()
    if keep:
        pathops.union([outline, band], out.getPen())
    else:
        pathops.difference(outline.contours, band.contours, out.getPen())
    return out


def _zone(side: str, limit: tuple[float, float]) -> pathops.Path:
    """该臂所在的半格区域（截面上取整个厚度方向，长度上取到垂直笔画为止）。

    范围一律止于 em 框的格边：越出格子是 :func:`_bleed` 的事，归一阶段先越出
    去，外扩再叠一次就变成 20 单位（实测 ``╗ ╞ ╡ ╪`` 就是这样多出来的 10）。
    """
    if side in ("左", "右"):
        return _rect(limit[0], float(CELL_BOTTOM), limit[1], float(CELL_TOP))
    return _rect(0.0, limit[0], float(CELL), limit[1])


def _normalize(outline: pathops.Path) -> pathops.Path:
    """把 40 模数的细臂削回细线模数，双条对齐到标准双线截面；带心不动。"""
    spans = {side: _edge_spans(outline, side) for side in _EDGE_PROBE}
    vertical = [s for side in ("下", "上") for s in spans[side]]
    horizontal = [s for side in ("左", "右") for s in spans[side]]
    vx = (min(a for a, _ in vertical), max(b for _, b in vertical)) if vertical else None
    hy = (min(a for a, _ in horizontal), max(b for _, b in horizontal)) if horizontal else None

    for side in ("左", "右", "下", "上"):
        intervals = spans[side]
        if not intervals:
            continue
        horiz = side in ("左", "右")
        perp = vx if horiz else hy
        # 归一只负责「把笔画摆到标准截面」，不负责越界：范围止于格边，
        # 越出的 BLEED 交给 _bleed 一次性做，两处叠加就会越 20 单位。
        out_lo, out_hi = (0.0, float(CELL)) if horiz else (float(CELL_BOTTOM), float(CELL_TOP))
        if perp is None:
            limit = (out_lo, out_hi)
        elif side in ("左", "下"):
            limit = (out_lo, perp[0] - 0.5)
        else:
            limit = (perp[1] + 0.5, out_hi)
        if limit[1] - limit[0] < 1.0:
            continue
        center = 350.0 if horiz else 500.0
        light = _LIGHT_H if horiz else _LIGHT_V
        heavy = _HEAVY_H if horiz else _HEAVY_V
        canon = _DOUBLE_H if horiz else _DOUBLE_V

        if len(intervals) == 1:  # 单条臂
            lo, hi = intervals[0]
            if abs((lo + hi) / 2 - center) > 2.5:  # 不在带心上（斜线、圆角），不动
                continue
            width = hi - lo
            if abs(width - (light[1] - light[0])) <= 12.0:
                target = light  # 细臂（含源里 41.2 / 40.2 那一套模数）
            elif abs(width - (heavy[1] - heavy[0])) <= 12.0:
                target = heavy  # 粗臂（源里混线型比 ━ ┃ 各厚 1 单位）
            else:
                continue
            if abs(width - (target[1] - target[0])) < 0.4:
                continue
            # 只保留该半格内的标准截面，其余（含源里 1 单位的歪斜）一律削掉
            trimmed = _clip_stats(outline, _zone(side, limit), keep=False)
            kept = pathops.Path()
            pathops.intersection(outline.contours, _band(side, *target, limit).contours, kept.getPen())
            merged = pathops.Path()
            pathops.union([trimmed, kept], merged.getPen())
            outline = merged
            continue

        if len(intervals) == 2:  # 双条：逐条对齐标准截面
            if abs(intervals[0][0] - canon[0][0]) > 3 or abs(intervals[1][1] - canon[1][1]) > 3:
                continue
            for (lo, hi), (c_lo, c_hi) in zip(intervals, canon):
                if lo < c_lo - 0.4:
                    outline = _clip_stats(outline, _band(side, lo, c_lo, limit), keep=False)
                elif lo > c_lo + 0.4:
                    outline = _clip_stats(outline, _band(side, c_lo, lo, limit), keep=True)
                if hi > c_hi + 0.4:
                    outline = _clip_stats(outline, _band(side, c_hi, hi, limit), keep=False)
                elif hi < c_hi - 0.4:
                    outline = _clip_stats(outline, _band(side, hi, c_hi, limit), keep=True)
    return outline


def _bleed(outline: pathops.Path) -> pathops.Path:
    """把贴住 em 框四边的墨迹整体外扩 BLEED：只延长贴边的笔画，不碰格内的笔画。

    四边与四个拐角各取一块，**全部从外扩前的墨迹上截取再平移**。按边逐次叠加
    到 outline 上的写法会让拐角落在两条边带里各平移一次，越出 20 单位；拐角
    另给一块斜向平移，才既只越 BLEED、又不留对角缺口（四格交汇处会露白点）。
    """
    x0, y0 = 0.0, float(CELL_BOTTOM)
    x1, y1 = float(CELL), float(CELL_TOP)
    t = BLEED
    zones = (
        ((x0, y1 - BAND, x1, y1), (0.0, t)),           # 贴上边
        ((x0, y0, x1, y0 + BAND), (0.0, -t)),          # 贴下边
        ((x0, y0, x0 + BAND, y1), (-t, 0.0)),          # 贴左边
        ((x1 - BAND, y0, x1, y1), (t, 0.0)),           # 贴右边
        ((x0, y1 - BAND, x0 + BAND, y1), (-t, t)),     # 左上角
        ((x1 - BAND, y1 - BAND, x1, y1), (t, t)),      # 右上角
        ((x0, y0, x0 + BAND, y0 + BAND), (-t, -t)),    # 左下角
        ((x1 - BAND, y0, x1, y0 + BAND), (t, -t)),     # 右下角
    )
    source = pathops.Path()
    source.addPath(outline)  # 快照：各块都基于外扩前的墨迹，互不叠加
    parts = []
    for rect, (tx, ty) in zones:
        part = pathops.Path()
        pathops.intersection(source.contours, _rect(*rect).contours, part.getPen())
        if not part.bounds:
            continue
        parts.append(part.transform(1, 0, 0, 1, tx, ty))
    for part in parts:
        outline.addPath(part)
    return outline


def _clean(outline: pathops.Path) -> pathops.Path:
    """收尾清理：合并重叠轮廓、墨迹收进外扩框、丢掉亚单位的毛刺。

    源里若干字（``╗ ╡ ╪``）本身是两片重叠墨，搬进格子后重叠处会剩下 1 单位厚的
    长条；外扩时它们又被平移一次，于是有 1 单位宽的墨跑到格边外 15–20 单位。宽度
    不足 1.2 单位的轮廓一律视作这类毛刺丢掉——成套笔画没有这么细的东西。
    """
    merged = pathops.Path()
    try:
        pathops.union(list(outline.contours), merged.getPen())
    except Exception:  # 极端自交时退回原样，交由裁剪兜底
        merged.addPath(outline)
    box = _rect(-BLEED, CELL_BOTTOM - BLEED, CELL + BLEED, CELL_TOP + BLEED)
    inside = pathops.Path()
    pathops.intersection(merged.contours, box.contours, inside.getPen())
    out = pathops.Path()
    for contour in inside.contours:
        b = contour.bounds
        if not b:
            continue
        if min(b[2] - b[0], b[3] - b[1]) < 1.2:  # 亚单位毛刺
            continue
        out.addPath(contour)
    return out if out.bounds else inside


def path(glyph_set, cmap, cp: int) -> pathops.Path | None:
    """把一个制表符搬进 1 em 格子：缩放 → 对齐中心 → 裁剪 → 放大到 1000 → 削平 40 模数细臂 → 外扩 → 收尾清理。"""
    normalize = NORMALIZE_STROKES and cp not in _NO_NORMALIZE
    rebuilt = _REBUILD.get(cp)
    if rebuilt is not None:  # 成套尺寸打架的字：直接按成品框坐标重画，不取源字形
        outline = pathops.Path()
        for rect in rebuilt:
            outline.addPath(_rect(*rect))
        return _clean(_bleed(_normalize(outline) if normalize else outline))

    merged = pathops.Path()
    for base_cp, clip in parts_of(cp):
        sx, sy, dx, dy = placement(base_cp)
        name = cmap.get(base_cp)
        if name is None:
            continue
        piece = pathops.Path()
        glyph_set[name].draw(piece.getPen())
        if not piece.bounds:
            continue
        piece = piece.transform(sx, 0, 0, sy, dx, dy)  # 源坐标 → 格子坐标
        if clip is not None:  # 只留半格（混线型、坏字形）
            cut = pathops.Path()
            pathops.intersection(piece.contours, _rect(*clip).contours, cut.getPen())
            piece = cut
        if piece.bounds:
            merged.addPath(piece)

    if not merged.bounds:
        return merged
    x0, y0, x1, y1 = clip_box()  # 统一裁剪挡位
    clipped = pathops.Path()
    pathops.intersection(merged.contours, _rect(x0, y0, x1, y1).contours, clipped.getPen())
    if not clipped.bounds:
        return clipped
    a, b = to_font(0.0, 0.0)  # to_font 是等比 + 平移，直接写成仿射
    final = clipped.transform(CROP_SCALE, 0, 0, CROP_SCALE, a, b)
    return _clean(_bleed(_normalize(final) if normalize else final))


def build_glyph(glyph_set, cmap, cp: int):
    """返回可直接塞进 glyf 的 TTGlyph；空字形返回 None。"""
    outline = path(glyph_set, cmap, cp)
    if outline is None or not outline.bounds:
        return None
    pen = TTGlyphPen(None)
    outline.draw(pen)
    return pen.glyph()


def describe() -> str:
    """给构建日志用的一句话。"""
    return (
        f"统一缩放 1.000（细线 998 与粗线/双线 1000 的差由裁剪补平）+ 带心对齐 500"
        f" + 统一裁剪 {CROP} + 笔画截面归一（细 30.2/32.2）+ 贴边外扩 {BLEED:g}"
        f" + 收尾清理（合并重叠、收进外扩框、去亚单位毛刺）"
    )
