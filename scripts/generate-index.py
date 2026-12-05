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


DISCOVER_KEYS = (
    "config_paths", "config_paths_macos", "config_paths_linux", "config_paths_windows",
    "config_dirs", "config_dirs_macos", "config_dirs_linux", "config_dirs_windows",
    "cli_commands",
)


def validate_manifest(client_dir: Path, manifest: dict) -> dict:
    """Protocol v3 validation, mirroring the engine's manifest rules."""
    for banned in ("config", "gateway"):
        if banned in manifest:
            fail(f"{client_dir}: [{banned}] was removed in protocol v3; use documents/locators and profiles")
    plugin = manifest.get("plugin")
    if not isinstance(plugin, dict):
        fail(f"{client_dir}: no [plugin] section")
    plugin_id = plugin.get("id")
    if plugin_id != client_dir.name:
        fail(f"{client_dir}: folder name must equal plugin id")
    if plugin.get("spec_version") != 3:
        fail(f"{plugin_id}: spec_version must be 3, got {plugin.get('spec_version')!r}")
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
    if not isinstance(discover, dict) or not any(discover.get(k) for k in DISCOVER_KEYS):
        fail(f"{plugin_id}: manifest has no [discover] evidence")
    for key in DISCOVER_KEYS:
        if key in discover and key.startswith("config_paths"):
            check_user_paths(plugin_id, f"discover.{key}", discover[key])

    import_profiles = manifest.get("import_profiles", {})
    gateway_profiles = manifest.get("gateway_profiles", {})
    if not isinstance(import_profiles, dict) or not isinstance(gateway_profiles, dict):
        fail(f"{plugin_id}: import_profiles/gateway_profiles must be tables of named rules")
    for name, profile in gateway_profiles.items():
        if not isinstance(profile, dict) or not isinstance(profile.get("url_key"), str):
            fail(f"{plugin_id}: gateway_profiles.{name} needs a url_key")
        extra = profile.get("extra", {})
        if not isinstance(extra, dict):
            fail(f"{plugin_id}: gateway_profiles.{name}.extra must be a table")
        if profile["url_key"] in extra:
            fail(f"{plugin_id}: gateway_profiles.{name}.extra repeats url_key {profile['url_key']!r}")

    seen_docs = set()
    for document in manifest.get("documents", []) or []:
        doc_id = document.get("id")
        if not isinstance(doc_id, str):
            fail(f"{plugin_id}: every document needs an id")
        if doc_id in seen_docs:
            fail(f"{plugin_id}: duplicate document id {doc_id!r}")
        seen_docs.add(doc_id)
        where = f"{plugin_id}/{doc_id}"
        if document.get("format") not in ("json", "toml"):
            fail(f"{where}: format must be \"json\" or \"toml\"")
        has_candidates, has_workspace = "candidates" in document, "workspace_file" in document
        if has_candidates == has_workspace:
            fail(f"{where}: exactly one of candidates / workspace_file is required")
        for key in ("candidates", "candidates_macos", "candidates_linux", "candidates_windows"):
            if key in document:
                paths = document[key]
                if not isinstance(paths, list) or not paths:
                    fail(f"{where}: {key} must list at least one path")
                check_user_paths(plugin_id, f"{doc_id}.{key}", paths)
        if has_workspace:
            fixed = document["workspace_file"]
            if not isinstance(fixed, str) or not fixed or fixed.startswith(("~", "/")):
                fail(f"{where}: workspace_file must be a path relative to the workspace root")
            for key in ("candidates_macos", "candidates_linux", "candidates_windows"):
                if key in document:
                    fail(f"{where}: {key} only applies to candidates-based documents")

        seen_locators = set()
        for locator in document["locators"]:
            loc_id = locator.get("id")
            if not isinstance(loc_id, str):
                fail(f"{where}: every locator needs an id")
            if loc_id in seen_locators:
                fail(f"{where}: duplicate locator id {loc_id!r}")
            seen_locators.add(loc_id)
            at = f"{where}/{loc_id}"
            table = locator.get("table")
            if not isinstance(table, list):
                fail(f"{at}: table must be an array of path segments")
            captures = 0
            for segment in table:
                if isinstance(segment, str):
                    continue
                if isinstance(segment, dict) and isinstance(segment.get("capture"), str) and segment["capture"] \
                        and len(segment) == 1:
                    captures += 1
                    continue
                fail(f"{at}: table segments must be literal strings or {{ capture = \"...\" }}")
            if captures > 1:
                fail(f"{at}: at most one capture segment per locator")
            scope = locator.get("scope")
            if scope not in ("user", "project_local", "project_shared"):
                fail(f"{at}: scope must be user, project_local or project_shared")
            if scope == "project_local" and captures == 0:
                fail(f"{at}: scope project_local requires a capture segment in table")
            if scope in ("user", "project_shared") and captures:
                fail(f"{at}: only project_local locators may capture keys")
            if scope == "project_shared" and not has_workspace:
                fail(f"{at}: scope project_shared requires a workspace_file document")
            writable = locator.get("access", "read_only") == "read_write"
            if not writable and (locator.get("create_file") or locator.get("create_container")):
                fail(f"{at}: creation flags need access = \"read_write\"")
            for ref, profiles, kind in (
                (locator.get("import_profile"), import_profiles, "import_profiles"),
                (locator.get("gateway_profile"), gateway_profiles, "gateway_profiles"),
            ):
                if ref is not None and ref not in profiles:
                    fail(f"{at}: {kind}.{ref} is not defined")

    return plugin


def check_user_paths(plugin_id: str, where: str, paths: object) -> None:
    if not isinstance(paths, list):
        fail(f"{plugin_id}: {where} must be an array")
    for path in paths:
        if not isinstance(path, str) or not (path.startswith("~") or path.startswith("/")):
            fail(f"{plugin_id}: {where} entries must start with ~ or be absolute, got {path!r}")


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
            entry["icon_url"] = f"clients/{plugin['id']}/{plugin['icon']}"
        plugins.append(entry)
    return {"spec_version": 3, "plugins": plugins}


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
