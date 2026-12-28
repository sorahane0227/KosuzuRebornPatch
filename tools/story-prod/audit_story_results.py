#!/usr/bin/env python3
"""Audit progress and validation state of local story translation results.

Prints only counts, batch names, item indexes and stable warning names; it
never includes Japanese source text or translated text in the report.

Usage:
  python3 -I tools/story-prod/audit_story_results.py \
      --work-dir _local/stage4/story_prod --allow-incomplete \
      --report /tmp/story_audit.json
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import story_result_lib as lib  # noqa: E402

REPORT_SCHEMA = "kosuzu.story_audit.v1"


def audit(work_dir: Path, allow_incomplete: bool = False, forbid_style_tags: bool = False) -> tuple[dict, int]:
    work_dir = Path(work_dir)
    protected_path = work_dir / "protected_terms.json"
    protected = lib.pack.load_protected(str(protected_path)) if protected_path.exists() else []
    batch_paths = sorted((work_dir / "batches").glob("*.json"))
    if not batch_paths:
        raise lib.StoryResultError("no batches found")
    batches = [(p, lib.load_json(p)) for p in batch_paths]

    missing: list[str] = []
    invalid: list[dict] = []
    warning_counts: Counter[str] = Counter()
    error_count = 0
    warning_count = 0
    items_done = 0
    items_total = 0
    warning_samples: list[dict] = []
    for path, batch in batches:
        name = batch.get("batch", path.stem)
        items = batch.get("items", [])
        items_total += len(items)
        result_path = work_dir / "results" / f"{name}.json"
        if not result_path.exists():
            missing.append(name)
            continue
        try:
            result = lib.load_json(result_path)
        except (OSError, json.JSONDecodeError) as exc:
            invalid.append({"batch": name, "error": f"cannot read result: {exc}"})
            error_count += 1
            continue
        if not isinstance(result, dict) or result.get("schema") != lib.RESULT_SCHEMA:
            invalid.append({"batch": name, "error": "wrong result schema"})
            error_count += 1
            continue
        if result.get("batch") != name:
            invalid.append({"batch": name, "error": "batch id mismatch"})
            error_count += 1
            continue
        if not isinstance(result.get("translations"), list):
            invalid.append({"batch": name, "error": "translations must be an aligned array"})
            error_count += 1
            continue
        report = lib.validate_story_result(batch, result, protected, forbid_style_tags)
        for error in report["errors"]:
            error_count += 1
            if len(invalid) < 60:
                invalid.append({"batch": name, "index": error.get("index"), "error": error.get("error")})
        for warning in report["warnings"]:
            name_key = str(warning.get("warning", "unknown")).split(":", 1)[0]
            warning_counts[name_key] += 1
            warning_count += 1
            if len(warning_samples) < 30:
                warning_samples.append({"batch": name, "index": warning.get("index"), "warning": warning.get("warning")})
        if not report["errors"]:
            items_done += len(result["translations"])

    batches_done = len(batches) - len(missing) - len({e["batch"] for e in invalid})
    report = {
        "schema": REPORT_SCHEMA,
        "batches_total": len(batches),
        "batches_done": max(0, batches_done),
        "batches_missing": len(missing),
        "missing_batches": missing,
        "items_total": items_total,
        "items_done": items_done,
        "error_count": error_count,
        "errors_sample": invalid,
        "warning_count": warning_count,
        "warning_counts": dict(sorted(warning_counts.items())),
        "warnings_sample": warning_samples,
    }
    ok = (not missing or allow_incomplete) and error_count == 0
    return report, (0 if ok else 1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--allow-incomplete", action="store_true")
    parser.add_argument("--forbid-style-tags", action="store_true")
    parser.add_argument("--report")
    args = parser.parse_args(argv)
    try:
        report, rc = audit(Path(args.work_dir), args.allow_incomplete, args.forbid_style_tags)
    except (lib.StoryResultError, lib.pack.PackBuildError, OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        Path(args.report).write_text(text, encoding="utf-8")
        summary = {k: v for k, v in report.items() if k not in ("missing_batches", "errors_sample", "warnings_sample")}
        summary["missing_batches"] = report["missing_batches"][:10]
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(text, end="")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
