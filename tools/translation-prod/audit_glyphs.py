#!/usr/bin/env python3
"""Audit glyph coverage of translated strings against the bundled Noto font.

This script needs `fontTools`; run it with plain `python3` (without -I) if
fontTools is installed in site-packages:

  python3 tools/translation-prod/audit_glyphs.py \
      --translations payload/translations/zh_Hans.json \
      --font _local/stage1/NotoSansCJKsc-Regular.otf \
      [--report _local/stage4/prod/glyph_audit.json]

Output contains only counts and missing code points (no source strings).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    from fontTools.ttLib import TTFont
except ImportError as exc:  # pragma: no cover
    raise SystemExit("fontTools is required; run with plain python3 (not -I)") from exc

SKIP_CODEPOINTS = {0x09, 0x0A, 0x0D, 0x20, 0xA0, 0xFEFF}


def load_cmap(font_path: str) -> set[int]:
    font = TTFont(font_path, lazy=True)
    cmap: set[int] = set()
    for table in font["cmap"].tables:
        if table.isUnicode():
            cmap.update(table.cmap.keys())
    font.close()
    return cmap


def audit_entries(entries: list[dict], cmap: set[int]) -> dict:
    missing: dict[int, int] = {}
    checked = 0
    for entry in entries:
        text = entry.get("translation")
        if not isinstance(text, str):
            continue
        for ch in text:
            cp = ord(ch)
            if cp in SKIP_CODEPOINTS:
                continue
            checked += 1
            if cp not in cmap:
                missing[cp] = missing.get(cp, 0) + 1
    return {
        "schema": "kosuzu.glyph_audit.v1",
        "entries": len(entries),
        "checked_code_points": checked,
        "missing_distinct": len(missing),
        "missing": [{"codepoint": f"U+{cp:04X}", "count": n}
                    for cp, n in sorted(missing.items())],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--translations", required=True)
    parser.add_argument("--font", required=True)
    parser.add_argument("--report")
    args = parser.parse_args(argv)
    doc = json.loads(Path(args.translations).read_text(encoding="utf-8"))
    entries = doc.get("entries", [])
    report = audit_entries(entries, load_cmap(args.font))
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.report:
        path = Path(args.report)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["missing_distinct"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
