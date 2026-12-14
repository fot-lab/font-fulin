# 字面抽取：`extract_face.py`

## 要回答的问题

TTC / OTC 集合里的某一面，怎么变成一个能直接喂给其它工具的单文件。

集合文件在 fontTools 里能用 `TTCollection(...)[i]` 打开，但大量工具（`compare_fonts.py`、
`probe_*`、PIL、浏览器预览、`fc-scan`）只认单面字体；以前的做法是现写三五行脚本另存一份，
集合路径与面号写死在脚本里，换一个集合就得改代码。

## 判据

只做三件事，**不动内容**：

1. 用序号或 family 片段选面（`name` 表 nameID 1，大小写不敏感包含匹配，命中多个则报错并要求用序号）；
2. `font.save()` 另存为单面字体；
3. 自检：输出首 4 字节不是 `ttcf`（确实不再是集合），表目录偏移是否 4 字节对齐。

不子集化、不改轮廓、不改 cmap、不改名字——抽出来的面与集合里那一面等价，`compare_fonts.py`
可以拿它当基准去比。

## 用法

```bash
# 先看有哪些面
.venv/Scripts/python.exe src/ToolAnalyze/extract_face.py <集合>.ttc --list

# 按序号抽
.venv/Scripts/python.exe src/ToolAnalyze/extract_face.py <集合>.ttc 2 face-tw.ttf

# 按 family 片段抽（唯一命中才允许）
.venv/Scripts/python.exe src/ToolAnalyze/extract_face.py ukai.ttc CN ukai-cn.ttf
```

## 输出

先列全部面（序号 + family），再打印被抽那一面的字形数 / UPM / cmap 码位数、输出文件体积，
最后一行给表数量与未对齐的表（正常是「无」）。

## 边界

- **不做子集化**：要减体积去 `build.py` 的子集通道，这里只管「取一面」。
- **CFF 轮廓的 OTC 同样适用**，但 `--list` 只读 family，个别集合的 family 为空，此时用序号。
- **不改数字签名相关的表**：`DSIG` 会原样带过来，抽完签名自然失效，预览与比对不受影响。
- **未按 4 字节对齐**只提示不修——那是 `font.save()` 的输出形态，真要修得重排表目录。

## 实测

`FulinArplKai.ttc`（3 面）：

```
0  FulinArplKai SC-CN
1  FulinArplKai TC-HK
2  FulinArplKai TC-TW
抽出第 2 面：FulinArplKai TC-TW — 26773 字形 / UPM 1024 / cmap 24133 码位
表 18 张；未按 4 字节对齐：无
```
