#!/usr/bin/env python3
"""Deterministically clean legacy punctuation in the master translation payload.

Rules applied to each translation string, outside protected terms, TMP tags and
brace placeholders:

1. An ellipsis immediately followed by a full stop is normalized:
   `……。` (and the legacy single-dot `…。`) become `……`.
2. Japanese corner quotation marks are converted to Chinese quotes:
   `「」` -> `“”`, `『』` -> `‘’`.
3. Full-width spaces (`\\u3000`) immediately after Chinese punctuation are
   removed inside the text body. Literal leading/trailing edge whitespace is
   preserved byte-for-byte, as are protected terms (including the quotes and
   spacing inside them), TMP tags, placeholders and ASCII `...`.

The tool is idempotent and reports only counts, never translation text.

Usage:
  python3 -I tools/translation-prod/cleanup_master_punctuation.py \
      --input payload/translations/zh_Hans.json \
      --protected _local/stage4/story_style/protected_terms.json \
      --out _local/stage4/prod_v10/payload/zh_Hans.json --report report.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PAYLOAD_SCHEMA = "kosuzu.translations.v1"
REPORT_SCHEMA = "kosuzu.punctuation_cleanup_report.v1"
PROTECTED_SCHEMA = "kosuzu.protected_terms.v1"

ELLIPSIS = "……"
ELLIPSIS_FULLSTOP_RE = re.compile(r"…+。")
QUOTE_MAP = {"「": "“", "」": "”", "『": "‘", "』": "’"}
# Characters after which a full-width space is a Japanese typesetting leftover.
# The corner brackets are included for any protected-span remainder.
PUNCT_AFTER_SPACE = frozenset("。！？…、，；：”’）】》」』")
EDGE_CHARS = " \t\u3000"
TAG_RE = re.compile(r"<[^>]*>")
BRACE_RE = re.compile(r"\{[^{}]*\}")
# Protected terms without any transformable character cannot be affected.
TRANSFORMABLE_CHARS = frozenset("…。「」『』\u3000" + "。！？、，；：”’）】》")


class PunctuationCleanupError(ValueError):
    pass


def load_protected_terms(path: Path) -> list[str]:
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PunctuationCleanupError(f"cannot read protected terms: {exc}") from exc
    if isinstance(doc, dict):
        if doc.get("schema") not in (None, PROTECTED_SCHEMA):
            raise PunctuationCleanupError("wrong protected terms schema")
        terms = doc.get("terms")
    else:
        terms = doc
    if not isinstance(terms, list) or not all(isinstance(t, str) and t for t in terms):
        raise PunctuationCleanupError("protected terms must be a list of non-empty strings")
    return terms


def _relevant_protected_terms(terms: list[str]) -> list[str]:
    relevant = {t for t in terms if any(ch in TRANSFORMABLE_CHARS for ch in t)}
    # Longest first so a longer protected phrase wins over a contained one.
    return sorted(relevant, key=len, reverse=True)


def _mask_spans(mask: bytearray, start: int, end: int) -> None:
    for index in range(start, end):
        mask[index] = 1


def _masked_positions(text: str, relevant_terms: list[str]) -> tuple[bytearray, int]:
    mask = bytearray(len(text))
    for match in TAG_RE.finditer(text):
        _mask_spans(mask, match.start(), match.end())
    for match in BRACE_RE.finditer(text):
        _mask_spans(mask, match.start(), match.end())
    protected_spans = 0
    for term in relevant_terms:
        start = text.find(term)
        while start != -1:
            end = start + len(term)
            _mask_spans(mask, start, end)
            protected_spans += 1
            start = text.find(term, start + 1)
    return mask, protected_spans


def _split_edge_whitespace(text: str) -> tuple[str, str, str]:
    lead_len = len(text) - len(text.lstrip(EDGE_CHARS))
    rest = text[lead_len:]
    trail_len = len(rest) - len(rest.rstrip(EDGE_CHARS))
    if trail_len >= len(rest):
        return text, "", ""
    core = rest[:len(rest) - trail_len]
    trail = rest[len(rest) - trail_len:]
    return core, trail, text[:lead_len]


def cleanup_text(text: str, relevant_terms: list[str]) -> tuple[str, dict[str, int]]:
    """Return the cleaned string and per-rule counts."""
    counts = {"ellipsis_fullstops": 0, "quotes": 0, "spaces": 0, "protected": 0}
    if not text:
        return text, counts
    core, trail, lead = _split_edge_whitespace(text)
    if not core:
        return text, counts
    mask, protected_spans = _masked_positions(core, relevant_terms)
    counts["protected"] = protected_spans

    # Pass 1+2: ellipsis-fullstop cleanup and corner quote conversion.
    staged: list[tuple[str, bool]] = []
    index = 0
    length = len(core)
    while index < length:
        match = ELLIPSIS_FULLSTOP_RE.match(core, index)
        if match and not any(mask[index:match.end()]):
            staged.append((ELLIPSIS, False))
            counts["ellipsis_fullstops"] += 1
            index = match.end()
            continue
        ch = core[index]
        masked = bool(mask[index])
        if not masked and ch in QUOTE_MAP:
            ch = QUOTE_MAP[ch]
            counts["quotes"] += 1
        staged.append((ch, masked))
        index += 1

    # Pass 3: drop full-width spaces right after Chinese punctuation.
    result: list[str] = []
    previous_char: str | None = None
    previous_masked = False
    for ch, masked in staged:
        if (
            ch == "\u3000"
            and not masked
            and previous_char in PUNCT_AFTER_SPACE
            and not previous_masked
        ):
            counts["spaces"] += 1
            continue
        result.append(ch)
        previous_char = ch
        previous_masked = masked

    cleaned = lead + "".join(result) + trail
    # Protected terms containing transformed characters must survive verbatim.
    for term in relevant_terms:
        if term in text and cleaned.count(term) < text.count(term):
            raise PunctuationCleanupError(
                f"protected term would be altered (len={len(term)})"
            )
    return cleaned, counts


def cleanup_payload(payload: dict, protected_terms: list[str]) -> tuple[dict, dict]:
    if not isinstance(payload, dict) or payload.get("schema") != PAYLOAD_SCHEMA:
        raise PunctuationCleanupError("wrong payload schema")
    entries = payload.get("entries")
    if not isinstance(entries, list):
        raise PunctuationCleanupError("payload entries must be a list")
    relevant = _relevant_protected_terms(protected_terms)
    new_entries: list[dict] = []
    report = {
        "schema": REPORT_SCHEMA,
        "entries_scanned": 0,
        "entries_changed": 0,
        "ellipsis_fullstops_removed": 0,
        "corner_quotes_converted": 0,
        "punctuation_spaces_removed": 0,
        "protected_terms_loaded": len(protected_terms),
        "protected_terms_relevant": len(relevant),
        "protected_spans_preserved": 0,
    }
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("translation"), str):
            raise PunctuationCleanupError("every entry must have a string translation")
        report["entries_scanned"] += 1
        old = entry["translation"]
        new, counts = cleanup_text(old, relevant)
        report["ellipsis_fullstops_removed"] += counts["ellipsis_fullstops"]
        report["corner_quotes_converted"] += counts["quotes"]
        report["punctuation_spaces_removed"] += counts["spaces"]
        report["protected_spans_preserved"] += counts["protected"]
        if new != old:
            report["entries_changed"] += 1
            copy = dict(entry)
            copy["translation"] = new
            new_entries.append(copy)
        else:
            new_entries.append(entry)
    out = dict(payload)
    out["entries"] = new_entries
    return out, report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--protected", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--report")
    parser.add_argument("--check", action="store_true", help="report only; do not write --out")
    args = parser.parse_args(argv)
    input_path = Path(args.input)
    output_path = Path(args.out)
    try:
        try:
            if input_path.resolve() == output_path.resolve():
                raise PunctuationCleanupError("--out must differ from --input")
        except OSError as exc:
            raise PunctuationCleanupError(str(exc)) from exc
        payload = json.loads(input_path.read_text(encoding="utf-8"))
        protected = load_protected_terms(Path(args.protected))
        cleaned, report = cleanup_payload(payload, protected)
        report["check_only"] = bool(args.check)
        report["changed"] = report["entries_changed"]
        text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if not args.check:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(
                json.dumps(cleaned, ensure_ascii=False, indent=1) + "\n",
                encoding="utf-8",
            )
        if args.report:
            Path(args.report).write_text(text, encoding="utf-8")
    except (OSError, json.JSONDecodeError, PunctuationCleanupError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(text, end="")
    return 1 if args.check and report["entries_changed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
