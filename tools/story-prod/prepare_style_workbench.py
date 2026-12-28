#!/usr/bin/env python3
"""Build a local story style-pass workbench from validated story results.

Each generated batch keeps the original batch id and item order, and adds the
current (already validated, ruby-stripped) translation as `current` beside the
Japanese `source`.  Style-pass results therefore keep using the ordinary
`kosuzu.story_batch_result.v1` aligned-array schema and can be merged by
`merge_story.py` with `--forbid-style-tags`.

All generated files are local-only (`_local/...`) and contain raw Japanese.

Usage:
  python3 -I tools/story-prod/prepare_style_workbench.py \
      --story-work-dir _local/stage4/story_prod \
      --out _local/stage4/story_style --force
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

BATCH_SCHEMA = "kosuzu.translation_batch.v1"
REPORT_SCHEMA = "kosuzu.story_style_workbench.v1"


class StyleWorkbenchError(ValueError):
    pass


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def prepare(src_dir: Path, out_dir: Path, force: bool = False) -> dict:
    src_dir = src_dir.resolve()
    out_dir = out_dir.resolve()
    if out_dir.exists():
        if not force:
            raise StyleWorkbenchError(f"output directory already exists (pass --force): {out_dir}")
        if out_dir == src_dir or src_dir in out_dir.parents:
            raise StyleWorkbenchError("output directory must not be the source directory or inside it")
        shutil.rmtree(out_dir)

    batch_dir = src_dir / "batches"
    result_dir = src_dir / "results"
    batch_paths = sorted(batch_dir.glob("*.json"))
    if not batch_paths:
        raise StyleWorkbenchError("no source batches found")
    for name in ("inventory.json", "source_cache.json", "protected_terms.json"):
        if not (src_dir / name).exists():
            raise StyleWorkbenchError(f"missing {name} in source work directory")

    out_dir.mkdir(parents=True)
    (out_dir / "batches").mkdir()
    (out_dir / "results").mkdir()
    for name in ("inventory.json", "source_cache.json", "protected_terms.json"):
        shutil.copyfile(src_dir / name, out_dir / name)

    total_items = 0
    batch_names: list[str] = []
    for path in batch_paths:
        batch = _load_json(path)
        name = batch.get("batch")
        result_path = result_dir / f"{name}.json"
        if not result_path.exists():
            raise StyleWorkbenchError(f"missing result for batch {name}")
        result = _load_json(result_path)
        if result.get("batch") != name:
            raise StyleWorkbenchError(f"batch id mismatch in {result_path.name}")
        items = batch.get("items", [])
        values = result.get("translations")
        if not isinstance(values, list) or len(values) != len(items):
            raise StyleWorkbenchError(f"translation count mismatch in {result_path.name}")
        out_items = []
        for item, current in zip(items, values):
            if not isinstance(current, str) or not current.strip():
                raise StyleWorkbenchError(f"empty current translation in {name}")
            out_items.append({
                "id": item["id"],
                "source": item["source"],
                "current": current,
            })
        style_batch = {
            "schema": BATCH_SCHEMA,
            "mode": "story_style_pass",
            "batch": name,
            "item_count": len(out_items),
            "items": out_items,
        }
        (out_dir / "batches" / path.name).write_text(
            json.dumps(style_batch, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        batch_names.append(name)
        total_items += len(out_items)

    report = {
        "schema": REPORT_SCHEMA,
        "batches": len(batch_names),
        "items": total_items,
        "batch_ids": batch_names,
    }
    (out_dir / "workbench.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--story-work-dir", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = prepare(Path(args.story_work_dir), Path(args.out), args.force)
    except (StyleWorkbenchError, OSError, json.JSONDecodeError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({k: report[k] for k in ("schema", "batches", "items")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
