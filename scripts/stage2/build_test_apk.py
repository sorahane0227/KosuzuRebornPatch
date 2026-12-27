#!/usr/bin/env python3
"""Build a re-signed test APK carrying the KosuzuRebornPatch payload.

Input is a user-provided original APK. Output stays in _local/ (gitignored)
and must never be redistributed. This is a development/test builder; the
production patch workflow lives in the patcher app (Stage 3+).

Payload injected:
  lib/arm64-v8a/libmain.so          -> wrapper startup shim
  lib/arm64-v8a/liborig.so          -> original libmain.so (SONAME patched)
  lib/arm64-v8a/libkosuzu_patch.so  -> native module (version-guarded hooks)
  assets/kosuzu_zh_hans.bin         -> KZTP v1 translation pack
  assets/font/common.xab            -> baked dynamic Chinese font bundle
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCAL = ROOT / "_local" / "stage2"
SDK = Path(os.environ.get("ANDROID_HOME", Path.home() / "Library/Android/sdk"))


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def find_build_tool(name: str) -> str:
    bt = SDK / "build-tools"
    candidates = sorted([p for p in bt.iterdir() if p.is_dir()], reverse=True) if bt.is_dir() else []
    for c in candidates:
        tool = c / name
        if tool.is_file():
            return str(tool)
    found = shutil.which(name)
    if found:
        return found
    raise SystemExit(f"cannot locate Android build-tool {name} (set ANDROID_HOME)")


def load_adapter_gen():
    path = ROOT / "tools" / "adapter-gen" / "adapter_gen.py"
    spec = importlib.util.spec_from_file_location("kosuzu_adapter_gen", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(mod)
    return mod


def patch_libmain_soname(data: bytes) -> bytes:
    old = b"libmain.so\x00"
    new = b"liborig.so\x00"
    count = data.count(old)
    if count != 1:
        raise SystemExit(f"unexpected libmain SONAME occurrence count: {count}")
    return data.replace(old, new)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--original-apk", required=True)
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--translation-pack", required=True)
    ap.add_argument("--common-xab", required=True, help="baked font bundle")
    ap.add_argument("--patch-so", default=str(LOCAL / "build_native" / "libkosuzu_patch.so"))
    ap.add_argument("--wrapper-so", default=str(LOCAL / "build_native" / "libmain.so"))
    ap.add_argument("--keystore", default=str(ROOT / "_local" / "stage1" / "debug.keystore"))
    ap.add_argument("--ks-alias", default="kosuzu_debug")
    ap.add_argument("--ks-pass", default="android")
    ap.add_argument("--out", default=str(LOCAL / "patched_stage2.apk"))
    args = ap.parse_args(argv)

    adapter = load_adapter_gen().validate_adapter(
        json.loads(Path(args.adapter).read_text(encoding="utf-8")))
    original = Path(args.original_apk)
    if not original.is_file():
        raise SystemExit(f"original APK not found: {original}")
    orig_bytes = original.read_bytes()
    orig_sha = sha256_bytes(orig_bytes)
    if orig_sha != adapter["apk"]["sha256"] or len(orig_bytes) != adapter["apk"]["size"]:
        raise SystemExit("original APK does not match adapter fingerprint (sha256/size)")

    for path, what in ((args.patch_so, "--patch-so"), (args.wrapper_so, "--wrapper-so"),
                       (args.translation_pack, "--translation-pack"),
                       (args.common_xab, "--common-xab")):
        if not Path(path).is_file():
            raise SystemExit(f"{what}: file not found: {path}")
    if not Path(args.keystore).is_file():
        raise SystemExit(f"keystore not found: {args.keystore} "
                         "(generate _local/stage1/debug.keystore or pass --keystore)")

    patch_so = Path(args.patch_so).read_bytes()
    wrapper_so = Path(args.wrapper_so).read_bytes()
    pack_bytes = Path(args.translation_pack).read_bytes()
    common_bytes = Path(args.common_xab).read_bytes()
    if len(pack_bytes) < 64 or pack_bytes[:4] != b"KZTP":
        raise SystemExit("translation pack is not a KZTP package")
    if len(common_bytes) > 64 * 1024 * 1024:
        raise SystemExit("common.xab unexpectedly large")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_unsigned = out_path.with_suffix(".unsigned.apk")
    tmp_aligned = out_path.with_suffix(".aligned.apk")
    tmp_signed = out_path.with_suffix(".signed.apk")

    replaced: list[str] = []
    lib_checks = {
        "lib/arm64-v8a/libil2cpp.so": adapter["libraries"]["libil2cpp.so"],
        "lib/arm64-v8a/libunity.so": adapter["libraries"]["libunity.so"],
        "lib/arm64-v8a/libmain.so": adapter["libraries"]["libmain.so"],
    }
    found_libs: set[str] = set()
    try:
        with zipfile.ZipFile(original, "r") as zin, zipfile.ZipFile(tmp_unsigned, "w") as zout:
            names = set(zin.namelist())
            for required in ("lib/arm64-v8a/libmain.so", "assets/font/common.xab"):
                if required not in names:
                    raise SystemExit(f"original APK missing {required}")
            for forbidden in ("lib/arm64-v8a/liborig.so", "lib/arm64-v8a/libkosuzu_patch.so",
                              "assets/kosuzu_zh_hans.bin"):
                if forbidden in names:
                    raise SystemExit(f"original APK unexpectedly already contains {forbidden}")
            # Read before writestr() mutates the shared ZipInfo objects.
            orig_main = patch_libmain_soname(zin.read("lib/arm64-v8a/libmain.so"))
            for info in zin.infolist():
                name = info.filename
                if name.startswith("META-INF/") and (
                        name.endswith((".SF", ".RSA", ".DSA", ".EC", ".MF"))):
                    continue  # drop old v1 signature material
                raw = zin.read(name)
                if name in lib_checks:
                    spec = lib_checks[name]
                    if len(raw) != spec["size"] or sha256_bytes(raw) != spec["sha256"]:
                        raise SystemExit(f"{name}: fingerprint mismatch against adapter")
                    found_libs.add(name)
                if name == "lib/arm64-v8a/libmain.so":
                    zout.writestr(info, wrapper_so)
                    replaced.append(name)
                elif name == "assets/font/common.xab":
                    zi = zipfile.ZipInfo(name, date_time=info.date_time)
                    zi.compress_type = info.compress_type
                    zi.external_attr = info.external_attr
                    zout.writestr(zi, common_bytes)
                    replaced.append(name)
                elif name == "lib/arm64-v8a/libil2cpp.so":
                    zout.writestr(info, raw)  # verified untouched
                else:
                    zout.writestr(info, raw)
            if found_libs != set(lib_checks):
                missing = sorted(set(lib_checks) - found_libs)
                raise SystemExit(f"required libraries missing from APK: {missing}")

            additions = [
                ("lib/arm64-v8a/liborig.so", orig_main, zipfile.ZIP_DEFLATED),
                ("lib/arm64-v8a/libkosuzu_patch.so", patch_so, zipfile.ZIP_DEFLATED),
                ("assets/kosuzu_zh_hans.bin", pack_bytes, zipfile.ZIP_DEFLATED),
            ]
            for name, data, comp in additions:
                zi = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
                zi.compress_type = comp
                zi.external_attr = 0o644 << 16
                zout.writestr(zi, data)
                replaced.append(name)

        zipalign = find_build_tool("zipalign")
        apksigner = find_build_tool("apksigner")
        subprocess.run([zipalign, "-f", "-p", "4", str(tmp_unsigned), str(tmp_aligned)],
                       check=True)
        subprocess.run([apksigner, "sign",
                        "--ks", args.keystore, "--ks-pass", f"pass:{args.ks_pass}",
                        "--key-pass", f"pass:{args.ks_pass}", "--ks-key-alias", args.ks_alias,
                        "--v1-signing-enabled", "true", "--v2-signing-enabled", "true",
                        "--v3-signing-enabled", "true",
                        "--out", str(tmp_signed), str(tmp_aligned)], check=True)
        os.replace(tmp_signed, out_path)
    finally:
        for p in (tmp_unsigned, tmp_aligned, tmp_signed):
            if p.exists():
                p.unlink()

    final = out_path.read_bytes()
    print(json.dumps({
        "output": str(out_path),
        "size": len(final),
        "sha256": sha256_bytes(final),
        "adapter": adapter["adapter_id"],
        "replaced_or_added": sorted(replaced),
        "translation_pack_sha256": sha256_bytes(pack_bytes),
        "common_xab_sha256": sha256_bytes(common_bytes),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
