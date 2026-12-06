#!/usr/bin/env python3
"""SemVer 2.0.0 versioning, changelog extraction, and GPG-signed release tag helper."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.catalog import ROOT_DIR, atomic_write_text

VERSION_FILE = ROOT_DIR / "VERSION"
CHANGELOG_FILE = ROOT_DIR / "CHANGELOG.md"

# Official SemVer 2.0.0 grammar with optional leading 'v'
SEMVER_RE = re.compile(
    r"^v?(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<prerelease>(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+(?P<build>[0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)

CONVENTIONAL_BREAKING_RE = re.compile(r"^[a-z]+(?:\([^)]+\))?!:")
CONVENTIONAL_FEAT_RE = re.compile(r"^feat(?:\([^)]+\))?:")
AUTO_SYNC_SUBJECT_RE = re.compile(r"^chore\(catalog\):\s*auto-sync\b", re.IGNORECASE)

BUMP_PRECEDENCE = {"patch": 1, "minor": 2, "major": 3}


@dataclass(frozen=True)
class SemVer:
    """Semantic Versioning 2.0.0 version tuple."""

    major: int
    minor: int
    patch: int
    prerelease: str | None = None
    build: str | None = None

    def format(self, with_v: bool = False) -> str:
        core = f"{self.major}.{self.minor}.{self.patch}"
        if self.prerelease:
            core = f"{core}-{self.prerelease}"
        if self.build:
            core = f"{core}+{self.build}"
        return f"v{core}" if with_v else core

    def bump(self, level: str) -> SemVer:
        """Return next SemVer following SemVer 2.0.0 rules (resets lower components)."""
        if level == "major":
            return SemVer(self.major + 1, 0, 0)
        if level == "minor":
            return SemVer(self.major, self.minor + 1, 0)
        if level == "patch":
            return SemVer(self.major, self.minor, self.patch + 1)
        raise ValueError(f"Unsupported bump level {level!r}; expected 'major', 'minor', or 'patch'")


def parse_semver(raw: str) -> SemVer:
    """Parse and validate a SemVer 2.0.0 string (with optional leading 'v')."""
    match = SEMVER_RE.match((raw or "").strip())
    if not match:
        raise ValueError(f"Invalid SemVer 2.0.0 version: {raw!r}")
    return SemVer(
        major=int(match.group("major")),
        minor=int(match.group("minor")),
        patch=int(match.group("patch")),
        prerelease=match.group("prerelease"),
        build=match.group("build"),
    )


def classify_commit(subject: str, body: str = "") -> str | None:
    """Classify a commit's SemVer impact ('major', 'minor', 'patch') or None if ignored."""
    subj = (subject or "").strip()
    if not subj or AUTO_SYNC_SUBJECT_RE.match(subj):
        return None
    full_body = (body or "").strip()
    if CONVENTIONAL_BREAKING_RE.match(subj) or re.search(
        r"^BREAKING[- ]CHANGE:", full_body, re.MULTILINE
    ):
        return "major"
    if CONVENTIONAL_FEAT_RE.match(subj):
        return "minor"
    return "patch"


def determine_bump(commits: list[tuple[str, str]]) -> str | None:
    """Pick the highest SemVer bump level across (subject, body) commit pairs."""
    best: str | None = None
    best_rank = 0
    for subject, body in commits:
        level = classify_commit(subject, body)
        if level and BUMP_PRECEDENCE[level] > best_rank:
            best = level
            best_rank = BUMP_PRECEDENCE[level]
    return best


def _run_git(args: list[str], repo_root: Path = ROOT_DIR) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo_root), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout


def get_latest_semver_tag(repo_root: Path = ROOT_DIR) -> str | None:
    """Return the most recent SemVer tag by version sort, or None if none exist."""
    out = _run_git(["tag", "-l", "v*.*.*", "--sort=-v:refname"], repo_root=repo_root)
    for line in out.splitlines():
        candidate = line.strip()
        if not candidate:
            continue
        try:
            parse_semver(candidate)
            return candidate
        except ValueError:
            continue
    return None


