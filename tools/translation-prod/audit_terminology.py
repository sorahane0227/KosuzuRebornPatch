#!/usr/bin/env python3
"""Audit controlled glossary terms in a kosuzu.translations.v1 payload.

This is a guard against terminology regressions (for example an old term being
reintroduced by a later term-replacement run). It inspects only the localized
Chinese text, never Japanese source strings, so it is safe to run in CI.

Rules:
  error  legacy_club       俱乐部 outside the protected proper noun 秘封俱乐部
  error  legacy_spot       景点 (replaced by 地标)
  error  bare_hakoniwa     箱庭 not preceded by 幻想 (replaced by 幻想箱庭)
  warn   narrative_heroine 女主角 as an ordinary narrative word; system Heroine
                           terminology must use 少女. Occurrences are listed for
                           manual narrative review rather than auto-failing.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "kosuzu.terminology_audit.v1"

RULES = (
    ("legacy_club", "error", re.compile(r"(?<!秘封)俱乐部"),
     "俱乐部 outside 秘封俱乐部; expected 同好圈"),
    ("legacy_spot", "error", re.compile(r"景点"),
     "景点 was replaced by 地标"),
    ("bare_hakoniwa", "error", re.compile(r"(?<!幻想)箱庭"),
     "箱庭 was replaced by 幻想箱庭"),
    ("narrative_heroine", "warn", re.compile(r"女主角"),
     "narrative use of 女主角; confirm it is not the system Heroine term (少女)"),
)


def audit_document(doc: dict) -> dict:
    if doc.get("schema") != "kosuzu.translations.v1":
        raise ValueError("expected schema kosuzu.translations.v1")
    entries = doc.get("entries")
    if not isinstance(entries, list):
        raise ValueError("entries must be a list")
    issues: list[dict] = []
    counts = {name: 0 for name, _, _, _ in RULES}
    for idx, entry in enumerate(entries):
        text = entry.get("translation")
        if not isinstance(text, str):
            continue
        base = {"index": idx, "layer": entry.get("layer")}
        if entry.get("layer") == "display":
            base["source_sha256"] = entry.get("source_sha256")
        else:
            base["label"] = entry.get("label")
        for name, severity, pattern, message in RULES:
            hits = len(pattern.findall(text))
            if not hits:
                continue
            counts[name] += hits
            issues.append({
                **base,
                "rule": name,
                "severity": severity,
                "count": hits,
                "message": message,
            })
    errors = sum(1 for i in issues if i["severity"] == "error")
    warnings = sum(1 for i in issues if i["severity"] == "warn")
    return {
        "schema": SCHEMA,
        "entries_scanned": len(entries),
        "counts": counts,
        "issues": issues,
        "error_count": errors,
        "warning_count": warnings,
        "ok": errors == 0,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Audit controlled glossary terms in translations")
    ap.add_argument("--translations", required=True, type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--strict-warnings", action="store_true")
    args = ap.parse_args(argv)
    doc = json.loads(args.translations.read_text(encoding="utf-8"))
    report = audit_document(doc)
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    if report["error_count"] or (args.strict_warnings and report["warning_count"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
