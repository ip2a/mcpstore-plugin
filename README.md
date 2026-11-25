# MCPStore Client Plugins

The official plugin source for [MCPStore](https://github.com/ip2a/mcpstore): one declarative manifest per coding client, describing how to detect it, which MCP config documents the engine may write, and how to integrate it with MCPStore's gateway.

[![Validate](https://github.com/ip2a/mcpstore-plugin/actions/workflows/validate.yml/badge.svg)](https://github.com/ip2a/mcpstore-plugin/actions/workflows/validate.yml)

## Available Plugins

See [`clients/`](clients/):

- **Claude Code** (`claude`) — Anthropic's Claude Code CLI
- **Codex** (`codex`) — Codex agent (TOML config)
- **Cursor** (`cursor`) — Cursor IDE
- **OpenCode** (`opencode`) — OpenCode with array command syntax
- **Pi** (`pi`) — Pi coding agent with native MCP
- **Oh My Pi** (`omp`) — Oh My Pi variant
- **Droid** (`droid`) — Factory Droid CLI (`~/.factory/mcp.json`, typed like Claude Code)
- **Kimi Code** (`kimi`) — Kimi Code CLI (`~/.kimi-code/mcp.json` or legacy `~/.kimi/mcp.json`, `transport` on url entries)

## How the daemon consumes this repository

The daemon fetches one URL — `index.json` at the configured `plugins.market_url` — and caches it under `~/.mcpstore/plugins/.market-catalog.json`. Every later list, install, and update reads that cache; `mcpstore plugin refresh` (or a daemon start) is the only thing that fetches. Zip archives under `dist/` are downloaded, blake3-verified, and unpacked as plugin folders.

## Contributing

Want to add support for a new client? See [CONTRIBUTING.md](CONTRIBUTING.md).

Quick steps:
1. Fork this repository
2. Copy an existing plugin as a template
3. Edit `plugin.toml` with your client's settings
4. Run `python3 scripts/generate-index.py` (CI enforces `--check`)
5. Submit a PR

---

## Plugin structure

```
<client-id>/
  plugin.toml    # Required: manifest describing client integration
  icon.svg       # Optional: shipped alongside, declared via icon + icon_source
```

The folder name **must** match `plugin.id` in the manifest.

## Manifest specification (protocol v2)

Every `plugin.toml` must conform to this structure. Unknown fields are errors (`deny_unknown_fields`); `spec_version` other than `2` is an error. There is no v1 compatibility path.

### `[plugin]` (required)

- **`id`** (string, required): Unique identifier matching folder name. Must match `^[a-z][a-z0-9-]*$`.
- **`label`** (string, required): Human-readable client name (English).
- **`spec_version`** (integer, required): Must be `2`.
- **`plugin_version`** (string, required): `MAJOR.MINOR.PATCH`; the catalog compares it against installed versions to offer updates.
- **`description`** (string, optional): Brief description of the client.
- **`icon`** + **`icon_source`** (strings, optional, paired): Icon file shipped in the plugin folder, and where it came from. Declaring one without the other is an error; the icon must resolve inside the plugin folder.

### `[config]` (optional; required for wiring)

The MCP document(s) the engine may read and write. Absent means **detect-only**: the client is discovered and reported, but import and gateway wiring refuse.

- **`paths`** (array of strings, required): The writable MCP documents, in priority order; first existing file wins for reads and writes. `~` is expanded. Platform variants `paths_macos` / `paths_linux` / `paths_windows` are optional overrides.
- **`format`** (string, default `"json"`): `"json"` or `"toml"`.
- **`servers_key`** (string, default `"mcpServers"`): Top-level key where MCP servers are stored.
- **`supported_fields`** (array of strings): Field names accepted in server entries; any other field causes import rejection.
- **`command_shape`** (string, default `"string"`): `"string"` (Claude, Cursor, Codex) or `"array"` (OpenCode: first element is the executable).
- **`env_key`** (string, default `"env"`): The key holding the environment map, when the client names it differently (OpenCode uses `"environment"`).
- **`type_map`** (table, optional): When present, an entry's `type` field must be one of these values, and the field it maps to (`"command"` or `"url"`) must be set. A `type` value outside the map is rejected. Examples: OpenCode `{ local = "command", remote = "url" }`; Pi `{ stdio = "command", http = "url" }`.
- **`reject_disabled`** (boolean, default `false`): If `true`, refuse to import entries with `enabled: false`.

### `[gateway]` (optional)

The gateway entry shape as this client's document stores it. Requires `[config]`: a client without a writable MCP document cannot hold a gateway entry.

- **`url_key`** (string, default `"url"`): Field name for the gateway URL in generated entries.
- **`extra`** (table, optional): Additional fixed fields to include in gateway entries (e.g., OpenCode's `{ type = "remote", enabled = true }`).

### `[discover]` (required, at least one field)

Detection evidence — where this client leaves traces. Deliberately separate from `[config]`: discovering a client does not mean any file is writable.

- **`config_paths`** (array of strings, optional): Config file candidates in priority order. `~` is expanded. First existing file wins.
- **`config_paths_macos`** / **`config_paths_linux`** / **`config_paths_windows`** (array, optional): Platform-specific overrides.
- **`config_dirs`** (array of strings, optional): Directories whose existence suggests the client. Fallback after config files.
- **`config_dirs_macos`** / **`config_dirs_linux`** / **`config_dirs_windows`** (array, optional): Platform-specific overrides.
- **`cli_commands`** (array of strings, optional): CLI executables to search for on PATH. Last resort.

## Rules and constraints

1. **Folder name = plugin id**: enforced at load time.
2. **Unknown fields are errors**: typos fail loudly; old field names (`gateway_entry`, v1 manifests) are rejected.
3. **Path rules**: `[config] paths` and `[discover]` paths must start with `~` or be absolute.
4. **Icon provenance**: `icon` and `icon_source` are all-or-nothing; the file must exist in the plugin folder.
5. **Gateway needs config**: `[gateway]` without `[config]` is rejected.
6. **Fail loud**: malformed manifests, missing icon files, duplicate ids, and incompatible `spec_version` all produce named errors. Plugins never silently fail.

## Index

`index.json` (generated) is one document: `spec_version` (must be `2`) and `plugins[]`, each with `id`, `label`, `plugin_version`, `spec_version`, `description`, `download` (repo-relative zip path), `digest` (blake3 hex of the zip), `discover` (verbatim from the manifest), and `icon`/`icon_source` when present. It carries no timestamp — regeneration is deterministic, and a clean checkout rebuilt twice is byte-identical.

## Validation

One command, locally:

```bash
python3 scripts/generate-index.py --check
```

Regenerates everything in memory and verifies `dist/` zips and `index.json` are exactly what the current manifests produce. CI runs the same check. `python3 scripts/generate-index.py` (without `--check`) writes them.

## Examples

See the client folders (`claude/`, `codex/`, `opencode/`, `cursor/`, `pi/`, `omp/`, `droid/`, `kimi/`) for reference implementations covering all format variations.