def get_current_version(
    version_file: Path = VERSION_FILE,
    repo_root: Path = ROOT_DIR,
) -> SemVer:
    if version_file.exists():
        text = version_file.read_text(encoding="utf-8").strip()
        if text:
            return parse_semver(text)
    latest_tag = get_latest_semver_tag(repo_root=repo_root)
    if latest_tag:
        return parse_semver(latest_tag)
    return SemVer(0, 0, 0)


def list_commits_since(
    ref: str | None,
    repo_root: Path = ROOT_DIR,
) -> list[tuple[str, str]]:
    """Return [(subject, body), ...] from `ref..HEAD` (or all commits if ref is None)."""
    rev_range = f"{ref}..HEAD" if ref else "HEAD"
    try:
        out = _run_git(
            ["log", rev_range, "--format=%x1e%s%x1f%b"],
            repo_root=repo_root,
        )
    except subprocess.CalledProcessError:
        return []
    commits: list[tuple[str, str]] = []
    for record in out.split("\x1e"):
        record = record.strip()
        if not record:
            continue
        subject, _, body = record.partition("\x1f")
        commits.append((subject.strip(), body.strip()))
    return commits


def extract_changelog_section(changelog_text: str, version: str) -> str | None:
    """Extract the markdown body for `## [X.Y.Z]` from CHANGELOG.md text."""
    target = parse_semver(version).format(with_v=False)
    pattern = re.compile(
        rf"^##\s+\[{re.escape(target)}\][^\n]*\n(?P<body>.*?)(?=^##\s+\[|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(changelog_text)
    if not match:
        return None
    body = match.group("body").strip()
    return body or None


def format_changelog_entry(
    version: str,
    release_date: str,
    commits: list[tuple[str, str]],
) -> str:
    """Format a Keep-a-Changelog section for `version` from classified commits."""
    added: list[str] = []
    changed: list[str] = []
    fixed: list[str] = []
    breaking: list[str] = []

    for subject, body in commits:
        level = classify_commit(subject, body)
        if level is None:
            continue
        clean = re.sub(r"^[a-z]+(?:\([^)]+\))?!?:\s*", "", subject).strip()
        if level == "major":
            breaking.append(f"- {clean}")
        elif CONVENTIONAL_FEAT_RE.match(subject):
            added.append(f"- {clean}")
        elif subject.lower().startswith(("fix:", "fix(")):
            fixed.append(f"- {clean}")
        else:
            changed.append(f"- {clean}")

    sections: list[str] = [f"## [{version}] - {release_date}", ""]
    for heading, items in (
        ("Breaking Changes", breaking),
        ("Added", added),
        ("Changed", changed),
        ("Fixed", fixed),
    ):
        if items:
            sections.append(f"### {heading}")
            sections.extend(items)
            sections.append("")

    if len(sections) == 2:
        sections.extend(["### Changed", "- Maintenance release.", ""])

    return "\n".join(sections).rstrip() + "\n"


def prepend_changelog_entry(
    changelog_path: Path,
    version: str,
    release_date: str,
    commits: list[tuple[str, str]],
) -> str:
    """Insert a new release section under `# Changelog` in `changelog_path`."""
    entry = format_changelog_entry(version, release_date, commits)
    if not changelog_path.exists():
        content = (
            "# Changelog\n\n"
            "All notable changes to this repository are documented in this file.\n"
            "Versioning follows [Semantic Versioning 2.0.0](https://semver.org/).\n\n"
            + entry
        )
        atomic_write_text(changelog_path, content)
        return entry

    existing = changelog_path.read_text(encoding="utf-8")
    if extract_changelog_section(existing, version) is not None:
        raise ValueError(f"CHANGELOG.md already contains a section for [{version}]")

    first_heading = re.search(r"^##\s+\[", existing, re.MULTILINE)
    if first_heading:
        idx = first_heading.start()
        updated = existing[:idx].rstrip() + "\n\n" + entry + "\n" + existing[idx:].lstrip()
    else:
        updated = existing.rstrip() + "\n\n" + entry
    atomic_write_text(changelog_path, updated)
    return entry


def cmd_next(bump: str) -> int:
    current = get_current_version()
    latest_tag = get_latest_semver_tag()
    commits = list_commits_since(latest_tag)

    detected = determine_bump(commits) if bump == "auto" else bump
    if detected is None:
        print(f"Current version: {current.format(with_v=True)}")
        print("No release-worthy commits since latest tag (only auto-sync or empty).")
        return 0

    nxt = SemVer(0, 0, 1) if current.format() == "0.0.0" and bump == "auto" else current.bump(detected)
    print(f"Current version : {current.format(with_v=True)}")
    print(f"Latest tag      : {latest_tag or '(none)'}")
    print(f"Detected bump   : {detected}")
    print(f"Next version    : {nxt.format(with_v=True)}")
    return 0


def cmd_notes(version: str, changelog_path: Path = CHANGELOG_FILE) -> int:
    if not changelog_path.exists():
        print(f"Error: {changelog_path} not found", file=sys.stderr)
        return 1
    body = extract_changelog_section(changelog_path.read_text(encoding="utf-8"), version)
    if body is None:
        print(f"Error: No section for [{parse_semver(version).format()}] in {changelog_path.name}", file=sys.stderr)
        return 1
    print(body)
    return 0


def cmd_prepare(bump: str, dry_run: bool) -> int:
    current = get_current_version()
    latest_tag = get_latest_semver_tag()
    commits = list_commits_since(latest_tag)

    detected = determine_bump(commits) if bump == "auto" else bump
    if detected is None:
        print("No release-worthy commits since latest tag; nothing to prepare.")
        return 1

    nxt = SemVer(0, 0, 1) if current.format() == "0.0.0" and bump == "auto" else current.bump(detected)
    next_str = nxt.format(with_v=False)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    if dry_run:
        print(f"[dry-run] Would set VERSION -> {next_str}")
        print("[dry-run] Would prepend to CHANGELOG.md:\n")
        print(format_changelog_entry(next_str, today, commits))
        return 0

    atomic_write_text(VERSION_FILE, f"{next_str}\n")
    prepend_changelog_entry(CHANGELOG_FILE, next_str, today, commits)
    print(f"Prepared release {nxt.format(with_v=True)} in VERSION and CHANGELOG.md.")
    return 0


def cmd_tag(version: str, target: str | None, message: str | None) -> int:
    parsed = parse_semver(version)
    tag_name = parsed.format(with_v=True)
    tag_msg = message or f"Release {tag_name}"
    cmd = ["git", "-C", str(ROOT_DIR), "tag", "-s", tag_name, "-m", tag_msg]
    if target:
        cmd.append(target)
    subprocess.run(cmd, check=True)
    print(f"Created GPG-signed tag {tag_name}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage SemVer 2.0.0 releases for ps5-payload-repo.")
    sub = parser.add_subparsers(dest="command", required=True)

    next_p = sub.add_parser("next", help="Compute the next SemVer version from commits since latest tag")
    next_p.add_argument("--bump", choices=["auto", "major", "minor", "patch"], default="auto")

    notes_p = sub.add_parser("notes", help="Print CHANGELOG.md release notes for a version")
    notes_p.add_argument("version", help="SemVer version (e.g. 0.4.0 or v0.4.0)")

    prep_p = sub.add_parser("prepare", help="Update VERSION and CHANGELOG.md for the next release")
    prep_p.add_argument("--bump", choices=["auto", "major", "minor", "patch"], default="auto")
    prep_p.add_argument("--dry-run", action="store_true")

    tag_p = sub.add_parser("tag", help="Create a GPG-signed SemVer annotated tag")
    tag_p.add_argument("version", help="SemVer version (e.g. 0.4.0 or v0.4.0)")
    tag_p.add_argument("--target", help="Optional target commit SHA or ref")
    tag_p.add_argument("--message", help="Optional tag annotation message")

    args = parser.parse_args()
    if args.command == "next":
        return cmd_next(args.bump)
    if args.command == "notes":
        return cmd_notes(args.version)
    if args.command == "prepare":
        return cmd_prepare(args.bump, args.dry_run)
    if args.command == "tag":
        return cmd_tag(args.version, args.target, args.message)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
