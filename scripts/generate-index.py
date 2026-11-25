#!/usr/bin/env python3
"""Generate the market index: `dist/<id>.zip` + `index.json` from `clients/*/`.

The index is the only file an mcpstore daemon fetches: one document listing
every plugin with its version, blake3 digest, and discovery rules. Zip roots
carry `plugin.toml` directly — the daemon unpacks the archive as the plugin
folder itself.

Deterministic by construction: fixed zip timestamps and permissions, no
timestamps anywhere in the output. A clean checkout regenerated twice must
produce byte-identical `dist/` and `index.json`.

Usage:
    python3 scripts/generate-index.py          # write dist/ + index.json
    python3 scripts/generate-index.py --check  # verify they are up to date
"""

import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipInfo, ZipFile

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.9/3.10
    import tomli as tomllib

from blake3 import blake3

ROOT = Path(__file__).resolve().parents[1]
CLIENTS = ROOT / "clients"
DIST = ROOT / "dist"
INDEX = ROOT / "index.json"

# Fixed zip metadata: every entry looks like it was packaged at the epoch,
# mode 0644. Same inputs, same bytes, forever.
ZIP_DATE_TIME = (1980, 1, 1, 0, 0, 0)
ZIP_EXTERNAL_ATTR = (0o100644 << 16)


def fail(message: str) -> None:
    raise SystemExit(message)


def validate_manifest(client_dir: Path, manifest: dict) -> dict:
    """Protocol v2 validation, mirroring the engine's manifest rules."""
    plugin = manifest.get("plugin")
    if not isinstance(plugin, dict):
        fail(f"{client_dir}: no [plugin] section")
    plugin_id = plugin.get("id")
    if plugin_id != client_dir.name:
        fail(f"{client_dir}: folder name must equal plugin id")
    if plugin.get("spec_version") != 2:
        fail(f"{plugin_id}: spec_version must be 2, got {plugin.get('spec_version')!r}")
    version = str(plugin.get("plugin_version", ""))
    parts = version.split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        fail(f"{plugin_id}: plugin_version {version!r} is not MAJOR.MINOR.PATCH")

    icon, icon_source = plugin.get("icon"), plugin.get("icon_source")
    if (icon is None) != (icon_source is None):
        fail(f"{plugin_id}: icon and icon_source must be declared together")
    if icon is not None and not (client_dir / icon).is_file():
        fail(f"{plugin_id}: icon file {icon!r} is not in the plugin folder")

    discover = manifest.get("discover")
    if not isinstance(discover, dict) or not (
        discover.get("config_paths")
        or discover.get("config_paths_macos")
        or discover.get("config_paths_linux")
        or discover.get("config_paths_windows")
        or discover.get("config_dirs")
        or discover.get("config_dirs_macos")
        or discover.get("config_dirs_linux")
        or discover.get("config_dirs_windows")
        or discover.get("cli_commands")
    ):
        fail(f"{plugin_id}: manifest has no [discover] evidence")

    config = manifest.get("config")
    if "gateway" in manifest and not isinstance(config, dict):
        fail(f"{plugin_id}: [gateway] requires a [config] section")
    if isinstance(config, dict):
        paths = config.get("paths")
        if not isinstance(paths, list) or not paths:
            fail(f"{plugin_id}: [config] must declare at least one writable path")

    return plugin


def plugin_bytes(client_dir: Path) -> list[tuple[str, bytes]]:
    files = sorted(
        path for path in client_dir.rglob("*") if path.is_file() and not path.name.startswith(".")
    )
    return [(str(path.relative_to(client_dir)), path.read_bytes()) for path in files]


def zip_bytes(files: list[tuple[str, bytes]]) -> bytes:
    import io

    buffer = io.BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        for name, data in files:
            info = ZipInfo(name, date_time=ZIP_DATE_TIME)
            info.external_attr = ZIP_EXTERNAL_ATTR
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, data)
    return buffer.getvalue()


def build_index() -> dict:
    plugins = []
    for client_dir in sorted(p for p in CLIENTS.iterdir() if p.is_dir()):
        manifest_path = client_dir / "plugin.toml"
        if not manifest_path.is_file():
            continue
        manifest = tomllib.loads(manifest_path.read_text())
        plugin = validate_manifest(client_dir, manifest)
        archive = zip_bytes(plugin_bytes(client_dir))
        digest = blake3(archive).hexdigest()
        dist_file = DIST / f"{plugin['id']}.zip"
        if "--check" in sys.argv[1:]:
            if not dist_file.is_file() or blake3(dist_file.read_bytes()).hexdigest() != digest:
                fail(f"{plugin['id']}: dist/{plugin['id']}.zip is missing or stale")
        else:
            dist_file.write_bytes(archive)
        entry = {
            "id": plugin["id"],
            "label": plugin["label"],
            "plugin_version": plugin["plugin_version"],
            "spec_version": plugin["spec_version"],
            "description": plugin.get("description"),
            "download": f"dist/{plugin['id']}.zip",
            "digest": digest,
            "discover": manifest["discover"],
        }
        if plugin.get("icon") is not None:
            entry["icon"] = plugin["icon"]
            entry["icon_source"] = plugin["icon_source"]
        plugins.append(entry)
    return {"spec_version": 2, "plugins": plugins}


def main() -> None:
    if "--check" not in sys.argv[1:]:
        DIST.mkdir(exist_ok=True)
    index = build_index()
    body = json.dumps(index, indent=2, ensure_ascii=False) + "\n"
    if "--check" in sys.argv[1:]:
        if not INDEX.is_file() or INDEX.read_text() != body:
            fail("index.json is missing or stale; run scripts/generate-index.py")
        print(f"index.json and dist/ are up to date: {len(index['plugins'])} plugins")
    else:
        DIST.mkdir(exist_ok=True)
        INDEX.write_text(body)
        print(f"index.json written: {len(index['plugins'])} plugins (deterministic)")


if __name__ == "__main__":
    main()
