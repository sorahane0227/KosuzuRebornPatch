"""Shared validation for story batch results (aligned translation arrays)."""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[1] / "translation-prod"
PACK_DIR = Path(__file__).resolve().parents[1] / "translation-pack"
for _path in (str(TOOLS_DIR), str(PACK_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)
import build_translation_pack as pack  # noqa: E402
import rules  # noqa: E402

KANA_RE = re.compile(r"[\u3040-\u30ff\uff66-\uff9f]")
JP_RE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f]")
RESULT_SCHEMA = "kosuzu.story_batch_result.v1"


class StoryResultError(ValueError):
    pass


def sha256_u16(text: str) -> str:
    return hashlib.sha256(text.encode("utf-16-le")).hexdigest()


def translation_unchanged_jp(source: str, value: str) -> bool:
    return source == value and JP_RE.search(source) is not None


def validate_story_result(batch: dict, result: dict, protected: list[str] | None = None,
                          forbid_style_tags: bool = False) -> dict:
    errors: list[dict] = []
    warnings: list[dict] = []
    items = batch.get("items", [])
    values = result.get("translations") if isinstance(result, dict) else None
    if not isinstance(values, list):
        return {"errors": [{"index": None, "error": "translations must be an array aligned with batch items"}],
                "warnings": [], "done": 0, "total": len(items)}
    if len(values) != len(items):
        errors.append({"index": None, "error": f"expected {len(items)} translations, got {len(values)}"})
    protected_set = set(protected or [])
    done = 0
    for index, item in enumerate(items):
        if index >= len(values):
            break
        value = values[index]
        if not isinstance(value, str) or not value.strip():
            errors.append({"index": index, "error": "empty or non-string translation"})
            continue
        source = item["source"]
        try:
            pack.validate_display_pair(source, value, f"item {index}")
            rules.validate_extra_tokens(source, value, f"item {index}")
        except (pack.PackBuildError, rules.ExtraTokenError) as exc:
            errors.append({"index": index, "error": str(exc)})
            continue
        if "\n" in value or "\r" in value:
            errors.append({"index": index, "error": "newline characters are not allowed in a single story line"})
            continue
        if forbid_style_tags and "<style=" in value:
            errors.append({"index": index, "error": "style tags are not allowed in story style-pass output"})
            continue
        if KANA_RE.search(value):
            kept = [t for t in protected_set if t and t in source and t in value]
            if not kept:
                warnings.append({"index": index, "warning": "kana_remaining"})
        if translation_unchanged_jp(source, value):
            warnings.append({"index": index, "warning": "unchanged_jp_source"})
        if source != source.strip() and value.strip() == value:
            warnings.append({"index": index, "warning": "edge_whitespace_changed"})
        if protected_set:
            if source in protected_set:
                errors.append({"index": index, "error": "source is protected and must not be translated"})
            else:
                missing = [t for t in protected_set if len(t) >= 2 and t in source and t not in value]
                if missing:
                    warnings.append({"index": index, "warning": f"protected_substring_changed:{len(missing)}"})
        done += 1
    return {"errors": errors, "warnings": warnings, "done": done, "total": len(items)}


def load_json(path: Path | str):
    return json.loads(Path(path).read_text(encoding="utf-8"))
