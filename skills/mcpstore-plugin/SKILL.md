---
name: mcpstore-plugin
description: Author, validate, and release client plugins in the mcpstore-plugin catalog (93 clients, protocol v3). Use when adding or editing a clients client-id plugin.toml, bumping plugin_version, regenerating dist and index.json, publishing to GitHub and the Gitee mirror, or debugging mcpstore daemon consumption (market fetch, detection, install, client MCP documents).
---

# MCPStore Client Plugin Authoring

Author plugins for the mcpstore-plugin catalog and release them to both official sources. The daemon fetches `index.json`, verifies each `dist/<id>.zip` by blake3 digest, and unpacks the archive as the plugin folder; every other operation reads the daemon's cached catalog.

## Before editing

- Read the v3 spec in `README.md` and the closest existing plugin in `clients/<id>/plugin.toml` (use `COVERAGE.md` to find one with the same capability shape). Unknown fields are errors; `spec_version` must be 3.
- Check `LESSONS.md` in the repo root for past migration and packaging traps.
- A plugin folder name must exactly match `plugin.id`.

## Authoring rules

- `[discover]` must identify the specific agent: `config_paths`, `config_dirs`, and/or `cli_commands`. Detection only observes; it never writes files or launches the client.
- One `[[documents]]` per coexisting file. A `candidates` list is an ordered fallback for ONE logical document (Kimi's new-then-legacy `mcp.json`), not a set of simultaneously read files.
- Locator scopes: `user`, `project_local` (capture segment required, e.g. `["projects", { capture = "project" }, "mcpServers"]`), `project_shared` (document must use `workspace_file`). Declare `read_write` plus `create_file`/`create_container` only for positions verified writable; keep read-only enumeration read-only. `read_write` locators must address a single literal table key.
- Reference `[import_profiles.default]` / `[gateway_profiles.default]` only when the client accepts the mapped fields and the generated HTTP entry. `type_map` maps the client's discriminator field; a `url_key`-only entry means presence-based detection.
- Icons: ship `icon`, `icon_source`, and license notice together, or omit entirely when redistribution rights are unclear.
- Bump `plugin_version` (MAJOR.MINOR.PATCH) whenever changing an existing package; update its `COVERAGE.md` row in the same change.

## Validate and build

Run from the repo root with Python 3.11+ (3.13 on this machine) and `blake3` installed:

```sh
python3 scripts/generate-index.py          # regenerate dist/ + index.json
python3 scripts/generate-index.py --check  # CI gate; artifacts must be up to date
```

Also validate all manifests against `plugin.schema.json` (jsonschema) before committing. `--check` and CI are deterministic: zip timestamps and permissions are fixed, so a clean regeneration is byte-identical.

## Test against the host daemon

Never test writes against a real user's `~` config. Use an isolated HOME:

1. Serve the repo root over HTTP (a long-lived process, not a one-shot command that dies with the tool session).
2. Point a disposable HOME's `~/.mcpstore/config.toml` `[plugins].market_urls` at it, plus the sibling `MCPSTORE_SOCKET`/`MCPSTORE_PID` env trio, and start `mcpstore start` from the host repo (`/Volumes/data0/data4work/2025_6/mcpstore`).
3. Bootstrap installs detected clients; verify documents with `GET /clients/:id/document?workspace=...` on the web panel port, not the core port.

Prefer process-level verification for RPC commands: the CLI talks to whatever daemon owns the socket, so a stale daemon answers with old behavior regardless of the local binary.

## Release to both official sources

1. Commit manifests + regenerated `dist/` + `index.json` together in one commit.
2. Push to `origin` (GitHub, HTTPS via gh credential helper).
3. Push to `gitee` (`git@gitee.com:ip2a/mcpstore-plugin.git`, SSH key configured in `~/.ssh/config` as host `gitee`).
4. Verify publication by ref, not raw bytes: `git ls-remote https://gitee.com/ip2a/mcpstore-plugin.git refs/heads/main` must show the pushed SHA. Gitee's raw CDN caches for roughly 20 seconds; `raw/main/...` can serve stale content immediately after push. Definitive artifact check: download `dist/<id>.zip` from Gitee and compare its blake3 digest against `index.json`.

The Gitee mirror must never lag the GitHub source: a stale mirror is an invalid source by spec_version and silently wastes the daemon's fallback attempt.
