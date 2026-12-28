#!/usr/bin/env python3
"""Strip pinyin ruby annotations from local translation documents.

The Japanese source attaches readings with TMP <style=pN> spans. Translators
rendered those readings as pinyin, which overlaps the main text at runtime and
has no user value. This tool removes only Latin-letter ruby spans
(<style=pN>pinyin</style>) while preserving plain text, other TMP tags and
non-Latin emphasis annotations such as <style=p1>·</style>.

Supported documents:
  * kosuzu.translations.v1 (translation payload JSON)
  * kosuzu.story_batch_result.v1 (story results: aligned translations array)
  * kosuzu.translation_batch_result.v1 (master results: id->text map or list)

Usage:
  python3 -I tools/translation-prod/strip_pinyin_ruby.py PATH [PATH ...]

Paths may be files or directories; directories are scanned recursively for
*.json files. Only supported schemas are rewritten.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "translation-pack"))
import build_translation_pack as pack  # noqa: E402

PAYLOAD_SCHEMA = "kosuzu.translations.v1"
STORY_SCHEMA = "kosuzu.story_batch_result.v1"
MASTER_SCHEMA = "kosuzu.translation_batch_result.v1"


def strip_document(doc) -> tuple[object, int, int]:
    """Return (updated_doc, scanned_fields, changed_fields)."""
    if not isinstance(doc, dict):
        raise ValueError("document must be an object")
    schema = doc.get("schema")
    scanned = 0
    changed = 0
    if schema == PAYLOAD_SCHEMA:
        entries = doc.get("entries")
        if not isinstance(entries, list):
            raise ValueError("payload entries must be an array")
        for entry in entries:
            if isinstance(entry, dict) and isinstance(entry.get("translation"), str):
                scanned += 1
                old = entry["translation"]
                new = pack.strip_pinyin_ruby(old)
                if new != old:
                    entry["translation"] = new
                    changed += 1
    elif schema == STORY_SCHEMA:
        values = doc.get("translations")
        if isinstance(values, list):
            for index, old in enumerate(values):
                if isinstance(old, str):
                    scanned += 1
                    new = pack.strip_pinyin_ruby(old)
                    if new != old:
                        values[index] = new
                        changed += 1
        elif isinstance(values, dict):
            for key, old in list(values.items()):
                if isinstance(old, str):
                    scanned += 1
                    new = pack.strip_pinyin_ruby(old)
                    if new != old:
                        values[key] = new
                        changed += 1
        else:
            raise ValueError("translations must be an array or object")
    elif schema == MASTER_SCHEMA:
        values = doc.get("translations")
        if isinstance(values, dict):
            for key, old in list(values.items()):
                if isinstance(old, str):
                    scanned += 1
                    new = pack.strip_pinyin_ruby(old)
                    if new != old:
                        values[key] = new
                        changed += 1
        elif isinstance(values, list):
            for item in values:
                if isinstance(item, dict) and isinstance(item.get("translation"), str):
                    scanned += 1
                    old = item["translation"]
                    new = pack.strip_pinyin_ruby(old)
                    if new != old:
                        item["translation"] = new
                        changed += 1
        else:
            raise ValueError("translations must be an array or object")
    else:
        raise ValueError(f"unsupported schema: {schema!r}")
    return doc, scanned, changed


def _indent_for(path: Path, doc: dict) -> int:
    if isinstance(doc, dict) and doc.get("schema") == PAYLOAD_SCHEMA:
        return 1
    return 2


def process_path(path: Path, check_only: bool = False) -> dict:
    raw = path.read_text(encoding="utf-8")
    doc = json.loads(raw)
    doc, scanned, changed = strip_document(doc)
    if changed and not check_only:
        indent = _indent_for(path, doc)
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=indent) + "\n", encoding="utf-8")
    return {"path": str(path), "schema": doc.get("schema"), "scanned": scanned,
            "changed": changed, "written": bool(changed and not check_only)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", help="JSON files or directories to scan")
    parser.add_argument("--check", action="store_true", help="report only; do not rewrite")
    args = parser.parse_args(argv)
    files: list[Path] = []
    for raw in args.paths:
        path = Path(raw)
        if path.is_dir():
            files.extend(sorted(path.rglob("*.json")))
        elif path.is_file():
            files.append(path)
        else:
            print(f"error: not found: {path}", file=sys.stderr)
            return 1
    total_changed = 0
    results = []
    for path in files:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(doc, dict) or doc.get("schema") not in (
                    PAYLOAD_SCHEMA, STORY_SCHEMA, MASTER_SCHEMA):
                continue
            result = process_path(path, args.check)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"error: {path}: {exc}", file=sys.stderr)
            return 1
        results.append(result)
        total_changed += result["changed"]
    summary = {
        "schema": "kosuzu.pinyin_strip_report.v1",
        "files_scanned": len(results),
        "files_changed": sum(1 for r in results if r["changed"]),
        "fields_changed": total_changed,
        "check_only": bool(args.check),
        "changed_files": [r for r in results if r["changed"]],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 1 if args.check and total_changed else 0


if __name__ == "__main__":
    raise SystemExit(main())
