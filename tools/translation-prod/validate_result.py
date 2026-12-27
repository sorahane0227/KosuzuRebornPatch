#!/usr/bin/env python3
"""Validate a translator result file against its batch (local workbench).

Checks JSON shape, unknown/missing ids, and TMP tag / composite / printf
placeholder parity using the same port as the KZTP builder.

Usage:
  python3 -I tools/translation-prod/validate_result.py \
      --batch _local/stage4/prod/batches/ui_001.json \
      --result _local/stage4/prod/results/ui_001.json \
      [--protected _local/stage4/prod/protected_terms.json] \
      [--allow-partial]
"""
from __future__ import annotations

import argparse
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

KANA_RE = re.compile(r"[\u3040-\u30ff\uff66-\uff9f]")


def validate(batch: dict, result: dict, protected: list[str] | None = None,
             allow_partial: bool = False) -> dict:
    errors: list[dict] = []
    warnings: list[dict] = []
    items = {it["id"]: it for it in batch.get("items", [])}
    raw = result.get("translations") if isinstance(result, dict) else None
    if isinstance(raw, list):
        values = {e.get("id"): e.get("translation") for e in raw if isinstance(e, dict)}
    elif isinstance(raw, dict):
        values = raw
    else:
        return {"errors": [{"item": None, "error": "translations must be object or list"}], "warnings": []}
    for key in sorted(set(values) - set(items)):
        errors.append({"item": key, "error": "unknown id"})
    missing = sorted(set(items) - set(values))
    if missing and not allow_partial:
        errors.append({"item": None, "error": f"missing {len(missing)} item(s)", "missing": missing[:20]})
    for key, value in values.items():
        if key not in items:
            continue
        if not isinstance(value, str) or not value.strip():
            errors.append({"item": key, "error": "empty or non-string translation"})
            continue
        source = items[key]["source"]
        try:
            pack.validate_display_pair(source, value, key)
            rules.validate_extra_tokens(source, value, key)
        except (pack.PackBuildError, rules.ExtraTokenError) as exc:
            errors.append({"item": key, "error": str(exc)})
            continue
        if KANA_RE.search(value):
            # Japanese proper nouns preserved from the source are expected in
            # some strings; flag only for manual confirmation.
            kept = [t for t in (protected or []) if t and t in source and t in value]
            if not kept:
                warnings.append({"item": key, "warning": "kana_remaining"})
        if translation_unchanged_jp(source, value):
            warnings.append({"item": key, "warning": "unchanged_jp_source"})
        if protected:
            protected_set = set(protected)
            if source in protected_set:
                errors.append({"item": key, "error": "source is protected and must not be translated"})
            else:
                missing_protected = [t for t in protected_set if len(t) >= 2 and t in source and t not in value]
                if missing_protected:
                    warnings.append({"item": key, "warning": f"protected_substring_changed:{len(missing_protected)}"})
    return {"errors": errors, "warnings": warnings,
            "done": len(set(values) & set(items)), "total": len(items)}


def translation_unchanged_jp(source: str, value: str) -> bool:
    return source == value and re.search(r"[\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f]", source) is not None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--result", required=True)
    parser.add_argument("--protected")
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args(argv)
    try:
        batch = json.loads(Path(args.batch).read_text(encoding="utf-8"))
        result = json.loads(Path(args.result).read_text(encoding="utf-8"))
        if result.get("schema") != "kosuzu.translation_batch_result.v1":
            print(json.dumps({"errors": [{"item": None, "error": "wrong result schema"}], "warnings": []}, indent=2))
            return 1
        if result.get("batch") != batch.get("batch"):
            print(json.dumps({"errors": [{"item": None, "error": "batch id mismatch"}], "warnings": []}, indent=2))
            return 1
        protected = pack.load_protected(args.protected) if args.protected else None
        report = validate(batch, result, protected, args.allow_partial)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if not report["errors"] else 1
    except (OSError, json.JSONDecodeError, pack.PackBuildError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
