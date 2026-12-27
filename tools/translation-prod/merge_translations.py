#!/usr/bin/env python3
"""Merge completed local translation batches into the shippable JSON.

Input results live under the gitignored work directory:
  results/<batch>.json with
    {"schema":"kosuzu.translation_batch_result.v1",
     "batch":"<id>", "translations":{"d:<sha256>":"译文", ...}}
    (a list of {"id","translation"} objects is also accepted)

The output contains only translations plus display source SHA-256 hashes or
template labels.  Japanese source text stays in the local work directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
PACK_DIR = TOOLS_DIR.parent / "translation-pack"
for _path in (str(TOOLS_DIR), str(PACK_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)
import build_translation_pack as pack  # noqa: E402
import rules  # noqa: E402

RESULT_SCHEMA = "kosuzu.translation_batch_result.v1"
TRANSLATIONS_SCHEMA = "kosuzu.translations.v1"
INVENTORY_SCHEMA = "kosuzu.translation_inventory.v1"
KANA_RE = re.compile(r"[\u3040-\u30ff\uff66-\uff9f]")
JP_RE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f]")


class MergeError(ValueError):
    pass


def load_existing(path: Path) -> dict:
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or doc.get("schema") != TRANSLATIONS_SCHEMA:
        raise MergeError(f"base translations schema must be {TRANSLATIONS_SCHEMA}")
    if doc.get("language") != "zh-Hans" or doc.get("source_language") != "ja-JP":
        raise MergeError("base translations language must be zh-Hans / ja-JP")
    if not isinstance(doc.get("entries"), list):
        raise MergeError("base translations entries must be an array")
    return doc


def parse_result(doc: object, source: str) -> dict[str, str]:
    if not isinstance(doc, dict):
        raise MergeError(f"{source}: result must be a JSON object")
    if doc.get("schema") != RESULT_SCHEMA:
        raise MergeError(f"{source}: schema must be {RESULT_SCHEMA}")
    raw = doc.get("translations")
    out: dict[str, str] = {}
    if isinstance(raw, dict):
        items = list(raw.items())
    elif isinstance(raw, list):
        items = []
        for idx, entry in enumerate(raw):
            if not isinstance(entry, dict) or not isinstance(entry.get("id"), str) or not isinstance(entry.get("translation"), str):
                raise MergeError(f"{source}: translations[{idx}] needs string id and translation")
            items.append((entry["id"], entry["translation"]))
    else:
        raise MergeError(f"{source}: translations must be an object or list")
    for key, value in items:
        if not isinstance(key, str) or not isinstance(value, str):
            raise MergeError(f"{source}: translation keys and values must be strings")
        if key in out and out[key] != value:
            raise MergeError(f"{source}: conflicting duplicate id {key}")
        out[key] = value
    return out


def collect_results(results_dir: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Return (id -> translation, id -> origin file)."""
    merged: dict[str, str] = {}
    origins: dict[str, str] = {}
    for path in sorted(results_dir.glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        values = parse_result(doc, path.name)
        for key, value in values.items():
            if not value.strip():
                raise MergeError(f"{path.name}: empty translation for {key}")
            if key in merged and merged[key] != value:
                raise MergeError(f"{key}: conflicting translations in {origins[key]} and {path.name}")
            merged[key] = value
            origins[key] = path.name
    return merged, origins


def _load_protected_terms(path: Path | None) -> list[str]:
    if path is None:
        return []
    return pack.load_protected(str(path))


def merge(work_dir: Path, results_dir: Path, base_path: Path,
          out_path: Path, report_path: Path | None = None) -> dict:
    inventory = json.loads((work_dir / "inventory.json").read_text(encoding="utf-8"))
    if inventory.get("schema") != INVENTORY_SCHEMA:
        raise MergeError(f"inventory schema must be {INVENTORY_SCHEMA}")
    source_cache = json.loads((work_dir / "source_cache.json").read_text(encoding="utf-8"))
    if not isinstance(source_cache, dict):
        raise MergeError("local source_cache.json must be an object")
    base = load_existing(base_path)
    results, result_origins = collect_results(results_dir)
    protected = _load_protected_terms(work_dir / "protected_terms.json")
    protected_long = [t for t in protected if len(t) >= 2]

    items = {it["source_sha256"]: it for it in inventory.get("items", [])}
    expected_ids = {it["id"] for it in inventory.get("items", []) if not it.get("existing") and it.get("batch")}
    unknown = sorted(set(results) - expected_ids)
    if unknown:
        sample = ", ".join(unknown[:8])
        raise MergeError(f"results contain {len(unknown)} unknown or non-batch id(s): {sample}")

    existing_entries = list(base["entries"])
    base_display: dict[str, str] = {}
    for entry in existing_entries:
        if entry.get("layer") == "display":
            sha = entry.get("source_sha256")
            if sha in base_display:
                raise MergeError(f"base contains duplicate display entry {sha}")
            base_display[sha] = entry.get("translation", "")
    existing_display = set(base_display)
    template_labels = {e.get("label") for e in existing_entries if e.get("layer") == "template"}
    out_entries = list(existing_entries)

    new_display = 0
    new_template = 0
    warnings: list[dict] = []
    processed = 0
    seen_template_labels: set[str] = set()

    for item in inventory.get("items", []):
        sha = item["source_sha256"]
        result_id = item["id"]
        source = item["source"]
        cached = source_cache.get(sha)
        if cached != source:
            raise MergeError(f"{sha}: inventory source does not match local source cache")
        if hashlib.sha256(source.encode("utf-16-le")).hexdigest() != sha:
            raise MergeError(f"{sha}: source SHA-256 mismatch")

        if result_id in results:
            translation = results[result_id]
            processed += 1
            try:
                pack.validate_display_pair(source, translation, f"d:{sha}")
                rules.validate_extra_tokens(source, translation, f"d:{sha}")
            except (pack.PackBuildError, rules.ExtraTokenError) as exc:
                raise MergeError(f"item {result_id} ({result_origins[result_id]}): {exc}") from exc
            if sha in existing_display:
                # Batches normally exclude existing entries; tolerate an exact
                # duplicate only when it matches the approved base translation.
                if base_display[sha] != translation:
                    raise MergeError(f"{result_id}: conflicts with existing display translation")
            else:
                item_warnings: list[str] = []
                if KANA_RE.search(translation):
                    # Keep warning semantics identical to validate_result.py: kana
                    # inside an exact preserved protected term is expected.
                    kept = [t for t in protected if t and t in source and t in translation]
                    if not kept:
                        item_warnings.append("kana_remaining")
                if translation == source and JP_RE.search(source):
                    item_warnings.append("unchanged_jp_source")
                missing = [t for t in protected_long if t in source and t not in translation]
                if missing:
                    item_warnings.append(f"protected_substring_changed:{len(missing)}")
                if len(translation) > max(len(source) * 2 + 8, 24):
                    item_warnings.append("expansion_gt_2x")
                if item_warnings:
                    warnings.append({"id": result_id, "flags": item_warnings})

                out_entries.append({
                    "layer": "display",
                    "source_sha256": sha,
                    "translation": translation,
                    "status": "approved",
                })
                new_display += 1
        elif sha in existing_display:
            # Existing approved display entries also own map labels; expand
            # their literal (non-placeholder) templates too.
            translation = base_display[sha]
            try:
                pack.validate_display_pair(source, translation, f"d:{sha}")
                rules.validate_extra_tokens(source, translation, f"d:{sha}")
            except (pack.PackBuildError, rules.ExtraTokenError) as exc:
                raise MergeError(f"existing display {sha}: {exc}") from exc
        else:
            continue

        for label in item.get("template_labels", []):
            if not isinstance(label, str) or not label:
                continue
            if label in template_labels or label in seen_template_labels:
                continue
            # The display-pair validator already checked tags, composite and
            # printf placeholders; the template validator checks syntax only.
            try:
                pack.validate_template_syntax(translation, f"t:{label}")
                pack.validate_display_pair(source, translation, f"t:{label}")
                rules.validate_extra_tokens(source, translation, f"t:{label}")
            except (pack.PackBuildError, rules.ExtraTokenError) as exc:
                raise MergeError(f"item {result_id}: template {label}: {exc}") from exc
            seen_template_labels.add(label)
            out_entries.append({
                "layer": "template",
                "label": label,
                "translation": translation,
                "status": "approved",
            })
            new_template += 1

    out = {
        "schema": TRANSLATIONS_SCHEMA,
        "language": "zh-Hans",
        "source_language": "ja-JP",
        "entries": out_entries,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    report = {
        "schema": "kosuzu.translation_merge_report.v1",
        "processed_result_items": processed,
        "new_display": new_display,
        "new_template": new_template,
        "total_entries": len(out_entries),
        "total_display": sum(1 for e in out_entries if e.get("layer") == "display"),
        "total_template": sum(1 for e in out_entries if e.get("layer") == "template"),
        "protected_terms": len(protected),
        "warning_count": len(warnings),
        "warnings": warnings,
    }
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--results-dir")
    parser.add_argument("--base", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--report")
    args = parser.parse_args(argv)
    try:
        work = Path(args.work_dir)
        results = Path(args.results_dir) if args.results_dir else work / "results"
        report = merge(work, results, Path(args.base), Path(args.out),
                       Path(args.report) if args.report else None)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (MergeError, OSError, json.JSONDecodeError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
