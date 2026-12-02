"""Catalog schema validation, stable IDs, icon storage, and GitHub Pages generation.

Conforms strictly to PS5 Payload Manager (`itsPLK/ps5-payload-manager`) C backend
limits in `include/repository.h`, `src/slot.c`, and `CUSTOM_REPOSITORIES.md`.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
SOURCES_FILE = ROOT_DIR / "sources.json"
CATALOG_FILE = ROOT_DIR / "payloads.json"
CATALOG_V2_FILE = ROOT_DIR / "payloads_v2.json"
ICONS_FILE = ROOT_DIR / "icons.json"
README_FILE = ROOT_DIR / "README.md"
PAYLOADS_DOC_FILE = ROOT_DIR / "PAYLOADS.md"
SITE_DIR = ROOT_DIR / "site"

# Exact RepoPayload buffer capacities (max UTF-8 bytes = capacity - 1) from include/repository.h
FIELD_BYTE_LIMITS: dict[str, int] = {
    "id": 127,
    "name": 127,
    "filename": 255,
    "url": 1023,
    "source": 1023,
    "source_direct": 1023,
    "description": 1023,
    "last_update": 63,
    "version": 63,
    "category": 127,
    "icon_key": 127,
    "author": 127,
    "details_url": 1023,
}

CHECKSUM_RE = re.compile(r"^[0-9a-f]{64}$")
ICON_PREFIXES = (
    "data:image/png;base64,",
    "data:image/jpeg;base64,",
    "data:image/svg+xml;base64,",
)
ICON_MAX_CHARS = 12288
ICONS_MAX_BYTES = 4 * 1024 * 1024
ICONS_MAX_KEYS = 4096

PUBLIC_FIELD_ORDER = [
    "id",
    "name",
    "filename",
    "url",
    "version",
    "last_update",
    "checksum",
    "category",
    "description",
    "author",
    "source",
    "source_direct",
    "details_url",
    "icon_key",
]


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def atomic_write_json(path: Path, value: Any) -> None:
    atomic_write_text(path, json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def utf8_truncate(value: str, max_bytes: int, ellipsis: str = "...") -> str:
    """Truncate a string cleanly on UTF-8 codepoint boundaries within max_bytes."""
    raw = value.encode("utf-8")
    if len(raw) <= max_bytes:
        return value
    suffix = ellipsis.encode("utf-8")
    if max_bytes <= len(suffix):
        return raw[:max_bytes].decode("utf-8", errors="ignore")
    trimmed = raw[: max_bytes - len(suffix)].decode("utf-8", errors="ignore")
    return trimmed.rstrip() + ellipsis


def payload_id(text: str) -> str:
    """Exact port of Payload Manager's `slot_slug()` (`src/slot.c`).

    ASCII lowercase [a-z0-9], '.' and '_' preserved unless leading or following '.',
    runs of other bytes collapse to '-', trailing '-._' stripped, max 127 bytes.
    """
    out: list[str] = []
    last_dash = True
    for byte in (text or "").encode("utf-8"):
        if len(out) >= FIELD_BYTE_LIMITS["id"]:
            break
        ch = chr(byte)
        if byte < 128 and ch.isalnum():
            out.append(ch.lower())
            last_dash = False
        elif ch in "._" and out and out[-1] != ".":
            out.append(ch)
            last_dash = False
        elif not last_dash:
            out.append("-")
            last_dash = True
    while out and out[-1] in "-._":
        out.pop()
    return "".join(out) or "payload"


def validate_id(value: str) -> str:
    if not isinstance(value, str) or not value or payload_id(value) != value:
        suggestion = payload_id(value if isinstance(value, str) else "")
        raise ValueError(
            f"Invalid payload id {value!r}: must match normalized slot_slug form (e.g. {suggestion!r})"
        )
    if value == "pldmgr":
        raise ValueError(
            "Payload id 'pldmgr' is reserved by Payload Manager and ignored in custom repositories"
        )
    return value


def sanitize_filename_stem(stem: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", stem.strip()).strip("-._")
    return cleaned or "payload"


def sanitize_version_for_filename(version: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", (version or "").strip()).strip("-._")
    return cleaned or "latest"


def normalize_and_validate_entry(raw_entry: dict[str, Any]) -> dict[str, Any]:
    """Normalize optional fields, truncate safe display fields, and validate strict requirements."""
    entry = dict(raw_entry)

    name = (entry.get("name") or "").strip()
    if not name:
        raise ValueError("Payload entry missing required 'name'")
    name = utf8_truncate(name, FIELD_BYTE_LIMITS["name"], "")
    entry["name"] = name

    raw_id = entry.get("id") or payload_id(name)
    entry["id"] = validate_id(raw_id)

    filename = (entry.get("filename") or "").strip()
    if not filename or "/" in filename or "\\" in filename or filename in {".", ".."}:
        raise ValueError(f"Invalid filename {filename!r} for payload {entry['id']!r}")
    if len(filename.encode("utf-8")) > FIELD_BYTE_LIMITS["filename"]:
        raise ValueError(f"Filename exceeds {FIELD_BYTE_LIMITS['filename']} bytes: {filename!r}")
    entry["filename"] = filename

    url = (entry.get("url") or "").strip()
    if not url.startswith(("https://", "http://")):
        raise ValueError(f"Payload {entry['id']!r} URL must start with https:// or http://: {url!r}")
    if len(url.encode("utf-8")) > FIELD_BYTE_LIMITS["url"]:
        raise ValueError(f"Payload {entry['id']!r} URL exceeds {FIELD_BYTE_LIMITS['url']} bytes")
    entry["url"] = url

    checksum = (entry.get("checksum") or "").strip().lower()
    if checksum:
        if not CHECKSUM_RE.match(checksum):
            raise ValueError(
                f"Payload {entry['id']!r} checksum must be 64 lowercase hex characters: {checksum!r}"
            )
        entry["checksum"] = checksum
    else:
        entry.pop("checksum", None)

    # Truncate descriptive/metadata strings safely to C buffer capacities
    for field in ("description", "category", "author", "version", "last_update"):
        if field in entry and entry[field] is not None:
            val = str(entry[field]).strip()
            if val:
                limit = FIELD_BYTE_LIMITS[field]
                ellipsis = "..." if field == "description" else ""
                entry[field] = utf8_truncate(val, limit, ellipsis)
            else:
                entry.pop(field, None)

    # Strict validation for optional URLs and icon keys
    for url_field in ("source", "source_direct", "details_url"):
        if url_field in entry and entry[url_field] is not None:
            val = str(entry[url_field]).strip()
            if not val:
                entry.pop(url_field, None)
                continue
            if not val.startswith(("https://", "http://")):
                raise ValueError(f"Field {url_field!r} must be an HTTP(S) URL: {val!r}")
            if len(val.encode("utf-8")) > FIELD_BYTE_LIMITS[url_field]:
                raise ValueError(f"Field {url_field!r} exceeds {FIELD_BYTE_LIMITS[url_field]} bytes")
            entry[url_field] = val

    if "icon_key" in entry and entry["icon_key"] is not None:
        icon_key = str(entry["icon_key"]).strip()
        if icon_key:
            if len(icon_key.encode("utf-8")) > FIELD_BYTE_LIMITS["icon_key"]:
                raise ValueError(f"icon_key exceeds {FIELD_BYTE_LIMITS['icon_key']} bytes")
            entry["icon_key"] = icon_key
        else:
            entry.pop("icon_key", None)

    ordered: dict[str, Any] = {}
    for key in PUBLIC_FIELD_ORDER:
        if key in entry and entry[key] is not None:
            ordered[key] = entry[key]
    return ordered


def validate_catalog_entries(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if len(entries) > 4096:
        raise ValueError("Payload Manager allows at most 4,096 items per catalog")
    normalized: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for raw in entries:
        item = normalize_and_validate_entry(raw)
        if item["id"] in seen_ids:
            raise ValueError(f"Duplicate payload id {item['id']!r} in catalog")
        seen_ids.add(item["id"])
        normalized.append(item)
    return normalized


def validate_icons_map(icons: dict[str, str]) -> dict[str, str]:
    if not isinstance(icons, dict):
        raise ValueError("icons.json top-level 'icons' field must be an object")
    if len(icons) > ICONS_MAX_KEYS:
        raise ValueError(f"icons.json exceeds {ICONS_MAX_KEYS} unique keys")
    validated: dict[str, str] = {}
    for key, data_uri in icons.items():
        if not isinstance(key, str) or not key or len(key.encode("utf-8")) > FIELD_BYTE_LIMITS["icon_key"]:
            raise ValueError(f"Invalid icon key: {key!r}")
        if not isinstance(data_uri, str) or not data_uri.startswith(ICON_PREFIXES):
            raise ValueError(
                f"Icon {key!r} must be a PNG, JPEG, or SVG base64 data URI (WebP/URLs unsupported)"
            )
        if len(data_uri) > ICON_MAX_CHARS:
            raise ValueError(f"Icon {key!r} exceeds {ICON_MAX_CHARS} characters ({len(data_uri)})")
        encoded_part = data_uri.split(",", 1)[1]
        raw_bytes = base64.b64decode(encoded_part, validate=True)
        if not raw_bytes:
            raise ValueError(f"Icon {key!r} contains empty image data")
        validated[key] = data_uri

    serialized = json.dumps({"icons": validated}, ensure_ascii=False).encode("utf-8")
    if len(serialized) >= ICONS_MAX_BYTES:
        raise ValueError("icons.json exceeds Payload Manager's 4 MiB catalog limit")
    return validated


def assign_icon_data_uri(icons: dict[str, str], data_uri: str) -> str:
    """Validate and insert a base64 data URI into icons map, returning its content-addressed key."""
    candidate = dict(icons)
    key = hashlib.sha256(data_uri.encode("ascii")).hexdigest()
    candidate[key] = data_uri
    validate_icons_map(candidate)
    icons[key] = data_uri
    return key


def load_sources_config(path: Path = SOURCES_FILE) -> dict[str, Any]:
    if not path.exists():
        return {"catalog_name": "PS5 Payloads", "release_tag": "payloads-mirror", "sources": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    data.setdefault("catalog_name", "PS5 Payloads")
    data.setdefault("release_tag", "payloads-mirror")
    data.setdefault("sources", [])
    if not isinstance(data["sources"], list):
        raise ValueError(f"{path} 'sources' must be a list")
    return data


def load_existing_catalog(path: Path = CATALOG_FILE) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        return list(data.get("payloads", []))
    if isinstance(data, list):
        return data
    return []


def load_icons(path: Path = ICONS_FILE) -> dict[str, str]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return validate_icons_map(data.get("icons", {}))


def detect_github_repo(config: dict[str, Any] | None = None) -> tuple[str, str] | tuple[None, None]:
    """Resolve (owner, repo) from config, GITHUB_REPOSITORY env var, or git remote origin."""
    if config and config.get("github_repo"):
        parts = str(config["github_repo"]).strip("/").split("/")
        if len(parts) == 2 and all(parts):
            return parts[0], parts[1]

    env_repo = os.environ.get("GITHUB_REPOSITORY", "").strip("/")
    if "/" in env_repo:
        owner, repo = env_repo.split("/", 1)
        if owner and repo:
            return owner, repo

    try:
        res = subprocess.run(
            ["git", "-C", str(ROOT_DIR), "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            check=True,
        )
        remote = res.stdout.strip()
        match = re.search(r"github\.com[:/]([^/]+)/([^/\s]+?)(?:\.git)?$", remote)
        if match:
            return match.group(1), match.group(2)
    except Exception:
        pass

    return None, None


def compute_pages_catalog_url(owner: str | None, repo: str | None) -> str:
    if owner and repo:
        if repo.lower() == f"{owner.lower()}.github.io":
            return f"https://{owner.lower()}.github.io/payloads.json"
        return f"https://{owner.lower()}.github.io/{repo}/payloads.json"
    return "https://<your-github-username>.github.io/<your-repo-name>/payloads.json"


def save_catalog_files(
    entries: list[dict[str, Any]],
    catalog_name: str = "PS5 Payloads",
    icons: dict[str, str] | None = None,
    catalog_path: Path = CATALOG_FILE,
    catalog_v2_path: Path = CATALOG_V2_FILE,
    icons_path: Path = ICONS_FILE,
) -> list[dict[str, Any]]:
    """Validate and atomically write icons.json, payloads.json, and payloads_v2.json."""
    validated_entries = validate_catalog_entries(entries)
    validated_icons = validate_icons_map(icons if icons is not None else load_icons(icons_path))

    # Publish icons before catalog references
    atomic_write_json(icons_path, {"icons": validated_icons})

    doc = {
        "name": utf8_truncate(catalog_name.strip() or "PS5 Payloads", 255, ""),
        "icons_url": "icons.json",
        "payloads": validated_entries,
    }
    encoded = json.dumps(doc, ensure_ascii=False).encode("utf-8")
    if len(encoded) >= 16 * 1024 * 1024:
        raise ValueError("Catalog exceeds Payload Manager's 16 MiB manifest limit")

    atomic_write_json(catalog_path, doc)
    atomic_write_json(catalog_v2_path, doc)
    return validated_entries


def _escape_md_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()


def render_payloads_summary_table(entries: list[dict[str, Any]]) -> str:
    if not entries:
        return "_No payloads mirrored yet. Add repositories to `sources.json` and run a sync._"

    rows = [
        "| Payload | Version | Description | Last Updated | Source | Direct Download |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for item in entries:
        name = _escape_md_cell(item.get("name", item["id"]))
        ver = _escape_md_cell(item.get("version", "—"))
        desc = _escape_md_cell(item.get("description", "No description provided."))
        updated = _escape_md_cell(item.get("last_update", "—"))
        source_cell = f"[Source]({item['source']})" if item.get("source") else "—"
        dl_cell = f"[Download `.elf`]({item['url']})"
        rows.append(
            f"| **{name}** | `{ver}` | {desc} | `{updated}` | {source_cell} | {dl_cell} |"
        )
    return "\n".join(rows)


def update_readme_table(
    entries: list[dict[str, Any]],
    readme_path: Path = README_FILE,
) -> None:
    if not readme_path.exists():
        return

    start_marker = "<!-- PAYLOADS_START -->"
    end_marker = "<!-- PAYLOADS_END -->"
    content = readme_path.read_text(encoding="utf-8")
    if start_marker not in content or end_marker not in content:
        return

    body = render_payloads_summary_table(entries)
    replacement = f"{start_marker}\n{body}\n{end_marker}"
    updated_content = re.sub(
        f"{re.escape(start_marker)}.*?{re.escape(end_marker)}",
        lambda _: replacement,
        content,
        flags=re.DOTALL,
    )
    if updated_content != content:
        atomic_write_text(readme_path, updated_content)


def render_payloads_documentation(
    entries: list[dict[str, Any]],
    catalog_name: str = "PS5 Payloads",
) -> str:
    lines: list[str] = [
        f"# {catalog_name} — Watched Payloads Documentation",
        "",
        "> **Auto-generated file:** Maintained automatically by `scripts/sync_payloads.py` and `.github/workflows/sync.yml`.",
        "> Stays strictly in sync with [`sources.json`](./sources.json) and [`payloads.json`](./payloads.json) whenever upstream releases update or watched sources change.",
        "",
        f"**Total Watched Payloads:** {len(entries)}",
        "",
        "## Summary Table",
        "",
        render_payloads_summary_table(entries),
        "",
    ]

    if not entries:
        return "\n".join(lines).rstrip() + "\n"

    lines.extend(["---", "", "## Detailed Payload Reference", ""])

    # Group by category in stable display order while preserving last_update sort within each category
    by_category: dict[str, list[dict[str, Any]]] = {}
    for item in entries:
        cat = item.get("category", "Uncategorized")
        by_category.setdefault(cat, []).append(item)

    preferred_category_order = [
        "System & Jailbreak",
        "Loaders",
        "Games",
        "Networking & Servers",
        "Files & Saves",
        "Monitoring & Debugging",
        "Utilities & Tools",
        "Uncategorized",
    ]
    ordered_categories = [c for c in preferred_category_order if c in by_category] + sorted(
        c for c in by_category if c not in preferred_category_order
    )

    for cat in ordered_categories:
        lines.extend([f"### {cat}", ""])
        for item in by_category[cat]:
            name = item.get("name", item["id"])
            ver = item.get("version", "—")
            desc = item.get("description", "No description provided.")
            updated = item.get("last_update", "—")
            author = item.get("author", "Unknown")
            filename = item["filename"]
            checksum = item.get("checksum", "—")
            source = item.get("source")
            url = item["url"]
            source_direct = item.get("source_direct")

            lines.append(f"#### {name} (`{ver}`)")
            lines.append("")
            lines.append(f"{desc}")
            lines.append("")
            lines.append(f"- **Payload ID:** `{item['id']}`")
            lines.append(f"- **Author:** `{author}`")
            lines.append(f"- **Version:** `{ver}`")
            lines.append(f"- **Last Updated:** `{updated}`")
            lines.append(f"- **Mirrored Filename:** `{filename}`")
            lines.append(f"- **SHA-256 Checksum:** `{checksum}`")
            if source:
                lines.append(f"- **Source Repository:** {source}")
            lines.append(f"- **Direct Download (Mirror):** {url}")
            if source_direct and source_direct != url:
                lines.append(f"- **Upstream Release Asset:** {source_direct}")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def update_payloads_doc(
    entries: list[dict[str, Any]],
    catalog_name: str = "PS5 Payloads",
    doc_path: Path = PAYLOADS_DOC_FILE,
) -> None:
    rendered = render_payloads_documentation(entries=entries, catalog_name=catalog_name)
    existing = doc_path.read_text(encoding="utf-8") if doc_path.exists() else None
    if existing != rendered:
        atomic_write_text(doc_path, rendered)


def render_index_html(
    catalog_name: str,
    entries: list[dict[str, Any]],
    catalog_url: str,
    icons: dict[str, str] | None = None,
) -> str:
    escaped_title = html.escape(catalog_name)
    escaped_url = html.escape(catalog_url)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    icons_map = icons or {}

    rows_html: list[str] = []
    for item in entries:
        name = html.escape(item.get("name", item["id"]))
        pid = html.escape(item["id"])
        cat = html.escape(item.get("category", "Uncategorized"))
        ver = html.escape(item.get("version", "—"))
        updated = html.escape(item.get("last_update", "—"))
        desc = html.escape(item.get("description", ""))
        checksum = item.get("checksum", "")
        short_hash = html.escape(checksum[:12] + "…") if checksum else "—"
        dl_url = html.escape(item["url"])
        src_url = html.escape(item.get("source", ""))
        src_link = (
            f'<a href="{src_url}" target="_blank" rel="noopener">Upstream</a> · ' if src_url else ""
        )
        icon_uri = icons_map.get(item.get("icon_key", ""), "")
        icon_html = (
            f'<img class="payload-icon" src="{html.escape(icon_uri)}" alt="" loading="lazy">'
            if icon_uri
            else '<div class="payload-icon placeholder"></div>'
        )

        rows_html.append(
            f"""
            <tr>
              <td>
                <div class="payload-cell">
                  {icon_html}
                  <div>
                    <div class="payload-name">{name}</div>
                    <div class="payload-id">id: <code>{pid}</code></div>
                    {f'<div class="payload-desc">{desc}</div>' if desc else ''}
                  </div>
                </div>
              </td>
              <td><span class="badge">{cat}</span></td>
              <td><code>{ver}</code></td>
              <td><code>{updated}</code></td>
              <td title="{html.escape(checksum)}"><code>{short_hash}</code></td>
              <td class="actions">{src_link}<a href="{dl_url}">Download</a></td>
            </tr>"""
        )

    table_section = (
        f"""
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Payload</th>
                <th>Category</th>
                <th>Version</th>
                <th>Updated</th>
                <th>SHA-256</th>
                <th>Links</th>
              </tr>
            </thead>
            <tbody>
              {''.join(rows_html)}
            </tbody>
          </table>
        </div>
        """
        if rows_html
        else """
        <div class="empty">
          <p>No payloads synced yet. Add upstream repositories to <code>sources.json</code> and push to <code>main</code> (or trigger the GitHub Action).</p>
        </div>
        """
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escaped_title} — PS5 Payload Manager Repository</title>
  <style>
    :root {{
      color-scheme: dark;
      --bg: #0b0f19;
      --panel: #131a2a;
      --border: #23304d;
      --text: #e6edf7;
      --muted: #93a4c3;
      --accent: #3b82f6;
      --accent-hover: #60a5fa;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
      padding: 2rem 1rem 4rem;
    }}
    .container {{ max-width: 1040px; margin: 0 auto; }}
    header {{ margin-bottom: 1.75rem; }}
    h1 {{ margin: 0 0 0.35rem; font-size: 1.75rem; }}
    .subtitle {{ color: var(--muted); font-size: 0.95rem; margin: 0; }}
    .card {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 1.25rem;
      margin-bottom: 1.5rem;
    }}
    .url-row {{
      display: flex;
      gap: 0.65rem;
      flex-wrap: wrap;
      margin-top: 0.65rem;
    }}
    .url-box {{
      flex: 1;
      min-width: 240px;
      background: #080c14;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 0.6rem 0.85rem;
      color: #93c5fd;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.9rem;
      overflow-x: auto;
      white-space: nowrap;
    }}
    button {{
      background: var(--accent);
      color: #fff;
      border: none;
      border-radius: 8px;
      padding: 0.6rem 1.1rem;
      font-weight: 600;
      cursor: pointer;
    }}
    button:hover {{ background: var(--accent-hover); }}
    .steps {{ margin: 0.75rem 0 0; padding-left: 1.25rem; color: var(--muted); font-size: 0.9rem; }}
    .table-wrap {{ overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.92rem; }}
    th, td {{ text-align: left; padding: 0.85rem 0.75rem; border-bottom: 1px solid var(--border); vertical-align: top; }}
    th {{ color: var(--muted); font-weight: 600; font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.04em; }}
    .payload-cell {{ display: flex; align-items: flex-start; gap: 0.75rem; }}
    .payload-icon {{ width: 40px; height: 40px; border-radius: 9px; object-fit: cover; flex-shrink: 0; background: #080c14; border: 1px solid var(--border); }}
    .payload-name {{ font-weight: 600; }}
    .payload-id {{ font-size: 0.78rem; color: var(--muted); }}
    .payload-desc {{ font-size: 0.85rem; color: var(--muted); margin-top: 0.25rem; }}
    .badge {{
      display: inline-block;
      background: rgba(59, 130, 246, 0.15);
      color: #93c5fd;
      border: 1px solid rgba(59, 130, 246, 0.35);
      border-radius: 999px;
      padding: 0.15rem 0.6rem;
      font-size: 0.78rem;
      white-space: nowrap;
    }}
    a {{ color: var(--accent-hover); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .actions {{ white-space: nowrap; }}
    .empty {{ text-align: center; color: var(--muted); padding: 2rem 1rem; }}
    footer {{ margin-top: 2rem; color: var(--muted); font-size: 0.82rem; text-align: center; }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <h1>{escaped_title}</h1>
      <p class="subtitle">{len(entries)} mirrored payload(s) · Last built {generated_at}</p>
    </header>

    <section class="card">
      <strong>Add to PS5 Payload Manager (<code>pldmgr</code>)</strong>
      <div class="url-row">
        <div class="url-box" id="repo-url">{escaped_url}</div>
        <button type="button" onclick="copyRepoUrl(this)">Copy URL</button>
      </div>
      <ol class="steps">
        <li>Open Payload Manager on your PS5 (or <code>http://&lt;PS5-IP&gt;:8084</code> in a browser).</li>
        <li>Go to <strong>Settings → Manage Sources → Add Source</strong>.</li>
        <li>Paste the URL above and click <strong>Add</strong>.</li>
      </ol>
    </section>

    <section class="card">
      {table_section}
    </section>

    <footer>
      Catalog endpoints: <a href="payloads.json">payloads.json</a> · <a href="payloads_v2.json">payloads_v2.json</a> · <a href="icons.json">icons.json</a>
    </footer>
  </div>
  <script>
    function copyRepoUrl(btn) {{
      const url = window.location.href.replace(/\\/(index\\.html)?([?#].*)?$/, '') + '/payloads.json';
      const target = url.startsWith('http') ? url : document.getElementById('repo-url').textContent.trim();
      navigator.clipboard.writeText(target).then(() => {{
        const prev = btn.textContent;
        btn.textContent = 'Copied!';
        setTimeout(() => {{ btn.textContent = prev; }}, 1800);
      }});
    }}
  </script>
</body>
</html>
"""


