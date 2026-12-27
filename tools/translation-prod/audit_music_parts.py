#!/usr/bin/env python3
"""Audit Music_Part credit rows against the reviewed native prefix table.

The native module translates only reviewed role prefixes for labels matching
`Music_PartN_M`; the delimiter and suffix (performer/author names) are copied
unchanged.  This tool parses the same table from the C++ source so the local
coverage/drift report cannot diverge from the runtime behavior, and writes
original values only under the gitignored `_local/` directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent.parent
INVENTORY_SCHEMA = "kosuzu.translation_inventory.v1"
REPORT_SCHEMA = "kosuzu.music_part_audit.v1"
RULES_PATH = REPO_ROOT / "native" / "kosuzu_patch" / "core" / "music_part.cpp"
RULE_RE = re.compile(r'\{u"((?:[^"\\]|\\.)*)",\s*u"((?:[^"\\]|\\.)*)"\},')
DELIMITERS = (":", "：")


class MusicPartAuditError(ValueError):
    pass


def _unescape_cpp(text: str) -> str:
    out: list[str] = []
    i = 0
    escapes = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            nxt = text[i + 1]
            out.append(escapes.get(nxt, nxt))
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def load_cpp_rules(path: Path = RULES_PATH) -> list[tuple[str, str]]:
    source = path.read_text(encoding="utf-8")
    rules: list[tuple[str, str]] = []
    for match in RULE_RE.finditer(source):
        rules.append((match.group(1), match.group(2)))
    if not rules:
        raise MusicPartAuditError(f"no prefix rules found in {path.name}")
    if len({r[0] for r in rules}) != len(rules):
        raise MusicPartAuditError("duplicate source prefix in native table")
    return rules


def translate_music_part(source: str, rules: list[tuple[str, str]]) -> tuple[str | None, str]:
    best: tuple[str, str] | None = None
    for source_prefix, target_prefix in rules:
        if not source.startswith(source_prefix):
            continue
        if best is not None and len(source_prefix) <= len(best[0]):
            continue
        rest = source[len(source_prefix):]
        if not rest or rest[0] not in DELIMITERS or len(rest) <= 1:
            continue
        best = (source_prefix, target_prefix)
    if best is None:
        if any(d in source for d in DELIMITERS):
            return None, "unrecognized_prefix"
        return None, "no_delimiter"
    source_prefix, target_prefix = best
    return target_prefix + source[len(source_prefix):], "matched"


def sha256_u16(text: str) -> str:
    return hashlib.sha256(text.encode("utf-16-le")).hexdigest()


def guard_local(path: Path) -> Path:
    resolved = path.resolve()
    local = (REPO_ROOT / "_local").resolve()
    try:
        resolved.relative_to(local)
    except ValueError as exc:
        raise MusicPartAuditError(f"drift output must be inside _local/: {path}") from exc
    return resolved


def audit(inventory_path: Path, drift_out: Path | None = None,
          summary_out: Path | None = None, rules_path: Path = RULES_PATH) -> dict:
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    if not isinstance(inventory, dict) or inventory.get("schema") != INVENTORY_SCHEMA:
        raise MusicPartAuditError(f"inventory schema must be {INVENTORY_SCHEMA}")
    rules = load_cpp_rules(rules_path)
    items = [it for it in inventory.get("items", [])
             if "Music_PartN_N" in it.get("shapes", [])]
    matched = 0
    unmatched = 0
    reasons: Counter[str] = Counter()
    prefix_counts: Counter[str] = Counter()
    rows = 0
    drift_items: list[dict] = []
    for item in items:
        source = item["source"]
        rows += int(item.get("rows", 0))
        translated, reason = translate_music_part(source, rules)
        if translated is None:
            unmatched += 1
            reasons[reason] += 1
            drift_items.append({
                "id": item.get("id"),
                "source_sha256": item.get("source_sha256"),
                "reason": reason,
                "source": source,
                "rows": item.get("rows", 0),
            })
        else:
            matched += 1
            source_prefix = None
            for rule_from, _ in rules:
                if source.startswith(rule_from) and len(source) > len(rule_from) and source[len(rule_from)] in DELIMITERS:
                    if source_prefix is None or len(rule_from) > len(source_prefix):
                        source_prefix = rule_from
            if source_prefix is not None:
                prefix_counts[source_prefix] += 1
    report = {
        "schema": REPORT_SCHEMA,
        "unique_values": len(items),
        "rows": rows,
        "matched_values": matched,
        "unmatched_values": unmatched,
        "unmatched_reasons": dict(sorted(reasons.items())),
        "prefix_type_count": len(prefix_counts),
        "matched_prefix_counts": dict(sorted(prefix_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
        "rules_used": len([p for p in prefix_counts if any(r[0] == p for r in rules)]),
    }
    if drift_out is not None:
        target = guard_local(drift_out)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps({
            "schema": "kosuzu.music_part_drift.v1",
            "local_only": True,
            "unmatched_values": unmatched,
            "items": drift_items,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if summary_out is not None:
        target = guard_local(summary_out)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--drift-out")
    parser.add_argument("--summary-out")
    parser.add_argument("--rules", default=str(RULES_PATH))
    args = parser.parse_args(argv)
    try:
        report = audit(Path(args.inventory),
                       Path(args.drift_out) if args.drift_out else None,
                       Path(args.summary_out) if args.summary_out else None,
                       Path(args.rules))
    except (MusicPartAuditError, OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({k: v for k, v in report.items() if k != "matched_prefix_counts"},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
