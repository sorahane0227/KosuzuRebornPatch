#!/usr/bin/env python3
"""Normalize the safe punctuation residual in story style-pass results.

Two deterministic rules are applied to each translation string:
1. `……。` (ellipsis immediately followed by a full stop) becomes `……`.
2. A full-width space (`\u3000`) immediately after Chinese punctuation is
   removed (for example `“真的吗？　好啊！”` becomes `“真的吗？好啊！”`).
Everything else, including tags, placeholders, protected terms and literal
leading/trailing whitespace, is left byte-for-byte untouched.  The tool is
idempotent and reports only counts, never text.

Usage:
  python3 -I tools/story-prod/normalize_style_punctuation.py \
      --work-dir _local/stage4/story_style --report /tmp/style_punctuation.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RESULT_SCHEMA = "kosuzu.story_batch_result.v1"
REPORT_SCHEMA = "kosuzu.style_punctuation_report.v1"
ELLIPSIS_FULLSTOP = "……。"
ELLIPSIS = "……"
EDGE_RE = re.compile(r"^[ \t\u3000]*|[ \t\u3000]*$")
# Full-width spaces after Chinese punctuation are Japanese typesetting
# artifacts; literal edge whitespace is split off first and never touched.
PUNCT_SPACE_RE = re.compile(r"([。！？…、，；：”’）】》])\u3000+")


class StylePunctuationError(ValueError):
    pass


def _split_edge_whitespace(text: str) -> tuple[str, str, str]:
    lead_len = len(text) - len(text.lstrip(" \t\u3000"))
    rest = text[lead_len:]
    trail_len = len(rest) - len(rest.rstrip(" \t\u3000"))
    if trail_len >= len(rest):
        return text, "", ""
    return rest[:len(rest) - trail_len], rest[len(rest) - trail_len:], text[:lead_len]


def _normalize_text(text: str) -> tuple[str, int, int]:
    core, trail, lead = _split_edge_whitespace(text)
    if not core:
        return text, 0, 0
    removed = 0
    while ELLIPSIS_FULLSTOP in core:
        core = core.replace(ELLIPSIS_FULLSTOP, ELLIPSIS)
        removed += 1
    core, spaces = PUNCT_SPACE_RE.subn(r"\1", core)
    return lead + core + trail, removed, spaces


def normalize_results_dir(work_dir: Path, results_dir: Path | None = None) -> dict:
    work_dir = Path(work_dir)
    results_dir = Path(results_dir) if results_dir is not None else work_dir / "results"
    if not results_dir.is_dir():
        raise StylePunctuationError(f"results directory not found: {results_dir}")
    files_scanned = 0
    files_changed = 0
    items_changed = 0
    occurrences_removed = 0
    spaces_removed = 0
    changed_files: list[str] = []
    for path in sorted(results_dir.glob("*.json")):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise StylePunctuationError(f"cannot read {path.name}: {exc}") from exc
        if not isinstance(doc, dict) or doc.get("schema") != RESULT_SCHEMA:
            raise StylePunctuationError(f"wrong schema in {path.name}")
        values = doc.get("translations")
        if not isinstance(values, list):
            raise StylePunctuationError(f"translations must be an array in {path.name}")
        files_scanned += 1
        file_items = 0
        file_removed = 0
        file_spaces = 0
        out: list[str] = []
        for value in values:
            if not isinstance(value, str):
                raise StylePunctuationError(f"non-string translation in {path.name}")
            fixed, removed, spaces = _normalize_text(value)
            if removed or spaces:
                file_items += 1
            file_removed += removed
            file_spaces += spaces
            out.append(fixed)
        if file_removed or file_spaces:
            doc["translations"] = out
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            tmp.replace(path)
            files_changed += 1
            items_changed += file_items
            occurrences_removed += file_removed
            spaces_removed += file_spaces
            changed_files.append(path.stem)
    return {
        "schema": REPORT_SCHEMA,
        "files_scanned": files_scanned,
        "files_changed": files_changed,
        "items_changed": items_changed,
        "ellipsis_fullstops_removed": occurrences_removed,
        "punctuation_spaces_removed": spaces_removed,
        "changed_batches": changed_files,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--results-dir")
    parser.add_argument("--report")
    args = parser.parse_args(argv)
    try:
        report = normalize_results_dir(Path(args.work_dir), Path(args.results_dir) if args.results_dir else None)
    except StylePunctuationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        Path(args.report).write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
