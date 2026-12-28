#!/usr/bin/env python3
"""Reflow speech-bubble translations: drop only mid-sentence hard line breaks.

Character voice bubbles (CharacterVoiceMotionText-*.raw and
CharacterParameter.raw) are layout-wrapped in Japanese with explicit newlines
inside the master text.  Their Chinese translations inherit those breaks and
show up as short ragged lines in the game bubble.  A break is kept when the
preceding line ends a sentence (`。`, `！`, `？`, `…`, including a closing quote
or TMP tag after it); every other break is treated as a mid-sentence wrap and
removed so TMP can wrap the text to the bubble width.  The tool also strips
whitespace that sat at removed line boundaries, drops Japanese full-width
spaces and spaces after Chinese punctuation inside bubbles, and removes the
redundant `……。` sequence (ellipsis followed by a full stop).

Selection comes from the original master inventory origins, so legal notices,
UI help text and other multi-line documents keep their layout untouched.

Usage:
  python3 -I tools/translation-prod/reflow_bubble_newlines.py \
      --payload payload/translations/zh_Hans.json \
      --inventory _local/stage4/prod/inventory.json \
      --out _local/stage4/prod_v6/base_master_v3.reflowed.json \
      --report _local/stage4/prod_v6/bubble_reflow_report.json
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "translation-pack"))
import build_translation_pack as pack  # noqa: E402

PAYLOAD_SCHEMA = "kosuzu.translations.v1"
INVENTORY_SCHEMA = "kosuzu.translation_inventory.v1"
REPORT_SCHEMA = "kosuzu.bubble_reflow_report.v1"
BUBBLE_ORIGINS = frozenset({
    "raw:CharacterVoiceMotionText-1.raw",
    "raw:CharacterVoiceMotionText-2.raw",
    "raw:CharacterParameter.raw",
})
BOUNDARY_SPACE = " \t\u3000"
CJK_PUNCTUATION = "。！？、，：；…～♪」』”’）"
NEWLINE_RE = re.compile(r"\r\n|\r|\n")
SPACE_AFTER_PUNCT_RE = re.compile("(?<=[" + CJK_PUNCTUATION + "])[ \t]+")
SENTENCE_END = "。！？…"
CLOSING_QUOTES = "”’」』）)】]"
TRAILING_TAG_RE = re.compile(r"<[^>]*>$")


def line_ends_sentence(line: str) -> bool:
    """True when the line's last visible character ends a sentence.

    Trailing full/half-width spaces, closing quotes and TMP tags are ignored.
    """
    s = line.strip(BOUNDARY_SPACE)
    while s:
        tag = TRAILING_TAG_RE.search(s)
        if tag:
            s = s[:tag.start()].rstrip(BOUNDARY_SPACE)
            continue
        if s[-1] in CLOSING_QUOTES:
            s = s[:-1].rstrip(BOUNDARY_SPACE)
            continue
        break
    return bool(s) and s[-1] in SENTENCE_END


def join_bubble_lines(text: str) -> tuple[str, int, int]:
    """Reflow bubble lines; returns (text, removed_breaks, kept_breaks).

    A newline is kept only when the previous line ends a sentence; breaks
    inside a sentence are removed.
    """
    parts = NEWLINE_RE.split(text)
    if len(parts) == 1:
        joined = parts[0]
        removed = 0
        kept = 0
    else:
        out: list[str] = []
        removed = 0
        kept = 0
        for i, part in enumerate(parts):
            out.append(part.strip(BOUNDARY_SPACE))
            if i < len(parts) - 1:
                if line_ends_sentence(part):
                    out.append("\n")
                    kept += 1
                else:
                    removed += 1
        joined = "".join(out)
    joined = joined.replace("\u3000", "")
    joined = SPACE_AFTER_PUNCT_RE.sub("", joined)
    return joined, removed, kept


def normalize_bubble_punctuation(text: str) -> tuple[str, int]:
    """Remove redundant `……。` (ellipsis + full stop); returns (text, count)."""
    removed = 0
    while True:
        count = text.count("……。")
        if count == 0:
            return text, removed
        text = text.replace("……。", "……")
        removed += count


def clean_bubble_translation(text: str) -> tuple[str, dict]:
    joined, line_breaks, kept_breaks = join_bubble_lines(text)
    cleaned, ellipses = normalize_bubble_punctuation(joined)
    return cleaned, {"line_breaks_removed": line_breaks, "line_breaks_kept": kept_breaks,
                     "ellipsis_fullstops_removed": ellipses}


def bubble_source_map(inventory: dict) -> dict[str, str]:
    if not isinstance(inventory, dict) or inventory.get("schema") != INVENTORY_SCHEMA:
        raise ValueError("inventory must have schema %s" % INVENTORY_SCHEMA)
    sources: dict[str, str] = {}
    for item in inventory.get("items", []):
        origins = item.get("origins") or []
        if any(origin in BUBBLE_ORIGINS for origin in origins):
            sources[item["source_sha256"]] = item["source"]
    return sources


def reflow_payload(payload: dict, inventory: dict) -> tuple[dict, dict]:
    if not isinstance(payload, dict) or payload.get("schema") != PAYLOAD_SCHEMA:
        raise ValueError("payload must have schema %s" % PAYLOAD_SCHEMA)
    sources = bubble_source_map(inventory)
    out = copy.deepcopy(payload)
    report = {
        "schema": REPORT_SCHEMA,
        "bubble_inventory_entries": len(sources),
        "bubble_display_entries": 0,
        "changed_entries": 0,
        "line_breaks_removed": 0,
        "line_breaks_kept": 0,
        "ellipsis_fullstops_removed": 0,
        "remaining_translation_newlines": 0,
    }
    seen: set[str] = set()
    for entry in out.get("entries", []):
        if entry.get("layer") != "display":
            continue
        sha = entry.get("source_sha256")
        if sha not in sources:
            continue
        seen.add(sha)
        report["bubble_display_entries"] += 1
        old = entry.get("translation", "")
        new, counts = clean_bubble_translation(old)
        report["line_breaks_removed"] += counts["line_breaks_removed"]
        report["line_breaks_kept"] += counts["line_breaks_kept"]
        report["ellipsis_fullstops_removed"] += counts["ellipsis_fullstops_removed"]
        if new != old:
            if not isinstance(new, str) or not new:
                raise ValueError("bubble translation became empty: %s" % sha)
            pack.validate_display_pair(sources[sha], new, "bubble-reflow:%s" % sha)
            entry["translation"] = new
            report["changed_entries"] += 1
        if NEWLINE_RE.search(new):
            report["remaining_translation_newlines"] += 1
    report["bubble_display_entries"] = len(seen)
    return out, report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--payload", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args(argv)
    payload = json.loads(Path(args.payload).read_text(encoding="utf-8"))
    inventory = json.loads(Path(args.inventory).read_text(encoding="utf-8"))
    out, report = reflow_payload(payload, inventory)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
