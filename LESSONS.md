# LESSONS

错题本：只记踩过的坑与可复用的规避法，不记流水账。

## 2026-12-04 · v3 全量迁移（一次性文本手术脚本）

1. **改键名时别复用原始行**。批量重写 `key = value` 行时，路由用的键改名了（paths→candidates），但 emit 的还是原行原文，产出 `candidates` 路由、`paths` 正文，静默丢字段。规避：重命名键后必须用「新键 + 捕获的 value」重建行，不许直接 carry 原行。
2. **TOML 子表标题别丢**。`[config.type_map]` 迁移时把标题行存进了带键元组、正文存成无键元组，emit 时只挑无键项 → 标题被丢，正文键静默挂到父表下，校验才发现。规避：子表迁移要成对 emit（标题 + 正文同批），写完先 tomllib 重解析断言目标位置存在。
3. **自校验断言要放过「有意变更」的字段**。迁移脚本自检 `new["plugin"] == old["plugin"]`，而 spec_version/plugin_version 本来就要改，断言恒假，浪费两轮排查。规避：比较前先剔除被迁移逻辑有意修改的字段。
4. **macOS 系统 python3 没有 tomllib**（3.11 以下），且 PEP 668 禁 `pip install --user`。这台机器：`python3.13` 有 tomllib；jsonschema/blake3 用 `/tmp` 下 venv（`python3.11 -m venv`）。另：`scripts/generate-index.py` 文件名带连字符，不能 `import`，要 `importlib.util.spec_from_file_location`。
