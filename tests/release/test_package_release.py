#!/usr/bin/env python3
"""Tests for deterministic release packaging, payload manifests and checksums."""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "release" / "package_release.py"
spec = importlib.util.spec_from_file_location("package_release", SCRIPT)
pkg = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(pkg)
AUDIT_SCRIPT = ROOT / "scripts" / "release" / "audit_release.py"
audit_spec = importlib.util.spec_from_file_location("audit_release", AUDIT_SCRIPT)
audit = importlib.util.module_from_spec(audit_spec)
assert audit_spec.loader is not None
audit_spec.loader.exec_module(audit)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class PackageReleaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.binary = self.root / "kosuzu-reborn-patch"
        self.binary.write_bytes(b"fake-cli-binary\x00\x01")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_pkg(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = pkg.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_cli_zip_is_deterministic_and_contains_docs(self) -> None:
        d1, d2 = self.root / "d1", self.root / "d2"
        args = ["cli", "--binary", str(self.binary), "--platform", "macos-universal",
                "--version", "0.1.0"]
        c1, o1, e1 = self.run_pkg(*args, "--out-dir", str(d1))
        c2, o2, e2 = self.run_pkg(*args, "--out-dir", str(d2))
        self.assertEqual((c1, c2), (0, 0), msg=e1 + e2)
        a1 = Path(json.loads(o1)["archive"])
        a2 = Path(json.loads(o2)["archive"])
        self.assertEqual(a1.name, "KosuzuRebornPatch-0.1.0-macos-universal.zip")
        self.assertEqual(a1.read_bytes(), a2.read_bytes())
        with zipfile.ZipFile(a1) as zf:
            names = set(zf.namelist())
            self.assertIn("KosuzuRebornPatch-0.1.0-macos-universal/kosuzu-reborn-patch", names)
            self.assertIn("KosuzuRebornPatch-0.1.0-macos-universal/README-INSTALL.md", names)
            self.assertIn("KosuzuRebornPatch-0.1.0-macos-universal/LICENSE", names)
            self.assertIn("MIT License", zf.read("KosuzuRebornPatch-0.1.0-macos-universal/LICENSE").decode("utf-8"))
            self.assertIn("KosuzuRebornPatch-0.1.0-macos-universal/THIRD_PARTY_NOTICES.md", names)
            self.assertIn("KosuzuRebornPatch-0.1.0-macos-universal/licenses/OFL-NotoSansCJKsc.txt", names)
            info = zf.getinfo("KosuzuRebornPatch-0.1.0-macos-universal/kosuzu-reborn-patch")
            self.assertTrue((info.external_attr >> 16) & 0o111)
            self.assertEqual(info.date_time, (2026, 1, 1, 0, 0, 0))

    def test_cli_windows_and_linux_names(self) -> None:
        win, linux = self.root / "win", self.root / "linux"
        c, o, e = self.run_pkg("cli", "--binary", str(self.binary), "--platform", "windows-x64",
                               "--version", "0.1.0", "--out-dir", str(win))
        self.assertEqual(c, 0, msg=e)
        with zipfile.ZipFile(json.loads(o)["archive"]) as zf:
            self.assertIn("KosuzuRebornPatch-0.1.0-windows-x64/kosuzu-reborn-patch.exe", zf.namelist())
        c, o, e = self.run_pkg("cli", "--binary", str(self.binary), "--platform", "linux-x64",
                               "--version", "0.1.0", "--out-dir", str(linux))
        self.assertEqual(c, 0, msg=e)
        a = Path(json.loads(o)["archive"])
        self.assertEqual(a.name, "KosuzuRebornPatch-0.1.0-linux-x64.tar.gz")
        with tarfile.open(a) as tf:
            member = tf.getmember("KosuzuRebornPatch-0.1.0-linux-x64/kosuzu-reborn-patch")
            self.assertEqual(member.mode, 0o755)
            self.assertEqual(tf.extractfile(member).read(), self.binary.read_bytes())

    def test_bundle_payload_manifest_and_hash_validation(self) -> None:
        bdir = self.root / "bundle"
        (bdir / "assets").mkdir(parents=True)
        data = b"KZTP-fake-payload"
        (bdir / "assets" / "kosuzu_zh_hans.bin").write_bytes(data)
        manifest = {
            "schema": "kosuzu.bundle.v1",
            "bundle_id": "dankagu-zh-hans-2092",
            "version": "0.10.0",
            "adapter_id": "dankagu-android-2.1.0-2092-arm64",
            "game": {"package": "com.dena.a12026801"},
            "apk": {"sha256": "ef" * 32, "size": 1},
            "files": [{
                "path": "assets/kosuzu_zh_hans.bin", "role": "translation",
                "sha256": sha(data), "size": len(data), "apk_path": "assets/zh.bin",
            }],
        }
        (bdir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        out = self.root / "out"
        c, o, e = self.run_pkg("bundle", "--bundle-dir", str(bdir), "--version", "0.10.0", "--out-dir", str(out))
        self.assertEqual(c, 0, msg=e)
        archive = Path(json.loads(o)["archive"])
        self.assertEqual(archive.name, "patch-bundle-0.10.0.zip")
        with zipfile.ZipFile(archive) as zf:
            names = set(zf.namelist())
            self.assertIn("patch-bundle-0.10.0/bundle/manifest.json", names)
            self.assertIn("patch-bundle-0.10.0/bundle/assets/kosuzu_zh_hans.bin", names)
            self.assertIn("patch-bundle-0.10.0/PAYLOAD_MANIFEST.json", names)
            self.assertIn("patch-bundle-0.10.0/LICENSE", names)
            self.assertIn("MIT License", zf.read("patch-bundle-0.10.0/LICENSE").decode("utf-8"))
            self.assertFalse(any(n.lower().endswith(".apk") for n in names))
            pm = json.loads(zf.read("patch-bundle-0.10.0/PAYLOAD_MANIFEST.json"))
            self.assertEqual(pm["schema"], "kosuzu.payload_manifest.v1")
            self.assertEqual(pm["bundle_version"], "0.10.0")
            self.assertFalse(pm["apk_included"])
            self.assertEqual(pm["files"][0]["role"], "translation")
        # Tampered bundle file must be rejected by hash validation.
        (bdir / "assets" / "kosuzu_zh_hans.bin").write_bytes(b"tampered")
        c, _, err = self.run_pkg("bundle", "--bundle-dir", str(bdir), "--version", "0.10.0",
                                 "--out-dir", str(self.root / "bad"))
        self.assertEqual(c, 2)
        self.assertIn("hash mismatch", err)

    def test_bundle_refuses_apk_and_version_mismatch(self) -> None:
        bdir = self.root / "b2"
        bdir.mkdir()
        (bdir / "game.apk").write_bytes(b"not-allowed")
        manifest = {
            "schema": "kosuzu.bundle.v1", "bundle_id": "x", "version": "0.2.0",
            "files": [{"path": "game.apk", "role": "translation", "sha256": sha(b"not-allowed"), "size": 11}],
        }
        (bdir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        c, _, _ = self.run_pkg("bundle", "--bundle-dir", str(bdir), "--version", "0.2.0", "--out-dir", str(self.root / "x"))
        self.assertEqual(c, 2)
        c, _, err = self.run_pkg("bundle", "--bundle-dir", str(bdir), "--version", "0.3.0", "--out-dir", str(self.root / "y"))
        self.assertEqual(c, 2)
        self.assertIn("does not match", err)

    def test_sha256sums_sorted_and_excludes_itself(self) -> None:
        out = self.root / "dist"
        out.mkdir()
        (out / "b.zip").write_bytes(b"bbb")
        (out / "a.tar.gz").write_bytes(b"aaa")
        c, o, e = self.run_pkg("sums", "--out-dir", str(out))
        self.assertEqual(c, 0, msg=e)
        sums = (out / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
        self.assertEqual(sums, [f"{sha(b'aaa')}  a.tar.gz", f"{sha(b'bbb')}  b.zip"])
        # Re-running does not hash SHA256SUMS itself.
        c, o, e = self.run_pkg("sums", "--out-dir", str(out))
        self.assertEqual(c, 0)
        self.assertEqual((out / "SHA256SUMS").read_text(encoding="utf-8").splitlines(), sums)
        self.assertEqual(json.loads(o)["count"], 2)

    def test_invalid_inputs(self) -> None:
        c, _, err = self.run_pkg("cli", "--binary", str(self.root / "missing"), "--platform", "linux-x64",
                                 "--version", "0.1.0", "--out-dir", str(self.root / "o"))
        self.assertEqual(c, 2)
        self.assertIn("binary missing", err)
        c, _, err = self.run_pkg("cli", "--binary", str(self.binary), "--platform", "linux-x64",
                                 "--version", "../evil", "--out-dir", str(self.root / "o"))
        self.assertEqual(c, 2)
        self.assertIn("invalid version", err)

class ReleaseAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def make_zip(self, path: Path, entries: dict[str, bytes]) -> None:
        with zipfile.ZipFile(path, "w") as zf:
            for name, data in entries.items():
                zf.writestr(name, data)

    def test_archive_audit_rejects_apk_and_secret_material(self) -> None:
        root = Path(self.tmp.name)
        clean = root / "clean.zip"
        self.make_zip(clean, {"pkg/README.md": b"ok"})
        self.assertEqual(audit._audit_archive(clean)["issues"], [])
        release = root / "KosuzuRebornPatch-0.11.0-linux-x64.zip"
        self.make_zip(release, {"pkg/README.md": b"ok"})
        self.assertTrue(any("LICENSE" in i for i in audit._audit_archive(release)["issues"]))
        licensed = root / "patch-bundle-0.11.0.zip"
        self.make_zip(licensed, {"pkg/LICENSE": b"MIT License\n", "pkg/PAYLOAD_MANIFEST.json": b'{"apk_included": false}'})
        self.assertEqual(audit._audit_archive(licensed)["issues"], [])
        apk = root / "apk.zip"
        self.make_zip(apk, {"pkg/base.apk": b"PK"})
        self.assertTrue(any("base.apk" in i for i in audit._audit_archive(apk)["issues"]))
        secret = root / "secret.zip"
        self.make_zip(secret, {"pkg/note.txt": b"-----BEGIN " + b"PRIVATE KEY-----\nabc"})
        self.assertTrue(any("private-key" in i for i in audit._audit_archive(secret)["issues"]))

    def test_dist_audit_requires_apk_included_false_and_checksums(self) -> None:
        root = Path(self.tmp.name)
        dist = root / "dist"
        dist.mkdir()
        bundle = dist / "patch-bundle-0.11.0.zip"
        manifest = json.dumps({"apk_included": True}).encode()
        self.make_zip(bundle, {"bundle/PAYLOAD_MANIFEST.json": manifest})
        (dist / "SHA256SUMS").write_text(
            f"{sha(bundle.read_bytes())}  {bundle.name}\n", encoding="utf-8")
        self.assertTrue(any("apk_included" in i for i in audit.audit_dist(dist)["issues"]))
        self.make_zip(bundle, {"bundle/PAYLOAD_MANIFEST.json": b'{"apk_included": false}',
                               "bundle/LICENSE": b"MIT License\n"})
        (dist / "SHA256SUMS").write_text(
            f"{sha(bundle.read_bytes())}  {bundle.name}\n", encoding="utf-8")
        self.assertEqual(audit.audit_dist(dist)["issues"], [])
        (dist / "unlisted.zip").write_bytes(b"x")
        self.assertTrue(any("missing from SHA256SUMS" in i for i in audit.audit_dist(dist)["issues"]))

    def test_main_audits_current_repository(self) -> None:
        out = Path(self.tmp.name) / "report.json"
        with contextlib.redirect_stdout(io.StringIO()):
            code = audit.main(["--repo", str(ROOT), "--out", str(out)])
        report = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(code, 0, msg=report)
        self.assertTrue(report["ok"])
        self.assertEqual(report["repo"]["issues"], [])
        self.assertGreater(report["repo"]["checked"], 100)


if __name__ == "__main__":
    unittest.main(verbosity=2)
