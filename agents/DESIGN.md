# 设计文档组织原则

`src/` 下的每一个一级子目录，都在 `agents/design/` 下拥有一个同名的 `.md` 文档（如 `src/FontCompiler` ↔ `agents/design/FontCompiler.md`），用于交代该子目录「做什么、为什么这样做、边界在哪」。

命名必须与子目录同名；缺文档即视为待补。

用户明确指定了特例时，按特例处理；未指定时一律遵循本原则。
