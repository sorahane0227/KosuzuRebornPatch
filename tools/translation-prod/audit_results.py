#!/usr/bin/env python3
"""Audit all local translation result files against prepared batches.

Prints a sanitized JSON summary: counts, error/warning flags and item ids only
(no Japanese sources or translations).  Intended for the gitignored workbench
under `_local/`; no file is modified.

Usage:
  python3 -I tools/translation-prod/audit_results.py \
      --work-dir _local/stage4/prod [--allow-incomplete] [--report PATH]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
PACK_DIR = TOOLS_DIR.parent / "translation-pack"
for _path in (str(TOOLS_DIR), str(PACK_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)
import build_translation_pack as pack  # noqa: E402
import validate_result as vr  # noqa: E402


def audit(work_dir: Path, allow_incomplete: bool = False) -> dict:
    batches_dir = work_dir / "batches"
    results_dir = work_dir / "results"
    protected_path = work_dir / "protected_terms.json"
    protected = pack.load_protected(str(protected_path)) if protected_path.exists() else None
    batch_files = sorted(batches_dir.glob("*.json"))
    result_files = {p.stem: p for p in sorted(results_dir.glob("*.json"))}
    batch_names = {p.stem for p in batch_files}
    unknown_results = sorted(set(result_files) - batch_names)
    missing_batches = sorted(batch_names - set(result_files))
    items_done = 0
    items_total = 0
    errors: list[dict] = []
    warnings: list[dict] = []
    warning_counts: Counter[str] = Counter()
    for path in batch_files:
        batch = json.loads(path.read_text(encoding="utf-8"))
        name = batch.get("batch", path.stem)
        rpath = result_files.get(path.stem)
        if rpath is None:
            items_total += len(batch.get("items", []))
            continue
        try:
            result = json.loads(rpath.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append({"batch": name, "item": None, "error": f"invalid JSON: {exc}"})
            continue
        if result.get("schema") != "kosuzu.translation_batch_result.v1":
            errors.append({"batch": name, "item": None, "error": "wrong result schema"})
            continue
        if result.get("batch") != name:
            errors.append({"batch": name, "item": None, "error": "batch id mismatch"})
            continue
        report = vr.validate(batch, result, protected, allow_partial=allow_incomplete)
        items_done += report["done"]
        items_total += report["total"]
        for e in report["errors"]:
            errors.append({"batch": name, **e})
        for w in report["warnings"]:
            flag = w["warning"]
            warning_counts[flag.split(":", 1)[0]] += 1
            warnings.append({"batch": name, **w})
    for name in unknown_results:
        errors.append({"batch": name, "item": None, "error": "result has no matching batch"})
    if missing_batches and not allow_incomplete:
        errors.append({"batch": None, "item": None,
                       "error": f"missing {len(missing_batches)} batch result(s)",
                       "batches": missing_batches[:32]})
    return {
        "schema": "kosuzu.translation_audit.v1",
        "batches_total": len(batch_files),
        "batches_done": len(batch_files) - len(missing_batches),
        "items_done": items_done,
        "items_total": items_total,
        "missing_batches": missing_batches,
        "unknown_results": unknown_results,
        "error_count": len(errors),
        "errors": errors,
        "warning_count": len(warnings),
        "warning_counts": dict(sorted(warning_counts.items())),
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--allow-incomplete", action="store_true")
    parser.add_argument("--report")
    args = parser.parse_args(argv)
    report = audit(Path(args.work_dir), args.allow_incomplete)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.report:
        path = Path(args.report)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["error_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
