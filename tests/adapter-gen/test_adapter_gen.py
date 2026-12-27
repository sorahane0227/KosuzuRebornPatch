#!/usr/bin/env python3
"""Tests for tools/adapter-gen: fingerprints, bootstrap relocation, drift reports."""

from __future__ import annotations

import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools" / "adapter-gen"
STAGE3 = ROOT / "tests" / "stage3"
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(STAGE3))

import adapter_bootstrap  # noqa: E402
import adapter_gen  # noqa: E402
import fixtures  # noqa: E402

TOOL = TOOLS / "adapter_gen.py"


def old_prologues() -> dict[str, list[int]]:
    out = {}
    for i, hook_id in enumerate(
        ("populate_string", "populate_stringbuilder", "populate_chararray", "getmessage_by_label")
    ):
        out[hook_id] = [0xAA000000 + i * 0x100 + k for k in range(4)]
    return out


class AdapterBootstrapTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="kosuzu-adapter-")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.prologues = old_prologues()
        self.old_rvas = {
            "populate_string": 0x800,
            "populate_stringbuilder": 0x900,
            "populate_chararray": 0xA00,
            "getmessage_by_label": 0xB00,
        }
        self.old_anchor = 0x1000

    def make_previous(self) -> Path:
        old_unity = fixtures.build_elf(build_id=bytes(range(20, 40)), payload=b"unity-old")
        old_main = fixtures.build_elf(payload=b"main-old")
        old_lib = fixtures.make_libil2cpp_bytes(
            build_id=bytes(range(20)),
            prologues=self.prologues,
            rvas=self.old_rvas,
            anchor_rva=self.old_anchor,
        )
        previous = fixtures.build_adapter(
            apk_sha256="11" * 32,
            apk_size=123,
            libil2cpp=old_lib,
            libunity=old_unity,
            libmain=old_main,
            il2cpp_build_id=bytes(range(20)).hex(),
            unity_build_id=bytes(range(20, 40)).hex(),
            version_name="1.2.3",
            version_code=42,
            anchor_rva=self.old_anchor,
            prologues=self.prologues,
            rvas=self.old_rvas,
        )
        path = self.root / "previous.json"
        path.write_text(json.dumps(previous, indent=2), encoding="utf-8")
        return path

    def build_target(
        self,
        name: str,
        *,
        code_at: dict[int, bytes],
        anchor_rva: int = 0x1400,
        il2cpp_build_id: bytes | None = None,
        version_name: str = "1.3.0",
        version_code: int = 43,
    ) -> Path:
        libil2cpp = fixtures.build_elf(
            build_id=il2cpp_build_id or bytes(range(100, 120)),
            symbols={"il2cpp_string_new_utf16": anchor_rva},
            code_at=code_at,
            payload=b"il2cpp-new",
            with_sections=True,
        )
        libunity = fixtures.build_elf(build_id=bytes(range(120, 140)), payload=b"unity-new")
        libmain = fixtures.build_elf(payload=b"main-new")
        apk = self.root / f"{name}.apk"
        fixtures.build_apk(
            apk,
            package="com.example.kosuzu",
            version_code=version_code,
            version_name=version_name,
            min_sdk=23,
            target_sdk=31,
            libil2cpp=libil2cpp,
            libunity=libunity,
            libmain=libmain,
            font=b"UnityFS\0font",
        )
        return apk

    def code_positions(
        self,
        positions: dict[str, int],
        *,
        prologues: dict[str, list[int]] | None = None,
        extra: dict[int, bytes] | None = None,
    ) -> dict[int, bytes]:
        prologues = prologues or self.prologues
        code_at = {
            positions[hook_id]: struct.pack("<4I", *prologues[hook_id])
            for hook_id in positions
        }
        if extra:
            code_at.update(extra)
        return code_at

    def run_cli(self, *args: object) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", str(TOOL), *map(str, args)],
            capture_output=True,
            text=True,
            timeout=120,
        )

    def test_inspect_fixture_apk(self) -> None:
        fs = fixtures.make_fixture(self.root / "fixture")
        info = adapter_bootstrap.inspect_target_apk(fs.original_apk)
        self.assertEqual(info["manifest"]["package"], fs.package)
        self.assertEqual(info["manifest"]["version_code"], fs.version_code)
        self.assertEqual(info["manifest"]["version_name"], fs.version_name)
        self.assertEqual(info["manifest"]["min_sdk"], 23)
        self.assertTrue(info["manifest"]["extract_native_libs"])
        self.assertEqual(
            info["libraries"]["libil2cpp.so"]["build_id"],
            fs.libil2cpp_build_id.hex(),
        )
        self.assertEqual(
            info["libraries"]["libunity.so"]["build_id"],
            fs.libunity_build_id.hex(),
        )
        lib = info["elfs"]["libil2cpp.so"]
        self.assertEqual(
            adapter_bootstrap.symbol_rva(lib, "il2cpp_string_new_utf16"),
            fixtures.ANCHOR_RVA,
        )
        self.assertEqual(info["apk"]["sha256"], fixtures.sha256_hex(fs.original_apk.read_bytes()))
        self.assertEqual(info["libraries"]["libmain.so"]["sha256"],
                         fixtures.sha256_hex(fs.libmain))

    def test_bootstrap_mixed_resolutions(self) -> None:
        previous_path = self.make_previous()
        new_positions = {
            "populate_string": 0x800,            # unchanged old RVA -> rva_exact
            "populate_stringbuilder": 0xD00,     # old 0x900 + anchor delta +0x400
            "populate_chararray": 0x1800,        # only signature match
            "getmessage_by_label": 0xB00,        # unchanged old RVA
        }
        apk = self.build_target("target", code_at=self.code_positions(new_positions))
        out = self.root / "candidate.json"
        report_path = self.root / "drift.json"
        proc = self.run_cli(
            "bootstrap",
            "--apk", apk,
            "--previous", previous_path,
            "--out", out,
            "--report", report_path,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr + proc.stdout)
        candidate = json.loads(out.read_text())
        self.assertEqual(adapter_gen.validate_adapter(candidate), candidate)
        self.assertEqual(candidate["adapter_id"], "fixture-android-1.3.0-43-arm64")
        self.assertEqual(candidate["game"], {
            "package": "com.example.kosuzu",
            "version_code": 43,
            "version_name": "1.3.0",
            "min_sdk": 23,
        })
        self.assertEqual(candidate["anchors"]["il2cpp_string_new_utf16"], "0x1400")
        hooks = {h["id"]: h for h in candidate["hooks"]}
        self.assertEqual(hooks["populate_string"]["rva"], "0x800")
        self.assertEqual(hooks["populate_stringbuilder"]["rva"], "0xd00")
        self.assertEqual(hooks["populate_chararray"]["rva"], "0x1800")
        self.assertEqual(hooks["getmessage_by_label"]["rva"], "0xb00")
        self.assertEqual(hooks["populate_stringbuilder"]["prologue"],
                         [f"0x{w:08x}" for w in self.prologues["populate_stringbuilder"]])
        self.assertEqual(candidate["apk"]["sha256"],
                         fixtures.sha256_hex(apk.read_bytes()))
        self.assertNotEqual(candidate["libraries"]["libil2cpp.so"]["sha256"],
                            fixtures.sha256_hex(b"unrelated"))

        report = json.loads(report_path.read_text())
        self.assertEqual(report["schema"], "kosuzu.adapter_drift.v1")
        self.assertTrue(report["libraries"]["libil2cpp.so"]["changed"])
        self.assertEqual(report["libraries"]["libil2cpp.so"]["new_build_id"],
                         bytes(range(100, 120)).hex())
        self.assertEqual(report["anchors"]["il2cpp_string_new_utf16"]["new_rva"], "0x1400")
        resolutions = {h["id"]: h for h in report["hooks"]}
        self.assertEqual(resolutions["populate_string"]["resolution"], "rva_exact")
        self.assertEqual(resolutions["populate_stringbuilder"]["resolution"], "anchor_relative")
        self.assertEqual(resolutions["populate_chararray"]["resolution"], "prologue_scan_unique")
        self.assertEqual(resolutions["getmessage_by_label"]["resolution"], "rva_exact")
        self.assertEqual(report["snapshots"], {"compared": False})
        self.assertFalse(report["translations"]["provided"])

    def test_missing_and_ambiguous_prologue_fail_closed(self) -> None:
        previous_path = self.make_previous()
        good_positions = {
            "populate_string": 0x800,
            "populate_stringbuilder": 0xD00,
            "populate_chararray": 0x1800,
            "getmessage_by_label": 0xB00,
        }
        # Missing: change one word of populate_stringbuilder at its expected location.
        bad_prologues = {k: list(v) for k, v in self.prologues.items()}
        bad_prologues["populate_stringbuilder"][2] ^= 0xFF
        code = self.code_positions(good_positions, prologues=bad_prologues)
        apk = self.build_target("missing", code_at=code)
        out = self.root / "candidate-missing.json"
        report = self.root / "report-missing.json"
        proc = self.run_cli(
            "bootstrap", "--apk", apk, "--previous", previous_path,
            "--out", out, "--report", report,
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("populate_stringbuilder", proc.stderr)
        self.assertFalse(out.exists())
        self.assertFalse(report.exists())

        # Ambiguous: populate_chararray signature occurs at two non-candidate RVAs.
        extra = {0x1C00: struct.pack("<4I", *self.prologues["populate_chararray"])}
        code_amb = self.code_positions(good_positions, extra=extra)
        # Remove the single expected location so only the two extra locations match.
        delim = struct.pack("<4I", *self.prologues["populate_chararray"])
        code_amb = {k: v for k, v in code_amb.items() if v != delim or k == 0x1C00}
        code_amb[0x2000] = delim
        apk_amb = self.build_target("ambiguous", code_at=code_amb)
        out_amb = self.root / "candidate-amb.json"
        report_amb = self.root / "report-amb.json"
        proc = self.run_cli(
            "bootstrap", "--apk", apk_amb, "--previous", previous_path,
            "--out", out_amb, "--report", report_amb,
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("ambiguous", proc.stderr)
        self.assertFalse(out_amb.exists())
        self.assertFalse(report_amb.exists())

    def test_override_adapter_id_and_missing_anchor(self) -> None:
        previous_path = self.make_previous()
        positions = {
            "populate_string": 0x800,
            "populate_stringbuilder": 0x900,
            "populate_chararray": 0xA00,
            "getmessage_by_label": 0xB00,
        }
        apk = self.build_target(
            "samever", code_at=self.code_positions(positions),
            version_name="1.2.3", version_code=42,
        )
        out = self.root / "override.json"
        proc = self.run_cli(
            "bootstrap", "--apk", apk, "--previous", previous_path,
            "--out", out, "--report", self.root / "override-drift.json",
            "--adapter-id", "fixture-hotfix-arm64",
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertEqual(json.loads(out.read_text())["adapter_id"], "fixture-hotfix-arm64")

        # Same version without --adapter-id must refuse.
        out2 = self.root / "same-id.json"
        proc2 = self.run_cli(
            "bootstrap", "--apk", apk, "--previous", previous_path,
            "--out", out2, "--report", self.root / "same-id-drift.json",
        )
        self.assertEqual(proc2.returncode, 1)
        self.assertIn("adapter-id", proc2.stderr)
        self.assertFalse(out2.exists())

        # Target lacking the anchor export is rejected.
        no_anchor_lib = fixtures.build_elf(
            build_id=bytes(range(100, 120)),
            code_at=self.code_positions(positions),
            payload=b"no-anchor",
        )
        bad_apk = self.root / "no-anchor.apk"
        fixtures.build_apk(
            bad_apk,
            libil2cpp=no_anchor_lib,
            libunity=fixtures.build_elf(build_id=bytes(range(120, 140))),
            libmain=fixtures.build_elf(payload=b"main"),
        )
        proc3 = self.run_cli(
            "bootstrap", "--apk", bad_apk, "--previous", previous_path,
            "--out", self.root / "no-anchor.json",
            "--report", self.root / "no-anchor-drift.json",
        )
        self.assertEqual(proc3.returncode, 1)
        self.assertIn("il2cpp_string_new_utf16", proc3.stderr)

    def test_snapshot_drift_and_template_review(self) -> None:
        old_snapshot = {
            "schema": "kosuzu.master_text_snapshot.v1",
            "maps": {
                "MessageMap": [
                    {"label": "same_label", "value": "古い値"},
                    {"label": "changed_label", "value": "旧値"},
                    {"label": "removed_label", "value": "削除値"},
                ],
                "ErrorMessage": [{"title": "title", "message": "old message"}],
            },
            "raw_only_strings": {"Card_FlavorText.raw": ["alpha", "beta"]},
        }
        new_snapshot = {
            "schema": "kosuzu.master_text_snapshot.v1",
            "maps": {
                "MessageMap": [
                    {"label": "same_label", "value": "古い値"},
                    {"label": "changed_label", "value": "新値"},
                    {"label": "added_label", "value": "追加値"},
                ],
                "ErrorMessage": [{"title": "title", "message": "new message"}],
            },
            "raw_only_strings": {"Card_FlavorText.raw": ["alpha", "gamma"]},
        }
        old_path = self.root / "old_snapshot.json"
        new_path = self.root / "new_snapshot.json"
        old_path.write_text(json.dumps(old_snapshot, ensure_ascii=False), encoding="utf-8")
        new_path.write_text(json.dumps(new_snapshot, ensure_ascii=False), encoding="utf-8")
        translations = self.root / "zh_Hans.json"
        translations.write_text(json.dumps({
            "schema": "kosuzu.translations.v1",
            "entries": [
                {"layer": "template", "label": "same_label", "translation": "译文一"},
                {"layer": "template", "label": "changed_label", "translation": "译文二"},
                {"layer": "template", "label": "missing_label", "translation": "译文三"},
            ],
        }), encoding="utf-8")

        old_adapter = json.loads(self.make_previous().read_text())
        new_adapter = json.loads(json.dumps(old_adapter))
        new_adapter["adapter_id"] = "fixture-android-1.3.0-43-arm64"
        new_adapter["game"]["version_name"] = "1.3.0"
        new_adapter["game"]["version_code"] = 43
        report = adapter_bootstrap.build_drift_report(
            old_adapter,
            new_adapter,
            [],
            old_snapshot_path=old_path,
            new_snapshot_path=new_path,
            translations_path=translations,
        )
        msg = report["snapshots"]["maps"]["MessageMap"]
        self.assertEqual(msg["added_labels"], ["added_label"])
        self.assertEqual(msg["removed_labels"], ["removed_label"])
        self.assertEqual(len(msg["changed_labels"]), 1)
        self.assertEqual(msg["changed_labels"][0]["label"], "changed_label")
        err = report["snapshots"]["maps"]["ErrorMessage"]
        self.assertEqual(len(err["added_value_hashes"]), 1)
        self.assertEqual(len(err["removed_value_hashes"]), 1)
        raw = report["snapshots"]["raw_only"]
        self.assertEqual(len(raw["added_value_hashes"]), 1)
        self.assertEqual(len(raw["removed_value_hashes"]), 1)
        self.assertEqual(raw["files_changed"]["Card_FlavorText.raw"]["added_value_hashes"],
                         [fixtures.sha256_hex("gamma".encode())])
        statuses = {t["label"]: t["status"] for t in report["translations"]["templates"]}
        self.assertEqual(statuses, {
            "same_label": "unchanged",
            "changed_label": "changed",
            "missing_label": "not_found",
        })
        serialized = json.dumps(report, ensure_ascii=False)
        for forbidden in ("古い値", "旧値", "新値", "削除値", "追加値", "alpha", "beta",
                          "gamma", "old message", "new message", "译文"):
            self.assertNotIn(forbidden, serialized)

    def test_report_path_guard(self) -> None:
        with self.assertRaises(adapter_bootstrap.BootstrapError):
            adapter_bootstrap.guard_raw_report_path(ROOT / "docs" / "drift.json")
        allowed = adapter_bootstrap.guard_raw_report_path(ROOT / "_local" / "stage3" / "drift.json")
        self.assertEqual(allowed, (ROOT / "_local" / "stage3" / "drift.json").resolve())
        outside = self.root / "drift.json"
        self.assertEqual(adapter_bootstrap.guard_raw_report_path(outside), outside.resolve())

    def test_parse_errors(self) -> None:
        with self.assertRaises(adapter_bootstrap.BootstrapError):
            adapter_bootstrap.parse_elf(b"not an elf", "bad")
        with self.assertRaises(adapter_bootstrap.BootstrapError):
            adapter_bootstrap.parse_axml_manifest(b"\x03\x00\x08\x00" + b"\x00" * 12)


if __name__ == "__main__":
    unittest.main()
