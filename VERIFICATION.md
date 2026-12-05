# Verification notes

For the 93-client catalog, see [COVERAGE.md](COVERAGE.md). The sections below record the earlier eight-client pilot only.

Maintainer-side evidence for the plugin manifests in `clients/`. Nothing here
ships in the packages (`generate-index.py` zips `clients/<id>/` only); it is
the record of what was checked, against which source, before publishing.

## Method

Each manifest was verified against the Magpie source tree (v0.1.4757,
`internal/library/targets.go` `targetOf` + `internal/library/mcp.go` format
writers), which itself cites the agent's own docs or source for every path and
field shape. Magpie is a maintainer-side reference only — mcpstore does not
depend on it at runtime. No capability is inferred from a model-config path:
the `discover` paths below are the agent's actual MCP file (or, when the MCP
path is version-dependent, both candidates), while `config_dirs` and
`cli_commands` are detection-only clues the app never writes to.

## droid (Factory Droid CLI)

- MCP file: `~/.factory/mcp.json`, key `mcpServers`, entries typed
  `stdio`/`http`/`sse` exactly as Claude Code's
  (targets.go case "droid"; docs.factory.ai/cli/configuration/mcp).
- Fields verified from mcp.go `fmtClaude` writer/fields: `type`, `url`,
  `headers`, `command`, `args`, `env`.
- Gateway entry written as `{ "url": ..., "type": "http" }` — the streamable
  HTTP remote form `fmtClaude` produces (`add("type", s.Transport)`).
- Detection: config file `~/.factory/mcp.json`; dir `~/.factory`;
  CLI `droid` (droid.go: `Bin: "droid"`, `Dir: ~/.factory`).
- Caveat carried from magpie (`mcpFile.NoCmdRefs`): droid reads no variable
  reference in `command`/`args`. The gateway entry is a plain url, so wiring
  is unaffected; stdio entries the user imports keep their literal values.
- Known engine boundary: `sse` maps to `url` in `type_map`, but the gateway
  itself speaks streamable HTTP, so the gateway entry always uses `http`.

## kimi (Kimi Code CLI, Moonshot AI)

- MCP file: the `mcp.json` in its folder — `~/.kimi-code` for the 2.x
  TypeScript CLI (`$KIMI_CODE_HOME`), `~/.kimi` for the legacy Python
  kimi-cli (`$KIMI_SHARE_DIR`) — "which the old kimi-cli (fastmcp's
  MCPConfig) and the new Kimi Code read alike" (targets.go case "kimi";
  agent/kimi.go `kimiDir`).
- Fields verified from mcp.go `fmtKimi` writer/fields: `transport`, `type`,
  `url`, `headers`, `command`, `args`, `env`. A url entry carries
  `transport: http|sse`; a command entry omits it.
- Gateway entry written as `{ "url": ..., "transport": "http" }`.
- Detection: config files `~/.kimi-code/mcp.json` then `~/.kimi/mcp.json`
  (2.x preferred; whichever exists is the file both read); dirs likewise;
  CLI `kimi` (kimi.go: `Bin: "kimi"`).
- No `type_map`: the engine's discriminator field is `type`, kimi's is
  `transport`. Map-less import keys on the presence of `command`/`url`
  instead — no capability is guessed.

## Icons

No icons ship in this batch: no upstream-marked, redistributable brand asset
was collected, so the optional `plugin.icon` stays unset rather than
embedding a brand guess.

## Existing six

claude, codex, cursor, omp, opencode, pi keep their detection and config
facts; protocol v3 rewrites the single writable `[config] paths +
servers_key` declaration into `[[documents]]` + `[[documents.locators]]`
(one locator per entry table, with explicit scope and access) and requires
`spec_version = 3`. Claude additionally enumerates `projects.*.mcpServers`
read-only and the per-workspace `.mcp.json`; Cursor additionally enumerates
the per-workspace `.cursor/mcp.json` read-only. Import and gateway shapes
are unchanged, moved into named `[import_profiles.default]` and
`[gateway_profiles.default]` rules referenced by the writable locator.

## Reproduce

```
/usr/bin/python3 -m pip install --user blake3 tomli
/usr/bin/python3 scripts/generate-index.py
```

The build is deterministic (fixed zip timestamps and permissions, no
timestamps in the output): a clean checkout regenerated twice is
byte-identical. Verify with `scripts/generate-index.py --check`.

Then serve the repo root over HTTP and point an isolated mcpstore HOME's
`config.toml [plugins].market_url` at it; install validates each manifest
through the app's own `ManifestSetup::from_toml`.

### Project and shared-source inventory (content version 2.1.0)

Antigravity App and CLI declare the user `~/.gemini/config/mcp_config.json` and the selected root’s `.agents/mcp_config.json`. Only the CLI user locator authorizes writes. This release covers the fixed canonical workspace path. Ancestor search and compatibility-directory precedence require separate discovery semantics. [Google Antigravity discovery](https://antigravity.google/docs/customization-discovery)

Codex declares the user and selected project `.codex/config.toml` files independently. Project inventory reports configured entries on disk. Codex applies its own trust decision before loading the project layer. [OpenAI Codex configuration](https://developers.openai.com/codex/config-basic/)
