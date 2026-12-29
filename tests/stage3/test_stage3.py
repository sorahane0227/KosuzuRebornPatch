#!/usr/bin/env python3
"""End-to-end tests for the Stage 3 formal patcher CLI using synthetic fixtures."""

from __future__ import annotations

import json
import os
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fixtures import build_kztp, make_fixture  # noqa: E402

BIN = os.environ.get("KOSUZU_PATCH_BIN", "")
APKSIGNER = os.environ.get("KOSUZU_APKSIGNER", "")


def sha256_bytes(data: bytes) -> str:
    import hashlib
    return hashlib.sha256(data).hexdigest()


def zip_data_offset(apk_path: Path, name: str) -> int:
    raw = apk_path.read_bytes()
    with zipfile.ZipFile(apk_path) as zf:
        info = zf.getinfo(name)
    off = info.header_offset
    sig = struct.unpack_from("<I", raw, off)[0]
    name_len, extra_len = struct.unpack_from("<HH", raw, off + 26)
    if sig != 0x04034B50:
        raise AssertionError(f"bad local header signature at {off}")
    return off + 30 + name_len + extra_len


@unittest.skipUnless(BIN and Path(BIN).exists(), "KOSUZU_PATCH_BIN is not set")
class Stage3CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="kosuzu-stage3-")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.fs = make_fixture(self.root / "fixture")

    def cli(self, *args, expect: int = 0) -> dict:
        proc = subprocess.run(
            [BIN, "--json", *args],
            capture_output=True,
            text=True, encoding="utf-8", errors="replace",
            timeout=120,
        )
        self.assertEqual(
            proc.returncode,
            expect,
            msg=f"args={args}\nrc={proc.returncode}\nstdout={proc.stdout}\nstderr={proc.stderr}",
        )
        out = proc.stdout.strip()
        self.assertTrue(out, msg="expected JSON output on stdout")
        data = json.loads(out)
        if expect == 0:
            self.assertTrue(data.get("ok"), msg=proc.stdout)
            self.assertIn("result", data)
            self.assertNotIn("private_key", proc.stdout)
        else:
            self.assertFalse(data.get("ok"))
            self.assertEqual(data["error"]["exit_code"], expect)
            self.assertNotIn("private_key", proc.stdout)
        return data

    def create_bundle(self, *, adapter=None, out_name="bundle", version="0.2.0",
                      force=False, translation=None, ui_c_ui_image=None,
                      ui_hako_image=None, ui_m_ep_image=None,
                      ui_m_event_image=None, ui_m_cloud_image=None,
                      font_matissevpro=None, font_tsukuminpr6nb=None) -> Path:
        out = self.root / out_name
        args = [
            "bundle", "create",
            "--adapter", str(adapter or self.fs.adapter_path),
            "--module", str(self.fs.module),
            "--wrapper", str(self.fs.wrapper),
            "--translation", str(translation or self.fs.translation),
            "--font", str(self.fs.font_path),
            "--out", str(out),
            "--bundle-id", f"fixture-{out_name.replace('_', '-')}",
            "--bundle-version", version,
        ]
        if ui_c_ui_image is not None:
            args += ["--ui-c-ui-image", str(ui_c_ui_image)]
        if ui_hako_image is not None:
            args += ["--ui-hako-image", str(ui_hako_image)]
        if ui_m_ep_image is not None:
            args += ["--ui-m-ep-image", str(ui_m_ep_image)]
        if ui_m_event_image is not None:
            args += ["--ui-m-event-image", str(ui_m_event_image)]
        if ui_m_cloud_image is not None:
            args += ["--ui-m-cloud-image", str(ui_m_cloud_image)]
        if font_matissevpro is not None:
            args += ["--font-matissevpro", str(font_matissevpro)]
        if font_tsukuminpr6nb is not None:
            args += ["--font-tsukuminpr6nb", str(font_tsukuminpr6nb)]
        if force:
            args.append("--force")
        data = self.cli(*args)
        self.assertTrue(data["result"]["created"])
        return out

    # -- inspect ---------------------------------------------------------

    def test_inspect_original_and_compatibility(self) -> None:
        data = self.cli("inspect", str(self.fs.original_apk), "--adapter", str(self.fs.adapter_path))
        r = data["result"]
        self.assertEqual(data["command"], "inspect")
        self.assertEqual(r["manifest"]["package"], self.fs.package)
        self.assertEqual(r["manifest"]["version_code"], self.fs.version_code)
        self.assertEqual(r["manifest"]["version_name"], self.fs.version_name)
        self.assertEqual(r["manifest"]["min_sdk"], 23)
        self.assertEqual(r["manifest"]["target_sdk"], 31)
        self.assertTrue(r["manifest"]["extract_native_libs"])
        self.assertEqual(r["manifest"]["app_label"], "Fixture App")
        self.assertEqual(r["abi"], ["arm64-v8a"])
        self.assertEqual(r["native_libs"]["lib/arm64-v8a/libil2cpp.so"]["build_id"],
                         self.fs.libil2cpp_build_id.hex())
        self.assertTrue(r["adapter"]["compatible"])
        self.assertEqual(r["adapter"]["reasons"], [])
        self.assertFalse(any(r["patched_markers"].values()))
        # Fixture contains an old (fake) JAR signature entry.
        self.assertTrue(r["signatures"]["v1_jar"])
        self.assertFalse(r["signatures"]["v2"])
        self.assertFalse(r["signatures"]["v3"])

        # Incompatible adapter is reported (not an error) by inspect.
        bad = self.fs.variant_adapter("bad_version_adapter.json",
                                      lambda a: a["game"].update({"version_code": 999}))
        r2 = self.cli("inspect", str(self.fs.original_apk), "--adapter", str(bad))["result"]
        self.assertFalse(r2["adapter"]["compatible"])
        self.assertIn("version_code_mismatch", r2["adapter"]["reasons"])

        # extract_native_libs=false fixture.
        apk_no, _ = self.fs.rebuild_apk("noextract", extract_native_libs=False)
        r3 = self.cli("inspect", str(apk_no))["result"]
        self.assertFalse(r3["manifest"]["extract_native_libs"])

    # -- bundle create / verify -----------------------------------------

    def test_bundle_create_verify_and_tamper(self) -> None:
        bundle = self.create_bundle()
        manifest = json.loads((bundle / "manifest.json").read_text())
        self.assertEqual(manifest["schema"], "kosuzu.bundle.v1")
        self.assertEqual(manifest["format_version"], 1)
        self.assertEqual(manifest["version"], "0.2.0")
        self.assertEqual(manifest["adapter_id"], self.fs.adapter["adapter_id"])
        roles = {f["role"]: f for f in manifest["files"]}
        self.assertEqual(set(roles), {"adapter", "module", "wrapper", "translation", "font"})
        self.assertEqual(roles["adapter"]["path"], f"adapters/{self.fs.adapter['adapter_id']}.json")
        self.assertEqual(roles["adapter"]["apk_path"], "assets/kosuzu_adapter.json")
        self.assertEqual(roles["module"]["apk_path"], "lib/arm64-v8a/libkosuzu_patch.so")
        self.assertEqual(roles["wrapper"]["apk_path"], "lib/arm64-v8a/libmain.so")
        self.assertEqual(roles["translation"]["apk_path"], "assets/kosuzu_zh_hans.bin")
        self.assertEqual(roles["font"]["apk_path"], "assets/font/common.xab")

        data = self.cli("bundle", "verify", str(bundle))
        r = data["result"]
        self.assertTrue(r["valid"])
        self.assertEqual(r["bundle"]["bundle_id"], manifest["bundle_id"])
        self.assertEqual(r["bundle"]["file_count"], 5)
        self.assertEqual(r["translation"]["entry_count"], 3)
        self.assertEqual(r["translation"]["display_count"], 2)
        self.assertEqual(r["translation"]["template_count"], 1)
        self.assertEqual(r["translation"]["protected_count"], 1)

        # Existing output requires --force.
        self.cli(
            "bundle", "create",
            "--adapter", str(self.fs.adapter_path),
            "--module", str(self.fs.module),
            "--wrapper", str(self.fs.wrapper),
            "--translation", str(self.fs.translation),
            "--font", str(self.fs.font_path),
            "--out", str(bundle),
            expect=5,
        )
        self.create_bundle(force=True)

        # Tamper one byte of a bundle file -> integrity failure.
        bad = self.root / "bundle-tampered"
        shutil.copytree(bundle, bad)
        target = bad / "assets/kosuzu_zh_hans.bin"
        b = bytearray(target.read_bytes())
        b[-1] ^= 1
        target.write_bytes(bytes(b))
        data = self.cli("bundle", "verify", str(bad), expect=4)
        self.assertEqual(data["error"]["code"], "integrity_failure")
        data = self.cli("bundle", "verify", str(bad), expect=4)
        self.assertEqual(data["error"]["code"], "integrity_failure")

    def test_bundle_rejects_invalid_adapter_and_font(self) -> None:
        bad_adapter = self.fs.variant_adapter(
            "bad_schema_adapter.json", lambda a: a.update({"schema": "wrong"})
        )
        out = self.root / "bundle-bad-schema"
        self.cli(
            "bundle", "create",
            "--adapter", str(bad_adapter),
            "--module", str(self.fs.module),
            "--wrapper", str(self.fs.wrapper),
            "--translation", str(self.fs.translation),
            "--font", str(self.fs.font_path),
            "--out", str(out),
            expect=5,
        )
        self.assertFalse(out.exists())

        bad_font = self.root / "bad-font.xab"
        bad_font.write_bytes(b"NOTUNITY")
        bad_pack = self.root / "bad-pack.bin"
        bad_pack.write_bytes(b"NOTKZTP")
        self.cli(
            "bundle", "create",
            "--adapter", str(self.fs.adapter_path),
            "--module", str(self.fs.module),
            "--wrapper", str(self.fs.wrapper),
            "--translation", str(self.fs.translation),
            "--font", str(bad_font),
            "--out", str(self.root / "bundle-bad-font"),
            expect=5,
        )
        self.cli(
            "bundle", "create",
            "--adapter", str(self.fs.adapter_path),
            "--module", str(self.fs.module),
            "--wrapper", str(self.fs.wrapper),
            "--translation", str(bad_pack),
            "--font", str(self.fs.font_path),
            "--out", str(self.root / "bundle-bad-pack"),
            expect=4,
        )

    def test_optional_ui_image_bundles(self) -> None:
        cui = self.root / "ui_c_ui_img.xab"
        hako = self.root / "ui_hako_img.xab"
        m_ep = self.root / "ui_m_ep_img.xab"
        m_event = self.root / "ui_m_event_img.xab"
        m_cloud = self.root / "ui_m_cloud_img.xab"
        cui.write_bytes(b"UnityFS\0fixture-c-ui-image-bundle")
        hako.write_bytes(b"UnityFS\0fixture-hako-image-bundle")
        m_ep.write_bytes(b"UnityFS\0fixture-m-ep-image-bundle")
        m_event.write_bytes(b"UnityFS\0fixture-m-event-image-bundle")
        m_cloud.write_bytes(b"UnityFS\0fixture-m-cloud-image-bundle")
        bundle = self.create_bundle(out_name="bundle-ui", version="0.9.0",
                                    ui_c_ui_image=cui, ui_hako_image=hako,
                                    ui_m_ep_image=m_ep, ui_m_event_image=m_event,
                                    ui_m_cloud_image=m_cloud)
        manifest = json.loads((bundle / "manifest.json").read_text())
        roles = {f["role"]: f for f in manifest["files"]}
        self.assertEqual(set(roles), {"adapter", "module", "wrapper", "translation", "font",
                                      "ui_c_ui_img", "ui_hako_img", "ui_m_ep_img",
                                      "ui_m_event_img", "ui_m_cloud_img"})
        self.assertEqual(roles["ui_c_ui_img"]["apk_path"], "assets/layout/c_ui/img.xab")
        self.assertEqual(roles["ui_hako_img"]["apk_path"], "assets/layout/hako/img.xab")
        self.assertEqual(roles["ui_m_ep_img"]["apk_path"], "assets/layout/m_ep/img.xab")
        self.assertEqual(roles["ui_m_event_img"]["apk_path"], "assets/layout/m_event/img.xab")
        self.assertEqual(roles["ui_m_cloud_img"]["apk_path"], "assets/layout/m_cloud/img.xab")
        self.assertEqual(roles["ui_c_ui_img"]["path"], "ui/layout/c_ui/img.xab")
        self.assertEqual(roles["ui_hako_img"]["path"], "ui/layout/hako/img.xab")
        self.assertEqual(roles["ui_m_ep_img"]["path"], "ui/layout/m_ep/img.xab")
        self.assertEqual(roles["ui_m_event_img"]["path"], "ui/layout/m_event/img.xab")
        self.assertEqual(roles["ui_m_cloud_img"]["path"], "ui/layout/m_cloud/img.xab")
        v = self.cli("bundle", "verify", str(bundle))["result"]
        self.assertTrue(v["valid"])
        self.assertEqual(v["bundle"]["file_count"], 10)

        out = self.root / "ui-patched.apk"
        key = self.root / "ui-key.json"
        r = self.cli("patch", str(self.fs.original_apk), "-o", str(out),
                     "--bundle", str(bundle), "--key", str(key))["result"]
        self.assertEqual(r["verification"]["files_verified"], 10)
        with zipfile.ZipFile(out) as z:
            for role, payload in (("ui_c_ui_img", cui.read_bytes()),
                                  ("ui_hako_img", hako.read_bytes()),
                                  ("ui_m_ep_img", m_ep.read_bytes()),
                                  ("ui_m_event_img", m_event.read_bytes()),
                                  ("ui_m_cloud_img", m_cloud.read_bytes())):
                info = z.getinfo(roles[role]["apk_path"])
                self.assertEqual(info.compress_type, zipfile.ZIP_STORED,
                                 msg="UI bundles must stay stored for AssetBundle.LoadFromFile")
                self.assertEqual(z.read(roles[role]["apk_path"]), payload)

    def test_optional_localized_font_bundles(self) -> None:
        matisse = self.root / "font_matissevpro.xab"
        tsukumin = self.root / "font_tsukuminpr6nb.xab"
        matisse.write_bytes(b"UnityFS\0fixture-matissevpro-font-bundle")
        tsukumin.write_bytes(b"UnityFS\0fixture-tsukuminpr6nb-font-bundle")
        bundle = self.create_bundle(out_name="bundle-fonts", version="0.16.0-dev.1",
                                    font_matissevpro=matisse, font_tsukuminpr6nb=tsukumin)
        manifest = json.loads((bundle / "manifest.json").read_text())
        roles = {f["role"]: f for f in manifest["files"]}
        self.assertEqual(set(roles), {"adapter", "module", "wrapper", "translation", "font",
                                      "font_matissevpro", "font_tsukuminpr6nb"})
        self.assertEqual(roles["font_matissevpro"]["apk_path"], "assets/font/matissevpro.xab")
        self.assertEqual(roles["font_tsukuminpr6nb"]["apk_path"], "assets/font/tsukuminpr6nb.xab")
        self.assertEqual(roles["font_matissevpro"]["path"], "font/matissevpro.xab")
        self.assertEqual(roles["font_tsukuminpr6nb"]["path"], "font/tsukuminpr6nb.xab")
        v = self.cli("bundle", "verify", str(bundle))["result"]
        self.assertTrue(v["valid"])
        self.assertEqual(v["bundle"]["file_count"], 7)

        out = self.root / "fonts-patched.apk"
        key = self.root / "fonts-key.json"
        r = self.cli("patch", str(self.fs.original_apk), "-o", str(out),
                     "--bundle", str(bundle), "--key", str(key))["result"]
        self.assertEqual(r["verification"]["files_verified"], 7)
        with zipfile.ZipFile(out) as z:
            for role, payload in (("font_matissevpro", matisse.read_bytes()),
                                  ("font_tsukuminpr6nb", tsukumin.read_bytes())):
                info = z.getinfo(roles[role]["apk_path"])
                self.assertEqual(info.compress_type, zipfile.ZIP_STORED,
                                 msg="font bundles must stay stored for AssetBundle.LoadFromFile")
                self.assertEqual(z.read(roles[role]["apk_path"]), payload)

    def test_optional_high_fps_feature(self) -> None:
        bundle = self.create_bundle()
        key = self.root / "feature-key.json"
        marker_name = "assets/kosuzu_feature_high_fps"
        marker_data = b"kosuzu.feature.high_fps.v1\n"

        # Default patch: feature is off, no marker asset is embedded.
        out_default = self.root / "default.apk"
        r = self.cli("patch", str(self.fs.original_apk), "-o", str(out_default),
                     "--bundle", str(bundle), "--key", str(key))["result"]
        self.assertEqual(r["verification"]["features"], [])
        with zipfile.ZipFile(out_default) as z:
            self.assertNotIn(marker_name, z.namelist())
        v = self.cli("verify", str(out_default))["result"]
        self.assertEqual(v["features"], [])

        # Opt-in feature: marker asset embeds the choice into the patched APK.
        out_feature = self.root / "highfps.apk"
        r = self.cli("patch", str(self.fs.original_apk), "-o", str(out_feature),
                     "--bundle", str(bundle), "--key", str(key),
                     "--feature", "high-fps", "--feature", "high-fps")["result"]
        self.assertEqual(r["verification"]["features"], ["high-fps"])
        with zipfile.ZipFile(out_feature) as z:
            self.assertEqual(z.read(marker_name), marker_data)
        v = self.cli("verify", str(out_feature))["result"]
        self.assertEqual(v["features"], ["high-fps"])

        # Unknown feature is rejected before creating output.
        out_bad = self.root / "bad-feature.apk"
        data = self.cli("patch", str(self.fs.original_apk), "-o", str(out_bad),
                        "--bundle", str(bundle), "--key", str(key),
                        "--feature", "turbo", expect=5)
        self.assertEqual(data["error"]["code"], "invalid_input")
        self.assertIn("high-fps", data["error"]["message"])
        self.assertFalse(out_bad.exists())

        # Human-readable output exposes the selected feature state.
        proc = subprocess.run(
            [BIN, "patch", str(self.fs.original_apk), "-o", str(self.root / "human-feature.apk"),
             "--bundle", str(bundle), "--key", str(key), "--feature", "high-fps"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr + proc.stdout)
        self.assertIn("可选功能：高帧率严格模式（high-fps，全局 120 fps）", proc.stdout)

    # -- patch / verify roundtrip ---------------------------------------

    def test_patch_and_verify_roundtrip_minsdk23(self) -> None:
        bundle = self.create_bundle()
        out = self.root / "out" / "patched.apk"
        key = self.root / "keys" / "local.json"
        data = self.cli(
            "patch", str(self.fs.original_apk),
            "-o", str(out),
            "--bundle", str(bundle),
            "--key", str(key),
        )
        r = data["result"]
        self.assertTrue(out.exists())
        self.assertEqual(r["output_sha256"], sha256_bytes(out.read_bytes()))
        self.assertEqual(r["output_size"], out.stat().st_size)
        self.assertEqual(len(r["key_id"]), 64)
        self.assertTrue(r["verification"]["valid"])
        self.assertEqual(r["verification"]["app_label"], "东方弹幕神乐 Reborn")
        self.assertEqual(r["verification"]["signatures"], {"v1": True, "v2": True, "v3": True})
        self.assertEqual(r["verification"]["files_verified"], 5)
        self.assertEqual(r["verification"]["translation"]["entry_count"], 3)
        self.assertTrue(key.exists())
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(key.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o644)

        # Standalone verify + external bundle verification.
        v1 = self.cli("verify", str(out))["result"]
        self.assertTrue(v1["valid"])
        self.assertEqual(v1["app_label"], "东方弹幕神乐 Reborn")
        self.assertEqual(v1["signatures"], {"v1": True, "v2": True, "v3": True})
        self.assertEqual(v1["bundle"]["bundle_id"], "fixture-bundle")
        v2 = self.cli("verify", str(out), "--bundle", str(bundle))["result"]
        self.assertTrue(v2["valid"])

        # Embedded files, signatures and LIBORIG rewrite.
        with zipfile.ZipFile(self.fs.original_apk) as zorig:
            orig_names = zorig.namelist()
            orig_main = zorig.read("lib/arm64-v8a/libmain.so")
            orig_libil2cpp = zorig.read("lib/arm64-v8a/libil2cpp.so")
        with zipfile.ZipFile(out) as z:
            names = z.namelist()
            self.assertNotIn("META-INF/FIXTURE.SF", names)
            self.assertNotIn("META-INF/FIXTURE.RSA", names)
            self.assertIn("META-INF/androidx.core_core.version", names)
            self.assertIn("META-INF/fixture.kotlin_module", names)
            self.assertIn("META-INF/KOSUZU.SF", names)
            self.assertIn("META-INF/KOSUZU.EC", names)
            self.assertIn("META-INF/MANIFEST.MF", names)
            self.assertIn("assets/kosuzu_adapter.json", names)
            self.assertIn("assets/kosuzu_bundle_manifest.json", names)
            self.assertIn("assets/kosuzu_zh_hans.bin", names)
            self.assertIn("lib/arm64-v8a/libkosuzu_patch.so", names)
            self.assertIn("lib/arm64-v8a/liborig.so", names)
            self.assertEqual(z.read("lib/arm64-v8a/libil2cpp.so"), orig_libil2cpp)
            self.assertEqual(z.read("lib/arm64-v8a/libmain.so"), self.fs.wrapper.read_bytes())
            self.assertEqual(z.read("lib/arm64-v8a/libkosuzu_patch.so"), self.fs.module.read_bytes())
            self.assertEqual(z.read("assets/kosuzu_zh_hans.bin"), self.fs.translation.read_bytes())
            self.assertEqual(z.read("assets/font/common.xab"), self.fs.font_path.read_bytes())
            expected_orig = orig_main.replace(b"libmain.so\0", b"liborig.so\0", 1)
            self.assertNotEqual(expected_orig, orig_main)
            self.assertEqual(z.read("lib/arm64-v8a/liborig.so"), expected_orig)
            self.assertEqual(json.loads(z.read("assets/kosuzu_adapter.json")), self.fs.adapter)
            self.assertEqual(json.loads(z.read("assets/kosuzu_bundle_manifest.json")),
                             json.loads((bundle / "manifest.json").read_text()))
            # Stored .so entries must be 4096-byte aligned after re-pack.
            info = z.getinfo("lib/arm64-v8a/libextra.so")
            self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
            off = zip_data_offset(out, "lib/arm64-v8a/libextra.so")
            self.assertEqual(off % 4096, 0)
            # Most original entries preserved (order preserved for untouched prefix).
            self.assertGreaterEqual(len(names), len(orig_names))

        inspect = self.cli("inspect", str(out), "--adapter", str(self.fs.adapter_path))["result"]
        self.assertEqual(inspect["manifest"]["app_label"], "东方弹幕神乐 Reborn")
        markers = inspect["patched_markers"]
        self.assertTrue(markers["bundle_manifest"])
        self.assertTrue(markers["adapter_asset"])
        self.assertTrue(markers["translation_pack"])
        self.assertTrue(markers["patch_module"])
        self.assertTrue(markers["liborig"])
        self.assertTrue(markers["kosuzu_sf"])
        self.assertTrue(inspect["signatures"]["v2"])
        self.assertTrue(inspect["signatures"]["v3"])
        self.assertTrue(inspect["signatures"]["v1_jar"])

        # Output already exists without --force; same input/output rejected.
        self.cli(
            "patch", str(self.fs.original_apk),
            "-o", str(out), "--bundle", str(bundle), "--key", str(key),
            expect=5,
        )
        self.cli(
            "patch", str(self.fs.original_apk),
            "-o", str(out), "--bundle", str(bundle), "--key", str(key), "--force",
        )
        orig_copy = self.root / "same.apk"
        shutil.copyfile(self.fs.original_apk, orig_copy)
        before = orig_copy.read_bytes()
        self.cli(
            "patch", str(orig_copy), "-o", str(orig_copy), "--bundle", str(bundle),
            "--key", str(key), "--force",
            expect=5,
        )
        self.assertEqual(orig_copy.read_bytes(), before)

        # Verify with a different bundle manifest must fail.
        alt_bundle = self.root / "bundle-alt"
        shutil.copytree(bundle, alt_bundle)
        mpath = alt_bundle / "manifest.json"
        m = json.loads(mpath.read_text())
        m["version"] = "9.9.9"
        mpath.write_text(json.dumps(m, indent=2) + "\n")
        self.cli("verify", str(out), "--bundle", str(alt_bundle), expect=4)

        # Tampered APK content must fail signature verification.
        tampered = self.root / "tampered.apk"
        raw = bytearray(out.read_bytes())
        off = zip_data_offset(out, "assets/kosuzu_zh_hans.bin")
        raw[off] ^= 0x55
        tampered.write_bytes(bytes(raw))
        self.cli("verify", str(tampered), expect=4)

    def test_patch_minsdk24_has_no_v1(self) -> None:
        apk, adapter = self.fs.rebuild_apk("sdk24", min_sdk=24)
        bundle = self.create_bundle(adapter=adapter, out_name="bundle-sdk24")
        out = self.root / "patched-sdk24.apk"
        key = self.root / "key-sdk24.json"
        r = self.cli("patch", str(apk), "-o", str(out), "--bundle", str(bundle), "--key", str(key))["result"]
        self.assertEqual(r["verification"]["signatures"], {"v1": False, "v2": True, "v3": True})
        v = self.cli("verify", str(out), "--bundle", str(bundle))["result"]
        self.assertTrue(v["valid"])
        self.assertEqual(v["signatures"], {"v1": False, "v2": True, "v3": True})
        with zipfile.ZipFile(out) as z:
            names = z.namelist()
            self.assertNotIn("META-INF/KOSUZU.SF", names)
            self.assertNotIn("META-INF/FIXTURE.SF", names)
        inspect = self.cli("inspect", str(out))["result"]
        self.assertFalse(inspect["signatures"]["v1_jar"])
        self.assertTrue(inspect["signatures"]["v2"])
        self.assertTrue(inspect["signatures"]["v3"])

    def test_patch_rejects_incompatible_targets(self) -> None:
        cases = []

        def version_mut(a):
            a["game"]["version_code"] = 999
            a["game"]["version_name"] = "9.9.9"

        cases.append(("version", version_mut, "version_code_mismatch"))

        def lib_mut(a):
            a["libraries"]["libunity.so"]["sha256"] = "0" * 64

        cases.append(("library-sha", lib_mut, "library_sha256_mismatch:libunity.so"))

        def build_id_mut(a):
            a["libraries"]["libil2cpp.so"]["build_id"] = "00" * 20

        cases.append(("build-id", build_id_mut, "library_build_id_mismatch:libil2cpp.so"))

        def anchor_mut(a):
            a["anchors"]["il2cpp_string_new_utf16"] = "0x2000"

        cases.append(("anchor", anchor_mut, "anchor_symbol_mismatch"))

        def prologue_mut(a):
            a["hooks"][0]["prologue"][0] = "0x00000000"

        cases.append(("prologue", prologue_mut, "hook_prologue_mismatch:populate_string@0x800"))

        for name, mutate, expected_reason in cases:
            with self.subTest(case=name):
                adapter = self.fs.variant_adapter(f"{name}-adapter.json", mutate)
                bundle = self.create_bundle(adapter=adapter, out_name=f"bundle-{name}")
                out = self.root / f"patched-{name}.apk"
                key = self.root / f"key-{name}.json"
                data = self.cli(
                    "patch", str(self.fs.original_apk),
                    "-o", str(out), "--bundle", str(bundle), "--key", str(key),
                    expect=3,
                )
                self.assertEqual(data["error"]["code"], "unsupported_target")
                self.assertIn(expected_reason, data["error"]["message"])
                self.assertFalse(out.exists())

        # extractNativeLibs=false must be rejected.
        apk_no, adapter_no = self.fs.rebuild_apk("noext-li", extract_native_libs=False)
        bundle_no = self.create_bundle(adapter=adapter_no, out_name="bundle-noext")
        out_no = self.root / "patched-noext.apk"
        data = self.cli(
            "patch", str(apk_no), "-o", str(out_no), "--bundle", str(bundle_no),
            "--key", str(self.root / "key-noext.json"),
            expect=3,
        )
        self.assertEqual(data["error"]["code"], "unsupported_target")
        self.assertIn("extractNativeLibs", data["error"]["message"])
        self.assertFalse(out_no.exists())

        # Missing library / wrong main ELF fixture.
        apk_bad, adapter_bad = self.fs.rebuild_apk("bad-main")
        # Rebuild only libil2cpp returns same; target adaptor with wrong libmain hash.
        adapter_bad_data = json.loads(adapter_bad.read_text())
        adapter_bad_data["libraries"]["libmain.so"]["sha256"] = "1" * 64
        adapter_bad_path = self.root / "bad-main-adapter2.json"
        adapter_bad_path.write_text(json.dumps(adapter_bad_data, indent=2) + "\n")
        bundle_bad = self.create_bundle(adapter=adapter_bad_path, out_name="bundle-badmain")
        data = self.cli(
            "patch", str(apk_bad), "-o", str(self.root / "patched-badmain.apk"),
            "--bundle", str(bundle_bad), "--key", str(self.root / "key-badmain.json"),
            expect=3,
        )
        self.assertIn("library_sha256_mismatch:libmain.so", data["error"]["message"])

    def test_patch_rejects_tampered_bundle_pack(self) -> None:
        bundle = self.create_bundle()
        # Replace translation payload inside the bundle without updating manifest.
        pack = bundle / "assets/kosuzu_zh_hans.bin"
        b = bytearray(pack.read_bytes())
        b[-1] ^= 1
        pack.write_bytes(bytes(b))
        out = self.root / "patched-bad-bundle.apk"
        data = self.cli(
            "patch", str(self.fs.original_apk), "-o", str(out), "--bundle", str(bundle),
            "--key", str(self.root / "key.json"),
            expect=4,
        )
        self.assertEqual(data["error"]["code"], "integrity_failure")
        self.assertFalse(out.exists())

    # -- key management / doctor / logs ---------------------------------

    def test_key_management_permissions_and_no_secret_output(self) -> None:
        key = self.root / "keys" / "key.json"
        g1 = self.cli("key", "generate", "--key", str(key))
        self.assertEqual(g1["command"], "key generate")
        kid1 = g1["result"]["key_id"]
        self.assertEqual(len(kid1), 64)
        self.assertNotIn("private_key", g1["result"])
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(key.stat().st_mode), 0o600)

        # Refuses overwrite without --force with key_error.
        self.cli("key", "generate", "--key", str(key), expect=6)
        g2 = self.cli("key", "generate", "--key", str(key), "--force")["result"]
        kid2 = g2["key_id"]
        self.assertNotEqual(kid1, kid2)

        show = self.cli("key", "show", "--key", str(key))["result"]
        self.assertEqual(show["key_id"], kid2)
        self.assertEqual(show["algorithm"], "ecdsa-p256-sha256")
        self.assertNotIn("private_key", show)

        exported = self.root / "exported.json"
        self.cli("key", "export", "--out", str(exported), "--key", str(key))
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(exported.stat().st_mode), 0o600)
        self.cli("key", "export", "--out", str(exported), "--key", str(key), expect=6)
        self.cli("key", "export", "--out", str(exported), "--key", str(key), "--force", expect=0)

        imported = self.root / "imported.json"
        imp = self.cli("key", "import", "--input", str(exported), "--key", str(imported))["result"]
        self.assertEqual(imp["key_id"], kid2)
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(imported.stat().st_mode), 0o600)

        backup = self.root / "backup.json"
        rot = self.cli("key", "rotate", "--key", str(key), "--backup", str(backup))["result"]
        self.assertTrue(rot["rotated"])
        self.assertEqual(rot["old_key_id"], kid2)
        kid3 = rot["new_key"]["key_id"]
        self.assertNotEqual(kid3, kid2)
        self.assertEqual(self.cli("key", "show", "--key", str(key))["result"]["key_id"], kid3)
        self.assertEqual(self.cli("key", "show", "--key", str(backup))["result"]["key_id"], kid2)
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(backup.stat().st_mode), 0o600)

        # Insecure permissions must be rejected.
        if os.name == "posix":
            os.chmod(key, 0o644)
            data = self.cli("key", "show", "--key", str(key), expect=6)
            self.assertEqual(data["error"]["code"], "key_error")
            os.chmod(key, 0o600)
            self.assertEqual(self.cli("key", "show", "--key", str(key))["result"]["key_id"], kid3)

        bundle = self.create_bundle()
        doc = self.cli("doctor", "--bundle", str(bundle), "--key", str(key))["result"]
        self.assertTrue(doc["healthy"])
        self.assertEqual(doc["key"]["status"], "ok")
        self.assertEqual(doc["key"]["key"]["key_id"], kid3)
        self.assertEqual(doc["bundle"]["status"], "ok")
        self.assertTrue(doc["bundle"]["bundle"]["bundle_id"])
        self.assertNotIn("private_key", doc)

    def test_export_logs_and_doctor(self) -> None:
        bundle = self.create_bundle()
        key = self.root / "key.json"
        self.cli("key", "generate", "--key", str(key))
        out = self.root / "diag.json"
        data = self.cli(
            "export-logs", "--out", str(out),
            "--input", str(self.fs.original_apk),
            "--adapter", str(self.fs.adapter_path),
            "--bundle", str(bundle),
        )
        self.assertTrue(data["result"]["exported"])
        self.assertEqual(data["result"]["schema"], "kosuzu.export_logs.v1")
        text = out.read_text()
        logs = json.loads(text)
        self.assertEqual(logs["schema"], "kosuzu.export_logs.v1")
        self.assertEqual(logs["inspect"]["adapter"]["compatible"], True)
        self.assertEqual(logs["bundle"]["bundle"]["file_count"], 5)
        self.assertNotIn("private_key", text)
        # Do not leak absolute source paths / secrets from the key.
        self.assertNotIn(key.read_text(), text)
        self.cli("export-logs", "--out", str(out), "--bundle", str(bundle), expect=5)
        self.cli("export-logs", "--out", str(out), "--bundle", str(bundle), "--force")
        self.cli("export-logs", "--out", str(self.root / "x.json"), "--adapter", str(self.fs.adapter_path), expect=5)

    def test_human_output_smoke(self) -> None:
        bundle = self.create_bundle()
        out = self.root / "human.apk"
        key = self.root / "hkey.json"
        proc = subprocess.run(
            [BIN, "patch", str(self.fs.original_apk), "-o", str(out),
             "--bundle", str(bundle), "--key", str(key)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr + proc.stdout)
        self.assertIn("已生成 patched APK：", proc.stdout)
        self.assertIn("校验通过：true", proc.stdout)
        self.assertIn("请立即离线备份签名密钥", proc.stdout)
        self.assertNotIn("private_key", proc.stdout)
        proc2 = subprocess.run([BIN, "verify", str(out)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        self.assertEqual(proc2.returncode, 0, msg=proc2.stderr + proc2.stdout)
        self.assertIn("已校验 patched APK：", proc2.stdout)
        self.assertIn("v1=true v2=true v3=true", proc2.stdout)
        proc3 = subprocess.run([BIN, "verify", str(self.fs.original_apk)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        self.assertNotEqual(proc3.returncode, 0)
        proc4 = subprocess.run(
            [BIN, "patch", str(self.fs.original_apk), "-o", str(out),
             "--bundle", str(bundle), "--key", str(key)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
        )
        self.assertEqual(proc4.returncode, 5)
        self.assertIn("提示：", proc4.stderr)
        self.assertIn("--force", proc4.stderr)
        help_proc = subprocess.run([BIN, "--help"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        self.assertEqual(help_proc.returncode, 0)
        self.assertIn("简体中文离线补丁器", help_proc.stdout)
        self.assertIn("退出码", help_proc.stdout)
        self.assertIn("--force", help_proc.stdout)

    # -- external cross-check -------------------------------------------

    @unittest.skipUnless(APKSIGNER and Path(APKSIGNER).exists(), "KOSUZU_APKSIGNER not available")
    def test_apksigner_cross_verification(self) -> None:
        bundle = self.create_bundle()
        out = self.root / "patched-cross.apk"
        key = self.root / "cross-key.json"
        self.cli("patch", str(self.fs.original_apk), "-o", str(out),
                 "--bundle", str(bundle), "--key", str(key))
        proc = subprocess.run(
            [APKSIGNER, "verify", "--verbose", "--print-certs",
             "--min-sdk-version", "23", str(out)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr + proc.stdout)
        combined = proc.stdout + proc.stderr
        self.assertIn("Verifies", combined)
        self.assertIn("Verified using v1 scheme (JAR signing): true", combined)
        self.assertIn("Verified using v2 scheme (APK Signature Scheme v2): true", combined)
        self.assertIn("Verified using v3 scheme (APK Signature Scheme v3): true", combined)


if __name__ == "__main__":
    unittest.main(verbosity=2)
