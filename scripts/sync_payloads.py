#!/usr/bin/env python3
"""Poll upstream PS5 payload sources, extract/hash binaries, and build mirror catalogs.

Supports:
- GitHub Releases (latest, pre-release fallback, or pinned tag; detects silent re-tags via SHA-256/updated_at)
- Forgejo / Gitea Releases (e.g. git.etawen.dev)
- JSON update manifests (`manifest_url`, e.g. Cloudflare Workers `latest.json`)
- Direct .elf / .bin / .zip HTTP(S) URLs
- Automatic .zip and .tar.gz extraction with single-ELF auto-detection or `extract_file` filter
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import shutil
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Allow running directly as `python3 scripts/sync_payloads.py` or importing as `scripts.sync_payloads`
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.catalog import (
    CATALOG_FILE,
    CATALOG_V2_FILE,
    ICONS_FILE,
    PAYLOADS_DOC_FILE,
    README_FILE,
    ROOT_DIR,
    SITE_DIR,
    SOURCES_FILE,
    build_pages_site,
    detect_github_repo,
    load_existing_catalog,
    load_icons,
    load_sources_config,
    payload_id,
    sanitize_filename_stem,
    sanitize_version_for_filename,
    save_catalog_files,
    update_payloads_doc,
    update_readme_table,
    validate_id,
)

DIST_PAYLOADS_DIR = ROOT_DIR / "dist" / "payloads"
MAX_PAYLOAD_BYTES = 512 * 1024 * 1024  # Payload Manager 512 MiB binary limit
USER_AGENT = "ps5-payload-repo-sync/1.0 (+https://github.com/itsPLK/ps5-payload-manager)"

_LAST_HOST_REQUEST_AT: dict[str, float] = {}
_RELEASE_CACHE: dict[tuple[str, str, str, bool, str | None], dict[str, Any] | None] = {}


def _pace_host(url: str, min_interval_sec: float = 1.5) -> None:
    """Polite per-host spacing for third-party Forgejo/Gitea servers with strict burst limits."""
    host = urllib.parse.urlparse(url).netloc.lower()
    if not host or host.endswith(("github.com", "githubusercontent.com")):
        return
    now = time.monotonic()
    prev = _LAST_HOST_REQUEST_AT.get(host)
    if prev is not None:
        wait = min_interval_sec - (now - prev)
        if wait > 0:
            time.sleep(wait)
    _LAST_HOST_REQUEST_AT[host] = time.monotonic()


def _urlopen_with_retry(req: urllib.request.Request, timeout: int = 30, retries: int = 4):
    """Open URL with automatic Retry-After / exponential backoff on HTTP 429 and transient 5xx."""
    url = req.full_url
    for attempt in range(retries):
        _pace_host(url)
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 502, 503, 504) and attempt < retries - 1:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                delay = float(retry_after) if (retry_after and retry_after.isdigit()) else (2.0 ** (attempt + 1))
                delay = min(max(delay, 1.5), 30.0)
                print(f"  [retry] HTTP {exc.code} from {urllib.parse.urlparse(url).netloc}; waiting {delay:.1f}s...")
                time.sleep(delay)
                continue
            raise


def github_headers(accept: str = "application/vnd.github+json") -> dict[str, str]:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": accept,
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
        headers["X-GitHub-Api-Version"] = "2022-11-28"
    return headers


def http_json(url: str, is_github: bool = False, timeout: int = 30) -> Any:
    headers = (
        github_headers()
        if is_github
        else {"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    req = urllib.request.Request(url, headers=headers)
    with _urlopen_with_retry(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse_git_repo_url(url: str) -> tuple[str | None, str | None, str | None]:
    """Extract (domain, owner, repo) from a GitHub / Gitea / Forgejo URL."""
    parsed = urllib.parse.urlparse((url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None, None, None
    parts = [p for p in parsed.path.strip("/").split("/") if p]
    if len(parts) < 2:
        return None, None, None
    owner = parts[0]
    repo = parts[1]
    if repo.endswith(".git"):
        repo = repo[:-4]
    return parsed.netloc.lower(), owner, repo


def fetch_github_repo_meta(owner: str, repo: str) -> dict[str, Any]:
    try:
        return http_json(f"https://api.github.com/repos/{owner}/{repo}", is_github=True)
    except Exception:
        return {}


def fetch_upstream_release(
    domain: str,
    owner: str,
    repo: str,
    include_prereleases: bool = False,
    pinned_tag: str | None = None,
) -> dict[str, Any] | None:
    """Fetch the target release metadata from GitHub or Gitea/Forgejo (cached per run)."""
    cache_key = (domain, owner, repo, include_prereleases, pinned_tag)
    if cache_key in _RELEASE_CACHE:
        return _RELEASE_CACHE[cache_key]

    result = _fetch_upstream_release_uncached(domain, owner, repo, include_prereleases, pinned_tag)
    _RELEASE_CACHE[cache_key] = result
    return result


def _fetch_upstream_release_uncached(
    domain: str,
    owner: str,
    repo: str,
    include_prereleases: bool = False,
    pinned_tag: str | None = None,
) -> dict[str, Any] | None:
    is_gh = domain == "github.com"
    api_base = (
        f"https://api.github.com/repos/{owner}/{repo}"
        if is_gh
        else f"https://{domain}/api/v1/repos/{owner}/{repo}"
    )

    if pinned_tag:
        try:
            return http_json(f"{api_base}/releases/tags/{urllib.parse.quote(pinned_tag)}", is_github=is_gh)
        except urllib.error.HTTPError as exc:
            print(f"  [warn] Pinned tag {pinned_tag!r} not found for {owner}/{repo}: HTTP {exc.code}")
            return None

    if not include_prereleases:
        try:
            rel = http_json(f"{api_base}/releases/latest", is_github=is_gh)
            if isinstance(rel, dict) and rel.get("assets"):
                return rel
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                print(f"  [warn] Error checking latest release for {owner}/{repo}: HTTP {exc.code}")
                return None
        except Exception as exc:
            print(f"  [warn] Error checking latest release for {owner}/{repo}: {exc}")
            return None

    # Fallback (or explicit include_prereleases): inspect recent non-draft releases
    list_url = f"{api_base}/releases?per_page=10" if is_gh else f"{api_base}/releases?limit=10"
    try:
        releases = http_json(list_url, is_github=is_gh)
        if isinstance(releases, list):
            non_drafts = [r for r in releases if not r.get("draft") and r.get("assets")]
            if not include_prereleases:
                stable = [r for r in non_drafts if not r.get("prerelease")]
                if stable:
                    return stable[0]
            if non_drafts:
                return non_drafts[0]
    except Exception as exc:
        print(f"  [warn] Error listing releases for {owner}/{repo}: {exc}")
    return None


def fetch_manifest_asset(manifest_url: str, spec: dict[str, Any]) -> dict[str, Any]:
    """Fetch a JSON update manifest and extract download URL, version, optional SHA-256, and date."""
    manifest = http_json(manifest_url, is_github=False)
    if not isinstance(manifest, dict):
        raise ValueError(f"Manifest at {manifest_url!r} did not return a JSON object")

    url_field = str(spec.get("manifest_url_field") or "url")
    version_field = str(spec.get("manifest_version_field") or "version")
    sha256_field = str(spec.get("manifest_sha256_field") or "sha256")
    date_field = str(spec.get("manifest_date_field") or "date")

    download_url = str(manifest.get(url_field) or "").strip()
    if not download_url.startswith(("https://", "http://")):
        raise ValueError(
            f"Manifest field {url_field!r} missing valid HTTP(S) URL in {manifest_url!r}: {download_url!r}"
        )

    version = str(manifest.get(version_field) or spec.get("version") or "latest").strip()

    raw_sha = str(manifest.get(sha256_field) or "").strip().lower()
    archive_sha256: str | None = None
    if raw_sha:
        if not re.match(r"^[0-9a-f]{64}$", raw_sha):
            raise ValueError(
                f"Manifest field {sha256_field!r} is not a 64-char hex SHA-256 in {manifest_url!r}: {raw_sha!r}"
            )
        archive_sha256 = raw_sha

    raw_date = str(manifest.get(date_field) or "").strip()
    parsed_date: str | None = None
    if raw_date and re.match(r"^\d{4}-\d{2}-\d{2}", raw_date):
        parsed_date = parse_iso_date(raw_date)

    asset_name = Path(urllib.parse.urlparse(download_url).path).name
    return {
        "download_url": download_url,
        "asset_name": asset_name,
        "version": version,
        "archive_sha256": archive_sha256,
        "date": parsed_date,
    }


def score_release_asset(
    asset_name: str,
    repo_name: str,
    item_name: str,
    preferred_ext: str = ".elf",
    asset_pattern: str | None = None,
    allow_archives: bool = True,
) -> float:
    """Score a release asset; returns < 0 when unsuitable."""
    lower = asset_name.lower()

    # Reject signatures, checksum text files, source archives, PC apps, packages
    if lower.endswith((".sha256", ".md5", ".sig", ".asc", ".txt", ".md", ".exe", ".msi", ".apk", ".pkg", ".7z")):
        return -1.0

    if asset_pattern and not re.search(asset_pattern, asset_name, re.IGNORECASE):
        return -1.0

    is_archive = lower.endswith((".zip", ".tar.gz", ".tgz"))
    is_binary = lower.endswith((".elf", ".bin"))
    if not is_binary and not (allow_archives and is_archive):
        return -1.0

    score = 0.0
    if lower.endswith(preferred_ext.lower()):
        score += 15.0
    elif is_binary:
        score += 8.0
    elif is_archive:
        # Prefer direct .elf/.bin when released alongside a .zip unless extract_file/pattern requested it
        score += 3.0

    if "ps5" in lower:
        score += 10.0
    if "ps4" in lower and "ps4" not in f"{repo_name} {item_name}".lower():
        score -= 20.0

    context = f"{repo_name} {item_name}".lower()
    for penalty_word, penalty in (("installer", 8.0), ("install", 5.0), ("helper", 10.0), ("stub", 10.0), ("pc", 8.0)):
        if penalty_word in lower and penalty_word not in context:
            score -= penalty

    tokens = [
        w
        for w in re.findall(r"[a-z0-9]+", context)
        if len(w) > 2 and w not in {"ps5", "ps4", "release", "payload", "the", "for"}
    ]
    for token in tokens:
        if token in lower:
            score += 3.0

    score -= len(asset_name) / 100.0
    return score


def select_best_asset(
    assets: list[dict[str, Any]],
    repo_name: str,
    item_name: str,
    preferred_ext: str = ".elf",
    asset_pattern: str | None = None,
    has_extract_file: bool = False,
) -> dict[str, Any] | None:
    scored: list[tuple[float, dict[str, Any]]] = []
    for asset in assets:
        name = asset.get("name") or ""
        if not name:
            continue
        score = score_release_asset(
            asset_name=name,
            repo_name=repo_name,
            item_name=item_name,
            preferred_ext=preferred_ext,
            asset_pattern=asset_pattern,
            allow_archives=True,
        )
        if has_extract_file and name.lower().endswith((".zip", ".tar.gz", ".tgz")) and score >= 0:
            score += 20.0
        if score >= 0:
            scored.append((score, asset))
    if not scored:
        return None
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return scored[0][1]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def stream_download(url: str, dest: Path, timeout: int = 120) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    parsed = urllib.parse.urlparse(url)
    is_gh_domain = parsed.netloc.lower().endswith(("github.com", "githubusercontent.com"))
    headers = {"User-Agent": USER_AGENT}
    if is_gh_domain:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if token and "api.github.com" in parsed.netloc.lower():
            headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, headers=headers)
    total = 0
    with _urlopen_with_retry(req, timeout=timeout) as resp, dest.open("wb") as out:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_PAYLOAD_BYTES:
                raise ValueError(f"Download exceeds 512 MiB limit: {url}")
            out.write(chunk)
    if total == 0:
        raise ValueError(f"Downloaded empty file from {url}")


def match_archive_member(
    members: list[str],
    extract_file: str | None,
    preferred_ext: str = ".elf",
) -> str:
    """Choose the target payload binary inside an archive."""
    files = [m for m in members if not m.endswith("/") and not Path(m).name.startswith("._")]
    if extract_file:
        # Exact match, basename match, glob match, or regex match
        for m in files:
            if m == extract_file or Path(m).name == extract_file or fnmatch.fnmatch(m, extract_file) or fnmatch.fnmatch(Path(m).name, extract_file):
                return m
        regex_hits = [m for m in files if re.search(extract_file, m, re.IGNORECASE)]
        if len(regex_hits) == 1:
            return regex_hits[0]
        raise ValueError(f"Archive does not contain matching extract_file={extract_file!r}; members={files}")

    preferred = [m for m in files if m.lower().endswith(preferred_ext.lower())]
    if len(preferred) == 1:
        return preferred[0]
    binaries = [m for m in files if m.lower().endswith((".elf", ".bin"))]
    if len(binaries) == 1:
        return binaries[0]
    if not binaries:
        raise ValueError(f"No .elf or .bin files found in archive (members={files})")
    raise ValueError(
        f"Multiple payload binaries in archive {binaries}; set 'extract_file' in sources.json to disambiguate"
    )


def extract_payload_from_archive(
    archive_path: Path,
    dest_dir: Path,
    stem: str,
    version: str,
    extract_file: str | None = None,
    preferred_ext: str = ".elf",
) -> Path:
    """Extract a single .elf/.bin from a .zip or .tar.gz archive into dest_dir."""
    lower_name = archive_path.name.lower()
    dest_dir.mkdir(parents=True, exist_ok=True)

    if lower_name.endswith(".zip"):
        with zipfile.ZipFile(archive_path, "r") as zf:
            chosen = match_archive_member(zf.namelist(), extract_file, preferred_ext)
            info = zf.getinfo(chosen)
            if info.file_size <= 0 or info.file_size > MAX_PAYLOAD_BYTES:
                raise ValueError(f"Invalid extracted member size ({info.file_size} bytes) for {chosen!r}")
            ext = Path(chosen).suffix.lower() or preferred_ext
            out_path = dest_dir / f"{stem}_{sanitize_version_for_filename(version)}{ext}"
            with zf.open(chosen, "r") as src, out_path.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            return out_path

    if lower_name.endswith((".tar.gz", ".tgz")):
        with tarfile.open(archive_path, "r:gz") as tf:
            file_members = [m for m in tf.getmembers() if m.isfile()]
            chosen_name = match_archive_member([m.name for m in file_members], extract_file, preferred_ext)
            member = next(m for m in file_members if m.name == chosen_name)
            if member.size <= 0 or member.size > MAX_PAYLOAD_BYTES:
                raise ValueError(f"Invalid extracted member size ({member.size} bytes) for {chosen_name!r}")
            ext = Path(chosen_name).suffix.lower() or preferred_ext
            out_path = dest_dir / f"{stem}_{sanitize_version_for_filename(version)}{ext}"
            extracted = tf.extractfile(member)
            if extracted is None:
                raise ValueError(f"Could not read {chosen_name!r} from tar archive")
            with extracted, out_path.open("wb") as dst:
                shutil.copyfileobj(extracted, dst)
            return out_path

    raise ValueError(f"Unsupported archive format: {archive_path.name}")


def fetch_mirror_release_assets(owner: str | None, repo: str | None, release_tag: str) -> dict[str, int]:
    """Return {asset_name: asset_id} currently present on our rolling GitHub Release."""
    if not owner or not repo:
        return {}
    url = f"https://api.github.com/repos/{owner}/{repo}/releases/tags/{urllib.parse.quote(release_tag)}"
    try:
        rel = http_json(url, is_github=True)
        return {
            asset["name"]: int(asset["id"])
            for asset in rel.get("assets", [])
            if asset.get("name") and asset.get("id")
        }
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return {}
        print(f"[warn] Failed to inspect mirror release {owner}/{repo}@{release_tag}: HTTP {exc.code}")
        return {}
    except Exception as exc:
        print(f"[warn] Failed to inspect mirror release {owner}/{repo}@{release_tag}: {exc}")
        return {}


def parse_iso_date(raw_ts: str | None) -> str:
    if raw_ts and len(raw_ts) >= 10 and re.match(r"^\d{4}-\d{2}-\d{2}", raw_ts):
        return raw_ts[:10]
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def write_github_output(values: dict[str, str]) -> None:
    output_file = os.environ.get("GITHUB_OUTPUT")
    if not output_file:
        return
    with open(output_file, "a", encoding="utf-8") as handle:
        for key, val in values.items():
            handle.write(f"{key}={val}\n")


def sync_all(
    sources_path: Path = SOURCES_FILE,
    catalog_path: Path = CATALOG_FILE,
    catalog_v2_path: Path = CATALOG_V2_FILE,
    icons_path: Path = ICONS_FILE,
    readme_path: Path = README_FILE,
    payloads_doc_path: Path = PAYLOADS_DOC_FILE,
    site_dir: Path = SITE_DIR,
    dist_dir: Path = DIST_PAYLOADS_DIR,
    force_download: bool = False,
    use_direct_urls: bool = False,
) -> dict[str, Any]:
    config = load_sources_config(sources_path)
    catalog_name = config.get("catalog_name", "PS5 Payloads")
    release_tag = config.get("release_tag", "payloads-mirror")
    source_specs: list[dict[str, Any]] = config.get("sources", [])

    owner, repo = detect_github_repo(config)
    mirror_base_url: str | None = None
    if owner and repo and not use_direct_urls:
        mirror_base_url = f"https://github.com/{owner}/{repo}/releases/download/{release_tag}"

    mirror_assets = fetch_mirror_release_assets(owner, repo, release_tag) if mirror_base_url else {}
    existing_by_id = {item["id"]: item for item in load_existing_catalog(catalog_path) if item.get("id")}
    icons = load_icons(icons_path)

    if dist_dir.exists():
        shutil.rmtree(dist_dir)
    dist_dir.mkdir(parents=True, exist_ok=True)

    next_entries: list[dict[str, Any]] = []
    staged_files: list[Path] = []
    catalog_changed = False

    for spec in source_specs:
        if spec.get("enabled", True) is False:
            continue

        source_url = (spec.get("source") or "").strip()
        direct_url = (spec.get("direct_url") or "").strip()
        manifest_url = (spec.get("manifest_url") or "").strip()
        domain, up_owner, up_repo = parse_git_repo_url(source_url) if source_url else (None, None, None)

        raw_name = (
            spec.get("name")
            or up_repo
            or Path(urllib.parse.urlparse(direct_url).path).stem
            or Path(urllib.parse.urlparse(manifest_url).path).stem
            or "payload"
        ).strip()
        pid = validate_id(spec.get("id") or payload_id(raw_name))
        prev = existing_by_id.get(pid, {})

        print(f"Checking [{pid}] ({raw_name})...")

        preferred_ext = spec.get("preferred_ext") or (".bin" if up_repo and "etahen" in up_repo.lower() else ".elf")
        extract_file = spec.get("extract_file")
        stem = sanitize_filename_stem(spec.get("filename_stem") or pid)

        download_url: str | None = None
        asset_name: str | None = None
        new_version: str = ""
        new_date: str = ""
        upstream_sha256: str | None = None
        manifest_sha256: str | None = None
        author = spec.get("author") or prev.get("author") or up_owner
        description = spec.get("description") or prev.get("description")
        canonical_source = source_url or prev.get("source")

        if manifest_url:
            canonical_source = source_url or manifest_url
            try:
                info = fetch_manifest_asset(manifest_url, spec)
            except Exception as exc:
                print(f"  [warn] Could not fetch manifest {manifest_url}: {exc}; keeping previous entry if cached.")
                if prev:
                    next_entries.append(prev)
                continue

            download_url = info["download_url"]
            asset_name = info["asset_name"] or f"{stem}{preferred_ext}"
            new_version = info["version"]
            manifest_sha256 = info["archive_sha256"]
            if manifest_sha256 and not asset_name.lower().endswith((".zip", ".tar.gz", ".tgz")):
                upstream_sha256 = manifest_sha256

            if info["date"]:
                new_date = info["date"]
            elif (
                prev
                and prev.get("version") == new_version
                and prev.get("source_direct") == download_url
                and prev.get("last_update")
            ):
                new_date = prev["last_update"]
            else:
                new_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        elif direct_url:
            download_url = direct_url
            asset_name = Path(urllib.parse.urlparse(direct_url).path).name or f"{stem}{preferred_ext}"
            new_version = str(spec.get("version") or prev.get("version") or "latest")
            new_date = prev.get("last_update") or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        elif domain and up_owner and up_repo:
            if not canonical_source.endswith("/releases"):
                canonical_source = f"https://{domain}/{up_owner}/{up_repo}/releases"
            release = fetch_upstream_release(
                domain=domain,
                owner=up_owner,
                repo=up_repo,
                include_prereleases=bool(spec.get("include_prereleases", False)),
                pinned_tag=spec.get("tag"),
            )
            if not release:
                print(f"  [warn] Could not fetch release for {up_owner}/{up_repo}; keeping previous entry if cached.")
                if prev:
                    next_entries.append(prev)
                continue

            asset = select_best_asset(
                assets=release.get("assets", []),
                repo_name=up_repo,
                item_name=raw_name,
                preferred_ext=preferred_ext,
                asset_pattern=spec.get("asset_pattern"),
                has_extract_file=bool(extract_file),
            )
            if not asset:
                print(f"  [warn] No matching payload asset in {up_owner}/{up_repo}@{release.get('tag_name')}")
                if prev:
                    next_entries.append(prev)
                continue

            download_url = asset.get("browser_download_url")
            asset_name = asset.get("name") or ""
            new_version = str(release.get("tag_name") or spec.get("version") or "latest")
            new_date = parse_iso_date(asset.get("updated_at") or release.get("published_at"))

            digest_str = str(asset.get("digest") or "")
            if digest_str.startswith("sha256:") and len(digest_str) == 71:
                upstream_sha256 = digest_str.split(":", 1)[1].lower()

            if not description and domain == "github.com":
                meta = fetch_github_repo_meta(up_owner, up_repo)
                if meta.get("description"):
                    description = str(meta["description"]).strip()
        else:
            print(f"  [warn] Source {pid!r} has neither valid 'source' repo URL, 'direct_url', nor 'manifest_url'; skipping.")
            continue

        if not download_url or not asset_name:
            if prev:
                next_entries.append(prev)
            continue

        is_archive = asset_name.lower().endswith((".zip", ".tar.gz", ".tgz"))
        provisional_ext = preferred_ext if is_archive else (Path(asset_name).suffix.lower() or preferred_ext)
        expected_filename = prev.get("filename") or f"{stem}_{sanitize_version_for_filename(new_version)}{provisional_ext}"
        if prev.get("version") != new_version:
            expected_filename = f"{stem}_{sanitize_version_for_filename(new_version)}{provisional_ext}"

        missing_on_mirror = bool(mirror_base_url) and (expected_filename not in mirror_assets)
        digest_mismatch = bool(
            not is_archive and upstream_sha256 and prev.get("checksum") and upstream_sha256 != prev.get("checksum")
        )
        needs_download = (
            force_download
            or not prev
            or prev.get("version") != new_version
            or prev.get("source_direct") != download_url
            or bool(direct_url)  # Always verify direct rolling URLs
            or digest_mismatch
            or missing_on_mirror
        )

        if not needs_download:
            print(f"  Up to date ({new_version})")
            updated_entry = dict(prev)
            updated_entry["name"] = raw_name
            if spec.get("category"):
                updated_entry["category"] = spec["category"]
            if description:
                updated_entry["description"] = description
            if author:
                updated_entry["author"] = author
            if canonical_source:
                updated_entry["source"] = canonical_source
            if spec.get("icon_key"):
                updated_entry["icon_key"] = spec["icon_key"]
            if spec.get("details_url"):
                updated_entry["details_url"] = spec["details_url"]
            if mirror_base_url:
                updated_entry["url"] = f"{mirror_base_url}/{updated_entry['filename']}"
            next_entries.append(updated_entry)
            continue

        # Download & extract/stage
        print(f"  Fetching {asset_name} ({new_version})...")
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_path = Path(tmpdir) / asset_name
                stream_download(download_url, tmp_path)

                if manifest_sha256:
                    downloaded_sha = sha256_file(tmp_path)
                    if downloaded_sha != manifest_sha256:
                        raise ValueError(
                            f"Downloaded SHA-256 {downloaded_sha} does not match manifest sha256 {manifest_sha256}"
                        )

                if is_archive:
                    staged_path = extract_payload_from_archive(
                        archive_path=tmp_path,
                        dest_dir=dist_dir,
                        stem=stem,
                        version=new_version,
                        extract_file=extract_file,
                        preferred_ext=preferred_ext,
                    )
                else:
                    ext = Path(asset_name).suffix.lower() or preferred_ext
                    staged_path = dist_dir / f"{stem}_{sanitize_version_for_filename(new_version)}{ext}"
                    shutil.copy2(tmp_path, staged_path)

            checksum = sha256_file(staged_path)

            # For direct rolling URLs, if checksum matches previous AND mirror already has the file, skip re-upload
            if (
                direct_url
                and prev
                and prev.get("checksum") == checksum
                and not missing_on_mirror
                and not force_download
            ):
                staged_path.unlink(missing_ok=True)
                print(f"  Direct URL unchanged (SHA-256 {checksum[:12]}…)")
                next_entries.append(prev)
                continue

            if direct_url and (not prev or prev.get("checksum") != checksum):
                new_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

            final_filename = staged_path.name
            if mirror_base_url:
                final_url = f"{mirror_base_url}/{final_filename}"
                staged_files.append(staged_path)
            else:
                if is_archive:
                    # Without a configured GitHub mirror repo yet, use a placeholder mirror URL
                    final_url = f"https://github.com/OWNER/REPO/releases/download/{release_tag}/{final_filename}"
                else:
                    final_url = download_url

            entry: dict[str, Any] = {
                "id": pid,
                "name": raw_name,
                "filename": final_filename,
                "url": final_url,
                "version": new_version,
                "last_update": new_date,
                "checksum": checksum,
                "category": spec.get("category") or prev.get("category") or "Uncategorized",
            }
            if description:
                entry["description"] = description
            if author:
                entry["author"] = author
            if canonical_source:
                entry["source"] = canonical_source
            entry["source_direct"] = download_url
            if spec.get("details_url") or prev.get("details_url"):
                entry["details_url"] = spec.get("details_url") or prev.get("details_url")
            if spec.get("icon_key") or prev.get("icon_key"):
                entry["icon_key"] = spec.get("icon_key") or prev.get("icon_key")

            next_entries.append(entry)
        except Exception as exc:
            print(f"  [error] Failed syncing {pid}: {exc}")
            if prev:
                next_entries.append(prev)

    # Sort newest updates first, breaking ties alphabetically by id
    next_entries.sort(key=lambda item: (item.get("last_update", ""), item["id"]), reverse=True)

    before_json = catalog_path.read_text(encoding="utf-8") if catalog_path.exists() else ""
    validated = save_catalog_files(
        entries=next_entries,
        catalog_name=catalog_name,
        icons=icons,
        catalog_path=catalog_path,
        catalog_v2_path=catalog_v2_path,
        icons_path=icons_path,
    )
    after_json = catalog_path.read_text(encoding="utf-8")
    catalog_changed = (before_json != after_json) or bool(staged_files)

    before_readme = readme_path.read_text(encoding="utf-8") if readme_path.exists() else ""
    before_doc = payloads_doc_path.read_text(encoding="utf-8") if payloads_doc_path.exists() else ""

    update_readme_table(validated, readme_path=readme_path)
    update_payloads_doc(validated, catalog_name=catalog_name, doc_path=payloads_doc_path)

    after_readme = readme_path.read_text(encoding="utf-8") if readme_path.exists() else ""
    after_doc = payloads_doc_path.read_text(encoding="utf-8") if payloads_doc_path.exists() else ""
    docs_changed = (before_readme != after_readme) or (before_doc != after_doc)
    catalog_changed = catalog_changed or docs_changed

    build_pages_site(
        site_dir=site_dir,
        catalog_path=catalog_path,
        icons_path=icons_path,
        sources_path=sources_path,
    )

    try:
        site_out = str(site_dir.relative_to(ROOT_DIR))
    except ValueError:
        site_out = str(site_dir)

    write_github_output(
        {
            "changed": "true" if catalog_changed else "false",
            "staged_count": str(len(staged_files)),
            "release_tag": release_tag,
            "site_dir": site_out,
        }
    )

    print(
        f"\nSync complete: {len(validated)} catalog entries, "
        f"{len(staged_files)} binary update(s) staged, changed={catalog_changed}."
    )
    return {
        "entries": validated,
        "staged_files": staged_files,
        "changed": catalog_changed,
        "release_tag": release_tag,
    }


def prune_stale_release_assets(
    sources_path: Path = SOURCES_FILE,
    catalog_path: Path = CATALOG_FILE,
) -> int:
    """Delete superseded binary assets from the rolling GitHub Release."""
    config = load_sources_config(sources_path)
    release_tag = config.get("release_tag", "payloads-mirror")
    owner, repo = detect_github_repo(config)
    if not owner or not repo:
        print("Skipping release asset cleanup (no GitHub repository detected).")
        return 0

    active_filenames = {item["filename"] for item in load_existing_catalog(catalog_path) if item.get("filename")}
    current_assets = fetch_mirror_release_assets(owner, repo, release_tag)
    removed = 0

    for asset_name, asset_id in current_assets.items():
        if asset_name in active_filenames:
            continue
        del_url = f"https://api.github.com/repos/{owner}/{repo}/releases/assets/{asset_id}"
        req = urllib.request.Request(del_url, headers=github_headers(), method="DELETE")
        try:
            with urllib.request.urlopen(req, timeout=30):
                pass
            print(f"Removed superseded release asset: {asset_name}")
            removed += 1
        except Exception as exc:
            print(f"[warn] Could not delete stale asset {asset_name} ({asset_id}): {exc}")

    return removed


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync upstream PS5 payload sources and build catalog.")
    parser.add_argument("--force", action="store_true", help="Force re-download of all configured sources")
    parser.add_argument(
        "--direct-urls",
        action="store_true",
        help="Write upstream direct download URLs instead of mirror release URLs (for local testing)",
    )
    parser.add_argument(
        "--prune-release",
        action="store_true",
        help="Only prune superseded assets from the rolling GitHub Release",
    )
    parser.add_argument(
        "--build-site-only",
        action="store_true",
        help="Rebuild static GitHub Pages bundle (`site/`) without polling upstream sources",
    )
    args = parser.parse_args()

    if args.prune_release:
        prune_stale_release_assets()
        return 0

    if args.build_site_only:
        out = build_pages_site()
        print(f"Built GitHub Pages bundle at {out}")
        return 0

    sync_all(force_download=args.force, use_direct_urls=args.direct_urls)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
