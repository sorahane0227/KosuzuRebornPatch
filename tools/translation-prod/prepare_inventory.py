#!/usr/bin/env python3
"""Prepare a local, gitignored translation workbench from a master snapshot.

The remote master snapshot contains original Japanese text and therefore lives
only under `_local/`.  This tool derives:

  * a source cache keyed by SHA-256 of the UTF-16LE source,
  * the exact protected-term set (kept original by policy),
  * batches of unique display strings with context, and
  * template labels attached to display strings that carry placeholders.

Translations are merged back into the shippable JSON by
`merge_translations.py`; original text never leaves the work directory.

Only the Python standard library is required.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
CENSUS_DIR = TOOLS_DIR.parent / "census"
if str(CENSUS_DIR) not in sys.path:
    sys.path.insert(0, str(CENSUS_DIR))
import master_census as mc  # noqa: E402

INVENTORY_SCHEMA = "kosuzu.translation_inventory.v1"
BATCH_SCHEMA = "kosuzu.translation_batch.v1"
PROTECTED_SCHEMA = "kosuzu.protected_terms.v1"
SNAPSHOT_SCHEMA = "kosuzu.master_text_snapshot.v1"
TRANSLATIONS_SCHEMA = "kosuzu.translations.v1"
BATCH_SIZE = 200
PLACEHOLDER_RE = re.compile(r"\{[^{}\n]{0,32}\}|%\d*[sd]|@\d+|\?\d+")

BUCKET_PRIORITY = {
    "ui_system_help": 10,
    "content_metadata": 20,
    "pending_raid_bot_names": 30,
    "pending_voice_actor_names": 30,
    "tweets_narrative": 40,
    "story_dialogue": 50,
    "ruby_name": 60,
}
CATEGORY_BUCKET_PREFIX = {
    "ui_system_help": "ui",
    "content_metadata": "content",
    "pending_raid_bot_names": "raidbot",
    "pending_voice_actor_names": "actor",
    "tweets_narrative": "tweets",
    "story_dialogue": "story",
    "ruby_name": "ruby",
}


class InventoryError(ValueError):
    pass


def sha256_u16(text: str) -> str:
    return hashlib.sha256(text.encode("utf-16-le")).hexdigest()


def guard_repo_local(path: Path, repo_root: Path) -> Path:
    resolved = path.resolve()
    local = (repo_root / "_local").resolve()
    try:
        resolved.relative_to(local)
    except ValueError as exc:
        raise InventoryError(f"output must be inside the repository _local/ directory: {path}") from exc
    return resolved


def _item_context(snapshot: dict, map_name: str, row: dict) -> list[tuple[str, str, str, str]]:
    """Return (field, source, category, shape) tuples for one map row."""
    out: list[tuple[str, str, str, str]] = []
    if map_name == "ErrorMessage":
        for field in ("title", "message"):
            source = row.get(field, "")
            if source and mc.has_jp(source):
                out.append((field, source, "ui_system_help", f"ErrorMessage.{field}"))
        return out
    label = row.get("label", "")
    source = row.get("value", "")
    if not source or not mc.has_jp(source):
        return out
    if map_name == "MessageMap":
        shape = mc.normalize_shape(label)
        out.append(("value", source, mc.classify_shape(shape), shape))
    else:
        out.append(("value", source, "ui_system_help", map_name))
    return out


def build_inventory(snapshot: dict, existing_translations: dict | None = None) -> tuple[dict, dict, dict, dict]:
    """Return (inventory, source_cache, protected_doc, template_labels)."""
    if not isinstance(snapshot, dict) or snapshot.get("schema") != SNAPSHOT_SCHEMA:
        raise InventoryError(f"snapshot schema must be {SNAPSHOT_SCHEMA}")
    maps = snapshot.get("maps")
    if not isinstance(maps, dict):
        raise InventoryError("snapshot.maps must be an object")

    existing_display: set[str] = set()
    existing_templates: set[str] = set()
    if existing_translations is not None:
        if existing_translations.get("schema") != TRANSLATIONS_SCHEMA:
            raise InventoryError(f"existing translations schema must be {TRANSLATIONS_SCHEMA}")
        for entry in existing_translations.get("entries", []):
            if entry.get("layer") == "display":
                existing_display.add(entry.get("source_sha256", ""))
            elif entry.get("layer") == "template":
                existing_templates.add(entry.get("label", ""))

    # source -> aggregated metadata
    meta: dict[str, dict] = {}

    def add(source: str, cat: str, origin: str, shape: str) -> None:
        item = meta.setdefault(
            source,
            {"categories": set(), "shapes": set(), "origins": set(), "rows": 0},
        )
        item["categories"].add(cat)
        item["shapes"].add(shape)
        item["origins"].add(origin)
        item["rows"] += 1

    for map_name in mc.MESSAGE_MAP_FILES:
        rows = maps.get(map_name)
        if not isinstance(rows, list):
            raise InventoryError(f"snapshot.maps missing {map_name}")
        for row in rows:
            if not isinstance(row, dict):
                raise InventoryError(f"invalid row in {map_name}")
            for field, source, cat, shape in _item_context(snapshot, map_name, row):
                add(source, cat, f"{map_name}.{field}", shape)

    raw_only = snapshot.get("raw_only_strings", {})
    if not isinstance(raw_only, dict):
        raise InventoryError("snapshot.raw_only_strings must be an object")
    for file_name, values in raw_only.items():
        if not isinstance(values, list):
            raise InventoryError(f"raw_only_strings[{file_name}] must be a list")
        cat = mc.classify_raw_file(file_name) or "unclassified_raw"
        for source in values:
            if isinstance(source, str) and mc.has_jp(source):
                add(source, cat, f"raw:{file_name}", file_name)

    protected_terms = sorted(
        source
        for source, item in meta.items()
        if "protected" in item["categories"]
    )
    protected_set = set(protected_terms)

    # Every label whose value is a translatable source becomes a template
    # candidate, with or without placeholders.  The game concatenates label
    # results and passes them as format arguments to other templates (for
    # example "ヒロイン" + "一覧"); translating only placeholder-bearing labels
    # leaves those intermediate values Japanese.
    template_label_sources: dict[str, set[str]] = defaultdict(set)
    translatable_cats = set(mc.TRANSLATABLE_CATEGORIES) | {
        "pending_voice_actor_names", "pending_raid_bot_names"}
    for map_name in ("MessageMap", "MessageMap-Menu", "MessageMap-Refund", "MessageMap-Rom"):
        for row in maps.get(map_name, []):
            label = row.get("label", "")
            source = row.get("value", "")
            if not label or not source:
                continue
            if not mc.has_jp(source):
                continue
            if source in protected_set:
                continue
            cats = meta.get(source, {}).get("categories", set())
            if cats & translatable_cats:
                template_label_sources[source].add(label)

    items: list[dict] = []
    for source in sorted(meta):
        info = meta[source]
        if not mc.has_jp(source):
            continue
        if source in protected_set:
            primary = "protected"
        else:
            # A value may be used both by a reading-only label (Yomi) and by a
            # real display label (for example item name + item name reading).
            # The Yomi occurrence must not hide the displayable text and push
            # the whole item into the excluded aux_reading bucket.
            primary_categories = set(info["categories"])
            if primary_categories - {"aux_reading"}:
                primary_categories.discard("aux_reading")
            primary = min(primary_categories, key=lambda c: mc.CATEGORY_RANK.get(c, 999))
        work_bucket = primary
        if primary in ("ui_system_help", "content_metadata", "story_dialogue", "tweets_narrative"):
            if "Character_NameDispText_N" in info["shapes"]:
                work_bucket = "ruby_name"
        sha = sha256_u16(source)
        labels = sorted(template_label_sources.get(source, set())) if work_bucket in BUCKET_PRIORITY else []
        items.append(
            {
                "id": f"d:{sha}",
                "source_sha256": sha,
                "source": source,
                "category": primary,
                "bucket": work_bucket,
                "chars": len(source),
                "tags": sorted(set(mc.TAG_RE.findall(source))),
                "placeholder_like": bool(PLACEHOLDER_RE.search(source)),
                "template_labels": labels,
                "origins": sorted(info["origins"]),
                "shapes": sorted(info["shapes"]),
                "rows": info["rows"],
                "existing": sha in existing_display,
            }
        )

    # Deterministic batches for non-existing translatable items.
    by_bucket: dict[str, list[dict]] = defaultdict(list)
    for item in items:
        if item["existing"]:
            continue
        if item["bucket"] not in BUCKET_PRIORITY:
            continue
        by_bucket[item["bucket"]].append(item)

    batches: list[dict] = []
    for bucket in sorted(by_bucket, key=lambda b: (BUCKET_PRIORITY[b], b)):
        entries = sorted(by_bucket[bucket], key=lambda it: it["source_sha256"])
        prefix = CATEGORY_BUCKET_PREFIX.get(bucket, bucket)
        for idx in range(0, len(entries), BATCH_SIZE):
            batch_id = f"{prefix}_{idx // BATCH_SIZE + 1:03d}"
            batch_items = [
                {
                    "id": it["id"],
                    "source": it["source"],
                    "origins": it["origins"],
                    "template_labels": it["template_labels"],
                }
                for it in entries[idx:idx + BATCH_SIZE]
            ]
            batch = {
                "schema": BATCH_SCHEMA,
                "batch": batch_id,
                "bucket": bucket,
                "item_count": len(batch_items),
                "items": batch_items,
            }
            batches.append(batch)
            for it in entries[idx:idx + BATCH_SIZE]:
                it["batch"] = batch_id

    source_cache = {sha256_u16(source): source for source in sorted(meta)}
    protected_doc = {"schema": PROTECTED_SCHEMA, "terms": protected_terms}
    template_labels = {
        sha256_u16(source): sorted(labels)
        for source, labels in template_label_sources.items()
    }

    bucket_stats: dict[str, dict] = {}
    for bucket in sorted(by_bucket, key=lambda b: (BUCKET_PRIORITY[b], b)):
        vals = by_bucket[bucket]
        bucket_stats[bucket] = {
            "items": len(vals),
            "chars": sum(it["chars"] for it in vals),
            "batches": sum(1 for b in batches if b["bucket"] == bucket),
            "template_labels": sum(len(it["template_labels"]) for it in vals),
        }
    inventory = {
        "schema": INVENTORY_SCHEMA,
        "bucket_priority": BUCKET_PRIORITY,
        "stats": {
            "total_unique_jp_sources": len(items),
            "protected_terms": len(protected_terms),
            "existing_display": sum(1 for it in items if it["existing"]),
            "pending_by_bucket": bucket_stats,
            "template_labels_total": sum(len(it["template_labels"]) for it in items),
            "pending_template_labels": sum(
                len(labels) for sha, labels in template_labels.items()
                if any(it["source_sha256"] == sha and not it["existing"] for it in items)
            ),
        },
        "items": items,
    }
    return inventory, source_cache, protected_doc, template_labels


def write_workbench(work_dir: Path, inventory: dict, source_cache: dict,
                    protected_doc: dict, template_labels: dict,
                    batches: list[dict]) -> None:
    work_dir.mkdir(parents=True, exist_ok=True)
    batches_dir = work_dir / "batches"
    batches_dir.mkdir(parents=True, exist_ok=True)
    (work_dir / "results").mkdir(parents=True, exist_ok=True)
    for name, doc in (
        ("inventory.json", inventory),
        ("source_cache.json", source_cache),
        ("protected_terms.json", protected_doc),
        ("template_labels.json", template_labels),
        ("stats.json", inventory["stats"]),
    ):
        (work_dir / name).write_text(
            json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    for batch in batches:
        (batches_dir / f"{batch['batch']}.json").write_text(
            json.dumps(batch, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


def _split_batches(inventory: dict) -> list[dict]:
    by_batch: dict[str, list[dict]] = defaultdict(list)
    for item in inventory["items"]:
        if "batch" in item:
            by_batch[item["batch"]].append(item)
    out = []
    for batch_id in sorted(by_batch):
        entries = by_batch[batch_id]
        out.append(
            {
                "schema": BATCH_SCHEMA,
                "batch": batch_id,
                "bucket": entries[0]["bucket"],
                "item_count": len(entries),
                "items": [
                    {
                        "id": it["id"],
                        "source": it["source"],
                        "origins": it["origins"],
                        "template_labels": it["template_labels"],
                    }
                    for it in entries
                ],
            }
        )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--existing-translations")
    args = parser.parse_args(argv)
    try:
        repo_root = TOOLS_DIR.parents[1]
        work_dir = guard_repo_local(Path(args.work_dir), repo_root)
        snapshot = json.loads(Path(args.snapshot).read_text(encoding="utf-8"))
        existing = None
        if args.existing_translations:
            existing = json.loads(Path(args.existing_translations).read_text(encoding="utf-8"))
        inventory, cache, protected, template_labels = build_inventory(snapshot, existing)
        batches = _split_batches(inventory)
        write_workbench(work_dir, inventory, cache, protected, template_labels, batches)
        print(json.dumps({"work_dir": str(work_dir), "stats": inventory["stats"]}, ensure_ascii=False, indent=2))
        return 0
    except (InventoryError, OSError, json.JSONDecodeError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
