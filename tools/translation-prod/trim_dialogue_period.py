#!/usr/bin/env python3
"""Deterministically drop the paragraph-final full stop from dialogue bubbles.

Scope: character voice bubbles (entries whose production inventory origins
include the raw CharacterVoiceMotionText-1/2 or CharacterParameter files) and
landmark spot bubbles (entries listed in the local spot inventory).  Story
script lines are handled by the native story-script transformer at runtime,
because the same translated line may occur both mid-paragraph (period must be
kept) and at the paragraph end (period is dropped) in different scripts.

Only display-layer entries are touched.  For each selected entry, when the
last visible character (ignoring trailing ASCII / full-width spaces and
trailing TMP tags such as ``</size>``) is ``。``, that single code point is
removed; the trailing suffix is kept verbatim.  Internal sentence periods,
newlines, ``！？…`` and closing quotes/brackets are left unchanged.  Template
entries are never edited.

The inventory inputs are local-only corpus artifacts under ``_local/`` and are
never committed; only counts are written to the report.

Usage:
  python3 -I tools/translation-prod/trim_dialogue_period.py \
      --input payload/translations/zh_Hans.json \
      --prod-inventory _local/stage4/prod_v2/inventory.json \
      --spot-inventory _local/stage4/spot_prod/inventory.json \
      --protected _local/stage4/story_style/protected_terms.json \
      --out _local/stage4/prod_v14/payload/zh_Hans.json --report report.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PAYLOAD_SCHEMA = "kosuzu.translations.v1"
REPORT_SCHEMA = "kosuzu.dialogue_period_trim_report.v1"
PROTECTED_SCHEMA = "kosuzu.protected_terms.v1"
BUBBLE_ORIGINS = frozenset({
    "raw:CharacterVoiceMotionText-1.raw",
    "raw:CharacterVoiceMotionText-2.raw",
    "raw:CharacterParameter.raw",
})
TRAILING_WS = " \t\u3000"
FULL_STOP = "。"


class DialoguePeriodTrimError(ValueError):
    pass


def _strip_id_prefix(item_id: object) -> str:
    if not isinstance(item_id, str):
        raise DialoguePeriodTrimError("inventory item id must be a string")
    return item_id[2:] if item_id.startswith("d:") else item_id


def load_selected_shas(prod_inventory: Path | None = None,
                       spot_inventory: Path | None = None) -> tuple[set[str], dict]:
    """Return selected display source hashes and count-only metadata."""
    selected: set[str] = set()
    bubble_count = 0
    spot_count = 0
    if prod_inventory is not None:
        try:
            doc = json.loads(Path(prod_inventory).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise DialoguePeriodTrimError(f"cannot read prod inventory: {exc}") from exc
        if not isinstance(doc, dict) or not isinstance(doc.get("items"), list):
            raise DialoguePeriodTrimError("prod inventory must contain an items list")
        for item in doc["items"]:
            if not isinstance(item, dict):
                raise DialoguePeriodTrimError("prod inventory items must be objects")
            origins = item.get("origins") or []
            if not isinstance(origins, list):
                raise DialoguePeriodTrimError("prod inventory origins must be a list")
            if any(origin in BUBBLE_ORIGINS for origin in origins):
                selected.add(_strip_id_prefix(item.get("id")))
                bubble_count += 1
    if spot_inventory is not None:
        try:
            doc = json.loads(Path(spot_inventory).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise DialoguePeriodTrimError(f"cannot read spot inventory: {exc}") from exc
        if not isinstance(doc, dict) or not isinstance(doc.get("items"), list):
            raise DialoguePeriodTrimError("spot inventory must contain an items list")
        for item in doc["items"]:
            if not isinstance(item, dict):
                raise DialoguePeriodTrimError("spot inventory items must be objects")
            selected.add(_strip_id_prefix(item.get("id")))
            spot_count += 1
    if prod_inventory is None and spot_inventory is None:
        raise DialoguePeriodTrimError("at least one inventory selection is required")
    return selected, {
        "prod_bubble_entries": bubble_count,
        "spot_entries": spot_count,
        "selected_unique": len(selected),
    }


def load_protected_period_terms(path: Path) -> tuple[str, ...]:
    """Load protected terms that end with a full stop (longest first)."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DialoguePeriodTrimError(f"cannot read protected terms: {exc}") from exc
    if isinstance(doc, dict):
        if doc.get("schema") not in (None, PROTECTED_SCHEMA):
            raise DialoguePeriodTrimError("wrong protected terms schema")
        terms = doc.get("terms")
    else:
        terms = doc
    if not isinstance(terms, list) or not all(isinstance(t, str) and t for t in terms):
        raise DialoguePeriodTrimError("protected terms must be a list of non-empty strings")
    ending = {term.rstrip(TRAILING_WS) for term in terms
              if term.rstrip(TRAILING_WS).endswith(FULL_STOP)}
    return tuple(sorted(ending, key=len, reverse=True))


