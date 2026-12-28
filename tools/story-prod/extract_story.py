#!/usr/bin/env python3
"""Extract unique story dialogue lines and speaker names into translation batches.

Reads decoded (plaintext) story `.bytes` scripts from the local gitignored corpus
and writes raw Japanese workbench files only under `_local/` (or outside the
repository).  Output batches use the same schema as Stage 4 batches so
validate_result.py and validate_glyphs apply unchanged.

Usage:
  python3 -I tools/story-prod/extract_story.py \
      --scripts _local/stage4/story/plain \
      --base-translations payload/translations/zh_Hans.json \
      --base-source-cache _local/stage4/prod_v2/source_cache.json \
      --protected _local/stage4/prod_v2/protected_terms.json \
      --work-dir _local/stage4/story_prod
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CMD_RE = re.compile(r"^([A-Z][A-Z0-9_]*),")
JP_RE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f]")
MARKER_RE = re.compile(r"[A-Za-z0-9_]+_[0-9]+")
TEXT_BY_COUNT = {"TALK", "TALK_SD"}
TEXT_UNTIL_MARKER = {"SET_CARD_TEXT", "INFO_BOARD", "SET_TALK_POPUP", "CHOICE_MESSAGE"}


class ExtractError(ValueError):
    pass


def sha256_u16(text: str) -> str:
    return hashlib.sha256(text.encode("utf-16-le")).hexdigest()


def is_marker(line: str) -> bool:
    return MARKER_RE.fullmatch(line.strip(" \t")) is not None


def parse_tail_count(line: str) -> int | None:
    fields = line.split(",")
    for token in reversed(fields):
        if token == "":
            continue
        if not token.isdigit() or len(token) > 7:
            return None
        value = int(token)
        return value if value <= 1_000_000 else None
    return None


def parse_script(text: str):
    """Yield (kind, value, line_no) following the native transformer grammar.

    kind is 'line' or 'speaker'.  `text` must already use LF line endings.
    """
    lines = text.split("\n")
    mode = None
    remaining = 0
    for index, raw in enumerate(lines):
        line = raw.rstrip("\r")
        line_no = index + 1
        if mode == "count" and remaining > 0:
            if line:
                yield "line", line, line_no
            remaining -= 1
            if remaining == 0:
                mode = "marker"
            continue
        if mode == "marker":
            if is_marker(line):
                mode = None
            elif line:
                yield "line", line, line_no
            continue
        m = CMD_RE.match(line)
        if not m:
            continue
        command = m.group(1)
        mode = None
        remaining = 0
        if command == "TALK":
            comma = line.find(",")
            end = line.find(",", comma + 1)
            if end < 0:
                end = len(line)
            speaker = line[comma + 1:end]
            if speaker:
                yield "speaker", speaker, line_no
            count = parse_tail_count(line)
            if count is not None:
                mode = "count" if count > 0 else "marker"
                remaining = count
        elif command == "TALK_SD":
            count = parse_tail_count(line)
            if count is not None:
                mode = "count" if count > 0 else "marker"
                remaining = count
        elif command in TEXT_UNTIL_MARKER:
            mode = "marker"


def guard_work_dir(path: Path) -> None:
    try:
        rel = path.resolve().relative_to(REPO_ROOT.resolve())
    except ValueError:
        return
    if rel.parts[:1] != ("_local",):
        raise ExtractError("work-dir inside repository must be under _local/")


def load_sources(cache_path: Path) -> dict[str, str]:
    data = json.loads(cache_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ExtractError("source cache must be an object")
    return data


def build_display_map(translations_path: Path, cache: dict[str, str]) -> dict[str, str]:
    doc = json.loads(translations_path.read_text(encoding="utf-8"))
    out: dict[str, str] = {}
    for entry in doc.get("entries", []):
        if entry.get("layer") != "display":
            continue
        sha = entry.get("source_sha256")
        source = cache.get(sha)
        if source is None:
            raise ExtractError(f"display entry missing source in cache: {sha}")
        if sha256_u16(source) != sha:
            raise ExtractError(f"source cache hash mismatch: {sha}")
        if sha in out and out[sha] != entry.get("translation"):
            raise ExtractError(f"duplicate display translation: {sha}")
        out[sha] = entry["translation"]
    return out


def extract(scripts: Path, work_dir: Path, base_translations: Path,
            base_source_cache: Path, protected_path: Path, batch_size: int = 400) -> dict:
    if batch_size < 1:
        raise ExtractError("batch-size must be positive")
    guard_work_dir(work_dir)
    cache = load_sources(base_source_cache)
    display_map = build_display_map(base_translations, cache)

    files = sorted(p for p in scripts.rglob("*.bytes"))
    if not files:
        raise ExtractError(f"no .bytes story scripts under {scripts}")
    scanned = 0
    skipped_tests = 0
    command_blocks = Counter()
    line_order: dict[str, tuple[str, int]] = {}
    line_rows = 0
    speaker_order: dict[str, tuple[str, int]] = {}
    speaker_rows = 0

    for path in files:
        name = path.name
        if name.startswith("evtest") or "_999_" in name:
            skipped_tests += 1
            continue
        scanned += 1
        rel = path.relative_to(scripts).as_posix()
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ExtractError(f"invalid UTF-8 in {rel}: {exc}") from exc
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        for kind, value, line_no in parse_script(text):
            if kind == "line":
                line_rows += 1
                if JP_RE.search(value) and value not in line_order:
                    line_order[value] = (rel, line_no)
            else:
                speaker_rows += 1
                if JP_RE.search(value) and value not in speaker_order:
                    speaker_order[value] = (rel, line_no)

        # Count command blocks for the sanitized report.
        for line in text.split("\n"):
            m = CMD_RE.match(line)
            if m and m.group(1) in (TEXT_BY_COUNT | TEXT_UNTIL_MARKER):
                command_blocks[m.group(1)] += 1

    pending_lines: list[tuple[str, str]] = []  # (source, origin desc)
    existing_lines = 0
    for source, (rel, line_no) in sorted(line_order.items(), key=lambda kv: kv[1]):
        sha = sha256_u16(source)
        if cache.get(sha, source) != source:
            raise ExtractError(f"source cache conflict for {sha}")
        if sha in display_map:
            existing_lines += 1
            continue
        cache[sha] = source
        pending_lines.append((source, f"{rel}:{line_no}"))

    pending_speakers: list[tuple[str, str]] = []
    existing_speakers = 0
    for source, (rel, line_no) in sorted(speaker_order.items(), key=lambda kv: kv[1]):
        sha = sha256_u16(source)
        if cache.get(sha, source) != source:
            raise ExtractError(f"source cache conflict for {sha}")
        if sha in display_map:
            existing_speakers += 1
            continue
        cache[sha] = source
        pending_speakers.append((source, f"{rel}:{line_no}"))

    work_dir.mkdir(parents=True, exist_ok=True)
    for sub in ("batches", "results"):
        (work_dir / sub).mkdir(exist_ok=True)
    (work_dir / "source_cache.json").write_text(
        json.dumps(cache, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    protected = json.loads(protected_path.read_text(encoding="utf-8"))
    (work_dir / "protected_terms.json").write_text(
        json.dumps(protected, ensure_ascii=False, indent=1), encoding="utf-8")

    def emit_batches(prefix: str, bucket: str, rows: list[tuple[str, str]], extra: dict | None = None):
        count = 0
        for start in range(0, len(rows), batch_size):
            count += 1
            batch_name = f"{prefix}_{count:03d}"
            items = []
            for source, origin in rows[start:start + batch_size]:
                sha = sha256_u16(source)
                item = {
                    "id": f"d:{sha}",
                    "source": source,
                    "origins": [origin],
                    "single_line": True,
                    "template_labels": [],
                }
                if extra:
                    item.update(extra)
                items.append(item)
            doc = {
                "schema": "kosuzu.translation_batch.v1",
                "batch": batch_name,
                "bucket": bucket,
                "item_count": len(items),
                "items": items,
            }
            (work_dir / "batches" / f"{batch_name}.json").write_text(
                json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        return count

    line_batches = emit_batches("storyline", "story_script_line", pending_lines)
    speaker_batches = emit_batches("storyspeaker", "story_speaker_name", pending_speakers)

    items = []
    for source, origin in pending_lines:
        sha = sha256_u16(source)
        items.append({"id": f"d:{sha}", "source": source, "bucket": "story_script_line",
                      "origin": origin, "chars": len(source), "existing": False})
    for source, origin in pending_speakers:
        sha = sha256_u16(source)
        items.append({"id": f"d:{sha}", "source": source, "bucket": "story_speaker_name",
                      "origin": origin, "chars": len(source), "existing": False})
    inventory = {
        "schema": "kosuzu.story_inventory.v1",
        "items": items,
        "existing_display_count": existing_lines + existing_speakers,
    }
    (work_dir / "inventory.json").write_text(
        json.dumps(inventory, ensure_ascii=False, indent=1), encoding="utf-8")

    stats = {
        "schema": "kosuzu.story_extract_stats.v1",
        "scripts_scanned": scanned,
        "scripts_skipped_test": skipped_tests,
        "command_blocks": dict(sorted(command_blocks.items())),
        "line_rows": line_rows,
        "line_unique_jp": len(line_order),
        "line_existing": existing_lines,
        "line_pending_unique": len(pending_lines),
        "line_pending_chars": sum(len(s) for s, _ in pending_lines),
        "speaker_rows": speaker_rows,
        "speaker_unique_jp": len(speaker_order),
        "speaker_existing": existing_speakers,
        "speaker_pending_unique": len(pending_speakers),
        "batches_lines": line_batches,
        "batches_speakers": speaker_batches,
        "batch_size": batch_size,
        "protected_source_exact_matches": sum(1 for s, _ in pending_lines if s in set(protected.get("terms", []))),
    }
    (work_dir / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scripts", required=True)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--base-translations", required=True)
    parser.add_argument("--base-source-cache", required=True)
    parser.add_argument("--protected", required=True)
    parser.add_argument("--batch-size", type=int, default=400)
    args = parser.parse_args(argv)
    try:
        stats = extract(Path(args.scripts), Path(args.work_dir), Path(args.base_translations),
                        Path(args.base_source_cache), Path(args.protected), args.batch_size)
    except (ExtractError, OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
