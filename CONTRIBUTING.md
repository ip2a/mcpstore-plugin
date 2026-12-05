# Contributing to the Agent market

Edit the authoritative `clients/<id>/plugin.toml`. Use [the v3 specification](README.md) and [the catalog](COVERAGE.md) to find a similar client. Cite the upstream path and format when adding or changing capabilities.

- `[discover]` identifies the specific Agent; a shared editor directory or a colliding command is not enough. Detection must not modify files or launch a client.
- Declare a `[[documents]]` entry only for a native MCP document the consumer can parse, one entry per coexisting file — a candidates group is an ordered fallback for ONE logical document (e.g. Kimi's new-then-legacy `mcp.json`), while files that are read simultaneously live in separate documents. A directory, a model settings file, and a writable MCP document are not interchangeable. Scope each locator honestly (`user` / `project_local` / `project_shared`) and set creation flags only where a missing file or table can legitimately be created. Do not declare access permissions: locators describe query positions and table shapes, while the host owns editability and applies OS file permissions. Reference an `[import_profiles]` / `[gateway_profiles]` rule only if the client accepts the mapped import or the generated HTTP entry.
- For icons, include `icon`, `icon_source`, and the applicable license notice in the package. Omit the icon when redistribution rights are unclear.
- Bump `plugin_version` when changing an existing package. Keep discovery limitations and capability notes in [COVERAGE.md](COVERAGE.md) up to date.

With Python 3.11+ and `blake3` installed, regenerate and check the release artifacts:

```sh
python3 scripts/generate-index.py
python3 scripts/generate-index.py --check
```

Commit the updated manifests, packages and index together. CI also checks the JSON Schema. Test any new write rule against disposable configuration fixtures, never a real user's files.