def trailing_period_index(text: str) -> int:
    """Index of a paragraph-final visible ``。``, or -1 when another character ends it.

    Trailing spaces/tabs/U+3000 and trailing TMP tags (anything of the form
    ``<...>`` immediately at the end, repeatedly) are ignored.  Closing quotes
    and brackets are deliberately not skipped: ``。”`` ends with a closing
    quote, not a full stop, and must stay unchanged.
    """
    end = len(text)
    while True:
        while end > 0 and text[end - 1] in TRAILING_WS:
            end -= 1
        if end > 0 and text[end - 1] == ">":
            open_index = text.rfind("<", 0, end - 1)
            if open_index != -1:
                end = open_index
                continue
        break
    if end > 0 and text[end - 1] == FULL_STOP:
        return end - 1
    return -1


def _inside_protected_period(text: str, period_index: int,
                             protected_periods: tuple[str, ...]) -> bool:
    end = period_index + 1
    for term in protected_periods:
        if end >= len(term) and text[end - len(term):end] == term:
            return True
    return False


def trim_payload(payload: dict, selected: set[str],
                 protected_periods: tuple[str, ...] = ()) -> tuple[dict, dict]:
    if not isinstance(payload, dict) or payload.get("schema") != PAYLOAD_SCHEMA:
        raise DialoguePeriodTrimError("wrong payload schema")
    entries = payload.get("entries")
    if not isinstance(entries, list):
        raise DialoguePeriodTrimError("payload entries must be a list")

    new_entries: list[dict] = []
    seen: set[str] = set()
    report = {
        "schema": REPORT_SCHEMA,
        "entries_scanned": 0,
        "selected_entries": len(selected),
        "selected_matched": 0,
        "entries_changed": 0,
        "periods_trimmed": 0,
        "selected_without_trailing_period": 0,
        "skipped_protected_terms": 0,
        "selected_missing_in_payload": 0,
        "protect_period_terms_loaded": len(protected_periods),
    }
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("translation"), str):
            raise DialoguePeriodTrimError("every entry must have a string translation")
        report["entries_scanned"] += 1
        if entry.get("layer") != "display":
            new_entries.append(entry)
            continue
        sha = entry.get("source_sha256")
        if not isinstance(sha, str):
            raise DialoguePeriodTrimError("display entry must have a source_sha256")
        if sha not in selected:
            new_entries.append(entry)
            continue
        seen.add(sha)
        report["selected_matched"] += 1
        old = entry["translation"]
        period_index = trailing_period_index(old)
        if period_index < 0:
            report["selected_without_trailing_period"] += 1
            new_entries.append(entry)
            continue
        if _inside_protected_period(old, period_index, protected_periods):
            report["skipped_protected_terms"] += 1
            new_entries.append(entry)
            continue
        copy = dict(entry)
        copy["translation"] = old[:period_index] + old[period_index + 1:]
        new_entries.append(copy)
        report["entries_changed"] += 1
        report["periods_trimmed"] += 1

    report["selected_missing_in_payload"] = len(selected - seen)
    out = dict(payload)
    out["entries"] = new_entries
    return out, report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--prod-inventory")
    parser.add_argument("--spot-inventory")
    parser.add_argument("--protected")
    parser.add_argument("--out", required=True)
    parser.add_argument("--report")
    parser.add_argument("--check", action="store_true", help="report only; do not write --out")
    args = parser.parse_args(argv)
    input_path = Path(args.input)
    output_path = Path(args.out)
    try:
        try:
            if input_path.resolve() == output_path.resolve():
                raise DialoguePeriodTrimError("--out must differ from --input")
        except OSError as exc:
            raise DialoguePeriodTrimError(str(exc)) from exc
        payload = json.loads(input_path.read_text(encoding="utf-8"))
        selected, selection_counts = load_selected_shas(
            Path(args.prod_inventory) if args.prod_inventory else None,
            Path(args.spot_inventory) if args.spot_inventory else None,
        )
        protected_periods = (load_protected_period_terms(Path(args.protected))
                             if args.protected else ())
        trimmed, report = trim_payload(payload, selected, protected_periods)
        report.update(selection_counts)
        report["selected_entries"] = len(selected)
        report["check_only"] = bool(args.check)
        report["changed"] = report["entries_changed"]
        text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if not args.check:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(
                json.dumps(trimmed, ensure_ascii=False, indent=1) + "\n",
                encoding="utf-8",
            )
        if args.report:
            Path(args.report).write_text(text, encoding="utf-8")
    except (OSError, json.JSONDecodeError, DialoguePeriodTrimError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(text, end="")
    return 1 if args.check and report["entries_changed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
