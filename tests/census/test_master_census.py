#!/usr/bin/env python3
"""Standard-library tests for tools/census/master_census.py.

All strings and tables here are synthetic fixtures: no original game text.
Run directly (`python3 -I tests/census/test_master_census.py`) or through
`tests/census/run_census_tests.sh`.
"""
from __future__ import annotations

import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools" / "census"))

import master_census as mc  # noqa: E402


def _align4(buf: bytearray) -> int:
    while len(buf) % 4:
        buf.append(0)
    return len(buf)


def _append_string(buf: bytearray, text: str) -> int:
    _align4(buf)
    pos = len(buf)
    raw = text.encode("utf-8")
    buf.extend(struct.pack("<I", len(raw)))
    buf.extend(raw)
    buf.append(0)
    return pos


def build_map(pairs: list[tuple[str, str]]) -> bytes:
    """Build a minimal D4AO FlatBuffer with root field0 = vector<table>.

    Each entry table has slot1 and slot2 as UTF-8 string offsets, matching the
    MessageMap (Label, Value) and ErrorMessage (ErrorTitle, ErrorMessage)
    layouts consumed by parse_map_pairs.
    """
    buf = bytearray(24)
    struct.pack_into("<I", buf, 0, 16)  # root table at 16
    buf[4:8] = b"D4AO"
    # Root table vtable at 8: vlen 6, object len 8, slot0 offset 4.
    struct.pack_into("<HHH", buf, 8, 6, 8, 4)
    struct.pack_into("<i", buf, 16, 8)  # table - vtable = 16 - 8

    vec_pos = 24
    buf.extend(struct.pack("<I", len(pairs)))
    elem_positions: list[int] = []
    for _ in pairs:
        elem_positions.append(len(buf))
        buf.extend(b"\x00\x00\x00\x00")
    struct.pack_into("<I", buf, 20, vec_pos - 20)  # root slot0 uoffset

    for elem_pos, (first, second) in zip(elem_positions, pairs):
        _align4(buf)
        vt = len(buf)
        buf.extend(struct.pack("<HHHHH", 10, 12, 0, 4, 8))
        buf.extend(b"\x00\x00")  # align table start to 4 bytes (vt + 12)
        tab = len(buf)
        assert tab == vt + 12 and len(buf) % 4 == 0
        buf.extend(struct.pack("<i", 12))  # table - vtable
        slot1 = len(buf)
        buf.extend(b"\x00\x00\x00\x00")
        slot2 = len(buf)
        buf.extend(b"\x00\x00\x00\x00")
        s1 = _append_string(buf, first)
        s2 = _append_string(buf, second)
        struct.pack_into("<I", buf, slot1, s1 - slot1)
        struct.pack_into("<I", buf, slot2, s2 - slot2)
        struct.pack_into("<I", buf, elem_pos, tab - elem_pos)
    return bytes(buf)


def raw_strings(strings: list[str]) -> bytes:
    buf = bytearray(b"\x00\x00\x00\x00")
    for text in strings:
        buf.extend(struct.pack("<I", len(text.encode("utf-8"))))
        buf.extend(text.encode("utf-8"))
        buf.append(0)
    return bytes(buf)


