#!/usr/bin/env python3
"""Merge completed story translation batches into the shippable JSON payload.

Story result files use the compact aligned-array schema
`kosuzu.story_batch_result.v1` and live under the local work directory
`results/<batch>.json`.  Merged entries are ordinary display entries keyed by
the SHA-256 of the UTF-16LE source text; Japanese sources never enter the
output.

Usage:
  python3 -I tools/story-prod/merge_story.py \
      --work-dir _local/stage4/story_prod \
      --base payload/translations/zh_Hans.json \
      --out _local/stage4/story_prod/merged.json \
      --report _local/stage4/story_prod/merge_report.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _path in (str(HERE), str(HERE.parent / "translation-prod"), str(HERE.parent / "translation-pack")):
    if _path not in sys.path:
        sys.path.insert(0, _path)
import build_translation_pack as pack  # noqa: E402
import story_result_lib as lib  # noqa: E402

INVENTORY_SCHEMA = "kosuzu.story_inventory.v1"
TRANSLATIONS_SCHEMA = "kosuzu.translations.v1"
BATCH_SCHEMA = "kosuzu.translation_batch.v1"
REPORT_SCHEMA = "kosuzu.story_merge_report.v1"


class StoryMergeError(ValueError):
    pass


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_base(path: Path) -> dict:
    doc = _load_json(path)
    if not isinstance(doc, dict) or doc.get("schema") != TRANSLATIONS_SCHEMA:
        raise StoryMergeError(f"base translations schema must be {TRANSLATIONS_SCHEMA}")
    if doc.get("language") != "zh-Hans" or doc.get("source_language") != "ja-JP":
        raise StoryMergeError("base translations language must be zh-Hans / ja-JP")
    if not isinstance(doc.get("entries"), list):
        raise StoryMergeError("base translations entries must be an array")
    return doc


def _load_batches(work_dir: Path) -> list[dict]:
    batch_dir = work_dir / "batches"
    paths = sorted(batch_dir.glob("*.json"))
    if not paths:
        raise StoryMergeError("no batch files found")
    out = []
    for path in paths:
        batch = _load_json(path)
        if not isinstance(batch, dict) or batch.get("schema") != BATCH_SCHEMA:
            raise StoryMergeError(f"{path.name}: wrong batch schema")
        if not isinstance(batch.get("items"), list) or not isinstance(batch.get("batch"), str):
            raise StoryMergeError(f"{path.name}: malformed batch")
        out.append(batch)
    return out


def _base_display_entries(base: dict) -> tuple[list[dict], dict[str, str]]:
    entries = list(base["entries"])
    display: dict[str, str] = {}
    for entry in entries:
        if entry.get("layer") == "display":
            sha = entry.get("source_sha256")
            if not isinstance(sha, str) or sha in display:
                raise StoryMergeError("base contains malformed or duplicate display entry")
            display[sha] = entry.get("translation", "")
    return entries, display


def _summarize_warnings(warnings: list[dict]) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for w in warnings:
        name = str(w.get("warning", "unknown"))
        counts[name.split(":", 1)[0]] += 1
    return dict(sorted(counts.items()))


def merge_story(work_dir: Path, results_dir: Path, base_path: Path,
                out_path: Path, report_path: Path | None = None,
                allow_partial: bool = False, forbid_style_tags: bool = False) -> dict:
    inventory = _load_json(work_dir / "inventory.json")
    if not isinstance(inventory, dict) or inventory.get("schema") != INVENTORY_SCHEMA:
        raise StoryMergeError(f"inventory schema must be {INVENTORY_SCHEMA}")
    source_cache = _load_json(work_dir / "source_cache.json")
    if not isinstance(source_cache, dict):
        raise StoryMergeError("source_cache.json must be an object")
    protected_path = work_dir / "protected_terms.json"
    protected = pack.load_protected(str(protected_path)) if protected_path.exists() else []
    protected_set = set(protected)
    base = load_base(base_path)
    entries, base_display = _base_display_entries(base)

    inventory_items = inventory.get("items", [])
    if not isinstance(inventory_items, list):
        raise StoryMergeError("inventory items must be an array")
    inv_by_id: dict[str, dict] = {}
    for item in inventory_items:
        item_id = item.get("id")
        if not isinstance(item_id, str) or item_id in inv_by_id:
            raise StoryMergeError("inventory contains malformed or duplicate item id")
        inv_by_id[item_id] = item

    batches = _load_batches(work_dir)
    batch_ids = [b["batch"] for b in batches]
    if len(set(batch_ids)) != len(batch_ids):
        raise StoryMergeError("duplicate batch ids")
    seen_ids: set[str] = set()
    for batch in batches:
        for item in batch["items"]:
            if item.get("id") not in inv_by_id:
                raise StoryMergeError(f"batch {batch['batch']} references item outside inventory")
            if item["id"] in seen_ids:
                raise StoryMergeError(f"item {item['id']} appears in more than one batch")
            seen_ids.add(item["id"])

    new_display = 0
    merged_items = 0
    done_batches = 0
    missing_batches: list[str] = []
    all_warnings: list[dict] = []
    matched_inventory: set[str] = set()

    for batch in batches:
        name = batch["batch"]
        result_path = results_dir / f"{name}.json"
        if not result_path.exists():
            missing_batches.append(name)
            continue
        result = _load_json(result_path)
        if not isinstance(result, dict) or result.get("schema") != lib.RESULT_SCHEMA:
            raise StoryMergeError(f"{result_path.name}: wrong result schema")
        if result.get("batch") != name:
            raise StoryMergeError(f"{result_path.name}: batch id mismatch ({result.get('batch')})")
        report = lib.validate_story_result(batch, result, protected, forbid_style_tags)
        if report["errors"]:
            first = report["errors"][0]
            raise StoryMergeError(
                f"{name}: {len(report['errors'])} validation error(s); first index {first.get('index')}: {first.get('error')}")
        done_batches += 1
        for warning in report["warnings"]:
            idx = warning.get("index")
            item_id = batch["items"][idx]["id"] if isinstance(idx, int) and 0 <= idx < len(batch["items"]) else None
            all_warnings.append({"batch": name, "id": item_id, "warning": warning.get("warning")})

        for idx, item in enumerate(batch["items"]):
            item_id = item["id"]
            if item_id in matched_inventory:
                raise StoryMergeError(f"duplicate item {item_id}")
            inv = inv_by_id[item_id]
            if inv.get("source") != item.get("source"):
                raise StoryMergeError(f"{item_id}: batch source differs from inventory")
            source = item["source"]
            if source in protected_set:
                raise StoryMergeError(f"{item_id}: source is protected and must remain original")
            sha = lib.sha256_u16(source)
            if item_id != f"d:{sha}":
                raise StoryMergeError(f"{item_id}: id does not match source hash")
            cached = source_cache.get(sha)
            if cached != source:
                raise StoryMergeError(f"{sha}: inventory source does not match local source cache")
            translation = result["translations"][idx]
            if sha in base_display:
                if base_display[sha] != translation:
                    raise StoryMergeError(f"{item_id}: conflicts with existing display translation")
                matched_inventory.add(item_id)
                continue
            entries.append({
                "layer": "display",
                "source_sha256": sha,
                "translation": translation,
                "status": "approved",
            })
            base_display[sha] = translation
            matched_inventory.add(item_id)
            new_display += 1
            merged_items += 1

    if missing_batches and not allow_partial:
        raise StoryMergeError(
            f"{len(missing_batches)} batch result(s) missing (first: {missing_batches[0]}); pass allow_partial for partial merge")

    out_doc = {
        "schema": TRANSLATIONS_SCHEMA,
        "language": "zh-Hans",
        "source_language": "ja-JP",
        "entries": entries,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out_doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    report = {
        "schema": REPORT_SCHEMA,
        "batches_total": len(batches),
        "batches_done": done_batches,
        "missing_batches": missing_batches,
        "items_total": len(inventory_items),
        "items_remaining": len(inventory_items) - len(matched_inventory),
        "items_merged": merged_items,
        "new_display_entries": new_display,
        "base_display_entries": len(entries) - new_display,
        "total_entries": len(entries),
        "protected_terms": len(protected),
        "warning_count": len(all_warnings),
        "warning_counts": _summarize_warnings(all_warnings),
    }
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--results-dir")
    parser.add_argument("--report")
    parser.add_argument("--allow-partial", action="store_true")
    parser.add_argument("--forbid-style-tags", action="store_true")
    args = parser.parse_args(argv)
    work_dir = Path(args.work_dir)
    results_dir = Path(args.results_dir) if args.results_dir else work_dir / "results"
    try:
        report = merge_story(work_dir, results_dir, Path(args.base), Path(args.out),
                             Path(args.report) if args.report else None, args.allow_partial,
                             args.forbid_style_tags)
    except (StoryMergeError, pack.PackBuildError, OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
