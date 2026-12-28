#!/usr/bin/env python3
"""Pre-release compliance audit (stdlib only).

Checks the git repository for accidentally tracked binaries/secrets and checks
release archives for forbidden game APKs or private-key material. Emits a
kosuzu.release_audit.v1 JSON report and exits non-zero when any check fails.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

SCHEMA = "kosuzu.release_audit.v1"
FORBIDDEN_REPO_SUFFIXES = {
    ".apk", ".xapk", ".apks", ".aab", ".jar", ".zip",
    ".so", ".dll", ".dylib", ".exe", ".bin", ".xab", ".dat",
    ".otf", ".ttf", ".ttc", ".woff", ".woff2", ".dex", ".arsc",
}
FORBIDDEN_ARCHIVE_SUFFIXES = {".apk", ".xapk", ".apks", ".aab", ".jar"}
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN (?:EC |RSA |)PRIVATE KEY-----"),
    re.compile(r'"private_key"\s*:'),
    re.compile(r'"private_key_pem"\s*:'),
)
SENSITIVE_NAMES = ("private_key", "private_key_pem", "keystore.json")
REQUIRED_FILES = ("LICENSE", "THIRD_PARTY_NOTICES.md", "licenses/OFL-NotoSansCJKsc.txt",
                  "scripts/release/README-INSTALL.md")


def _scan_text_for_secrets(name: str, data: bytes) -> list[str]:
    issues: list[str] = []
    base = name.rsplit("/", 1)[-1].lower()
    for needle in SENSITIVE_NAMES:
        if needle in base:
            issues.append(f"secret-like filename: {name}")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return issues
    for pat in SECRET_PATTERNS:
        if pat.search(text):
            issues.append(f"private-key material in: {name}")
    return issues


def audit_repo(root: Path) -> dict:
    issues: list[str] = []
    files: list[str] = []
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "-z"],
                             check=True, capture_output=True).stdout
        files = sorted(p for p in out.decode("utf-8").split("\0") if p)
    except (OSError, subprocess.CalledProcessError) as exc:
        return {"checked": 0, "issues": [f"git ls-files failed: {exc}"]}
    for rel in files:
        low = rel.lower()
        if low.startswith("_local/") or low.startswith("target/"):
            issues.append(f"forbidden tracked path: {rel}")
        if any(low.endswith(s) for s in FORBIDDEN_REPO_SUFFIXES):
            issues.append(f"forbidden tracked binary/archive: {rel}")
        if Path(rel).name.lower() in SENSITIVE_NAMES:
            issues.append(f"secret-like tracked filename: {rel}")
        p = root / rel
        if p.is_file() and p.stat().st_size <= 4 * 1024 * 1024:
            data = p.read_bytes()
            if b"\0" not in data[:4096]:
                issues.extend(f"{rel}: {x}" for x in _scan_text_for_secrets(rel, data))
    for req in REQUIRED_FILES:
        if not (root / req).exists():
            issues.append(f"required release file missing: {req}")
    return {"checked": len(files), "issues": issues}


def _audit_archive(path: Path) -> dict:
    issues: list[str] = []
    entries = 0
    bundle_manifest = None
    has_mit_license = False
    release_archive = path.name.startswith(("patch-bundle-", "KosuzuRebornPatch-"))

    def inspect_member(name: str, data: bytes | None) -> None:
        nonlocal bundle_manifest, has_mit_license
        if any(name.lower().endswith(s) for s in FORBIDDEN_ARCHIVE_SUFFIXES):
            issues.append(f"forbidden archive member: {name}")
        if data is None:
            return
        issues.extend(_scan_text_for_secrets(name, data))
        if name.rsplit("/", 1)[-1] == "LICENSE" and b"MIT License" in data:
            has_mit_license = True
        if name.endswith("/PAYLOAD_MANIFEST.json"):
            bundle_manifest = json.loads(data.decode("utf-8"))

    try:
        if path.suffix == ".zip":
            with zipfile.ZipFile(path) as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    entries += 1
                    data = zf.read(info) if info.file_size <= 4 * 1024 * 1024 else None
                    inspect_member(info.filename, data)
        elif path.name.endswith(".tar.gz") or path.suffix in (".tgz", ".tar"):
            with tarfile.open(path, "r:*") as tf:
                for member in tf.getmembers():
                    if not member.isfile():
                        continue
                    entries += 1
                    data = None
                    if member.size <= 4 * 1024 * 1024:
                        fh = tf.extractfile(member)
                        if fh is not None:
                            data = fh.read()
                    inspect_member(member.name, data)
        else:
            issues.append("unsupported archive type")
    except (OSError, zipfile.BadZipFile, tarfile.TarError, ValueError) as exc:
        issues.append(f"cannot read archive: {exc}")
    if bundle_manifest is not None:
        if bundle_manifest.get("apk_included") is not False:
            issues.append("PAYLOAD_MANIFEST.json does not declare apk_included=false")
    if path.name.startswith("patch-bundle-") and bundle_manifest is None:
        issues.append("patch-bundle archive is missing PAYLOAD_MANIFEST.json")
    if release_archive and not has_mit_license:
        issues.append("release archive is missing MIT LICENSE")
    return {"archive": path.name, "entries": entries, "issues": issues}


def audit_dist(dist_dir: Path) -> dict:
    issues: list[str] = []
    archives: list[dict] = []
    if not dist_dir.is_dir():
        return {"archives": [], "issues": [f"dist directory not found: {dist_dir}"]}
    sums_path = dist_dir / "SHA256SUMS"
    listed: dict[str, str] = {}
    if not sums_path.exists():
        issues.append("SHA256SUMS missing")
    else:
        for line in sums_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            parts = line.split("  ", 1)
            if len(parts) != 2 or not re.fullmatch(r"[0-9a-f]{64}", parts[0]):
                issues.append(f"malformed SHA256SUMS line: {line!r}")
                continue
            listed[parts[1]] = parts[0]
        for name, digest in sorted(listed.items()):
            p = dist_dir / name
            if not p.is_file():
                issues.append(f"SHA256SUMS lists missing file: {name}")
            elif hashlib.sha256(p.read_bytes()).hexdigest() != digest:
                issues.append(f"SHA256 mismatch: {name}")
    for p in sorted(dist_dir.iterdir()):
        if p.name == "SHA256SUMS" or p.name.endswith(".part"):
            continue
        if p.name not in listed:
            issues.append(f"file missing from SHA256SUMS: {p.name}")
        result = _audit_archive(p)
        archives.append(result)
        issues.extend(f"{result['archive']}: {item}" for item in result["issues"])
    return {"archives": archives, "issues": issues}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Audit repo and release archives for compliance")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument("--dist", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    report = {"schema": SCHEMA, "repo": audit_repo(args.repo)}
    if args.dist is not None:
        report["dist"] = audit_dist(args.dist)
    report["ok"] = not report["repo"]["issues"] and not report.get("dist", {}).get("issues", [])
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
