# Contributing to the Agent market

Edit the authoritative `clients/<id>/plugin.toml`. Use [the v2 specification](README.md) and [the catalog](COVERAGE.md) to find a similar client. Cite the upstream path and format when adding or changing capabilities.

- `[discover]` identifies the specific Agent; a shared editor directory or a colliding command is not enough. Detection must not modify files or launch a client.
- Declare `[config]` only for a native MCP document the consumer can parse. A directory, a model settings file, and a writable MCP document are not interchangeable. Declare `[gateway]` only if the client accepts the generated HTTP entry.
- For icons, include `icon`, `icon_source`, and the applicable license notice in the package. Omit the icon when redistribution rights are unclear.
- Bump `plugin_version` when changing an existing package. Keep discovery limitations and capability notes in [COVERAGE.md](COVERAGE.md) up to date.

With Python 3.11+ and `blake3` installed, regenerate and check the release artifacts:

```sh
python3 scripts/generate-index.py
python3 scripts/generate-index.py --check
```

Commit the updated manifests, packages and index together. CI also checks the JSON Schema. Test any new write rule against disposable configuration fixtures, never a real user's files.
