#!/usr/bin/env python3
"""CLI helper to add, list, remove, and validate upstream sources in `sources.json`."""

from __future__ import annotations

import argparse
import sys
import urllib.parse
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.catalog import (
    SOURCES_FILE,
    atomic_write_json,
    load_sources_config,
    payload_id,
    validate_id,
)
from scripts.sync_payloads import parse_git_repo_url


def cmd_list(path: Path) -> int:
    config = load_sources_config(path)
    sources = config.get("sources", [])
    print(f"Catalog Name : {config.get('catalog_name')}")
    print(f"Release Tag  : {config.get('release_tag')}")
    print(f"Total Sources: {len(sources)}\n")
    if not sources:
        print("  (empty — add repos with `python3 scripts/manage_sources.py add <url>`)")
        return 0
    for item in sources:
        target = item.get("source") or item.get("manifest_url") or item.get("direct_url") or "?"
        cat = item.get("category", "Uncategorized")
        status = "" if item.get("enabled", True) else " [disabled]"
        print(f"  - {item['id']:<24} | {cat:<22} | {target}{status}")
    return 0


def cmd_add(args: argparse.Namespace, path: Path) -> int:
    config = load_sources_config(path)
    sources: list[dict[str, Any]] = config["sources"]

    url = args.url.strip()
    is_manifest = bool(getattr(args, "manifest", False))
    is_direct = not is_manifest and url.lower().endswith((".elf", ".bin")) and "/releases/download/" not in url.lower()

    domain, owner, repo = parse_git_repo_url(url)
    if is_manifest:
        if not url.startswith(("https://", "http://")):
            print(f"Error: Manifest URL must start with http:// or https://: {url!r}", file=sys.stderr)
            return 1
        inferred_name = args.name or Path(urllib.parse.urlparse(url).path).stem or "payload"
    elif args.direct or is_direct:
        inferred_name = args.name or Path(urllib.parse.urlparse(url).path).stem or "payload"
    elif domain and owner and repo:
        inferred_name = args.name or repo
        # Normalize GitHub/Forgejo repo URLs (strip /releases/tag/... or trailing paths)
        url = f"https://{domain}/{owner}/{repo}"
    else:
        print(f"Error: Could not parse repository or direct .elf/.bin URL from {url!r}", file=sys.stderr)
        return 1

    pid = validate_id(args.id or payload_id(inferred_name))
    if any(existing.get("id") == pid for existing in sources):
        print(f"Error: Source with id {pid!r} already exists in {path.name}", file=sys.stderr)
        return 1

    entry: dict[str, Any] = {
        "id": pid,
        "name": inferred_name,
    }
    if is_manifest:
        entry["manifest_url"] = url
        if getattr(args, "manifest_url_field", None):
            entry["manifest_url_field"] = args.manifest_url_field
        if getattr(args, "manifest_version_field", None):
            entry["manifest_version_field"] = args.manifest_version_field
        if getattr(args, "manifest_sha256_field", None):
            entry["manifest_sha256_field"] = args.manifest_sha256_field
    elif args.direct or is_direct:
        entry["direct_url"] = url
    else:
        entry["source"] = url

    if args.category:
        entry["category"] = args.category
    if args.description:
        entry["description"] = args.description
    if args.asset_pattern:
        entry["asset_pattern"] = args.asset_pattern
    if args.extract_file:
        entry["extract_file"] = args.extract_file
    if args.preferred_ext:
        entry["preferred_ext"] = args.preferred_ext
    if args.include_prereleases:
        entry["include_prereleases"] = True

    sources.append(entry)
    atomic_write_json(path, config)
    print(f"Added [{pid}] ({inferred_name}) -> {url}")
    return 0


def cmd_remove(target_id: str, path: Path) -> int:
    config = load_sources_config(path)
    before = len(config["sources"])
    config["sources"] = [s for s in config["sources"] if s.get("id") != target_id]
    if len(config["sources"]) == before:
        print(f"Error: No source with id {target_id!r} found in {path.name}", file=sys.stderr)
        return 1
    atomic_write_json(path, config)
    print(f"Removed [{target_id}] from {path.name}")
    return 0


def cmd_validate(path: Path) -> int:
    config = load_sources_config(path)
    seen: set[str] = set()
    for idx, spec in enumerate(config["sources"]):
        raw_id = spec.get("id") or payload_id(spec.get("name", ""))
        pid = validate_id(raw_id)
        if pid in seen:
            raise ValueError(f"Duplicate id {pid!r} at index {idx}")
        seen.add(pid)
        if not spec.get("source") and not spec.get("direct_url") and not spec.get("manifest_url"):
            raise ValueError(f"Source {pid!r} must define 'source', 'direct_url', or 'manifest_url'")
        manifest_url = spec.get("manifest_url")
        if manifest_url is not None and not str(manifest_url).strip().startswith(("https://", "http://")):
            raise ValueError(f"Source {pid!r} 'manifest_url' must start with http:// or https://")
    print(f"{path.name} is valid ({len(seen)} source(s)).")
    return 0


def main() -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--file", type=Path, default=SOURCES_FILE, help="Path to sources.json")

    parser = argparse.ArgumentParser(description="Manage PS5 payload upstream sources.", parents=[common])
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="List configured payload sources", parents=[common])
    sub.add_parser("validate", help="Validate sources.json schema and IDs", parents=[common])

    add_p = sub.add_parser("add", help="Add a repository or direct .elf/.bin URL", parents=[common])
    add_p.add_argument("url", help="GitHub/Forgejo repo URL or direct .elf/.bin URL")
    add_p.add_argument("--id", help="Explicit permanent payload ID (defaults to slug of name/repo)")
    add_p.add_argument("--name", help="Display name in Payload Manager")
    add_p.add_argument("--category", default="Utilities & Tools", help="Dashboard category")
    add_p.add_argument("--description", help="Optional description override")
    add_p.add_argument("--asset-pattern", help="Regex filter for release asset filenames")
    add_p.add_argument("--extract-file", help="Path/glob inside a .zip or .tar.gz release asset")
    add_p.add_argument("--preferred-ext", choices=[".elf", ".bin"], help="Preferred binary extension")
    add_p.add_argument("--include-prereleases", action="store_true", help="Include pre-release tags")
    add_p.add_argument("--direct", action="store_true", help="Treat URL as a direct binary link")
    add_p.add_argument("--manifest", action="store_true", help="Treat URL as a JSON update manifest")
    add_p.add_argument("--manifest-url-field", help="JSON field containing the download URL in the manifest")
    add_p.add_argument("--manifest-version-field", help="JSON field containing the version/build in the manifest")
    add_p.add_argument("--manifest-sha256-field", help="JSON field containing the SHA-256 hash in the manifest")

    rm_p = sub.add_parser("remove", help="Remove a source by its id", parents=[common])
    rm_p.add_argument("id", help="Payload source id to remove")

    args = parser.parse_args()
    if args.command == "list":
        return cmd_list(args.file)
    if args.command == "add":
        return cmd_add(args, args.file)
    if args.command == "remove":
        return cmd_remove(args.id, args.file)
    if args.command == "validate":
        return cmd_validate(args.file)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
