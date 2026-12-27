#!/usr/bin/env python3
"""Build a sanitized census of remote master text for KosuzuRebornPatch.

Input is an extracted local master tar directory (589 FlatBuffer `.raw` tables
plus `SchemaHash.json`).  The tool never prints or writes original game strings
to its normal JSON output: it reports counts, field shapes, markup patterns and
hashes/identifiers only.  It optionally writes a raw canonical snapshot when
explicitly asked with --snapshot-out; inside the repository such a snapshot is
only allowed below the gitignored `_local/` directory.

Only Python standard library is required.

Usage:
  python3 tools/census/master_census.py \
      --extracted _local/stage4/census/master_extracted \
      --out _local/stage4/census/census_stats.json \
      --snapshot-out _local/stage4/census/snapshot_20261227.json
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

SCHEMA = "kosuzu.master_census.v1"
SNAPSHOT_SCHEMA = "kosuzu.master_text_snapshot.v1"

MESSAGE_MAP_FILES = {
    "MessageMap": "MessageMap.raw",
    "MessageMap-Menu": "MessageMap-Menu.raw",
    "MessageMap-Refund": "MessageMap-Refund.raw",
    "MessageMap-Rom": "MessageMap-Rom.raw",
    "ErrorMessage": "ErrorMessage.raw",
}
EXPECTED_RAW_FILES = 589

JP_RE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f]")
DIGITS_RE = re.compile(r"\d+")
TAG_RE = re.compile(r"<[^<>\n]{1,64}>")
BRACE_RE = re.compile(r"\{[^{}\n]{0,32}\}")
PRINTF_RE = re.compile(r"%(?:\d+\$)?[-+#0 ']*\d*(?:\.\d+)?[diouxXaAeEfFgGcs%]")
AT_RE = re.compile(r"@\d+")
QUESTION_RE = re.compile(r"\?\d+")
DOLLAR_RE = re.compile(r"\$[A-Za-z][A-Za-z0-9_]*")
MAX_STRING_SCAN_LEN = 32768
MAX_TAG_PATTERNS = 24

# ---- FlatBuffers / string scanning (stdlib only) ----


class CensusError(ValueError):
    pass


def u16(b: bytes, o: int) -> int:
    return struct.unpack_from("<H", b, o)[0]


def i32(b: bytes, o: int) -> int:
    return struct.unpack_from("<i", b, o)[0]


def u32(b: bytes, o: int) -> int:
    return struct.unpack_from("<I", b, o)[0]


def vfield(b: bytes, tab: int, slot: int) -> int | None:
    vt = tab - i32(b, tab)
    off = u16(b, vt + 4 + 2 * slot)
    return tab + off if off else None


def fstring(b: bytes, tab: int, slot: int) -> str:
    p = vfield(b, tab, slot)
    if p is None:
        return ""
    if p + 4 > len(b):
        raise CensusError("string field out of bounds")
    s = p + u32(b, p)
    if s + 4 > len(b):
        raise CensusError("string out of bounds")
    n = u32(b, s)
    if s + 4 + n > len(b):
        raise CensusError("string out of bounds")
    return b[s + 4:s + 4 + n].decode("utf-8", "replace")


def parse_map_pairs(data: bytes) -> list[tuple[str, str]]:
    """Parse entry vector fields slot1 and slot2 as UTF-8 strings.

    For the four MessageMap tables slot1=Label and slot2=Value.  For
    ErrorMessage slot1=ErrorTitle and slot2=ErrorMessage (both displayed).
    """
    if len(data) < 16:
        raise CensusError("FlatBuffer too short")
    if data[4:8] != b"D4AO":
        raise CensusError("FlatBuffer identifier is not D4AO")
    root = u32(data, 0)
    p = vfield(data, root, 0)
    if p is None:
        return []
    vec = p + u32(data, p)
    if vec + 4 > len(data):
        raise CensusError("vector out of bounds")
    count = u32(data, vec)
    out: list[tuple[str, str]] = []
    for idx in range(count):
        ep = vec + 4 + 4 * idx
        if ep + 4 > len(data):
            raise CensusError("entry offset out of bounds")
        tab = ep + u32(data, ep)
        out.append((fstring(data, tab, 1), fstring(data, tab, 2)))
    return out


def _is_printable_text(s: str) -> bool:
    for ch in s:
        u = ord(ch)
        if ch in "\n\r\t":
            continue
        if u < 0x20 or u == 0x7F or 0x80 <= u <= 0x9F:
            return False
    return True


def scan_flatbuffer_strings(data: bytes) -> list[str]:
    """Best-effort scanner for FlatBuffer length-prefixed UTF-8 strings.

    It looks for `u32 length + UTF-8 bytes + NUL`, accepts printable UTF-8
    (including newlines/tabs and full-width space), and advances past hits.
    For non-message master tables this may include non-display labels or
    internal names; classification below is intentionally conservative.
    """
    out: list[str] = []
    n = len(data)
    i = 0
    while i + 5 <= n:
        ln = u32(data, i)
        if 1 <= ln <= MAX_STRING_SCAN_LEN and i + 4 + ln < n and data[i + 4 + ln] == 0:
            try:
                s = data[i + 4:i + 4 + ln].decode("utf-8")
            except UnicodeDecodeError:
                s = ""
            if s and _is_printable_text(s):
                out.append(s)
                i += 4 + ln + 1
                continue
        i += 1
    return out


# ---- Classification rules ----

PROTECTED_SHAPES = {
    "Music_Title_N",
    "Music_TitleYomi_N",
    "Music_OriginalName_N",
    "Music_Circle_N",
    "Music_Vocal_N",
    "Music_PartN_N",
    "Music_IllustratorName_N",
    "Card_IllustratorName_N",
    "Heroine_IllustratorName_N",
    "CreaterName_CreaterName_N",
}

STORY_SHAPES = {
    "Card_FlavorText_N",
    "Card_GachaMessage_N",
    "Character_LoginMessageN_N",
    "Heroine_FlavorText_N",
    "Heroine_MenuTextN_N",
    "SpotObject_ReconstructionMesssage_N",
    "Spot_FirstFlavorText_N",
    "Spot_MapFlavorText_N",
}

# Non-Yomi fields that are UI/system labels, menus, tutorials or help.  All
# NameYomi / TitleYomi-ish readings are classified as aux_reading first;
# protected shapes take precedence over everything.
UI_SHAPES = {
    "BookVoiceCategory_Name_N",
    "ClubPosition_Name_N",
    "ClubRole_Name_N",
    "DanmakuPassActivationKey_Description_N",
    "DanmakuPassActivationKey_Name_N",
    "DanmakuPassType_Name_N",
    "DownloadBG_Description_N",
    "DownloadBG_Name_N",
    "ExpeditionChallengeType_Description_N",
    "ExpeditionFilterType_Description_N",
    "GachaProductType_Name_N",
    "GachaRarityLabel_Name_N",
    "GachaTicketType_Description_N",
    "GachaTicketType_Name_N",
    "ImageHelp_Description_N",
    "ImageHelp_Name_N",
    "MissionCategoryID_Name_N",
    "MissionTypeID_Name_N",
    "PurchaseButtonID_Name_N",
    "SelectTicketType_Description_N",
    "SelectTicketType_Name_N",
    "ShopCategoryID_Name_N",
    "SortFilterString_Name_N",
    "TransitionID_Name_N",
    "TutorialAdv_Msg_N",
    "TutorialRGame_Msg_N",
}

CATEGORY_ORDER = [
    "protected",
    "pending_voice_actor_names",
    "pending_raid_bot_names",
    "aux_reading",
    "internal_non_display",
    "ui_system_help",
    "story_dialogue",
    "tweets_narrative",
    "content_metadata",
    "unclassified_raw",
]
CATEGORY_RANK = {name: idx for idx, name in enumerate(CATEGORY_ORDER)}
TRANSLATABLE_CATEGORIES = [
    "ui_system_help",
    "story_dialogue",
    "tweets_narrative",
    "content_metadata",
]


def normalize_shape(label: str) -> str:
    return DIGITS_RE.sub("N", label)


def classify_shape(shape: str) -> str:
    if shape in PROTECTED_SHAPES:
        return "protected"
    if shape == "Character_ActorName_N":
        return "pending_voice_actor_names"
    if "Yomi" in shape:
        return "aux_reading"
    if shape in STORY_SHAPES:
        return "story_dialogue"
    if "Tweet" in shape:
        return "tweets_narrative"
    if shape in UI_SHAPES:
        return "ui_system_help"
    return "content_metadata"


def classify_raw_file(file_name: str) -> str | None:
    if re.match(r"^CharacterVoiceMotionText(?:-\d+)?\.raw$", file_name):
        return "story_dialogue"
    if re.match(r"^CharacterParameter\.raw$", file_name):
        return "story_dialogue"
    if re.match(r"^BingoCharacterMessage(?:-\d+)?\.raw$", file_name):
        return "story_dialogue"
    if re.match(r"^GpxTemplate(?:-\d+)?\.raw$", file_name):
        return "ui_system_help"
    if re.match(r"^EventRaidBot(?:-\d+)?\.raw$", file_name):
        return "pending_raid_bot_names"
    if re.match(r"^BarrageData(?:-\d+)?\.raw$", file_name):
        return "internal_non_display"
    if re.match(r"^(?:Boss|Danmaku)\.raw$", file_name):
        return "internal_non_display"
    return None


def has_jp(s: str) -> bool:
    return JP_RE.search(s) is not None


def jp_char_count(s: str) -> int:
    return len(JP_RE.findall(s))


def make_basic_stats(values: set[str]) -> dict[str, int]:
    return {
        "unique_strings": len(values),
        "unique_chars": sum(len(v) for v in values),
        "unique_jp_chars": sum(jp_char_count(v) for v in values),
    }


def _pick_category(categories: set[str]) -> str:
    return min(categories, key=lambda c: CATEGORY_RANK.get(c, 999))


def build_census(extracted_dir: Path) -> tuple[dict, dict]:
    """Return (sanitized_stats, raw_snapshot) for an extracted master dir."""
    if not extracted_dir.is_dir():
        raise CensusError(f"extracted directory not found: {extracted_dir}")

    missing = [fn for fn in MESSAGE_MAP_FILES.values() if not (extracted_dir / fn).is_file()]
    if missing:
        raise CensusError("missing required map file(s): " + ", ".join(missing))

    raw_files = sorted(extracted_dir.glob("*.raw"))
    if len(raw_files) != EXPECTED_RAW_FILES:
        raise CensusError(
            f"expected {EXPECTED_RAW_FILES} .raw files, found {len(raw_files)}"
        )

    map_stats: dict[str, dict] = {}
    map_all_jp: set[str] = set()
    map_all_values: set[str] = set()
    map_value_categories: dict[str, set[str]] = defaultdict(set)
    shape_stats: dict[str, dict] = defaultdict(
        lambda: {
            "shape": "",
            "category": "",
            "rows": 0,
            "jp_rows": 0,
            "values": set(),
            "jp_values": set(),
            "jp_row_chars": 0,
        }
    )
    category_rows: Counter[str] = Counter()
    category_row_chars: Counter[str] = Counter()
    category_jp_chars: Counter[str] = Counter()
    protected_values_raw: set[str] = set()
    nonprotected_map_jp_raw: set[str] = set()
    protected_value_shapes: dict[str, set[str]] = defaultdict(set)
    nonprotected_value_shapes: dict[str, set[str]] = defaultdict(set)
    snapshot_maps: dict[str, list] = {}
    map_value_row_categories: dict[str, set[str]] = defaultdict(set)

    for map_name, file_name in MESSAGE_MAP_FILES.items():
        pairs = parse_map_pairs((extracted_dir / file_name).read_bytes())
        is_error = map_name == "ErrorMessage"
        is_message_map = map_name == "MessageMap"
        entry_count = len(pairs)
        value_fields = 0
        jp_rows = 0
        jp_row_chars = 0
        unique_all: set[str] = set()
        unique_jp: set[str] = set()
        snapshot_entries: list[dict] = []

        for first, second in pairs:
            if is_error:
                snapshot_entries.append({"title": first, "message": second})
                vals = [v for v in (first, second) if v]
            else:
                snapshot_entries.append({"label": first, "value": second})
                vals = [second] if second else []
            if is_message_map:
                shape = normalize_shape(first)
                cat = classify_shape(shape)
                st = shape_stats[shape]
                st["shape"] = shape
                st["category"] = cat
            else:
                # Menu/Refund/Rom MessageMaps and ErrorMessage are UI/help text.
                shape = ""
                cat = "ui_system_help"
                st = None
            for val in vals:
                value_fields += 1
                unique_all.add(val)
                map_all_values.add(val)
                map_value_categories[val].add(cat)
                map_value_row_categories[val].add(cat)
                if has_jp(val):
                    jp_rows += 1
                    jp_row_chars += len(val)
                    unique_jp.add(val)
                    map_all_jp.add(val)
                    if is_message_map:
                        st["rows"] += 1
                        st["values"].add(val)
                        st["jp_rows"] += 1
                        st["jp_values"].add(val)
                        st["jp_row_chars"] += len(val)
                    category_rows[cat] += 1
                    category_row_chars[cat] += len(val)
                    category_jp_chars[cat] += jp_char_count(val)
                    if cat == "protected":
                        protected_values_raw.add(val)
                        if is_message_map:
                            protected_value_shapes[val].add(shape)
                    else:
                        nonprotected_map_jp_raw.add(val)
                        if is_message_map:
                            nonprotected_value_shapes[val].add(shape)
                elif is_message_map:
                    st["rows"] += 1
                    st["values"].add(val)

        snapshot_maps[map_name] = snapshot_entries
        map_stats[map_name] = {
            "entries": entry_count,
            "nonempty_value_fields": value_fields,
            "all_unique_values": len(unique_all),
            "jp_value_rows": jp_rows,
            "jp_row_chars": jp_row_chars,
            "jp_unique_strings": len(unique_jp),
            "jp_unique_chars": sum(len(v) for v in unique_jp),
        }

    # Raw tables: generic FlatBuffer string scanner.  Messages maps are included
    # in the 589 raw files, so scanning all gives global unique coverage.
    raw_file_stats: list[dict] = []
    raw_all_occurrences = 0
    raw_all_occurrence_chars = 0
    raw_all_jp: set[str] = set()
    raw_new_jp: set[str] = set()
    raw_new_categories: dict[str, set[str]] = defaultdict(set)
    raw_only_by_file: dict[str, list[str]] = {}
    files_with_jp = 0
    raw_map_files = set(MESSAGE_MAP_FILES.values())

    for path in raw_files:
        strings = scan_flatbuffer_strings(path.read_bytes())
        jp_list = [s for s in strings if has_jp(s)]
        if not jp_list:
            continue
        files_with_jp += 1
        jp_unique = set(jp_list)
        new_unique = jp_unique - map_all_jp
        raw_all_occurrences += len(jp_list)
        raw_all_occurrence_chars += sum(len(s) for s in jp_list)
        raw_all_jp.update(jp_unique)
        raw_new_jp.update(new_unique)
        raw_only_cat = classify_raw_file(path.name)
        if new_unique:
            cat = raw_only_cat or "unclassified_raw"
            raw_new_categories[cat].update(new_unique)
            raw_only_by_file[path.name] = sorted(new_unique)
            if path.name in raw_map_files:
                raise CensusError(f"unexpected raw-only strings in map file {path.name}")
        raw_file_stats.append(
            {
                "file": path.name,
                "jp_occurrences": len(jp_list),
                "jp_occurrences_chars": sum(len(s) for s in jp_list),
                "jp_unique": len(jp_unique),
                "jp_unique_chars": sum(len(s) for s in jp_unique),
                "new_unique": len(new_unique),
                "new_unique_chars": sum(len(s) for s in new_unique),
                "raw_only_category": raw_only_cat if new_unique else None,
            }
        )

    # Assign every global unique JP string a primary category.  Map-derived
    # values follow category priority; raw-only values follow their table rule.
    all_jp = map_all_jp | raw_new_jp
    if raw_all_jp != all_jp:
        # Some map string may not have been found by the raw scanner; keep the
        # union so reported global totals remain conservative.
        all_jp |= raw_all_jp
    value_category: dict[str, str] = {}
    for v in sorted(all_jp):
        cats = set(map_value_categories.get(v, set()))
        if v in raw_new_jp:
            for cat, vals in raw_new_categories.items():
                if v in vals:
                    cats.add(cat)
        if not cats:
            cats.add("unclassified_raw")
        value_category[v] = _pick_category(cats)

    category_values: dict[str, set[str]] = defaultdict(set)
    for v, cat in value_category.items():
        category_values[cat].add(v)

    category_stats: dict[str, dict] = {}
    for cat in CATEGORY_ORDER:
        vals = category_values.get(cat, set())
        st = make_basic_stats(vals)
        st.update(
            {
                "map_rows": category_rows.get(cat, 0),
                "map_row_chars": category_row_chars.get(cat, 0),
                "map_row_jp_chars": category_jp_chars.get(cat, 0),
            }
        )
        if vals:
            category_stats[cat] = st

    global_stats = {
        "entries": sum(m["entries"] for m in map_stats.values()),
        "nonempty_value_fields": sum(m["nonempty_value_fields"] for m in map_stats.values()),
        "all_unique_values": len(map_all_values),
        "map_jp_rows": sum(m["jp_value_rows"] for m in map_stats.values()),
        "map_jp_row_chars": sum(m["jp_row_chars"] for m in map_stats.values()),
        "map_jp_unique_strings": len(map_all_jp),
        "map_jp_unique_chars": sum(len(v) for v in map_all_jp),
        "global_unique_jp_strings": len(all_jp),
        "global_unique_jp_chars": sum(len(v) for v in all_jp),
    }

    translatable_values: set[str] = set()
    for cat in TRANSLATABLE_CATEGORIES:
        translatable_values |= category_values.get(cat, set())
    translatable_stats = make_basic_stats(translatable_values)

    # Protected per-field breakdown.
    protected_shapes: list[dict] = []
    for shape in sorted(PROTECTED_SHAPES):
        st = shape_stats.get(shape)
        if not st or not st["jp_values"]:
            continue
        vals = st["jp_values"]
        protected_shapes.append(
            {
                "shape": shape,
                "jp_rows": st["jp_rows"],
                "jp_unique_strings": len(vals),
                "jp_unique_chars": sum(len(v) for v in vals),
                "jp_unique_jp_chars": sum(jp_char_count(v) for v in vals),
            }
        )

    # Collision audit (no original values emitted).
    protected_values = category_values.get("protected", set())
    protected_sub_min2 = sorted(
        (v for v in protected_values if len(v) >= 2), key=len, reverse=True
    )
    exact_collisions_raw = protected_values_raw & nonprotected_map_jp_raw
    exact_pair_counter: Counter[str] = Counter()
    for value in exact_collisions_raw:
        for protected_shape in protected_value_shapes.get(value, set()):
            for other_shape in nonprotected_value_shapes.get(value, set()):
                exact_pair_counter[f"{protected_shape}->{other_shape}"] += 1
    exact_without_shape = len(
        exact_collisions_raw
        - {v for v in exact_collisions_raw if nonprotected_value_shapes.get(v)}
    )
    substring_by_cat: dict[str, int] = {}
    substring_total = 0
    for cat in TRANSLATABLE_CATEGORIES:
        count = 0
        for v in sorted(category_values.get(cat, set())):
            hit = False
            for p in protected_sub_min2:
                if len(p) >= len(v):
                    if p == v:
                        hit = True
                        break
                    continue
                if p in v:
                    hit = True
                    break
            if hit:
                count += 1
        substring_by_cat[cat] = count
        substring_total += count

    # Source-category overlaps across map fields (counts only).
    overlap_counter: Counter[str] = Counter()
    for v, cats in map_value_categories.items():
        if len(cats) > 1:
            overlap_counter["+".join(sorted(cats))] += 1

    # Shape stats sanitized.
    shapes_out: list[dict] = []
    for shape in sorted(shape_stats):
        st = shape_stats[shape]
        vals = st["jp_values"]
        if not vals:
            continue
        shapes_out.append(
            {
                "shape": shape,
                "category": st["category"],
                "rows": st["rows"],
                "jp_rows": st["jp_rows"],
                "jp_unique_strings": len(vals),
                "jp_unique_chars": sum(len(v) for v in vals),
                "jp_row_chars": st["jp_row_chars"],
            }
        )

    # Markup / length distribution over unique translatable strings.
    markup = {
        "newline_strings": 0,
        "angle_tag_strings": 0,
        "brace_placeholder_strings": 0,
        "printf_placeholder_strings": 0,
        "at_number_strings": 0,
        "question_number_strings": 0,
        "dollar_directive_strings": 0,
        "fullwidth_space_strings": 0,
    }
    tag_patterns: Counter[str] = Counter()
    length_buckets = [
        ("1-10", 1, 10),
        ("11-25", 11, 25),
        ("26-50", 26, 50),
        ("51-100", 51, 100),
        ("101-300", 101, 300),
        ("301-1000", 301, 1000),
        ("1000+", 1001, None),
    ]
    bucket_stats = {
        name: {"unique_strings": 0, "unique_chars": 0}
        for name, _, _ in length_buckets
    }
    max_length = 0
    for v in translatable_values:
        ln = len(v)
        max_length = max(max_length, ln)
        if "\n" in v:
            markup["newline_strings"] += 1
        tags = TAG_RE.findall(v)
        if tags:
            markup["angle_tag_strings"] += 1
            for tag in tags:
                tag_patterns[DIGITS_RE.sub("N", tag)] += 1
        if BRACE_RE.search(v):
            markup["brace_placeholder_strings"] += 1
        if PRINTF_RE.search(v):
            markup["printf_placeholder_strings"] += 1
        if AT_RE.search(v):
            markup["at_number_strings"] += 1
        if QUESTION_RE.search(v):
            markup["question_number_strings"] += 1
        if DOLLAR_RE.search(v):
            markup["dollar_directive_strings"] += 1
        if "\u3000" in v:
            markup["fullwidth_space_strings"] += 1
        for name, lo, hi in length_buckets:
            if ln >= lo and (hi is None or ln <= hi):
                bucket_stats[name]["unique_strings"] += 1
                bucket_stats[name]["unique_chars"] += ln
                break
    markup["top_angle_tag_patterns"] = [
        {"pattern": p, "occurrences": c}
        for p, c in sorted(tag_patterns.items(), key=lambda kv: (-kv[1], kv[0]))[
            :MAX_TAG_PATTERNS
        ]
    ]

    raw_only_stats = {
        cat: make_basic_stats(vals) for cat, vals in raw_new_categories.items() if vals
    }

    stats = {
        "schema": SCHEMA,
        "source": {
            "raw_files": len(raw_files),
            "map_files": len(MESSAGE_MAP_FILES),
        },
        "global": global_stats,
        "maps": map_stats,
        "categories": {
            cat: category_stats[cat] for cat in CATEGORY_ORDER if cat in category_stats
        },
        "translatable": translatable_stats,
        "raw_scan": {
            "files_scanned": len(raw_files),
            "files_with_jp": files_with_jp,
            "jp_occurrences": raw_all_occurrences,
            "jp_occurrences_chars": raw_all_occurrence_chars,
            "jp_unique_all": len(raw_all_jp),
            "jp_unique_all_chars": sum(len(v) for v in raw_all_jp),
            "new_unique": len(raw_new_jp),
            "new_unique_chars": sum(len(v) for v in raw_new_jp),
        },
        "raw_only_stats": raw_only_stats,
        "raw_files_with_jp": raw_file_stats,
        "protected": {
            "shapes": protected_shapes,
            "exact_collisions_raw": len(exact_collisions_raw),
            "exact_collision_shape_pairs": dict(sorted(exact_pair_counter.items())),
            "exact_collisions_without_shape": exact_without_shape,
            "substring_collisions_translatable": substring_total,
            "substring_collisions_by_category": substring_by_cat,
        },
        "overlaps": dict(sorted(overlap_counter.items())),
        "shape_stats": shapes_out,
        "markup": markup,
        "length_buckets": bucket_stats,
        "max_translatable_length": max_length,
    }

    snapshot = {
        "schema": SNAPSHOT_SCHEMA,
        "maps": snapshot_maps,
        "raw_only_strings": raw_only_by_file,
    }
    return stats, snapshot


def _guard_snapshot_path(path: Path) -> Path:
    repo_root = Path(__file__).resolve().parents[2]
    target = path.resolve()
    try:
        rel = target.relative_to(repo_root)
    except ValueError:
        return target
    if not rel.parts or rel.parts[0] != "_local":
        raise CensusError(
            "refusing to write a snapshot containing original game strings "
            "inside the repository outside _local/"
        )
    return target


def serialize_json(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--extracted", required=True, type=Path)
    parser.add_argument("--out", type=Path, help="write sanitized stats JSON here")
    parser.add_argument(
        "--snapshot-out",
        type=Path,
        help="write raw canonical snapshot (must be under gitignored _local/ if inside repo)",
    )
    args = parser.parse_args(argv)
    try:
        stats, snapshot = build_census(args.extracted)
        stats_text = serialize_json(stats)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(stats_text, encoding="utf-8")
        else:
            sys.stdout.write(stats_text)
        if args.snapshot_out:
            target = _guard_snapshot_path(args.snapshot_out)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(serialize_json(snapshot), encoding="utf-8")
    except (CensusError, OSError) as exc:
        print(f"master_census: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
