#!/usr/bin/env python3
"""Validate one story result file (translations array aligned with batch items).

Usage:
  python3 -I tools/story-prod/validate_story_result.py \
      --batch _local/stage4/story_prod/batches/storyline_001.json \
      --result _local/stage4/story_prod/results/storyline_001.json \
      --protected _local/stage4/story_prod/protected_terms.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import story_result_lib as lib  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--result", required=True)
    parser.add_argument("--protected")
    parser.add_argument("--forbid-style-tags", action="store_true")
    args = parser.parse_args(argv)
    try:
        batch = lib.load_json(args.batch)
        result = lib.load_json(args.result)
        if not isinstance(result, dict) or result.get("schema") != lib.RESULT_SCHEMA:
            print(json.dumps({"errors": [{"index": None, "error": "wrong result schema"}], "warnings": []}, indent=2))
            return 1
        if result.get("batch") != batch.get("batch"):
            print(json.dumps({"errors": [{"index": None, "error": "batch id mismatch"}], "warnings": []}, indent=2))
            return 1
        protected = lib.pack.load_protected(args.protected) if args.protected else None
        report = lib.validate_story_result(batch, result, protected, args.forbid_style_tags)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if not report["errors"] else 1
    except (OSError, json.JSONDecodeError, lib.pack.PackBuildError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
