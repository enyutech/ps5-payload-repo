"""Unit tests for PS5 Payload Manager custom repository tooling."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.catalog import (
    assign_icon_data_uri,
    build_pages_site,
    normalize_and_validate_entry,
    payload_id,
    save_catalog_files,
    utf8_truncate,
    validate_catalog_entries,
    validate_icons_map,
    validate_id,
)
from scripts.sync_payloads import (
    extract_payload_from_archive,
    parse_git_repo_url,
    select_best_asset,
    sync_all,
)


class CatalogValidationTests(unittest.TestCase):
    def test_payload_id_matches_pldmgr_slot_slug(self) -> None:
        self.assertEqual(payload_id("Disk Space Analyzer"), "disk-space-analyzer")
        self.assertEqual(payload_id("ps5debug-NG"), "ps5debug-ng")
        self.assertEqual(payload_id("..foo..bar__baz--"), "foo.-bar__baz")
        self.assertEqual(payload_id("🚀✨"), "payload")
        self.assertEqual(len(payload_id("a" * 200)), 127)

    def test_reserved_pldmgr_id_rejected(self) -> None:
        with self.assertRaises(ValueError):
            validate_id("pldmgr")

    def test_entry_validation_and_utf8_truncation(self) -> None:
        valid_hash = hashlib.sha256(b"elf-binary").hexdigest()
        long_desc = "🔥" * 400  # 1,600 UTF-8 bytes -> must truncate cleanly <= 1023 bytes
        entry = normalize_and_validate_entry(
            {
                "name": "FTP Server",
                "filename": "ftpsrv_v0.19.elf",
                "url": "https://example.com/ftpsrv_v0.19.elf",
                "checksum": valid_hash.upper(),
                "description": long_desc,
                "category": "Networking",
            }
        )
        self.assertEqual(entry["id"], "ftp-server")
        self.assertEqual(entry["checksum"], valid_hash)
        self.assertLessEqual(len(entry["description"].encode("utf-8")), 1023)
        self.assertTrue(entry["description"].endswith("..."))

    def test_malformed_checksum_and_traversal_filename_rejected(self) -> None:
        with self.assertRaises(ValueError):
            normalize_and_validate_entry(
                {
                    "name": "Bad Hash",
                    "filename": "bad.elf",
                    "url": "https://example.com/bad.elf",
                    "checksum": "12345",
                }
            )
        with self.assertRaises(ValueError):
            normalize_and_validate_entry(
                {
                    "name": "Bad Path",
                    "filename": "../bad.elf",
                    "url": "https://example.com/bad.elf",
                }
            )

    def test_duplicate_ids_rejected(self) -> None:
        items = [
            {"id": "dup", "name": "One", "filename": "a.elf", "url": "https://example.com/a.elf"},
            {"id": "dup", "name": "Two", "filename": "b.elf", "url": "https://example.com/b.elf"},
        ]
        with self.assertRaises(ValueError):
            validate_catalog_entries(items)

    def test_icon_validation_rules(self) -> None:
        svg = b"<svg xmlns='http://www.w3.org/2000/svg' width='64' height='64'></svg>"
        uri = "data:image/svg+xml;base64," + base64.b64encode(svg).decode("ascii")
        icons: dict[str, str] = {}
        key = assign_icon_data_uri(icons, uri)
        self.assertEqual(len(key), 64)
        self.assertIn(key, validate_icons_map(icons))

        # WebP is rejected by Payload Manager
        webp_uri = "data:image/webp;base64," + base64.b64encode(b"RIFF").decode("ascii")
        with self.assertRaises(ValueError):
            assign_icon_data_uri({}, webp_uri)

        # Oversized (> 12,288 chars) data URI rejected
        huge_uri = "data:image/png;base64," + base64.b64encode(b"x" * 10000).decode("ascii")
        with self.assertRaises(ValueError):
            assign_icon_data_uri({}, huge_uri)

    def test_utf8_truncate_never_splits_multibyte_codepoints(self) -> None:
        text = "abc" + "é" * 50
        truncated = utf8_truncate(text, 20, "...")
        self.assertLessEqual(len(truncated.encode("utf-8")), 20)


class SyncAndExtractionTests(unittest.TestCase):
    def test_parse_git_repo_url(self) -> None:
        self.assertEqual(
            parse_git_repo_url("https://github.com/ps5-payload-dev/elfldr/releases"),
            ("github.com", "ps5-payload-dev", "elfldr"),
        )
        self.assertEqual(
            parse_git_repo_url("https://git.etawen.dev/earthonion/garlic-savemgr.git"),
            ("git.etawen.dev", "earthonion", "garlic-savemgr"),
        )

    def test_asset_scoring_prefers_ps5_elf(self) -> None:
        assets = [
            {"name": "tool-windows-x64.exe", "browser_download_url": "https://example.com/win.exe"},
            {"name": "tool-ps4.elf", "browser_download_url": "https://example.com/ps4.elf"},
            {"name": "tool-ps5.elf", "browser_download_url": "https://example.com/ps5.elf"},
            {"name": "tool-ps5.elf.sha256", "browser_download_url": "https://example.com/sha"},
        ]
        chosen = select_best_asset(assets, repo_name="ps5-tool", item_name="Tool")
        self.assertIsNotNone(chosen)
        assert chosen is not None
        self.assertEqual(chosen["name"], "tool-ps5.elf")

    def test_zip_and_targz_extraction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # Single-ELF zip auto-detection
            zip_single = tmp_dir / "release.zip"
            with zipfile.ZipFile(zip_single, "w") as zf:
                zf.writestr("README.md", "docs")
                zf.writestr("bin/payload.elf", b"\x7fELF-ps5-payload")

            out_elf = extract_payload_from_archive(zip_single, tmp_dir / "out", "my-tool", "v1.2.0")
            self.assertEqual(out_elf.name, "my-tool_v1.2.0.elf")
            self.assertEqual(out_elf.read_bytes(), b"\x7fELF-ps5-payload")

            # Multi-ELF zip disambiguated via extract_file
            zip_multi = tmp_dir / "bundle.zip"
            with zipfile.ZipFile(zip_multi, "w") as zf:
                zf.writestr("ps4/tool.elf", b"ps4")
                zf.writestr("ps5/tool.elf", b"ps5")

            with self.assertRaises(ValueError):
                extract_payload_from_archive(zip_multi, tmp_dir / "out2", "bundle", "v1.0")

            chosen_elf = extract_payload_from_archive(
                zip_multi, tmp_dir / "out2", "bundle", "v1.0", extract_file="ps5/tool.elf"
            )
            self.assertEqual(chosen_elf.read_bytes(), b"ps5")

            # .tar.gz extraction
            tgz_path = tmp_dir / "bundle.tar.gz"
            with tarfile.open(tgz_path, "w:gz") as tf:
                data = b"\x7fELF-tar"
                info = tarfile.TarInfo(name="nested/server.elf")
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))

            tar_elf = extract_payload_from_archive(tgz_path, tmp_dir / "out3", "srv", "v0.5")
            self.assertEqual(tar_elf.name, "srv_v0.5.elf")
            self.assertEqual(tar_elf.read_bytes(), b"\x7fELF-tar")

    def test_empty_sync_and_pages_build(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources_path = root / "sources.json"
            catalog_path = root / "payloads.json"
            catalog_v2_path = root / "payloads_v2.json"
            icons_path = root / "icons.json"
            readme_path = root / "README.md"
            payloads_doc_path = root / "PAYLOADS.md"
            site_dir = root / "site"
            dist_dir = root / "dist"

            sources_path.write_text(
                json.dumps(
                    {
                        "catalog_name": "Test Repo",
                        "github_repo": "alice/ps5-repo",
                        "release_tag": "payloads-mirror",
                        "sources": [],
                    }
                ),
                encoding="utf-8",
            )
            icons_path.write_text(json.dumps({"icons": {}}), encoding="utf-8")
            readme_path.write_text("<!-- PAYLOADS_START -->\n<!-- PAYLOADS_END -->\n", encoding="utf-8")

            save_catalog_files(
                [],
                catalog_name="Test Repo",
                icons={},
                catalog_path=catalog_path,
                catalog_v2_path=catalog_v2_path,
                icons_path=icons_path,
            )
            result = sync_all(
                sources_path=sources_path,
                catalog_path=catalog_path,
                catalog_v2_path=catalog_v2_path,
                icons_path=icons_path,
                readme_path=readme_path,
                payloads_doc_path=payloads_doc_path,
                site_dir=site_dir,
                dist_dir=dist_dir,
            )
            self.assertEqual(result["entries"], [])
            self.assertTrue(payloads_doc_path.exists())
            self.assertIn("Total Watched Payloads:** 0", payloads_doc_path.read_text(encoding="utf-8"))
            self.assertTrue((site_dir / "payloads.json").exists())
            self.assertTrue((site_dir / "payloads_v2.json").exists())
            self.assertTrue((site_dir / "icons.json").exists())
            self.assertTrue((site_dir / ".nojekyll").exists())
            html_out = (site_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn("https://alice.github.io/ps5-repo/payloads.json", html_out)

            # Rebuilding site directly also succeeds
            build_pages_site(
                site_dir=site_dir,
                catalog_path=catalog_path,
                icons_path=icons_path,
                sources_path=sources_path,
            )


if __name__ == "__main__":
    unittest.main()