def build_pages_site(
    site_dir: Path = SITE_DIR,
    catalog_path: Path = CATALOG_FILE,
    icons_path: Path = ICONS_FILE,
    sources_path: Path = SOURCES_FILE,
) -> Path:
    """Assemble the static GitHub Pages output directory (`site/`)."""
    config = load_sources_config(sources_path)
    catalog_name = config.get("catalog_name", "PS5 Payloads")
    entries = validate_catalog_entries(load_existing_catalog(catalog_path))
    icons = load_icons(icons_path)

    if site_dir.exists():
        shutil.rmtree(site_dir)
    site_dir.mkdir(parents=True, exist_ok=True)

    # Save v2 object wrapper to both payloads.json and payloads_v2.json, plus legacy bare array payloads_v1.json
    save_catalog_files(
        entries=entries,
        catalog_name=catalog_name,
        icons=icons,
        catalog_path=site_dir / "payloads.json",
        catalog_v2_path=site_dir / "payloads_v2.json",
        icons_path=site_dir / "icons.json",
    )
    legacy_entries = [{k: v for k, v in item.items() if k != "id"} for item in entries]
    atomic_write_json(site_dir / "payloads_v1.json", legacy_entries)

    # Optional markdown details directory for details_url support
    details_src = ROOT_DIR / "details"
    if details_src.is_dir():
        shutil.copytree(details_src, site_dir / "details")

    owner, repo = detect_github_repo(config)
    catalog_url = compute_pages_catalog_url(owner, repo)
    atomic_write_text(
        site_dir / "index.html",
        render_index_html(catalog_name=catalog_name, entries=entries, catalog_url=catalog_url, icons=icons),
    )
    atomic_write_text(site_dir / ".nojekyll", "")
    return site_dir
