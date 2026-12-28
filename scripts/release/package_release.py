#!/usr/bin/env python3
"""Deterministic Stage 5 release packaging for the CLI and patch bundle.

Usage:
  package_release.py cli    --binary PATH --platform windows-x64|macos-universal|linux-x64 --version X.Y.Z --out-dir dist
  package_release.py bundle --bundle-dir DIR --version X.Y.Z --out-dir dist
  package_release.py sums   --out-dir dist

The script is standard-library only, creates deterministic archives (fixed
timestamps, sorted entries, uid/gid 0), verifies bundle file hashes before
packaging, and never includes an APK.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
import stat
import sys
import tarfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_NOTICES = ROOT / "THIRD_PARTY_NOTICES.md"
DEFAULT_OFL = ROOT / "licenses" / "OFL-NotoSansCJKsc.txt"
DEFAULT_INSTALL = SCRIPT_DIR / "README-INSTALL.md"
DEFAULT_LICENSE = ROOT / "LICENSE"

VERSION_RE_BYTES = set("0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ._-")
FIXED_DATETIME = (2026, 1, 1, 0, 0, 0)
FIXED_MTIME = 1767225600  # 2026-01-01T00:00:00Z

PLATFORMS: dict[str, dict[str, Any]] = {
    "windows-x64": {"archive": "zip", "binary": "kosuzu-reborn-patch.exe", "mode": 0o644},
    "macos-universal": {"archive": "zip", "binary": "kosuzu-reborn-patch", "mode": 0o755},
    "linux-x64": {"archive": "tar.gz", "binary": "kosuzu-reborn-patch", "mode": 0o755},
}


class ReleaseError(Exception):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_version(value: str, what: str = "version") -> str:
    if not value or value.startswith(".") or any(ch not in VERSION_RE_BYTES for ch in value):
        raise ReleaseError(f"invalid {what}: {value!r}")
    return value


def safe_relative(path: str) -> str:
    p = PurePosixPath(path)
    if p.is_absolute() or not p.parts or any(part in ("", ".", "..") for part in p.parts) or "\\" in path:
        raise ReleaseError(f"unsafe relative path in bundle manifest: {path!r}")
    return p.as_posix()


def write_zip(path: Path, root_name: str, files: list[tuple[str, bytes, int]]) -> None:
    """files: (relative path under root_name, data, unix mode). Sorted output."""
    tmp = path.with_name(path.name + ".part")
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        dir_info = zipfile.ZipInfo(root_name + "/", FIXED_DATETIME)
        dir_info.create_system = 3
        dir_info.external_attr = (stat.S_IFDIR | 0o755) << 16
        zf.writestr(dir_info, b"")
        for rel, data, mode in sorted(files, key=lambda item: item[0]):
            info = zipfile.ZipInfo(f"{root_name}/{rel}", FIXED_DATETIME)
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | mode) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    os.replace(tmp, path)


def write_tar_gz(path: Path, root_name: str, files: list[tuple[str, bytes, int]]) -> None:
    tmp = path.with_name(path.name + ".part")
    raw_tar = io.BytesIO()
    with tarfile.open(fileobj=raw_tar, mode="w", format=tarfile.PAX_FORMAT) as tf:
        d = tarfile.TarInfo(root_name)
        d.type = tarfile.DIRTYPE
        d.mode = 0o755
        d.mtime = FIXED_MTIME
        d.uid = d.gid = 0
        d.uname = d.gname = ""
        tf.addfile(d)
        for rel, data, mode in sorted(files, key=lambda item: item[0]):
            info = tarfile.TarInfo(f"{root_name}/{rel}")
            info.size = len(data)
            info.mode = mode
            info.mtime = FIXED_MTIME
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            tf.addfile(info, io.BytesIO(data))
    with open(tmp, "wb") as fh:
        with gzip.GzipFile(filename="", mode="wb", fileobj=fh, mtime=0, compresslevel=9) as gz:
            gz.write(raw_tar.getvalue())
    os.replace(tmp, path)


def read_release_docs(notices: Path, ofl: Path, install: Path,
                      license_file: Path | None = None) -> list[tuple[str, bytes, int]]:
    docs: list[tuple[str, bytes, int]] = []
    for rel, src in (
        ("README-INSTALL.md", install),
        ("LICENSE", license_file or DEFAULT_LICENSE),
        ("THIRD_PARTY_NOTICES.md", notices),
        ("licenses/OFL-NotoSansCJKsc.txt", ofl),
    ):
        if not src.is_file():
            raise ReleaseError(f"missing required release document: {src}")
        docs.append((rel, src.read_bytes(), 0o644))
    return docs


def cmd_cli(args: argparse.Namespace) -> dict[str, Any]:
    version = check_version(args.version)
    spec = PLATFORMS.get(args.platform)
    if spec is None:
        raise ReleaseError(f"unknown platform: {args.platform}")
    binary = Path(args.binary)
    if not binary.is_file() or binary.stat().st_size == 0:
        raise ReleaseError(f"binary missing or empty: {binary}")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    root_name = f"KosuzuRebornPatch-{version}-{args.platform}"
    files: list[tuple[str, bytes, int]] = [
        (spec["binary"], binary.read_bytes(), spec["mode"]),
    ]
    files.extend(read_release_docs(Path(args.notices), Path(args.ofl), Path(args.install),
                                   Path(args.license)))
    if spec["archive"] == "zip":
        archive = out_dir / f"{root_name}.zip"
        write_zip(archive, root_name, files)
    else:
        archive = out_dir / f"{root_name}.tar.gz"
        write_tar_gz(archive, root_name, files)
    data = archive.read_bytes()
    return {
        "kind": "cli",
        "platform": args.platform,
        "archive": str(archive),
        "sha256": sha256_bytes(data),
        "size": len(data),
        "files": [rel for rel, _, _ in sorted(files, key=lambda item: item[0])],
    }


def validate_bundle(bundle_dir: Path) -> tuple[dict[str, Any], bytes, list[tuple[str, bytes, int]]]:
    manifest_path = bundle_dir / "manifest.json"
    if not manifest_path.is_file():
        raise ReleaseError(f"bundle manifest not found: {manifest_path}")
    manifest_bytes = manifest_path.read_bytes()
    try:
        manifest = json.loads(manifest_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ReleaseError(f"invalid bundle manifest JSON: {exc}") from exc
    if manifest.get("schema") != "kosuzu.bundle.v1":
        raise ReleaseError("bundle manifest schema must be kosuzu.bundle.v1")
    if not isinstance(manifest.get("files"), list) or not manifest["files"]:
        raise ReleaseError("bundle manifest has no files")
    files: list[tuple[str, bytes, int]] = [("bundle/manifest.json", manifest_bytes, 0o644)]
    seen: set[str] = set()
    for entry in manifest["files"]:
        rel = safe_relative(str(entry.get("path", "")))
        if rel in seen or rel == "manifest.json":
            raise ReleaseError(f"duplicate or reserved bundle path: {rel}")
        seen.add(rel)
        src = bundle_dir / rel
        if not src.is_file():
            raise ReleaseError(f"bundle file missing: {rel}")
        data = src.read_bytes()
        expected = str(entry.get("sha256", "")).lower()
        actual = sha256_bytes(data)
        if actual != expected:
            raise ReleaseError(f"bundle file hash mismatch for {rel}: {actual} != {expected}")
        if entry.get("size") != len(data):
            raise ReleaseError(f"bundle file size mismatch for {rel}: {len(data)} != {entry.get('size')}")
        mode = 0o755 if rel.startswith("lib/") and rel.endswith(".so") else 0o644
        files.append((f"bundle/{rel}", data, mode))
    return manifest, manifest_bytes, files


def cmd_bundle(args: argparse.Namespace) -> dict[str, Any]:
    version = check_version(args.version)
    bundle_dir = Path(args.bundle_dir)
    manifest, manifest_bytes, files = validate_bundle(bundle_dir)
    if str(manifest.get("version")) != version:
        raise ReleaseError(
            f"bundle manifest version {manifest.get('version')!r} does not match --version {version!r}"
        )
    payload_manifest = {
        "schema": "kosuzu.payload_manifest.v1",
        "bundle_id": manifest.get("bundle_id"),
        "bundle_version": version,
        "adapter_id": manifest.get("adapter_id"),
        "game": manifest.get("game"),
        "original_apk": manifest.get("apk"),
        "bundle_manifest_sha256": sha256_bytes(manifest_bytes),
        "files": [
            {
                "path": f"bundle/{safe_relative(str(entry['path']))}",
                "role": entry.get("role"),
                "sha256": entry.get("sha256"),
                "size": entry.get("size"),
                "apk_path": entry.get("apk_path"),
            }
            for entry in manifest["files"]
        ],
        "apk_included": False,
    }
    files.append(
        (
            "PAYLOAD_MANIFEST.json",
            (json.dumps(payload_manifest, ensure_ascii=False, indent=1) + "\n").encode("utf-8"),
            0o644,
        )
    )
    files.extend(read_release_docs(Path(args.notices), Path(args.ofl), Path(args.install),
                                   Path(args.license)))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    root_name = f"patch-bundle-{version}"
    archive = out_dir / f"{root_name}.zip"
    for rel, _, _ in files:
        if rel.lower().endswith(".apk"):
            raise ReleaseError("refusing to package an APK into a release archive")
    write_zip(archive, root_name, files)
    data = archive.read_bytes()
    return {
        "kind": "bundle",
        "bundle_version": version,
        "archive": str(archive),
        "sha256": sha256_bytes(data),
        "size": len(data),
        "files": [rel for rel, _, _ in sorted(files, key=lambda item: item[0])],
    }


def cmd_sums(args: argparse.Namespace) -> dict[str, Any]:
    out_dir = Path(args.out_dir)
    if not out_dir.is_dir():
        raise ReleaseError(f"output directory not found: {out_dir}")
    target = Path(args.out) if args.out else out_dir / "SHA256SUMS"
    entries: list[tuple[str, str]] = []
    for p in sorted(out_dir.iterdir(), key=lambda item: item.name):
        if p.is_file() and p.name != target.name and not p.name.endswith(".part"):
            entries.append((sha256_bytes(p.read_bytes()), p.name))
    if not entries:
        raise ReleaseError("no release files found for SHA256SUMS")
    with target.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("".join(f"{digest}  {name}\n" for digest, name in entries))
    return {"kind": "sums", "out": str(target), "count": len(entries)}


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Deterministic Stage 5 release packaging.")
    sub = ap.add_subparsers(dest="command", required=True)

    def add_docs(p: argparse.ArgumentParser) -> None:
        p.add_argument("--notices", type=Path, default=DEFAULT_NOTICES)
        p.add_argument("--ofl", type=Path, default=DEFAULT_OFL)
        p.add_argument("--install", type=Path, default=DEFAULT_INSTALL)
        p.add_argument("--license", type=Path, default=DEFAULT_LICENSE)

    cli = sub.add_parser("cli", help="package one platform CLI binary")
    cli.add_argument("--binary", type=Path, required=True)
    cli.add_argument("--platform", choices=sorted(PLATFORMS), required=True)
    cli.add_argument("--version", required=True)
    cli.add_argument("--out-dir", type=Path, required=True)
    add_docs(cli)

    bundle = sub.add_parser("bundle", help="package a verified patch bundle")
    bundle.add_argument("--bundle-dir", type=Path, required=True)
    bundle.add_argument("--version", required=True)
    bundle.add_argument("--out-dir", type=Path, required=True)
    add_docs(bundle)

    sums = sub.add_parser("sums", help="write SHA256SUMS for files in output dir")
    sums.add_argument("--out-dir", type=Path, required=True)
    sums.add_argument("--out", type=Path, default=None)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "cli":
            result = cmd_cli(args)
        elif args.command == "bundle":
            result = cmd_bundle(args)
        else:
            result = cmd_sums(args)
    except ReleaseError as exc:
        print(f"release packaging error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
