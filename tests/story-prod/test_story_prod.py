#!/usr/bin/env python3
"""Unit tests for story-script extraction, validation, audit and merge tools."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS = REPO_ROOT / "tools" / "story-prod"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
import audit_story_results as audit  # noqa: E402
import extract_story as extract  # noqa: E402
import merge_story as merge  # noqa: E402
import normalize_style_punctuation as style_punct  # noqa: E402
import prepare_style_workbench as style_wb  # noqa: E402
import story_result_lib as lib  # noqa: E402


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


SCRIPT = """\
main_001,2,50
TALK,アリス,1,,
<size=2em>「こんにちは」</size>
main_001_1
TALK_SD,-1,0,CH00101,1,face_01,NONE,0,2,
テストだよ
二行目
main_001_2
SET_CARD_TEXT,1,1,
カードの文

次の行
main_001_3
WAIT_SEC,1,
色味調整
INFO_BOARD,1,
案内文
main_001_4
SET_TALK_POPUP,-1,0,CH00201,0,0,200,1,
ポップ
main_001_5
CHOICE_MESSAGE,1,
選択肢
main_001_6
"""


class ParseScriptTests(unittest.TestCase):
    def test_parses_only_dialogue_blocks(self):
        rows = list(extract.parse_script(SCRIPT))
        lines = [v for k, v, _ in rows if k == "line"]
        speakers = [v for k, v, _ in rows if k == "speaker"]
        self.assertEqual(speakers, ["アリス"])
        self.assertEqual(lines, [
            "<size=2em>「こんにちは」</size>",
            "テストだよ", "二行目", "カードの文", "次の行",
            "案内文", "ポップ", "選択肢",
        ])
        self.assertNotIn("色味調整", lines)

    def test_marker_and_count_variants(self):
        text = "H,1\nTALK,A,0,\nmark_1\nINFO_BOARD,1,\n\n本文\ninfo_1\n"
        rows = list(extract.parse_script(text))
        self.assertEqual([v for k, v, _ in rows if k == "line"], ["本文"])
        self.assertEqual([v for k, v, _ in rows if k == "speaker"], ["A"])

    def test_guard_rejects_repo_path_outside_local(self):
        with self.assertRaises(extract.ExtractError):
            extract.guard_work_dir(REPO_ROOT / "not_local_dir")
        extract.guard_work_dir(REPO_ROOT / "_local" / "x")
        extract.guard_work_dir(Path(tempfile.gettempdir()) / "kosuzu_story_test")


class ExtractTests(unittest.TestCase):
    def test_extract_dedupes_existing_and_batches(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            scripts = root / "scripts"
            (scripts / "sub").mkdir(parents=True)
            (scripts / "sub" / "evmain_001.bytes").write_bytes(b"\xef\xbb\xbf" + SCRIPT.replace("\n", "\r\n").encode("utf-8"))
            test_script = SCRIPT.replace("こんにちは", "てすと")
            (scripts / "sub" / "evtest_001.bytes").write_text(test_script, encoding="utf-8")
            (scripts / "sub" / "evmain_999_001.bytes").write_text(test_script, encoding="utf-8")

            existing_source = "テストだよ"
            existing_sha = lib.sha256_u16(existing_source)
            base_translations = root / "base.json"
            write_json(base_translations, {
                "schema": "kosuzu.translations.v1",
                "language": "zh-Hans",
                "source_language": "ja-JP",
                "entries": [{"layer": "display", "source_sha256": existing_sha,
                             "translation": "测试哦", "status": "approved"}],
            })
            base_cache = root / "cache.json"
            write_json(base_cache, {existing_sha: existing_source})
            protected = root / "protected.json"
            write_json(protected, {"schema": "kosuzu.protected_terms.v1", "terms": []})
            work = root / "work"
            stats = extract.extract(scripts, work, base_translations, base_cache, protected, batch_size=2)

            self.assertEqual(stats["scripts_scanned"], 1)
            self.assertEqual(stats["scripts_skipped_test"], 2)
            self.assertEqual(stats["line_unique_jp"], 8)
            self.assertEqual(stats["line_existing"], 1)
            self.assertEqual(stats["line_pending_unique"], 7)
            self.assertEqual(stats["speaker_pending_unique"], 1)
            self.assertEqual(stats["batches_lines"], 4)
            self.assertEqual(stats["batches_speakers"], 1)
            cache = json.loads((work / "source_cache.json").read_text(encoding="utf-8"))
            self.assertEqual(cache[existing_sha], existing_source)
            self.assertIn(lib.sha256_u16("案内文"), cache)
            names = sorted(p.name for p in (work / "batches").glob("*.json"))
            self.assertEqual(names, [
                "storyline_001.json", "storyline_002.json", "storyline_003.json",
                "storyline_004.json", "storyspeaker_001.json",
            ])
            inv = json.loads((work / "inventory.json").read_text(encoding="utf-8"))
            self.assertEqual(len(inv["items"]), 8)


class ValidateResultTests(unittest.TestCase):
    def _batch(self, *sources):
        return {"items": [{"id": "d:" + lib.sha256_u16(s), "source": s} for s in sources]}

    def test_valid_and_array_length(self):
        batch = self._batch("こんにちは", "<size=2em>あ</size>")
        result = {"translations": ["你好", "<size=2em>啊</size>"]}
        report = lib.validate_story_result(batch, result, [])
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["done"], 2)
        short = lib.validate_story_result(batch, {"translations": ["你好"]}, [])
        self.assertTrue(any("expected 2" in e["error"] for e in short["errors"]))

    def test_tag_newline_and_empty_errors(self):
        batch = self._batch("<size=2em>あ</size>", "あ", "い")
        result = {"translations": ["<size=3em>啊</size>", "啊\n", "   "]}
        report = lib.validate_story_result(batch, result, [])
        self.assertEqual(len(report["errors"]), 3)
        self.assertEqual(report["done"], 0)

    def test_pinyin_ruby_dropped_but_not_allowed(self):
        source = "<size=2em>「後戸<style=p2>うしろど</style>の国へ」</size>"
        batch = self._batch(source)
        report = lib.validate_story_result(batch, {"translations": ["<size=2em>「后户之国」</size>"]}, [])
        self.assertEqual(report["errors"], [])
        bad = lib.validate_story_result(
            batch, {"translations": ["<size=2em>「后户<style=p2>hòu hù</style>之国」</size>"]}, [])
        self.assertTrue(any("pinyin" in e["error"] for e in bad["errors"]))

    def test_warnings_and_protected(self):
        batch = self._batch("\u3000あ", "あ", "保護語")
        result = {"translations": ["啊", "あ", "保护词"]}
        report = lib.validate_story_result(batch, result, ["保護語"])
        kinds = [w["warning"] for w in report["warnings"]]
        self.assertIn("edge_whitespace_changed", kinds)
        self.assertIn("unchanged_jp_source", kinds)
        self.assertTrue(any(e["error"] == "source is protected and must not be translated"
                            for e in report["errors"]))

    def test_protected_substring_preserved_suppresses_kana_warning(self):
        batch = self._batch("曲名あ")
        result = {"translations": ["曲名あ"]}
        report = lib.validate_story_result(batch, result, ["あ"])
        kinds = [w["warning"] for w in report["warnings"]]
        self.assertIn("unchanged_jp_source", kinds)
        self.assertNotIn("kana_remaining", kinds)


def _make_workbench(root: Path, items: list[tuple[str, str]]):
    work = root / "work"
    (work / "batches").mkdir(parents=True)
    (work / "results").mkdir()
    inv_items = []
    cache = {}
    for index, (batch_name, source) in enumerate(items):
        sha = lib.sha256_u16(source)
        inv_items.append({"id": "d:" + sha, "source": source, "bucket": "story_script_line"})
        cache[sha] = source
        batch_path = work / "batches" / f"{batch_name}.json"
        batch = json.loads(batch_path.read_text(encoding="utf-8")) if batch_path.exists() else {
            "schema": "kosuzu.translation_batch.v1", "batch": batch_name, "items": []
        }
        batch["items"].append({"id": "d:" + sha, "source": source})
        write_json(batch_path, batch)
    write_json(work / "inventory.json", {"schema": "kosuzu.story_inventory.v1", "items": inv_items})
    write_json(work / "source_cache.json", cache)
    write_json(work / "protected_terms.json", {"schema": "kosuzu.protected_terms.v1", "terms": []})
    base = root / "base.json"
    write_json(base, {"schema": "kosuzu.translations.v1", "language": "zh-Hans",
                      "source_language": "ja-JP", "entries": []})
    return work, base


class MergeAndAuditTests(unittest.TestCase):
    def test_partial_then_complete_merge(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, base = _make_workbench(root, [
                ("storyline_001", "こんにちは"), ("storyline_001", "さようなら"),
                ("storyline_002", "ありがとう"),
            ])
            write_json(work / "results" / "storyline_001.json", {
                "schema": lib.RESULT_SCHEMA, "batch": "storyline_001",
                "translations": ["你好", "再见"],
            })
            report, rc = audit.audit(work, allow_incomplete=True)
            self.assertEqual(rc, 0)
            self.assertEqual((report["batches_done"], report["items_done"]), (1, 2))

            with self.assertRaises(merge.StoryMergeError):
                merge.merge_story(work, work / "results", base, root / "out.json")
            out_partial = root / "partial.json"
            rep = merge.merge_story(work, work / "results", base, out_partial, allow_partial=True)
            self.assertEqual(rep["new_display_entries"], 2)
            self.assertEqual(rep["items_remaining"], 1)

            write_json(work / "results" / "storyline_002.json", {
                "schema": lib.RESULT_SCHEMA, "batch": "storyline_002",
                "translations": ["谢谢"],
            })
            out = root / "out.json"
            report_path = root / "report.json"
            rep = merge.merge_story(work, work / "results", base, out, report_path)
            self.assertEqual((rep["batches_done"], rep["items_remaining"], rep["new_display_entries"]), (2, 0, 3))
            doc = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(len(doc["entries"]), 3)
            self.assertEqual(report_path.exists(), True)
            raw_report = report_path.read_text(encoding="utf-8")
            self.assertNotIn("こんにちは", raw_report)
            self.assertNotIn("你好", raw_report)
            report, rc = audit.audit(work)
            self.assertEqual((rc, report["error_count"], report["batches_done"]), (0, 0, 2))

    def test_merge_rejects_invalid_result(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, base = _make_workbench(root, [("storyline_001", "<size=2em>あ</size>")])
            write_json(work / "results" / "storyline_001.json", {
                "schema": lib.RESULT_SCHEMA, "batch": "storyline_001",
                "translations": ["<size=3em>啊</size>"],
            })
            with self.assertRaises(merge.StoryMergeError):
                merge.merge_story(work, work / "results", base, root / "out.json")
            self.assertFalse((root / "out.json").exists())

    def test_merge_rejects_unknown_id_and_protected_source(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, base = _make_workbench(root, [("storyline_001", "保護語")])
            write_json(work / "protected_terms.json",
                       {"schema": "kosuzu.protected_terms.v1", "terms": ["保護語"]})
            write_json(work / "results" / "storyline_001.json", {
                "schema": lib.RESULT_SCHEMA, "batch": "storyline_001", "translations": ["保护语"],
            })
            with self.assertRaises(merge.StoryMergeError):
                merge.merge_story(work, work / "results", base, root / "out.json")


class StyleWorkbenchTests(unittest.TestCase):
    def test_style_workbench_adds_current_and_requires_force(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, _base = _make_workbench(root, [("storyline_001", "こんにちは"), ("storyline_001", "ありがとう")])
            write_json(work / "results" / "storyline_001.json", {
                "schema": lib.RESULT_SCHEMA, "batch": "storyline_001",
                "translations": ["你好", "谢谢"],
            })
            out = root / "style"
            rep = style_wb.prepare(work, out)
            self.assertEqual((rep["batches"], rep["items"]), (1, 2))
            batch = json.loads((out / "batches" / "storyline_001.json").read_text(encoding="utf-8"))
            self.assertEqual(batch["mode"], "story_style_pass")
            self.assertEqual([i["current"] for i in batch["items"]], ["你好", "谢谢"])
            self.assertEqual([i["source"] for i in batch["items"]], ["こんにちは", "ありがとう"])
            with self.assertRaises(style_wb.StyleWorkbenchError):
                style_wb.prepare(work, out)
            self.assertTrue(style_wb.prepare(work, out, force=True)["items"] == 2)

    def test_forbid_style_tags_in_validator_and_merge(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, base = _make_workbench(root, [("storyline_001", "好<style=p1>・</style>东西")])
            result = {"schema": lib.RESULT_SCHEMA, "batch": "storyline_001",
                      "translations": ["好<style=p1>·</style>东西"]}
            self.assertEqual(lib.validate_story_result(
                json.loads((work / "batches" / "storyline_001.json").read_text(encoding="utf-8")),
                result, [], forbid_style_tags=True)["errors"][0]["error"],
                "style tags are not allowed in story style-pass output")
            write_json(work / "results" / "storyline_001.json", result)
            with self.assertRaises(merge.StoryMergeError):
                merge.merge_story(work, work / "results", base, root / "out.json", forbid_style_tags=True)
            audit_rep, audit_rc = audit.audit(work, forbid_style_tags=True)
            self.assertEqual(audit_rc, 1)
            self.assertEqual(audit_rep["error_count"], 1)
            write_json(work / "results" / "storyline_001.json", {
                "schema": lib.RESULT_SCHEMA, "batch": "storyline_001", "translations": ["好·东西"],
            })
            rep = merge.merge_story(work, work / "results", base, root / "out.json", forbid_style_tags=True)
            self.assertEqual(rep["new_display_entries"], 1)


class StylePunctuationTests(unittest.TestCase):
    def test_normalizes_only_ellipsis_fullstop_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            results = root / "results"
            write_json(results / "storyline_001.json", {
                "schema": lib.RESULT_SCHEMA, "batch": "storyline_001",
                "translations": [
                    "真的吗……。", "等等…………。", "正常……？", "……已经……。",
                    "“真的吗？\u3000好啊！”", "<size=2em>“坏掉了啦。\u3000</size>",
                    "<size=2em>\u3000就算是我，</size>", "结尾。\u3000", "\u3000开头。\u3000",
                ],
            })
            write_json(results / "storyline_002.json", {
                "schema": lib.RESULT_SCHEMA, "batch": "storyline_002",
                "translations": ["没有变化。"],
            })
            rep = style_punct.normalize_results_dir(root)
            self.assertEqual(rep["files_scanned"], 2)
            self.assertEqual(rep["files_changed"], 1)
            self.assertEqual(rep["items_changed"], 5)
            self.assertEqual(rep["ellipsis_fullstops_removed"], 3)
            self.assertEqual(rep["punctuation_spaces_removed"], 2)
            self.assertEqual(rep["changed_batches"], ["storyline_001"])
            first = json.loads((results / "storyline_001.json").read_text(encoding="utf-8"))
            self.assertEqual(first["translations"], [
                "真的吗……", "等等…………", "正常……？", "……已经……",
                "“真的吗？好啊！”", "<size=2em>“坏掉了啦。</size>",
                "<size=2em>\u3000就算是我，</size>", "结尾。\u3000", "\u3000开头。\u3000",
            ])
            self.assertEqual(first["batch"], "storyline_001")
            second = json.loads((results / "storyline_002.json").read_text(encoding="utf-8"))
            self.assertEqual(second["translations"], ["没有变化。"])
            again = style_punct.normalize_results_dir(root)
            self.assertEqual((again["files_changed"], again["items_changed"]), (0, 0))

    def test_rejects_wrong_schema(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_json(root / "results" / "bad.json", {"schema": "other", "translations": []})
            with self.assertRaises(style_punct.StylePunctuationError):
                style_punct.normalize_results_dir(root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
