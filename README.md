# font-fulin

font-fulin 是一个开源字体合集，汇集了多款优秀的开源字体，便于统一管理与使用。

## 收录字体

外部字体以 Git submodule 的形式存放在 `external/` 目录下。

## 使用

仿宋：[FulinSemiFang](../../releases/tag/fulinsemifang-20261215T023309Z)

楷体：[FulinArplKai](../../releases/tag/fulinarplkai-20261215T010734Z)

## 获取源码

如果已经克隆过仓库，可以执行：

```bash
git submodule update --init --recursive
```

或者按需拉取模块。

## 构建

需要 Python 3.12，并在 `.venv` 中安装 `fontmake`、`fonttools`、`skia-pathops`、`ufoLib2`。

FontCompiler 中有对上游工具进行流式化改造的补丁。

## 许可证

各字体遵循其各自的开源许可证，详情请参阅对应字体仓库。
