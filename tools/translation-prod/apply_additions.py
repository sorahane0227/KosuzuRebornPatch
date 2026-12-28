#!/usr/bin/env python3
"""Append reviewed curated display/template translations to a payload.

This is the escape hatch for runtime strings that the master census did not
place in a translatable bucket (for example item names that also have a Yomi
label).  The additions file is deliberately local-only: it contains Japanese
source text and lives under the gitignored _local/ directory.  Every addition
is validated with the same display-pair, extra-token and template-syntax checks
used by the translation-pack builder before it is appended.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
PACK_DIR = TOOLS_DIR.parent / "translation-pack"
for _path in (str(TOOLS_DIR), str(PACK_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)
import build_translation_pack as pack  # noqa: E402
import rules as extra_rules  # noqa: E402

ADDITIONS_SCHEMA = "kosuzu.translation_additions.v1"
REPORT_SCHEMA = "kosuzu.translation_additions_report.v1"
TRANSLATIONS_SCHEMA = "kosuzu.translations.v1"


class AdditionError(ValueError):
    pass


def sha256_u16(text: str) -> str:
    return hashlib.sha256(text.encode("utf-16-le")).hexdigest()


def load_additions(source: str | Path | dict) -> list[dict]:
    doc = json.loads(Path(source).read_text(encoding="utf-8")) if isinstance(source, (str, Path)) else source
    if not isinstance(doc, dict) or doc.get("schema") != ADDITIONS_SCHEMA:
        raise AdditionError(f"additions schema must be {ADDITIONS_SCHEMA}")
    raw = doc.get("additions")
    if not isinstance(raw, list) or not raw:
        raise AdditionError("additions must be a non-empty array")
    out: list[dict] = []
    seen_sha: set[str] = set()
    seen_labels: set[str] = set()
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise AdditionError(f"additions[{i}] must be an object")
        src = item.get("source")
        dst = item.get("translation")
        labels = item.get("template_labels", [])
        if not isinstance(src, str) or not src:
            raise AdditionError(f"additions[{i}].source must be a non-empty string")
        if not isinstance(dst, str) or not dst:
            raise AdditionError(f"additions[{i}].translation must be a non-empty string")
        if not isinstance(labels, list) or any(not isinstance(x, str) or not x for x in labels):
            raise AdditionError(f"additions[{i}].template_labels must be an array of non-empty strings")
        sha = sha256_u16(src)
        if sha in seen_sha:
            raise AdditionError(f"additions[{i}] duplicates an earlier source")
        seen_sha.add(sha)
        for label in labels:
            if label in seen_labels:
                raise AdditionError(f"additions[{i}] duplicates template label {label}")
            seen_labels.add(label)
        try:
            pack.validate_display_pair(src, dst, f"additions[{i}]")
            extra_rules.validate_extra_tokens(src, dst, f"additions[{i}]")
            if labels:
                pack.validate_template_syntax(dst, f"additions[{i}]")
        except (pack.PackBuildError, extra_rules.ExtraTokenError) as exc:
            raise AdditionError(str(exc)) from exc
        out.append({"source": src, "translation": dst, "template_labels": labels, "source_sha256": sha})
    return out


def apply_additions(doc: dict, additions: list[dict]) -> tuple[dict, dict]:
    if not isinstance(doc, dict) or doc.get("schema") != TRANSLATIONS_SCHEMA:
        raise AdditionError(f"translations schema must be {TRANSLATIONS_SCHEMA}")
    if doc.get("language") != "zh-Hans" or doc.get("source_language") != "ja-JP":
        raise AdditionError("translations language must be zh-Hans / ja-JP")
    entries = doc.get("entries")
    if not isinstance(entries, list):
        raise AdditionError("translations entries must be an array")

    existing_display: dict[str, int] = {}
    existing_template: dict[str, int] = {}
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise AdditionError(f"entries[{idx}] must be an object")
        layer = entry.get("layer")
        if layer == "display":
            sha = entry.get("source_sha256")
            if isinstance(sha, str):
                existing_display[sha] = idx
        elif layer == "template":
            label = entry.get("label")
            if isinstance(label, str):
                existing_template[label] = idx

    out_entries = list(entries)
    added_display = added_template = skipped_display = skipped_template = 0
    for i, addition in enumerate(additions):
        sha = addition["source_sha256"]
        dst = addition["translation"]
        if sha in existing_display:
            old = out_entries[existing_display[sha]].get("translation")
            if old != dst:
                raise AdditionError(
                    f"display entry {sha[:12]} already exists with a different translation")
            skipped_display += 1
        else:
            existing_display[sha] = len(out_entries)
            out_entries.append({"layer": "display", "source_sha256": sha,
                                "translation": dst, "status": "approved"})
            added_display += 1
        for label in addition["template_labels"]:
            if label in existing_template:
                old = out_entries[existing_template[label]].get("translation")
                if old != dst:
                    raise AdditionError(
                        f"template entry {label} already exists with a different translation")
                skipped_template += 1
            else:
                existing_template[label] = len(out_entries)
                out_entries.append({"layer": "template", "label": label,
                                    "translation": dst, "status": "approved"})
                added_template += 1

    new_doc = dict(doc)
    new_doc["entries"] = out_entries
    report = {
        "schema": REPORT_SCHEMA,
        "additions_total": len(additions),
        "added_display": added_display,
        "added_template": added_template,
        "skipped_display": skipped_display,
        "skipped_template": skipped_template,
        "entries_before": len(entries),
        "entries_after": len(out_entries),
    }
    return new_doc, report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--translations", required=True)
    parser.add_argument("--additions", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--report")
    args = parser.parse_args(argv)
    try:
        doc = json.loads(Path(args.translations).read_text(encoding="utf-8"))
        additions = load_additions(args.additions)
        new_doc, report = apply_additions(doc, additions)
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(new_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.report:
            rp = Path(args.report)
            rp.parent.mkdir(parents=True, exist_ok=True)
            rp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (AdditionError, OSError, json.JSONDecodeError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
