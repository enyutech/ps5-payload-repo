#!/usr/bin/env python3
"""Fetch and convert official payload icons into PS5 WebKit-safe (<12,288 char) data URIs.

Supports:
- Direct SVG minification (zero external tools)
- macOS built-in `/usr/bin/sips` or Pillow (if installed) for PNG/JPEG resizing & compression
- `@username` GitHub avatar shorthand and `github.com/.../blob/...` URL normalization
"""

from __future__ import annotations

import argparse
import base64
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.catalog import (
    ICONS_FILE,
    SOURCES_FILE,
    assign_icon_data_uri,
    atomic_write_json,
    load_icons,
    load_sources_config,
)

MAX_DATA_URI_CHARS = 12000
USER_AGENT = "ps5-payload-repo-icon-helper/1.0"


def normalize_icon_url(source: str) -> str:
    source = source.strip()
    if source.startswith("data:image/"):
        return source
    if source.startswith("@"):
        return f"https://github.com/{source[1:].strip()}.png"
    blob_match = re.match(r"^https?://github\.com/([^/]+)/([^/]+)/blob/([^/]+)/(.*)$", source)
    if blob_match:
        owner, repo, branch, rel_path = blob_match.groups()
        return f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{rel_path}"
    return source


def fetch_raw_image(source: str) -> tuple[bytes, str]:
    normalized = normalize_icon_url(source)
    if normalized.startswith("data:image/"):
        header, b64 = normalized.split(",", 1)
        mime = header.split(";")[0].replace("data:", "")
        return base64.b64decode(b64), mime
    if normalized.startswith(("http://", "https://")):
        req = urllib.request.Request(normalized, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read(), (resp.headers.get("Content-Type") or "")
    path = Path(normalized)
    if path.exists():
        return path.read_bytes(), ""
    raise FileNotFoundError(f"Icon source not found: {source}")


def _encode_uri(mime: str, raw: bytes) -> str:
    return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"


def _convert_with_sips(raw_bytes: bytes, max_chars: int = MAX_DATA_URI_CHARS) -> str:
    sips_bin = shutil.which("sips") or "/usr/bin/sips"
    if not os.path.exists(sips_bin):
        raise RuntimeError("macOS `sips` utility not available")

    with tempfile.TemporaryDirectory() as tmp:
        in_path = Path(tmp) / "input.img"
        in_path.write_bytes(raw_bytes)

        # Try lossless PNG first at descending square dimensions (preserves rounded alpha corners)
        for dim in (96, 80, 72, 64, 56, 48):
            out_png = Path(tmp) / f"out_{dim}.png"
            res = subprocess.run(
                [sips_bin, "-s", "format", "png", "-Z", str(dim), str(in_path), "--out", str(out_png)],
                capture_output=True,
                text=True,
            )
            if res.returncode == 0 and out_png.exists():
                uri = _encode_uri("image/png", out_png.read_bytes())
                if len(uri) <= max_chars:
                    return uri

        # Fallback to JPEG at descending dimensions & qualities for dense photographic icons
        for dim in (128, 96, 80, 64):
            for quality in ("80", "70", "60"):
                out_jpg = Path(tmp) / f"out_{dim}_{quality}.jpg"
                res = subprocess.run(
                    [
                        sips_bin,
                        "-s",
                        "format",
                        "jpeg",
                        "-s",
                        "formatOptions",
                        quality,
                        "-Z",
                        str(dim),
                        str(in_path),
                        "--out",
                        str(out_jpg),
                    ],
                    capture_output=True,
                    text=True,
                )
                if res.returncode == 0 and out_jpg.exists():
                    uri = _encode_uri("image/jpeg", out_jpg.read_bytes())
                    if len(uri) <= max_chars:
                        return uri

    raise ValueError(f"Could not compress image below {max_chars} chars")


def convert_to_data_uri(source: str, max_chars: int = MAX_DATA_URI_CHARS) -> str:
    if source.strip().startswith(("data:image/png;base64,", "data:image/jpeg;base64,", "data:image/svg+xml;base64,")):
        if len(source.strip()) <= max_chars:
            return source.strip()

    raw_bytes, mime_hint = fetch_raw_image(source)
    stripped = raw_bytes.lstrip()

    # Preserve compact SVGs directly
    if "svg" in mime_hint.lower() or stripped.startswith(b"<svg") or (stripped.startswith(b"<?xml") and b"<svg" in stripped[:400]):
        svg_text = raw_bytes.decode("utf-8", errors="ignore")
        svg_text = re.sub(r"<!--.*?-->", "", svg_text, flags=re.DOTALL)
        svg_text = re.sub(r"\s+", " ", svg_text).strip()
        uri = _encode_uri("image/svg+xml", svg_text.encode("utf-8"))
        if len(uri) <= max_chars:
            return uri

    # If already a tiny PNG or JPEG under limit, keep as-is
    if raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        uri = _encode_uri("image/png", raw_bytes)
        if len(uri) <= max_chars:
            return uri
    elif raw_bytes.startswith(b"\xff\xd8\xff"):
        uri = _encode_uri("image/jpeg", raw_bytes)
        if len(uri) <= max_chars:
            return uri

    return _convert_with_sips(raw_bytes, max_chars=max_chars)


def set_payload_icon(
    target_id: str,
    icon_source: str,
    sources_path: Path = SOURCES_FILE,
    icons_path: Path = ICONS_FILE,
) -> str:
    config = load_sources_config(sources_path)
    matched = [s for s in config["sources"] if s.get("id") == target_id]
    if not matched:
        raise ValueError(f"Payload id {target_id!r} not found in {sources_path.name}")

    data_uri = convert_to_data_uri(icon_source)
    icons = load_icons(icons_path)
    key = assign_icon_data_uri(icons, data_uri)
    atomic_write_json(icons_path, {"icons": icons})

    for spec in matched:
        spec["icon_key"] = key
    atomic_write_json(sources_path, config)
    return key


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch and assign a PS5 Payload Manager icon.")
    parser.add_argument("id", help="Payload ID in sources.json")
    parser.add_argument("source", help="Image URL, local path, @github_user, or data URI")
    args = parser.parse_args()

    key = set_payload_icon(args.id, args.source)
    print(f"Assigned icon_key={key[:16]}… to [{args.id}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
