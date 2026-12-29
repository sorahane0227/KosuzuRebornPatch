#!/usr/bin/env python3
"""Host tests for translation production workbench tools (stdlib only)."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "tools" / "translation-prod", ROOT / "tools" / "translation-pack",
              ROOT / "tools" / "census"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import audit_music_parts as mpa  # noqa: E402
import merge_translations as merge  # noqa: E402
import prepare_inventory as prep  # noqa: E402
import replace_terms as repl  # noqa: E402
import rules  # noqa: E402
import validate_result as vr  # noqa: E402
import strip_pinyin_ruby as strip  # noqa: E402
import reflow_bubble_newlines as bubble  # noqa: E402
import apply_additions as addl  # noqa: E402
import cleanup_master_punctuation as punct  # noqa: E402
import trim_dialogue_period as trim  # noqa: E402
import build_translation_pack as pack  # noqa: E402


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-16-le")).hexdigest()


def item(source: str, batch: str = "ui_001", labels=None) -> dict:
    return {"id": f"d:{sha(source)}", "source": source, "origins": ["MessageMap.value"],
            "template_labels": labels or []}


class RulesTests(unittest.TestCase):
    def test_valid_extra_tokens(self):
        rules.validate_extra_tokens(
            "<color=#fff>テスト</color> ?3秒 @0 {0} https://example.com/a\n$FreeSizeImage res,1,2",
            "<color=#fff>测试</color> ?3秒 @0 {0} https://example.com/a\n$FreeSizeImage res,1,2",
        )

    def test_named_brace_placeholders(self):
        rules.validate_extra_tokens("{yyyy}年{mm}月 {Target}", "{yyyy}年{mm}月 {Target}")
        pack_ = __import__("build_translation_pack")
        pack_.validate_display_pair("{yyyy}年{mm}月 {Target}", "生年 {yyyy}年{mm}月 目标{Target}", "named")
        for source, trans in [("{yyyy}", "{mm}"), ("{Target}", "{target}"),
                              ("{Target}", "{Target"), ("{1a}", "{1a}")]:
            with self.subTest(source=source):
                with self.assertRaises(pack_.PackBuildError):
                    pack_.validate_display_pair(source, trans, "named-bad")

    def test_changed_extra_tokens_raise(self):
        for source, trans in [
            ("?3秒", "?4秒"),
            ("@0さん", "@1先生"),
            ("https://example.com/a", "https://example.com/b"),
            ("$FreeSizeImage a,1\n文本", "文本\n$FreeSizeImage b,1"),
        ]:
            with self.subTest(source=source):
                with self.assertRaises(rules.ExtraTokenError):
                    rules.validate_extra_tokens(source, trans)


class ValidateResultTests(unittest.TestCase):
    def batch(self):
        return {"schema": "kosuzu.translation_batch.v1", "batch": "ui_001",
                "bucket": "ui_system_help", "item_count": 2,
                "items": [item("<b>テスト</b> {0}"), item("こんにちは")]}

    def test_valid_batch(self):
        b = self.batch()
        r = {"schema": "kosuzu.translation_batch_result.v1", "batch": "ui_001",
             "translations": {b["items"][0]["id"]: "<b>测试</b> {0}",
                              b["items"][1]["id"]: "你好"}}
        out = vr.validate(b, r, protected=["他の保護語"])
        self.assertEqual(out["errors"], [])
        self.assertEqual(out["done"], 2)
        self.assertEqual(out["total"], 2)

    def test_missing_unknown_and_bad_placeholder(self):
        b = self.batch()
        r = {"schema": "kosuzu.translation_batch_result.v1", "batch": "ui_001",
             "translations": {"d:unknown": "x", b["items"][0]["id"]: "<b>测试</b>"}}
        as_list = {"schema": "kosuzu.translation_batch_result.v1", "batch": "ui_001",
                   "translations": [{"id": k, "translation": v} for k, v in r["translations"].items()]}
        out = vr.validate(b, as_list, allow_partial=False)
        errs = [e["error"] for e in out["errors"]]
        self.assertTrue(any("unknown id" in e for e in errs))
        self.assertTrue(any("missing" in e for e in errs))
        self.assertTrue(any("placeholder" in e.lower() or "tag" in e.lower() for e in errs))
        partial = vr.validate(b, as_list, allow_partial=True)
        self.assertFalse(any("missing" in e["error"] for e in partial["errors"]))

    def test_protected_source_rejected_and_warning(self):
        b = self.batch()
        r = {"schema": "kosuzu.translation_batch_result.v1", "batch": "ui_001",
             "translations": {b["items"][0]["id"]: "<b>测试</b> {0}",
                              b["items"][1]["id"]: "こんにちは"}}
        out = vr.validate(b, r, protected=["こんにちは"])
        self.assertTrue(any(e["error"] == "source is protected and must not be translated"
                            for e in out["errors"]))
        # Extra tokens in an extra-token-bearing string are rejected.
        b2 = {"items": [item("テスト ?3 @0 https://example.com")]}
        r2 = {"schema": "kosuzu.translation_batch_result.v1", "batch": "ui_001",
              "translations": {b2["items"][0]["id"]: "测试 ?4 @0 https://example.com"}}
        out2 = vr.validate(b2, r2)
        self.assertTrue(out2["errors"])

    def test_empty_and_wrong_schema_rejected(self):
        b = self.batch()
        r = {"schema": "kosuzu.translation_batch_result.v1", "batch": "ui_001",
             "translations": {b["items"][0]["id"]: "", b["items"][1]["id"]: "你好"}}
        self.assertTrue(vr.validate(b, r)["errors"])


class InventoryTests(unittest.TestCase):
    def snapshot(self):
        return {
            "schema": "kosuzu.master_text_snapshot.v1",
            "maps": {
                "MessageMap": [
                    {"label": "Music_Title_1", "value": "テスト曲"},            # protected
                    {"label": "Card_Name_1", "value": "カード名"},               # content
                    {"label": "Card_FlavorText_1", "value": "物語だよ"},         # story
                    {"label": "Tweet_Title_1", "value": "つぶやき"},             # tweets
                    {"label": "Character_ActorName_1", "value": "声優名"},       # actor
                    {"label": "BookVoiceCategory_Name_1", "value": "ボイス"},    # ui
                    {"label": "Greeting_Msg_1", "value": "こんにちは {0}"},       # ui+template
                ],
                "MessageMap-Menu": [{"label": "Menu_1", "value": "設定"}],
                "MessageMap-Refund": [],
                "MessageMap-Rom": [],
                "ErrorMessage": [{"title": "エラー", "message": "失敗した {0}"}],
            },
            "raw_only_strings": {
                "EventRaidBot-1.raw": ["ボット名"],
                "BarrageData-1.raw": ["内部だんまく"],
                "GpxTemplate-1.raw": ["説明書"],
                "unused.raw": ["未知ファイル"],
            },
        }

    def test_inventory_categories_batches_and_protected(self):
        inv, cache, protected, labels = prep.build_inventory(self.snapshot())
        by_src = {it["source"]: it for it in inv["items"]}
        self.assertEqual(set(protected["terms"]), {"テスト曲"})
        self.assertEqual(by_src["テスト曲"]["bucket"], "protected")
        self.assertEqual(by_src["カード名"]["bucket"], "content_metadata")
        self.assertEqual(by_src["物語だよ"]["bucket"], "story_dialogue")
        self.assertEqual(by_src["つぶやき"]["bucket"], "tweets_narrative")
        self.assertEqual(by_src["声優名"]["bucket"], "pending_voice_actor_names")
        self.assertEqual(by_src["ボット名"]["bucket"], "pending_raid_bot_names")
        self.assertEqual(by_src["内部だんまく"]["bucket"], "internal_non_display")
        self.assertEqual(by_src["説明書"]["bucket"], "ui_system_help")
        self.assertEqual(by_src["未知ファイル"]["bucket"], "unclassified_raw")
        self.assertEqual(by_src["こんにちは {0}"]["template_labels"], ["Greeting_Msg_1"])
        self.assertIn("Greeting_Msg_1", labels[sha("こんにちは {0}")])
        # Labels without placeholders are attached too: callers concatenate or
        # format label values before the TMP display hook sees the result.
        self.assertEqual(by_src["カード名"]["template_labels"], ["Card_Name_1"])
        self.assertEqual(by_src["設定"]["template_labels"], ["Menu_1"])
        self.assertIn("Card_Name_1", labels[sha("カード名")])
        # Non-translatable buckets are absent from batches.
        b = prep._split_batches(inv)
        batch_ids = {it["source"] for batch in b for it in batch["items"]}
        self.assertNotIn("テスト曲", batch_ids)
        self.assertNotIn("内部だんまく", batch_ids)
        self.assertIn("こんにちは {0}", batch_ids)
        for source in batch_ids:
            self.assertEqual(cache[sha(source)], source)

    def test_yomi_label_does_not_hide_displayable_item_name(self):
        snap = self.snapshot()
        snap["maps"]["MessageMap"].extend([
            {"label": "SpotObjectItem_Name_1", "value": "かえで"},
            {"label": "SpotObjectItem_NameYomi_1", "value": "かえで"},
            {"label": "SpotObjectItem_NameYomi_2", "value": "よみだけ"},
        ])
        inv, _, _, labels = prep.build_inventory(snap)
        by_src = {it["source"]: it for it in inv["items"]}
        self.assertEqual(by_src["かえで"]["bucket"], "content_metadata")
        self.assertEqual(by_src["よみだけ"]["bucket"], "aux_reading")
        self.assertIn("SpotObjectItem_Name_1", labels[sha("かえで")])
        self.assertIn("かえで", {it["source"] for b in prep._split_batches(inv) for it in b["items"]})
        self.assertNotIn("よみだけ", {it["source"] for b in prep._split_batches(inv) for it in b["items"]})

    def test_existing_display_excluded_and_guard(self):
        snap = self.snapshot()
        existing = {"schema": "kosuzu.translations.v1", "language": "zh-Hans",
                    "source_language": "ja-JP", "entries": [
                        {"layer": "display", "source_sha256": sha("ボイス"),
                         "translation": "语音", "status": "approved"}]}
        inv, _, _, _ = prep.build_inventory(snap, existing)
        by_src = {it["source"]: it for it in inv["items"]}
        self.assertTrue(by_src["ボイス"]["existing"])
        batches = prep._split_batches(inv)
        self.assertNotIn("ボイス", {it["source"] for b in batches for it in b["items"]})
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with self.assertRaises(prep.InventoryError):
                prep.guard_repo_local(root / "outside.json", root)
            self.assertEqual(prep.guard_repo_local(root / "_local" / "x.json", root),
                             (root / "_local" / "x.json").resolve())


class MergeTests(unittest.TestCase):
    def setup_work(self, root: Path, source1="こんにちは {0}",
                   source2="こんにちは"):
        work = root / "work"
        (work / "results").mkdir(parents=True)
        inv, cache, protected, labels = prep.build_inventory(self.snap(source1, source2))
        (work / "inventory.json").write_text(json.dumps(inv, ensure_ascii=False))
        (work / "source_cache.json").write_text(json.dumps(cache, ensure_ascii=False))
        (work / "protected_terms.json").write_text(json.dumps(protected, ensure_ascii=False))
        base = {"schema": "kosuzu.translations.v1", "language": "zh-Hans",
                "source_language": "ja-JP", "entries": []}
        base_path = root / "base.json"
        base_path.write_text(json.dumps(base, ensure_ascii=False))
        return work, base_path, inv

    @staticmethod
    def snap(s1, s2):
        base = InventoryTests().snapshot()
        base["maps"]["MessageMap"].append({"label": "Greeting_Msg_1", "value": s1})
        base["maps"]["MessageMap"].append({"label": "Plain_Msg_1", "value": s2})
        return base

    def write_result(self, work: Path, name: str, values: dict):
        path = work / "results" / f"{name}.json"
        path.write_text(json.dumps({
            "schema": "kosuzu.translation_batch_result.v1", "batch": name,
            "translations": values}, ensure_ascii=False))

    def test_merge_display_template_and_report(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, base, inv = self.setup_work(root)
            self.write_result(work, "ui_001", {
                item("こんにちは {0}")["id"]: "你好 {0}",
                item("こんにちは")["id"]: "你好",
            })
            out = root / "out.json"
            rep = root / "report.json"
            report = merge.merge(work, work / "results", base, out, rep)
            self.assertEqual(report["new_display"], 2)
            self.assertEqual(report["new_template"], 2)
            doc = json.loads(out.read_text())
            displays = [e for e in doc["entries"] if e["layer"] == "display"]
            templates = [e for e in doc["entries"] if e["layer"] == "template"]
            self.assertEqual(len(displays), 2)
            self.assertEqual(sorted(templates, key=lambda e: e["label"]), [
                {"layer": "template", "label": "Greeting_Msg_1",
                 "translation": "你好 {0}", "status": "approved"},
                {"layer": "template", "label": "Plain_Msg_1",
                 "translation": "你好", "status": "approved"},
            ])
            self.assertTrue(all("source" not in e for e in doc["entries"]))

    def test_existing_display_labels_expand_to_templates(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, base, _ = self.setup_work(root)
            # Base already carries an approved, non-batch display entry.
            base.write_text(json.dumps({
                "schema": "kosuzu.translations.v1", "language": "zh-Hans",
                "source_language": "ja-JP", "entries": [
                    {"layer": "display", "source_sha256": sha("こんにちは"),
                     "translation": "你好", "status": "approved"}]}, ensure_ascii=False))
            self.write_result(work, "ui_001", {item("こんにちは {0}")["id"]: "你好 {0}"})
            out = root / "out.json"
            report = merge.merge(work, work / "results", base, out)
            self.assertEqual(report["processed_result_items"], 1)
            self.assertEqual(report["new_display"], 1)
            self.assertEqual(report["new_template"], 2)
            templates = {e["label"]: e["translation"] for e in json.loads(out.read_text())["entries"]
                         if e["layer"] == "template"}
            self.assertEqual(templates["Plain_Msg_1"], "你好")

    def test_merge_warning_parity_preserved_protected_kana(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, base, _ = self.setup_work(root, source2="テスト曲のボイス")
            self.write_result(work, "ui_001", {
                item("こんにちは {0}")["id"]: "你好 {0}",
                item("テスト曲のボイス")["id"]: "テスト曲的语音",
            })
            report = merge.merge(work, work / "results", base, root / "out1.json")
            self.assertEqual(report["warning_count"], 0)
            self.write_result(work, "ui_001", {
                item("こんにちは {0}")["id"]: "こんにちは {0}",
                item("テスト曲のボイス")["id"]: "测试曲的语音",
            })
            report = merge.merge(work, work / "results", base, root / "out2.json")
            by_id = {w["id"]: w["flags"] for w in report["warnings"]}
            self.assertEqual(by_id, {
                item("こんにちは {0}")["id"]: ["kana_remaining", "unchanged_jp_source"],
                item("テスト曲のボイス")["id"]: ["protected_substring_changed:1"],
            })

    def test_merge_rejects_bad_placeholder_conflict_unknown(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, base, _ = self.setup_work(root)
            self.write_result(work, "ui_001", {
                item("こんにちは {0}")["id"]: "你好",
                item("こんにちは")["id"]: "你好",
            })
            with self.assertRaises(merge.MergeError):
                merge.merge(work, work / "results", base, root / "out.json")
            self.write_result(work, "ui_001", {
                item("こんにちは {0}")["id"]: "你好 {0}",
                item("こんにちは")["id"]: "你好",
                item("unknown")["id"]: "未知",
            })
            with self.assertRaises(merge.MergeError):
                merge.merge(work, work / "results", base, root / "out.json")


class TermReplaceTests(unittest.TestCase):
    def inventory(self):
        return {"schema": "kosuzu.translation_inventory.v1", "items": [
            {"source_sha256": sha("矢印はクラブ所属"), "source": "矢印はクラブ所属",
             "template_labels": ["Club_Label", "Other_Club_Label"]},
            {"source_sha256": sha("サークル"), "source": "サークル",
             "template_labels": ["Circle_Label"]},
            {"source_sha256": sha("テスト"), "source": "テスト",
             "template_labels": ["Plain_Label"]},
        ]}

    def payload(self):
        return {"schema": "kosuzu.translations.v1", "language": "zh-Hans",
                "source_language": "ja-JP", "entries": [
                    {"layer": "display", "source_sha256": sha("矢印はクラブ所属"),
                     "translation": "箭头是社团所属", "status": "approved"},
                    {"layer": "template", "label": "Club_Label",
                     "translation": "箭头是社团所属", "status": "approved"},
                    {"layer": "template", "label": "Other_Club_Label",
                     "translation": "箭头是社团所属", "status": "approved"},
                    {"layer": "display", "source_sha256": sha("サークル"),
                     "translation": "同好会", "status": "approved"},
                    {"layer": "display", "source_sha256": sha("テスト"),
                     "translation": "测试", "status": "approved"},
                ]}

    def test_context_and_global_replacements(self):
        rules = repl.load_rules({"schema": repl.RULES_SCHEMA, "rules": [
            {"id": "club", "replace": "社团", "with": "俱乐部", "source_contains": ["クラブ所属"]},
            {"id": "circle", "replace": "同好会", "with": "社团"},
        ]})
        doc, report = repl.replace_terms(self.payload(), self.inventory(), rules)
        vals = [e["translation"] for e in doc["entries"]]
        self.assertEqual(vals, ["箭头是俱乐部所属", "箭头是俱乐部所属", "箭头是俱乐部所属", "社团", "测试"])
        self.assertEqual(report["entries_changed"], 4)
        self.assertEqual(report["changed_by_layer"], {"display": 2, "template": 2})
        self.assertEqual(report["rules"][0]["changed_entries"], 3)
        self.assertEqual(report["rules"][1]["changed_entries"], 1)

    def test_label_exact_limits_template_rule(self):
        rules = repl.load_rules({"schema": repl.RULES_SCHEMA, "rules": [
            {"id": "clear", "replace": "社团", "with": "同好圈",
             "label_exact": ["Club_Label"], "layers": ["template"]}]})
        doc, report = repl.replace_terms(self.payload(), self.inventory(), rules)
        vals = [e["translation"] for e in doc["entries"]]
        self.assertEqual(vals, ["箭头是社团所属", "箭头是同好圈所属", "箭头是社团所属", "同好会", "测试"])
        self.assertEqual(report["entries_changed"], 1)
        self.assertEqual(report["changed_by_layer"], {"display": 0, "template": 1})

    def test_context_mismatch_leaves_entry_and_bad_pair_rejected(self):
        rules = repl.load_rules({"schema": repl.RULES_SCHEMA, "rules": [
            {"id": "none", "replace": "测试", "with": "试验", "source_contains": ["存在しない"]}]})
        doc, report = repl.replace_terms(self.payload(), self.inventory(), rules)
        self.assertEqual(report["entries_changed"], 0)
        self.assertEqual(doc, self.payload())
        bad = repl.load_rules({"schema": repl.RULES_SCHEMA, "rules": [
            {"id": "brace", "replace": "测试", "with": "试验"}]})
        inv = self.inventory()
        inv["items"][2]["source"] = "テスト {0}"
        bad_payload = self.payload()
        bad_payload["entries"][3]["source_sha256"] = sha("テスト {0}")
        bad_payload["entries"][3]["translation"] = "测试 {0}"
        with self.assertRaises(repl.TermReplaceError):
            repl.replace_terms(bad_payload, inv, bad)


class MusicPartAuditTests(unittest.TestCase):
    def test_rules_and_prefix_only_translation(self):
        rules_cpp = mpa.load_cpp_rules()
        self.assertGreaterEqual(len(rules_cpp), 30)
        cases = [
            ("編曲者：作曲者名", "编曲：作曲者名"),
            ("原曲作曲者:作曲者名", "原曲作曲:作曲者名"),
            ("ギター・ミックス:担当者", "吉他混音:担当者"),
            ("Guitar：担当者", "吉他：担当者"),
            ("A.Guitar:B", "原声吉他:B"),
            ("All Instruments & Programming :X", "全部乐器与编程:X"),
        ]
        for source, expected in cases:
            with self.subTest(source=source):
                self.assertEqual(mpa.translate_music_part(source, rules_cpp), (expected, "matched"))
        for source, reason in [
            ("謎の担当者：名前", "unrecognized_prefix"),
            ("原曲 名前", "no_delimiter"),
            ("編曲者：", "unrecognized_prefix"),
            ("", "no_delimiter"),
        ]:
            with self.subTest(source=source):
                self.assertEqual(mpa.translate_music_part(source, rules_cpp), (None, reason))

    def test_duplicate_rule_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "rules.cpp"
            path.write_text('{u"X", u"甲"},\n{u"X", u"乙"},\n', encoding="utf-8")
            with self.assertRaises(mpa.MusicPartAuditError):
                mpa.load_cpp_rules(path)

    def test_audit_counts_and_local_guard(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            local = root / "_local"
            local.mkdir()
            inv = {
                "schema": "kosuzu.translation_inventory.v1",
                "items": [
                    {"id": "a", "source": "作詞者：名前", "source_sha256": "x",
                     "shapes": ["Music_PartN_N"], "rows": 2},
                    {"id": "b", "source": "謎：名前", "source_sha256": "y",
                     "shapes": ["Music_PartN_N"], "rows": 1},
                    {"id": "c", "source": "作詞者：名前", "source_sha256": "x",
                     "shapes": ["Music_Title_N"], "rows": 9},
                ],
            }
            inv_path = local / "inventory.json"
            inv_path.write_text(json.dumps(inv, ensure_ascii=False), encoding="utf-8")
            original_root = mpa.REPO_ROOT
            mpa.REPO_ROOT = root
            try:
                with self.assertRaises(mpa.MusicPartAuditError):
                    mpa.audit(inv_path, root / "outside.json")
                report = mpa.audit(inv_path, local / "drift.json", local / "summary.json")
            finally:
                mpa.REPO_ROOT = original_root
            self.assertEqual(report["unique_values"], 2)
            self.assertEqual(report["rows"], 3)
            self.assertEqual(report["matched_values"], 1)
            self.assertEqual(report["unmatched_values"], 1)
            self.assertEqual(report["unmatched_reasons"], {"unrecognized_prefix": 1})
            drift = json.loads((local / "drift.json").read_text(encoding="utf-8"))
            self.assertEqual(len(drift["items"]), 1)
            self.assertEqual(drift["items"][0]["source"], "謎：名前")
            # The summary never contains original strings.
            summary = (local / "summary.json").read_text(encoding="utf-8")
            self.assertNotIn("名前", summary)

    def test_bad_inventory_schema_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "inventory.json"
            path.write_text(json.dumps({"schema": "wrong", "items": []}), encoding="utf-8")
            with self.assertRaises(mpa.MusicPartAuditError):
                mpa.audit(path)


class PinyinRubyTests(unittest.TestCase):
    def test_strip_pinyin_ruby_keeps_plain_text_and_emphasis(self):
        self.assertEqual(
            pack.strip_pinyin_ruby("那无数<style=p2>wú shù</style>的幻想"),
            "那无数的幻想",
        )
        self.assertEqual(
            pack.strip_pinyin_ruby("丁礼田<style=p3>dīng lǐ tián</style> 舞<style=p1>wǔ</style>"),
            "丁礼田 舞",
        )
        emphasis = "好<style=p1>·</style>东<style=p1>·</style>西<style=p1>·</style>"
        self.assertEqual(pack.strip_pinyin_ruby(emphasis), emphasis)
        self.assertEqual(
            pack.strip_pinyin_ruby("<size=2em>「后户<style=p2>hòu hù</style>之国」</size>"),
            "<size=2em>「后户之国」</size>",
        )

    def test_display_pair_allows_dropped_ruby_and_rejects_pinyin(self):
        source = "<size=2em>「後戸<style=p2>うしろど</style>の国へ」</size>"
        pack.validate_display_pair(source, "<size=2em>「后户之国」</size>", "dropped")
        with self.assertRaises(pack.PackBuildError):
            pack.validate_display_pair(
                source, "<size=2em>「后户<style=p2>hòu hù</style>之国」</size>", "pinyin")
        with self.assertRaises(pack.PackBuildError):
            pack.validate_display_pair(source, "<size=3em>「后户之国」</size>", "size")

    def test_emphasis_style_still_allowed_in_display_pair(self):
        source = "ま<style=p1>・</style>と<style=p1>・</style>も<style=p1>・</style>"
        trans = "好<style=p1>·</style>东<style=p1>·</style>西<style=p1>·</style>"
        pack.validate_display_pair(source, trans, "emphasis")
        with self.assertRaises(pack.PackBuildError):
            pack.validate_template_syntax("名字<style=p1>míng zi</style>", "tmpl")

    def test_strip_document_schemas(self):
        payload = {"schema": "kosuzu.translations.v1", "entries": [
            {"layer": "display", "source_sha256": "0" * 64,
             "translation": "后户<style=p2>hòu hù</style>之国", "status": "approved"},
            {"layer": "template", "label": "Character_NameDispText_1",
             "translation": "好<style=p1>·</style>", "status": "approved"},
        ]}
        doc, scanned, changed = strip.strip_document(payload)
        self.assertEqual((scanned, changed), (2, 1))
        self.assertEqual(doc["entries"][0]["translation"], "后户之国")
        story = {"schema": "kosuzu.story_batch_result.v1", "batch": "x",
                 "translations": ["那<style=p2>nà</style>里", "你好"]}
        doc, scanned, changed = strip.strip_document(story)
        self.assertEqual((scanned, changed), (2, 1))
        self.assertEqual(doc["translations"][0], "那里")
        master = {"schema": "kosuzu.translation_batch_result.v1", "batch": "ruby_001",
                  "translations": {"d:a": "丁<style=p1>dīng</style>礼田"}}
        doc, scanned, changed = strip.strip_document(master)
        self.assertEqual((scanned, changed), (1, 1))
        self.assertEqual(doc["translations"]["d:a"], "丁礼田")



class BubbleReflowTests(unittest.TestCase):
    def test_join_bubble_lines_keeps_sentence_breaks_and_joins_mid_sentence(self):
        self.assertEqual(
            bubble.join_bubble_lines("已经过去100天了啊。\n看来异变还会继续下去呢。"),
            ("已经过去100天了啊。\n看来异变还会继续下去呢。", 0, 1),
        )
        self.assertEqual(
            bubble.join_bubble_lines("（已经过100天了呢。\n\u3000对前往地上这件事\n\u3000也完全习惯了）"),
            ("（已经过100天了呢。\n对前往地上这件事也完全习惯了）", 1, 1),
        )
        self.assertEqual(
            bubble.join_bubble_lines("盾牌？\u3000奖杯？\u3000\n用土捏的木雕熊之类？"),
            ("盾牌？奖杯？\n用土捏的木雕熊之类？", 0, 1),
        )
        self.assertEqual(
            bubble.join_bubble_lines("这个是，\n很重要的东西。"),
            ("这个是，很重要的东西。", 1, 0),
        )
        self.assertEqual(
            bubble.join_bubble_lines("他说：“走吧。”\n于是我们出发了。"),
            ("他说：“走吧。”\n于是我们出发了。", 0, 1),
        )
        self.assertEqual(
            bubble.join_bubble_lines("带<size=100%>标签。</size>\n下一句。"),
            ("带<size=100%>标签。</size>\n下一句。", 0, 1),
        )
        self.assertEqual(bubble.join_bubble_lines("单行<b>保留</b>"), ("单行<b>保留</b>", 0, 0))

    def test_normalize_bubble_punctuation_only_removes_redundant_fullstop(self):
        self.assertEqual(bubble.normalize_bubble_punctuation("等等……。真的吗……？"),
                         ("等等……真的吗……？", 1))
        self.assertEqual(bubble.normalize_bubble_punctuation("……。……。"), ("…………", 2))
        self.assertEqual(bubble.normalize_bubble_punctuation("好……"), ("好……", 0))

    def test_reflow_only_touches_bubble_origin_entries(self):
        src_b = "一行目\n二行目"
        src_ui = "注意一\n注意二"
        inv = {"schema": "kosuzu.translation_inventory.v1", "items": [
            {"id": "d:b", "source_sha256": sha(src_b), "source": src_b,
             "origins": ["raw:CharacterVoiceMotionText-2.raw"]},
            {"id": "d:u", "source_sha256": sha(src_ui), "source": src_ui,
             "origins": ["MessageMap.value"]},
            {"id": "d:p", "source_sha256": sha("一行目"),
             "source": "一行目", "origins": ["raw:CharacterParameter.raw"]},
            {"id": "d:k", "source_sha256": sha("一行目。\n二行目"),
             "source": "一行目。\n二行目", "origins": ["raw:CharacterVoiceMotionText-2.raw"]},
        ]}
        payload = {"schema": "kosuzu.translations.v1", "language": "zh-Hans", "entries": [
            {"layer": "display", "source_sha256": sha(src_b),
             "translation": "第一行\n第二行……。", "status": "approved"},
            {"layer": "display", "source_sha256": sha(src_ui),
             "translation": "注意一\n注意二……。", "status": "approved"},
            {"layer": "display", "source_sha256": sha("一行目"),
             "translation": "第一行……。", "status": "approved"},
            {"layer": "display", "source_sha256": sha("一行目。\n二行目"),
             "translation": "第一句。\n第二行……。", "status": "approved"},
        ]}
        out, report = bubble.reflow_payload(payload, inv)
        self.assertEqual(out["entries"][0]["translation"], "第一行第二行……")
        self.assertEqual(out["entries"][1]["translation"], "注意一\n注意二……。")
        self.assertEqual(out["entries"][2]["translation"], "第一行……")
        self.assertEqual(out["entries"][3]["translation"], "第一句。\n第二行……")
        self.assertEqual(report["changed_entries"], 3)
        self.assertEqual(report["line_breaks_removed"], 1)
        self.assertEqual(report["line_breaks_kept"], 1)
        self.assertEqual(report["ellipsis_fullstops_removed"], 3)
        self.assertEqual(report["remaining_translation_newlines"], 1)
        # Input document is not mutated.
        self.assertEqual(payload["entries"][0]["translation"], "第一行\n第二行……。")

    def test_bad_schema_rejected(self):
        with self.assertRaises(ValueError):
            bubble.reflow_payload({"schema": "wrong", "entries": []},
                                  {"schema": "kosuzu.translation_inventory.v1", "items": []})


class ApplyAdditionsTests(unittest.TestCase):
    def payload(self):
        return {"schema": "kosuzu.translations.v1", "language": "zh-Hans",
                "source_language": "ja-JP", "entries": [
                    {"layer": "display", "source_sha256": sha("既存"), "translation": "已有",
                     "status": "approved"}]}

    def doc(self):
        return {"schema": "kosuzu.translation_additions.v1", "additions": [
            {"source": "ぼんぼり", "translation": "灯笼",
             "template_labels": ["ClubObjectItem_Name_140100", "SpotObjectItem_Name_140100"]},
            {"source": "かまど", "translation": "灶台",
             "template_labels": ["SpotObjectItem_Name_9001200"]},
        ]}

    def test_additions_append_display_and_templates_idempotently(self):
        additions = addl.load_additions(self.doc())
        out, report = addl.apply_additions(self.payload(), additions)
        self.assertEqual(report["added_display"], 2)
        self.assertEqual(report["added_template"], 3)
        self.assertEqual(report["entries_before"], 1)
        self.assertEqual(report["entries_after"], 6)
        self.assertEqual(len(out["entries"]), 6)
        display = {e["source_sha256"]: e["translation"] for e in out["entries"] if e["layer"] == "display"}
        template = {e["label"]: e["translation"] for e in out["entries"] if e["layer"] == "template"}
        self.assertEqual(display[sha("ぼんぼり")], "灯笼")
        self.assertEqual(template["SpotObjectItem_Name_140100"], "灯笼")
        self.assertEqual(template["SpotObjectItem_Name_9001200"], "灶台")
        again, report2 = addl.apply_additions(out, additions)
        self.assertEqual(report2["added_display"], 0)
        self.assertEqual(report2["added_template"], 0)
        self.assertEqual(report2["skipped_display"], 2)
        self.assertEqual(report2["skipped_template"], 3)
        self.assertEqual(again, out)

    def test_conflict_and_invalid_addition_rejected(self):
        additions = addl.load_additions(self.doc())
        out, _ = addl.apply_additions(self.payload(), additions)
        same_sha_diff = {"schema": "kosuzu.translation_additions.v1", "additions": [
            {"source": "ぼんぼり", "translation": "雪洞", "template_labels": []}]}
        with self.assertRaises(addl.AdditionError):
            addl.apply_additions(out, addl.load_additions(same_sha_diff))
        same_label_diff = {"schema": "kosuzu.translation_additions.v1", "additions": [
            {"source": "別の語", "translation": "另一译", "template_labels": ["SpotObjectItem_Name_140100"]}]}
        with self.assertRaises(addl.AdditionError):
            addl.apply_additions(out, addl.load_additions(same_label_diff))
        bad_tag = {"schema": "kosuzu.translation_additions.v1", "additions": [
            {"source": "<b>テスト</b>", "translation": "<b>测试", "template_labels": []}]}
        with self.assertRaises(addl.AdditionError):
            addl.load_additions(bad_tag)
        dup = {"schema": "kosuzu.translation_additions.v1", "additions": [
            {"source": "ぼんぼり", "translation": "灯笼", "template_labels": []},
            {"source": "ぼんぼり", "translation": "灯笼", "template_labels": []}]}
        with self.assertRaises(addl.AdditionError):
            addl.load_additions(dup)


class MasterPunctuationCleanupTests(unittest.TestCase):
    def payload(self, values):
        return {
            "schema": "kosuzu.translations.v1", "language": "zh-Hans",
            "source_language": "ja-JP",
            "entries": [
                {"layer": "display", "source_sha256": sha(f"s{index}"),
                 "translation": value, "status": "approved"}
                for index, value in enumerate(values)
            ],
        }

    def test_quotes_ellipsis_spaces_and_edge_whitespace(self):
        protected = ["他の保護語"]
        values = [
            "「你好！」　他说……。\u3000",
            "\u3000『外层『里层』』　测试…。",
            "ねえねえ、知ってる？\u3000",
            "“前文。\u3000后文”\n……仍然。\u3000",
        ]
        out, report = punct.cleanup_payload(self.payload(values), protected)
        got = [e["translation"] for e in out["entries"]]
        self.assertEqual(got[0], "“你好！”他说……\u3000")
        self.assertEqual(got[1], "\u3000‘外层‘里层’’测试……")
        self.assertEqual(got[2], "ねえねえ、知ってる？\u3000")
        self.assertEqual(got[3], "“前文。后文”\n……仍然。\u3000")
        self.assertEqual(report["entries_scanned"], 4)
        self.assertEqual(report["entries_changed"], 3)
        self.assertEqual(report["ellipsis_fullstops_removed"], 2)
        self.assertEqual(report["corner_quotes_converted"], 6)
        self.assertEqual(report["punctuation_spaces_removed"], 3)
        # Idempotent and the input document is not mutated.
        again, again_report = punct.cleanup_payload(out, protected)
        self.assertEqual(again, out)
        self.assertEqual(again_report["entries_changed"], 0)
        self.assertEqual(out["entries"][0]["translation"],
                         "“你好！”他说……\u3000")
        self.assertEqual(values[0], "「你好！」　他说……。\u3000")

    def test_protected_terms_tags_placeholders_and_ascii_dots(self):
        protected = [
            "竹符「バンブースピアダンス」\u3000（X案）",
            "「ジオメトリッククリーチャー」（X案）",
            "紅楼\u3000～ Eastern Dream...",
        ]
        values = [
            "技能「竹符「バンブースピアダンス」\u3000（X案）」　发动……。",
            "卡牌「ジオメトリッククリーチャー」（X案）……。",
            "使用神乐通关「紅楼\u3000～ Eastern Dream...」",
            "<color=#fff>「标签内」</color>　{「占位」……。}测试…。",
            "保留<sprite name=\"「x」\">「正文」",
        ]
        out, report = punct.cleanup_payload(self.payload(values), protected)
        got = [e["translation"] for e in out["entries"]]
        self.assertEqual(got[0], "技能“竹符「バンブースピアダンス」\u3000（X案）”发动……")
        self.assertEqual(got[1], "卡牌「ジオメトリッククリーチャー」（X案）……")
        self.assertEqual(got[2], "使用神乐通关“紅楼\u3000～ Eastern Dream...”")
        self.assertEqual(got[3], "<color=#fff>“标签内”</color>　{「占位」……。}测试……")
        self.assertEqual(got[4], "保留<sprite name=\"「x」\">“正文”")
        self.assertEqual(report["entries_changed"], 5)

    def test_wrong_schema_and_bad_entries_rejected(self):
        with self.assertRaises(punct.PunctuationCleanupError):
            punct.cleanup_payload({"schema": "wrong", "entries": []}, [])
        with self.assertRaises(punct.PunctuationCleanupError):
            punct.cleanup_payload({"schema": "kosuzu.translations.v1",
                                   "entries": [{"layer": "display"}]}, [])

    def test_cli_check_mode_writes_report_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inp = root / "in.json"
            out = root / "out.json"
            prot = root / "protected.json"
            report = root / "report.json"
            inp.write_text(json.dumps(self.payload(["「测试」……。"])), encoding="utf-8")
            prot.write_text(json.dumps({"schema": "kosuzu.protected_terms.v1",
                                        "terms": ["保護"]}), encoding="utf-8")
            rc = punct.main(["--input", str(inp), "--protected", str(prot),
                             "--out", str(out), "--report", str(report), "--check"])
            self.assertEqual(rc, 1)
            self.assertFalse(out.exists())
            self.assertTrue(report.exists())
            rc = punct.main(["--input", str(inp), "--protected", str(prot),
                             "--out", str(out)])
            self.assertEqual(rc, 0)
            saved = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(saved["entries"][0]["translation"], "“测试”……")
            rc = punct.main(["--input", str(out), "--protected", str(prot),
                             "--out", str(root / "again.json"), "--check"])
            self.assertEqual(rc, 0)


class DialoguePeriodTrimTests(unittest.TestCase):
    def payload(self, values):
        entries = []
        for index, value in enumerate(values):
            if isinstance(value, tuple):
                layer, translation = value
            else:
                layer, translation = "display", value
            if layer == "template":
                entries.append({"layer": "template", "label": f"Label_{index}",
                                "translation": translation, "status": "approved"})
            else:
                entries.append({"layer": "display", "source_sha256": sha(f"s{index}"),
                                "translation": translation, "status": "approved"})
        return {"schema": "kosuzu.translations.v1", "language": "zh-Hans",
                "source_language": "ja-JP", "entries": entries}

    def test_trailing_period_index_rules(self):
        self.assertEqual(trim.trailing_period_index("第一句。第二句。"), 7)
        self.assertEqual(trim.trailing_period_index("保留“好吗。”"), -1)
        self.assertEqual(trim.trailing_period_index("保留！"), -1)
        self.assertEqual(trim.trailing_period_index("保留……"), -1)
        self.assertEqual(trim.trailing_period_index("保留.<size=100%>尾。</size>"),
                         "保留.<size=100%>尾。</size>".index("。"))
        self.assertEqual(trim.trailing_period_index("你好。\u3000 "), 2)
        self.assertEqual(trim.trailing_period_index("尾。</color>\n"), -1)
        self.assertEqual(trim.trailing_period_index("甲。\n乙。"), 4)

    def test_trim_payload_only_selected_display_entries(self):
        selected = {sha(f"s{i}") for i in range(8)}
        protected = ("ありあ。",)
        values = [
            "第一句。第二句。",
            "“这样啊。”",
            "……好！",
            "保留<size=100%>标签。</size>",
            "中间<b>粗。</b>\u3000",
            "你好，ありあ。",
            ("template", "模板。"),
            "没有句号",
        ]
        payload = self.payload(values)
        out, report = trim.trim_payload(payload, selected, protected)
        got = [entry["translation"] for entry in out["entries"]]
        self.assertEqual(got[0], "第一句。第二句")
        self.assertEqual(got[1], "“这样啊。”")
        self.assertEqual(got[2], "……好！")
        self.assertEqual(got[3], "保留<size=100%>标签</size>")
        self.assertEqual(got[4], "中间<b>粗</b>\u3000")
        self.assertEqual(got[5], "你好，ありあ。")
        self.assertEqual(got[6], "模板。")
        self.assertEqual(got[7], "没有句号")
        self.assertEqual(report["entries_scanned"], 8)
        self.assertEqual(report["selected_matched"], 7)
        self.assertEqual(report["entries_changed"], 3)
        self.assertEqual(report["periods_trimmed"], 3)
        self.assertEqual(report["selected_without_trailing_period"], 3)
        self.assertEqual(report["skipped_protected_terms"], 1)
        self.assertEqual(report["selected_missing_in_payload"], 1)
        # Input document is not mutated; a second pass changes nothing.
        self.assertEqual(payload["entries"][0]["translation"], "第一句。第二句。")
        again, again_report = trim.trim_payload(out, selected, protected)
        self.assertEqual(again, out)
        self.assertEqual(again_report["entries_changed"], 0)

    def test_selection_and_cli_check_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources = ["气泡一。", "气泡二。", "旁白。", "别的。", "地标。"]
            entries = [
                {"layer": "display", "source_sha256": sha(source),
                 "translation": source, "status": "approved"}
                for source in sources
            ]
            payload = {"schema": "kosuzu.translations.v1", "entries": entries}
            prod = {
                "schema": "kosuzu.translation_inventory.v1",
                "items": [
                    {"id": "d:" + sha("气泡一。"),
                     "origins": ["raw:CharacterVoiceMotionText-2.raw"]},
                    {"id": "d:" + sha("气泡二。"),
                     "origins": ["raw:CharacterVoiceMotionText-1.raw", "MessageMap.value"]},
                    {"id": "d:" + sha("旁白。"), "origins": ["raw:CharacterVoiceMotionText-3.raw"]},
                    {"id": "d:" + sha("别的。"), "origins": ["raw:CharacterParameter.raw"]},
                ],
            }
            spot = {
                "schema": "kosuzu.spot_inventory.v1",
                "items": [{"id": "d:" + sha("地标。"), "origins": ["spot"]}],
            }
            inp = root / "in.json"
            out = root / "out.json"
            prod_path = root / "prod.json"
            spot_path = root / "spot.json"
            prot_path = root / "protected.json"
            report_path = root / "report.json"
            inp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            prod_path.write_text(json.dumps(prod, ensure_ascii=False), encoding="utf-8")
            spot_path.write_text(json.dumps(spot, ensure_ascii=False), encoding="utf-8")
            prot_path.write_text(json.dumps(
                {"schema": "kosuzu.protected_terms.v1", "terms": ["保護。"]},
                ensure_ascii=False), encoding="utf-8")
            selected, counts = trim.load_selected_shas(prod_path, spot_path)
            self.assertEqual(counts["prod_bubble_entries"], 3)
            self.assertEqual(counts["spot_entries"], 1)
            self.assertEqual(counts["selected_unique"], 4)
            self.assertEqual(len(selected), 4)
            args = ["--input", str(inp), "--prod-inventory", str(prod_path),
                    "--spot-inventory", str(spot_path), "--protected", str(prot_path),
                    "--out", str(out), "--report", str(report_path)]
            self.assertEqual(trim.main(args + ["--check"]), 1)
            self.assertFalse(out.exists())
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["entries_changed"], 4)
            self.assertTrue(report["check_only"])
            self.assertEqual(trim.main(args), 0)
            saved = json.loads(out.read_text(encoding="utf-8"))
            got = [entry["translation"] for entry in saved["entries"]]
            self.assertEqual(got, ["气泡一", "气泡二", "旁白。", "别的", "地标"])
            check_args = list(args)
            check_args[check_args.index("--input") + 1] = str(out)
            check_args[check_args.index("--out") + 1] = str(root / "again.json")
            self.assertEqual(trim.main(check_args + ["--check"]), 0)
            self.assertFalse((root / "again.json").exists())
            # Same output is written with one-space indent and a trailing newline.
            raw = out.read_text(encoding="utf-8")
            self.assertTrue(raw.endswith("\n"))
            self.assertIn('\n "schema":', raw)


class PackEntryLimitTests(unittest.TestCase):
    def test_pack_accepts_more_than_one_hundred_thousand_entries(self):
        self.assertEqual(pack.MAX_ENTRIES, 500000)
        count = 100005
        entries = []
        cache = {}
        for i in range(count):
            source = f"原文{i}"
            digest = hashlib.sha256(source.encode("utf-16-le")).hexdigest()
            entries.append({"layer": "display", "source_sha256": digest,
                            "translation": "译文", "status": "approved"})
            cache[digest] = source
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trans = root / "zh_Hans.json"
            cache_path = root / "cache.json"
            out = root / "pack.bin"
            trans.write_text(json.dumps({
                "schema": "kosuzu.translations.v1", "language": "zh-Hans",
                "source_language": "ja-JP", "entries": entries,
            }, ensure_ascii=False), encoding="utf-8")
            cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            result = pack.build_pack(str(trans), str(cache_path), None, str(out))
            self.assertEqual(result["display"], count)
            self.assertTrue(out.exists())


class TerminologyAuditTests(unittest.TestCase):
    def test_flags_deprecated_terms_but_allows_proper_names(self):
        import audit_terminology as term
        doc = {"schema": "kosuzu.translations.v1", "entries": [
            {"layer": "display", "source_sha256": "a", "translation": "欢迎来到同好圈"},
            {"layer": "display", "source_sha256": "b", "translation": "秘封俱乐部初代会长"},
            {"layer": "display", "source_sha256": "c", "translation": "前往地标，游览幻想箱庭"},
            {"layer": "template", "label": "Bad", "translation": "俱乐部景点箱庭"},
            {"layer": "display", "source_sha256": "d", "translation": "我也要成为女主角"},
        ]}
        r = term.audit_document(doc)
        self.assertEqual(r["counts"], {
            "legacy_club": 1, "legacy_spot": 1, "bare_hakoniwa": 1, "narrative_heroine": 1,
        })
        self.assertEqual(r["error_count"], 3)
        self.assertEqual(r["warning_count"], 1)
        self.assertFalse(r["ok"])
        self.assertEqual({i["label"] for i in r["issues"] if i["layer"] == "template"}, {"Bad"})
        clean = term.audit_document({"schema": "kosuzu.translations.v1", "entries": [
            {"layer": "display", "source_sha256": "e", "translation": "幻想箱庭与同好圈"},
        ]})
        self.assertTrue(clean["ok"])
        self.assertEqual(clean["warning_count"], 0)

if __name__ == "__main__":
    unittest.main(verbosity=2)
