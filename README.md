# MCPStore Client Plugins

The official plugin source for [MCPStore](https://github.com/ip2a/mcpstore): one declarative manifest per coding client, describing how to detect it, which MCP config documents it keeps and where their entry tables live, and how to integrate it with MCPStore's gateway.

[![Validate](https://github.com/ip2a/mcpstore-plugin/actions/workflows/validate.yml/badge.svg)](https://github.com/ip2a/mcpstore-plugin/actions/workflows/validate.yml)

## Available Plugins

The v3 catalog covers **all 93 static built-in Agent clients in Magpie v0.1.4801**. See the [per-client capability table](COVERAGE.md) or the [machine-readable catalog](index.json). An entry can be installed and recognized without declaring any MCP document. Dynamic profiles and community add-ons are not part of this roster.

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

## Manifest specification (protocol v3)

Every `plugin.toml` must conform to this structure. Unknown fields are errors (`deny_unknown_fields`); `spec_version` other than `3` is an error. There is no v1 or v2 compatibility path.

### `[plugin]` (required)

- **`id`** (string, required): Unique identifier matching folder name. Must match `^[a-z][a-z0-9-]*$`.
- **`label`** (string, required): Human-readable client name (English).
- **`spec_version`** (integer, required): Must be `3`.
- **`plugin_version`** (string, required): `MAJOR.MINOR.PATCH`; the catalog compares it against installed versions to offer updates.
- **`description`** (string, optional): Brief description of the client.
- **`icon`** + **`icon_source`** (strings, optional, paired): Icon file shipped in the plugin folder, and where it came from. Declaring one without the other is an error; the icon must resolve inside the plugin folder.

### `[[documents]]` (optional; a plugin without documents is detect-only)

One entry per coexisting MCP document. Each document declares where the file comes from and which entry tables live inside it. Sources are either/or:

- **`candidates`** (array of strings): The document's file candidates in priority order; after platform filtering (`candidates_macos` / `candidates_linux` / `candidates_windows` overrides), the first existing file wins for reads and writes. When no candidate exists, explicit creation targets the first candidate. `~` is expanded.
- **`workspace_file`** (string): A fixed path relative to each workspace root selected in the host (e.g. `.mcp.json`, `.cursor/mcp.json`); resolves to one instance per root. Never absolute, never `~`-prefixed.
- **`format`** (string, required): `"json"` or `"toml"` — the strict codec used to parse and write this document.
- **`id`** (string, required): Document id, unique within the plugin.

A candidates group yields at most one document instance; files that coexist must be declared as separate documents.

### `[[documents.locators]]` (at least one per document)

One entry per name-to-entry table inside the document. Every entry the engine reports is attributable to a locator, with its scope and permissions.

- **`table`** (array, required): Path segments from the document root to the entry table. A segment is a literal key string, or a capture `{ capture = "project" }` that traverses one level of object members. An empty array means the root itself is the table. Literal matching only — a string `*` matches a literal `*` key.
- **`scope`** (string, required): `"user"` (user-level), `"project_local"` (one instance per captured key; requires exactly one capture segment), or `"project_shared"` (one instance per workspace root; requires a `workspace_file` document).
- **`access`** (string, default `"read_only"`): `"read_write"` allows managed add/edit/delete on this table; `"read_only"` only enumerates.
- **`create_file`** (boolean, default `false`): On explicit add, create the missing document file (first candidate, or the workspace path).
- **`create_container`** (boolean, default `false`): On explicit add, create missing literal containers along `table`. Never creates captured keys.
- **`import_profile`** (string, optional): Named `[import_profiles]` rule applied when entries from this locator are imported.
- **`gateway_profile`** (string, optional): Named `[gateway_profiles]` rule used to recommend a gateway entry at this locator.

### `[import_profiles.<name>]` (optional)

Reusable import-mapping rules that locators reference by name:

- **`supported_fields`** (array of strings, required): Field names accepted in server entries; any other field causes import rejection.
- **`command_shape`** (string, default `"string"`): `"string"` (Claude, Cursor, Codex) or `"array"` (OpenCode: first element is the executable).
- **`env_key`** (string, default `"env"`): The key holding the environment map, when the client names it differently (OpenCode uses `"environment"`).
- **`type_map`** (table, optional): When present, an entry's `type` field must be one of these values, and the field it maps to (`"command"` or `"url"`) must be set. A `type` value outside the map is rejected. Examples: OpenCode `{ local = "command", remote = "url" }`; Pi `{ stdio = "command", http = "url" }`.
- **`reject_disabled`** (boolean, default `false`): If `true`, refuse to import entries with `enabled: false`.

### `[gateway_profiles.<name>]` (optional)

The gateway entry shape as the referencing client stores it. A profile only matters where a locator references it; with no reference there is no recommendation:

- **`url_key`** (string, required): Field name for the gateway URL in recommended entries.
- **`extra`** (table, optional): Additional fixed fields to include in gateway entries (e.g. Claude's `{ type = "http" }`, OpenCode's `{ type = "remote", enabled = true }`). Must not repeat `url_key`.

### `[discover]` (required, at least one field)

Detection evidence — where this client leaves traces. Deliberately separate from `[[documents]]`: discovering a client does not mean any file is readable or writable.

- **`config_paths`** (array of strings, optional): Config file candidates in priority order. `~` is expanded. First existing file wins.
- **`config_paths_macos`** / **`config_paths_linux`** / **`config_paths_windows`** (array, optional): Platform-specific overrides.
- **`config_dirs`** (array of strings, optional): Directories whose existence suggests the client. Fallback after config files.
- **`config_dirs_macos`** / **`config_dirs_linux`** / **`config_dirs_windows`** (array, optional): Platform-specific overrides.
- **`cli_commands`** (array of strings, optional): CLI executables to search for on PATH. Last resort.

## Rules and constraints

1. **Folder name = plugin id**: enforced at load time.
2. **Unknown fields are errors**: typos fail loudly; old v2 section names (`[config]`, `[gateway]`, `servers_key`) are rejected.
3. **Path rules**: document `candidates` and `[discover]` paths must start with `~` or be absolute; `workspace_file` must be relative to the workspace root.
4. **Icon provenance**: `icon` and `icon_source` are all-or-nothing; the file must exist in the plugin folder.
5. **Locator binding**: `project_local` requires a capture segment in `table`; only `project_local` may capture; `project_shared` requires a `workspace_file` document; a read-only locator cannot declare creation flags; every `import_profile`/`gateway_profile` reference must resolve; document ids are unique per plugin, locator ids per document.
6. **Fail loud**: malformed manifests, missing icon files, duplicate ids, and incompatible `spec_version` all produce named errors. Plugins never silently fail.

## Example: Claude Code (one file, two scopes; plus a shared workspace file)

```toml
[[documents]]
id = "user_state"
format = "json"
candidates = ["~/.claude.json"]

  [[documents.locators]]
  id = "user"
  table = ["mcpServers"]
  scope = "user"
  access = "read_write"
  create_file = true
  create_container = true
  import_profile = "default"
  gateway_profile = "default"

  # Read-only enumeration of every project's private table in the same file
  [[documents.locators]]
  id = "project_local"
  table = ["projects", { capture = "project" }, "mcpServers"]
  scope = "project_local"
  access = "read_only"

[[documents]]
id = "shared"
format = "json"
workspace_file = ".mcp.json"

  [[documents.locators]]
  id = "shared"
  table = ["mcpServers"]
  scope = "project_shared"
  access = "read_only"
```

`~/.claude.json` holds the user-level table and, under `projects`, one `mcpServers` table per project (Claude Code local scope). The two locators read one file snapshot but authorize differently: the user table is writable, project tables enumerate only in this release. `.mcp.json` in a workspace root is a separate coexisting document, one instance per selected root. See `clients/claude/plugin.toml` for the full manifest.

## Index

`index.json` (generated) is one document: `spec_version` (must be `3`) and `plugins[]`, each with `id`, `label`, `plugin_version`, `spec_version`, `description`, `download` (repo-relative zip path), `digest` (blake3 hex of the zip), `discover` (verbatim from the manifest), and `icon`/`icon_source` when present. It carries no timestamp — regeneration is deterministic, and a clean checkout rebuilt twice is byte-identical.

## Validation

One command, locally:

```bash
python3 scripts/generate-index.py --check
```

Regenerates everything in memory and verifies `dist/` zips and `index.json` are exactly what the current manifests produce. CI runs the same check. `python3 scripts/generate-index.py` (without `--check`) writes them.

## Examples

See the client folders — `claude/` (multi-scope user file + shared workspace file), `cursor/` (user file + project file), `codex/` (TOML), `opencode/` (array command shape, custom env key, type map), `pi/` (reject_disabled) — for reference implementations covering the structure variations.