def make_fixture(root: Path) -> None:
    message_map_pairs = [
        ("Music_Title_1", "星の歌"),
        ("Music_Title_2", "月の夢"),
        ("Card_SecondName_1", "星の歌"),  # exact collision with protected value
        ("Music_Part1_1", "作詞者：作者名"),
        ("Character_ActorName_1", "声優名"),
        ("SortFilterString_Name_1", "並び替え"),
        ("Card_NameYomi_1", "ほしのうた"),
        ("Card_FlavorText_1", "星の歌が流れる夜"),  # protected substring
        ("Tweet_Title_1", "今日の星の歌"),
        ("PassiveSkill_Name_1", "無音の力"),
        ("PassiveSkill_Description_1", "テスト説明"),
        ("Empty_Value_1", ""),
        ("No_JP_Name_1", "ASCII only"),
    ]
    files: dict[str, bytes] = {
        "MessageMap.raw": build_map(message_map_pairs),
        "MessageMap-Menu.raw": build_map([("MenuLabel", "メニュー")]),
        "MessageMap-Refund.raw": build_map([("RefundLabel", "返金")]),
        "MessageMap-Rom.raw": build_map([("RomLabel", "タイトル画面")]),
        "ErrorMessage.raw": build_map([("エラー", "エラー説明")]),
        "CharacterVoiceMotionText-1.raw": raw_strings(["台詞新しい", "並び替え"]),
        "GpxTemplate-1.raw": raw_strings(["案内文"]),
        "EventRaidBot-1.raw": raw_strings(["ボット名"]),
        "BarrageData.raw": raw_strings(["内部名"]),
        "Boss.raw": raw_strings(["素材名"]),
        "CharacterParameter.raw": raw_strings(["設定台詞", "テスト説明"]),
    }
    # Fill up to the complete tar table count with inert D4AO raw files.
    filler = 589 - len(files)
    assert filler > 0
    for i in range(filler):
        files[f"Filler{i:04d}.raw"] = b"D4AO\x00\x00\x00\x00"
    for name, data in files.items():
        (root / name).write_bytes(data)


class CensusTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        make_fixture(self.root)
        self.stats, self.snapshot = mc.build_census(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_map_parser_and_scanner(self) -> None:
        pairs = mc.parse_map_pairs((self.root / "MessageMap.raw").read_bytes())
        self.assertEqual(len(pairs), 13)
        self.assertEqual(pairs[0], ("Music_Title_1", "星の歌"))
        self.assertEqual(pairs[11], ("Empty_Value_1", ""))
        scanned = set(mc.scan_flatbuffer_strings((self.root / "MessageMap.raw").read_bytes()))
        for label, value in pairs:
            self.assertIn(label, scanned)
            if value:
                self.assertIn(value, scanned)

    def test_rejects_bad_identifier_and_missing_files(self) -> None:
        bad = bytearray(build_map([("A_1", "値")]))
        bad[4:8] = b"XXXX"
        with self.assertRaises(mc.CensusError):
            mc.parse_map_pairs(bytes(bad))
        with tempfile.TemporaryDirectory() as empty:
            with self.assertRaises(mc.CensusError):
                mc.build_census(Path(empty))

    def test_global_and_category_counts(self) -> None:
        s = self.stats
        self.assertEqual(s["schema"], mc.SCHEMA)
        self.assertEqual(s["source"]["raw_files"], 589)
        self.assertEqual(s["global"]["global_unique_jp_strings"], 21)
        cats = s["categories"]
        self.assertEqual(cats["protected"]["unique_strings"], 3)
        self.assertEqual(cats["protected"]["unique_chars"], len("星の歌") + len("月の夢") + len("作詞者：作者名"))
        self.assertEqual(cats["pending_voice_actor_names"]["unique_strings"], 1)
        self.assertEqual(cats["pending_raid_bot_names"]["unique_strings"], 1)
        self.assertEqual(cats["aux_reading"]["unique_strings"], 1)
        self.assertEqual(cats["ui_system_help"]["unique_strings"], 7)
        self.assertEqual(cats["story_dialogue"]["unique_strings"], 3)
        self.assertEqual(cats["tweets_narrative"]["unique_strings"], 1)
        self.assertEqual(cats["content_metadata"]["unique_strings"], 2)
        self.assertEqual(cats["internal_non_display"]["unique_strings"], 2)
        self.assertEqual(s["translatable"]["unique_strings"], 7 + 3 + 1 + 2)
        self.assertEqual(
            sum(c["unique_strings"] for c in cats.values()),
            s["global"]["global_unique_jp_strings"],
        )

    def test_raw_only_rules_and_overlap(self) -> None:
        s = self.stats
        raw_only = s["raw_only_stats"]
        self.assertEqual(raw_only["story_dialogue"]["unique_strings"], 2)
        self.assertEqual(raw_only["ui_system_help"]["unique_strings"], 1)
        self.assertEqual(raw_only["pending_raid_bot_names"]["unique_strings"], 1)
        self.assertEqual(raw_only["internal_non_display"]["unique_strings"], 2)
        self.assertEqual(raw_only["story_dialogue"]["unique_chars"], len("台詞新しい") + len("設定台詞"))
        by_file = {entry["file"]: entry for entry in s["raw_files_with_jp"]}
        self.assertEqual(by_file["CharacterVoiceMotionText-1.raw"]["new_unique"], 1)
        self.assertEqual(by_file["CharacterVoiceMotionText-1.raw"]["jp_occurrences"], 2)
        self.assertEqual(by_file["CharacterParameter.raw"]["new_unique"], 1)
        self.assertEqual(by_file["MessageMap.raw"]["raw_only_category"], None)
        self.assertEqual(s["overlaps"].get("content_metadata+protected"), 1)

    def test_protected_collision_audit(self) -> None:
        p = self.stats["protected"]
        self.assertEqual(p["exact_collisions_raw"], 1)
        self.assertEqual(p["exact_collision_shape_pairs"], {"Music_Title_N->Card_SecondName_N": 1})
        self.assertEqual(p["exact_collisions_without_shape"], 0)
        self.assertEqual(p["substring_collisions_translatable"], 2)
        self.assertEqual(
            p["substring_collisions_by_category"],
            {"ui_system_help": 0, "story_dialogue": 1, "tweets_narrative": 1, "content_metadata": 0},
        )

    def test_markup_and_sanitized_output(self) -> None:
        s = self.stats
        self.assertEqual(s["markup"]["newline_strings"], 0)
        text = mc.serialize_json(s)
        for forbidden in ("星の歌", "並び替え", "台詞新しい", "設定台詞", "タイトル画面"):
            self.assertNotIn(forbidden, text)
        self.assertNotIn("Music_Title_1", text)

    def test_snapshot_contains_maps_and_raw_only(self) -> None:
        snap = self.snapshot
        self.assertEqual(snap["schema"], mc.SNAPSHOT_SCHEMA)
        self.assertEqual(snap["maps"]["MessageMap"][0], {"label": "Music_Title_1", "value": "星の歌"})
        self.assertEqual(snap["maps"]["ErrorMessage"][0], {"title": "エラー", "message": "エラー説明"})
        self.assertEqual(snap["raw_only_strings"]["CharacterVoiceMotionText-1.raw"], ["台詞新しい"])
        self.assertEqual(snap["raw_only_strings"]["CharacterParameter.raw"], ["設定台詞"])
        self.assertNotIn("テスト説明", snap["raw_only_strings"]["CharacterParameter.raw"])

    def test_snapshot_guard_and_cli(self) -> None:
        with self.assertRaises(mc.CensusError):
            mc._guard_snapshot_path(REPO_ROOT / "docs" / "forbidden_snapshot.json")
        self.assertEqual(
            mc._guard_snapshot_path(REPO_ROOT / "_local" / "census_test.json"),
            (REPO_ROOT / "_local" / "census_test.json").resolve(),
        )
        out_stats = self.root / "stats_out.json"
        out_snap = self.root / "snap_out.json"
        code = mc.main([
            "--extracted", str(self.root),
            "--out", str(out_stats),
            "--snapshot-out", str(out_snap),
        ])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out_stats.read_text(encoding="utf-8"))["schema"], mc.SCHEMA)
        self.assertIn("maps", json.loads(out_snap.read_text(encoding="utf-8")))

    def test_cli_error_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as empty:
            self.assertEqual(mc.main(["--extracted", empty, "--out", str(self.root / "x.json")]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
