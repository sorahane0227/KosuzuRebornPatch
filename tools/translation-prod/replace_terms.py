#!/usr/bin/env python3
"""Apply reviewed global terminology replacements to an approved translation payload.

The payload contains only translations plus display source hashes or template
labels.  Source strings come from the local, gitignored inventory.  Every
modified entry is re-validated with the same display-pair and extra-token
checks used by the translation-pack builder.  Rules can be limited by source
context (``source_contains`` or ``source_exact``), by layer, and — for
template entries — by exact label (``label_exact``).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
PACK_DIR = TOOLS_DIR.parent / "translation-pack"
for _path in (str(TOOLS_DIR), str(PACK_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)
import build_translation_pack as pack  # noqa: E402
import rules as extra_rules  # noqa: E402

RULES_SCHEMA = "kosuzu.term_replacement_rules.v1"
REPORT_SCHEMA = "kosuzu.term_replacement_report.v1"
TRANSLATIONS_SCHEMA = "kosuzu.translations.v1"
INVENTORY_SCHEMA = "kosuzu.translation_inventory.v1"
ALLOWED_FLAGS = {"J", "U"}


class TermReplaceError(ValueError):
    pass


def load_rules(source: str | Path | dict) -> list[dict]:
    doc = json.loads(Path(source).read_text(encoding="utf-8")) if isinstance(source, (str, Path)) else source
    if not isinstance(doc, dict) or doc.get("schema") != RULES_SCHEMA:
        raise TermReplaceError(f"rules schema must be {RULES_SCHEMA}")
    raw = doc.get("rules")
    if not isinstance(raw, list) or not raw:
        raise TermReplaceError("rules must be a non-empty array")
    out: list[dict] = []
    seen: set[str] = set()
    for i, rule in enumerate(raw):
        if not isinstance(rule, dict):
            raise TermReplaceError(f"rules[{i}] must be an object")
        rid = rule.get("id")
        if not isinstance(rid, str) or not rid or rid in seen:
            raise TermReplaceError(f"rules[{i}].id must be a unique non-empty string")
        seen.add(rid)
        old = rule.get("replace")
        new = rule.get("with")
        if not isinstance(old, str) or not old or not isinstance(new, str) or not new:
            raise TermReplaceError(f"rules[{i}] needs non-empty string replace/with")
        if old == new:
            raise TermReplaceError(f"rules[{i}]: replace and with must differ")
        contains = rule.get("source_contains")
        exact = rule.get("source_exact")
        if contains is not None and (not isinstance(contains, list) or not all(isinstance(x, str) and x for x in contains)):
            raise TermReplaceError(f"rules[{i}].source_contains must be an array of non-empty strings")
        if exact is not None and (not isinstance(exact, list) or not all(isinstance(x, str) and x for x in exact)):
            raise TermReplaceError(f"rules[{i}].source_exact must be an array of non-empty strings")
        label_exact = rule.get("label_exact")
        if label_exact is not None and (not isinstance(label_exact, list) or not all(isinstance(x, str) and x for x in label_exact)):
            raise TermReplaceError(f"rules[{i}].label_exact must be an array of non-empty strings")
        layers = rule.get("layers", ["display", "template"])
        if not isinstance(layers, list) or not layers or any(x not in ("display", "template") for x in layers):
            raise TermReplaceError(f"rules[{i}].layers must contain display/template")
        out.append({"id": rid, "replace": old, "with": new,
                    "source_contains": contains or [], "source_exact": exact or [],
                    "label_exact": label_exact or [], "layers": layers})
    return out


def rule_matches_source(rule: dict, source: str) -> bool:
    if rule["source_contains"] and not any(s in source for s in rule["source_contains"]):
        return False
    if rule["source_exact"] and source not in rule["source_exact"]:
        return False
    return True


def rule_matches_label(rule: dict, layer: str, label: str | None) -> bool:
    label_exact = rule.get("label_exact") or []
    if not label_exact:
        return True
    return layer == "template" and label in label_exact


def rewrite_text(source: str, translation: str, rules: list[dict],
                 layer: str = "display", label: str | None = None) -> tuple[str, dict[str, int]]:
    """Return (new_translation, {rule_id: occurrences})."""
    text = translation
    counts: dict[str, int] = {}
    for rule in rules:
        if layer not in rule["layers"]:
            continue
        if not rule_matches_source(rule, source):
            continue
        if not rule_matches_label(rule, layer, label):
            continue
        n = text.count(rule["replace"])
        if n:
            counts[rule["id"]] = counts.get(rule["id"], 0) + n
            text = text.replace(rule["replace"], rule["with"])
    return text, counts


def source_maps(inventory: dict) -> tuple[dict[str, str], dict[str, list[str]]]:
    if not isinstance(inventory, dict) or inventory.get("schema") != INVENTORY_SCHEMA:
        raise TermReplaceError(f"inventory schema must be {INVENTORY_SCHEMA}")
    display: dict[str, str] = {}
    labels: dict[str, set[str]] = defaultdict(set)
    for item in inventory.get("items", []):
        sha = item.get("source_sha256")
        source = item.get("source")
        if not isinstance(sha, str) or not isinstance(source, str):
            raise TermReplaceError("inventory item missing source/source_sha256")
        display[sha] = source
        for label in item.get("template_labels", []) or []:
            if isinstance(label, str) and label:
                labels[label].add(source)
    return display, {k: sorted(v) for k, v in labels.items()}


def replace_terms(doc: dict, inventory: dict, rules: list[dict]) -> tuple[dict, dict]:
    if not isinstance(doc, dict) or doc.get("schema") != TRANSLATIONS_SCHEMA:
        raise TermReplaceError(f"translations schema must be {TRANSLATIONS_SCHEMA}")
    if doc.get("language") != "zh-Hans" or doc.get("source_language") != "ja-JP":
        raise TermReplaceError("translations language must be zh-Hans / ja-JP")
    entries = doc.get("entries")
    if not isinstance(entries, list):
        raise TermReplaceError("translations entries must be an array")
    display_sources, label_sources = source_maps(inventory)

    out_entries = []
    changed_entries = 0
    per_rule: dict[str, dict[str, int]] = {r["id"]: {"changed_entries": 0, "occurrences": 0} for r in rules}
    changed_layers = {"display": 0, "template": 0}
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise TermReplaceError(f"entries[{idx}] must be an object")
        layer = entry.get("layer")
        translation = entry.get("translation")
        if layer not in ("display", "template") or not isinstance(translation, str):
            raise TermReplaceError(f"entries[{idx}] invalid layer/translation")
        if layer == "display":
            sha = entry.get("source_sha256")
            if sha not in display_sources:
                # Sources with no Japanese (for example "Ver.{0}") are outside
                # the inventory; allow them only when no rule could touch them.
                if any(layer in r["layers"] and r["replace"] in translation for r in rules):
                    raise TermReplaceError(f"entries[{idx}] display source hash missing from inventory")
                out_entries.append(entry)
                continue
            sources = [display_sources[sha]]
        else:
            label = entry.get("label")
            if label not in label_sources:
                if any(layer in r["layers"] and r["replace"] in translation for r in rules):
                    raise TermReplaceError(f"entries[{idx}] template label missing from inventory")
                out_entries.append(entry)
                continue
            sources = label_sources[label]
        new_translation = translation
        matched_rules: set[str] = set()
        matched_sources: list[str] = []
        # Rewrite once using a source variant that matches at least one rule.
        label = entry.get("label") if layer == "template" else None
        for source in sources:
            candidate, counts = rewrite_text(source, translation, rules, layer, label)
            if counts:
                new_translation = candidate
                matched_rules.update(counts)
                matched_sources.append(source)
        if not matched_rules:
            out_entries.append(entry)
            continue
        # Validate against every source variant (labels may in principle have
        # more than one row; whitespace variants still validate identically).
        for source in sources:
            try:
                pack.validate_display_pair(source, new_translation, f"entries[{idx}]")
                extra_rules.validate_extra_tokens(source, new_translation, f"entries[{idx}]")
                if layer == "template":
                    pack.validate_template_syntax(new_translation, f"entries[{idx}]")
            except (pack.PackBuildError, extra_rules.ExtraTokenError) as exc:
                raise TermReplaceError(str(exc)) from exc
        for rid in matched_rules:
            per_rule[rid]["changed_entries"] += 1
            occurrences = sum(
                rewrite_text(source, translation, [r for r in rules if r["id"] == rid], layer, label)[1].get(rid, 0)
                for source in matched_sources
            )
            per_rule[rid]["occurrences"] += occurrences
        changed_entries += 1
        changed_layers[layer] += 1
        new_entry = dict(entry)
        new_entry["translation"] = new_translation
        out_entries.append(new_entry)

    new_doc = dict(doc)
    new_doc["entries"] = out_entries
    report = {
        "schema": REPORT_SCHEMA,
        "entries_scanned": len(entries),
        "entries_changed": changed_entries,
        "changed_by_layer": changed_layers,
        "rules": [{"id": r["id"], **per_rule[r["id"]]} for r in rules],
    }
    return new_doc, report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--translations", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--rules", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--report")
    args = parser.parse_args(argv)
    try:
        doc = json.loads(Path(args.translations).read_text(encoding="utf-8"))
        inventory = json.loads(Path(args.inventory).read_text(encoding="utf-8"))
        rules = load_rules(args.rules)
        new_doc, report = replace_terms(doc, inventory, rules)
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(new_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.report:
            rp = Path(args.report)
            rp.parent.mkdir(parents=True, exist_ok=True)
            rp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (TermReplaceError, OSError, json.JSONDecodeError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
