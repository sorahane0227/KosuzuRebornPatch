#!/usr/bin/env python3
"""Build a KZTP v1 translation package for KosuzuRebornPatch.

The translation JSON stores only approved translations and source hashes for
display entries (Japanese originals stay in a gitignored local cache).

Usage:
  build_translation_pack.py --translations payload/translations/zh_Hans.json \
      --source-cache _local/stage2/source_cache.json \
      --out _local/stage2/payload/kosuzu_zh_hans.bin [--protected protected.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path

MAGIC = b"KZTP"
VERSION = 1
HEADER_SIZE = 64
ENTRY_SIZE = 32
PROTECTED_ENTRY_SIZE = 16
MAX_PACKAGE_BYTES = 32 * 1024 * 1024
MAX_ENTRIES = 500000
MAX_BLOB_BYTES = 16 * 1024 * 1024
FLAG_DISPLAY = 1
FLAG_TEMPLATE = 2
HASH_KIND_DISPLAY = 1
HASH_KIND_TEMPLATE = 2
HASH_KIND_PROTECTED = 0
FNV_OFFSET_BASIS = 14695981039346656037
FNV_PRIME = 1099511628211
MASK64 = (1 << 64) - 1
MAX_TOKENS = 128
HEX64 = re.compile(r"^[0-9a-f]{64}$")
STYLE_SPAN_RE = re.compile(r"<style=p\d+>[^<]*</style>")
PINYIN_STYLE_RE = re.compile(r"<style=p\d+>[^<]*[A-Za-z\u00C0-\u024F][^<]*</style>")


class PackBuildError(ValueError):
    pass


# ---- UTF-16 and hashing helpers (mirrors core/hash.h + core/utf16.cpp) ----

def utf16_units(text: str, what: str) -> tuple[int, ...]:
    if not isinstance(text, str):
        raise PackBuildError(f"{what}: expected string")
    try:
        raw = text.encode("utf-16-le")
    except UnicodeEncodeError as exc:
        raise PackBuildError(f"{what}: invalid Unicode string (lone surrogate?)") from exc
    units = struct.unpack(f"<{len(raw) // 2}H", raw) if raw else ()
    for i, u in enumerate(units):
        if u == 0:
            raise PackBuildError(f"{what}: NUL code unit is not allowed")
        if 0xD800 <= u <= 0xDBFF:
            if i + 1 >= len(units) or not (0xDC00 <= units[i + 1] <= 0xDFFF):
                raise PackBuildError(f"{what}: unpaired high surrogate")
        elif 0xDC00 <= u <= 0xDFFF:
            if i == 0 or not (0xD800 <= units[i - 1] <= 0xDBFF):
                raise PackBuildError(f"{what}: unpaired low surrogate")
    return units


def fnv1a_u16(kind: int, units: tuple[int, ...]) -> int:
    h = FNV_OFFSET_BASIS
    h ^= kind
    h = (h * FNV_PRIME) & MASK64
    for unit in units:
        h ^= unit
        h = (h * FNV_PRIME) & MASK64
    return 1 if h == 0 else h


# ---- Validator port (mirrors core/text_validator.cpp) ----

def _is_digit(u: int) -> bool:
    return 0x30 <= u <= 0x39


def _collect_tags(units: tuple[int, ...]) -> list[tuple[int, ...]]:
    out: list[tuple[int, ...]] = []
    n = len(units)
    i = 0
    while i < n:
        if units[i] != 0x3C:  # '<'
            i += 1
            continue
        j = i + 1
        while j < n and units[j] != 0x3E:  # '>'
            j += 1
        if j >= n:
            break
        if len(out) >= MAX_TOKENS:
            raise PackBuildError("too many TMP tags")
        out.append(units[i:j + 1])
        i = j + 1
    return out


def _is_name_start(u: int) -> bool:
    return (0x41 <= u <= 0x5A) or (0x61 <= u <= 0x7A) or u == 0x5F


def _is_name_char(u: int) -> bool:
    return _is_name_start(u) or _is_digit(u)


def _collect_composite(units: tuple[int, ...]) -> list[tuple[int, ...]]:
    out: list[tuple[int, ...]] = []
    n = len(units)
    i = 0
    while i < n:
        c = units[i]
        if c == 0x7B:  # '{'
            if i + 1 < n and units[i + 1] == 0x7B:
                i += 2
                continue
            j = i + 1
            if j >= n:
                raise PackBuildError("malformed composite placeholder")
            if _is_digit(units[j]):
                while j < n and _is_digit(units[j]):
                    j += 1
                if j < n and units[j] == 0x2C:  # ','
                    j += 1
                    if j < n and units[j] == 0x2D:  # '-'
                        j += 1
                    if j >= n or not _is_digit(units[j]):
                        raise PackBuildError("malformed composite alignment")
                    while j < n and _is_digit(units[j]):
                        j += 1
                if j < n and units[j] == 0x3A:  # ':'
                    j += 1
                    while j < n and units[j] not in (0x7D, 0x7B):
                        j += 1
                    if j < n and units[j] == 0x7B:
                        raise PackBuildError("nested composite brace")
                if j >= n or units[j] != 0x7D:  # '}'
                    raise PackBuildError("unterminated composite placeholder")
            elif _is_name_start(units[j]):
                j += 1
                while j < n and _is_name_char(units[j]):
                    j += 1
                if j >= n or units[j] != 0x7D:
                    raise PackBuildError("unterminated named placeholder")
            else:
                raise PackBuildError("malformed composite placeholder")
            if len(out) >= MAX_TOKENS:
                raise PackBuildError("too many composite placeholders")
            out.append(units[i:j + 1])
            i = j + 1
        elif c == 0x7D:  # '}'
            if i + 1 < n and units[i + 1] == 0x7D:
                i += 2
                continue
            raise PackBuildError("unmatched '}'")
        else:
            i += 1
    return out


def _collect_printf(units: tuple[int, ...]) -> list[tuple[int, ...]]:
    flags = set(map(ord, "-+ #0"))
    lengths = set(map(ord, "hljztL"))
    convs = set(map(ord, "diouxXfFeEgGcsp"))
    out: list[tuple[int, ...]] = []
    n = len(units)
    i = 0
    while i < n:
        if units[i] != 0x25:  # '%'
            i += 1
            continue
        if i + 1 < n and units[i + 1] == 0x25:
            i += 2
            continue
        j = i + 1
        while j < n and units[j] in flags:
            j += 1
        if j < n and units[j] == 0x2A:  # '*'
            j += 1
        else:
            while j < n and _is_digit(units[j]):
                j += 1
        if j < n and units[j] == 0x2E:  # '.'
            j += 1
            if j < n and units[j] == 0x2A:
                j += 1
            else:
                while j < n and _is_digit(units[j]):
                    j += 1
        if j < n and units[j] in lengths:
            first = units[j]
            j += 1
            if first in (ord("h"), ord("l")) and j < n and units[j] == first:
                j += 1
        if j < n and units[j] in convs:
            j += 1
            if len(out) >= MAX_TOKENS:
                raise PackBuildError("too many printf placeholders")
            out.append(units[i:j])
            i = j
        else:
            i += 1
    return out


def _syntax_ok(units: tuple[int, ...]) -> bool:
    if not units:
        return False
    if not any(u not in (0x20, 0x09, 0x0A, 0x0D) for u in units):
        return False
    try:
        _collect_composite(units)
        _collect_printf(units)
    except PackBuildError:
        return False
    return True


def strip_pinyin_ruby(text: str) -> str:
    """Remove pinyin ruby annotations (<style=pN>latin reading</style>).

    The source text uses <style=pN> spans for Japanese readings and a few
    emphasis dots. Pinyin annotations caused overlapping layout, so
    translations drop Latin-letter ruby spans while preserving other text
    and non-pinyin annotations.
    """
    return PINYIN_STYLE_RE.sub("", text)


def _without_style_spans(text: str) -> str:
    return STYLE_SPAN_RE.sub("", text)


def validate_template_syntax(text: str, what: str) -> None:
    units = utf16_units(text, what)
    if not units or not any(u not in (0x20, 0x09, 0x0A, 0x0D) for u in units):
        raise PackBuildError(f"{what}: translation must not be empty/whitespace")
    if PINYIN_STYLE_RE.search(text):
        raise PackBuildError(f"{what}: pinyin ruby annotations are not allowed")
    _collect_composite(units)
    _collect_printf(units)


def validate_display_pair(source: str, translation: str, what: str) -> None:
    su = utf16_units(source, f"{what}.source")
    tu = utf16_units(translation, f"{what}.translation")
    if not _syntax_ok(su):
        raise PackBuildError(f"{what}: source syntax is invalid")
    if not _syntax_ok(tu):
        raise PackBuildError(f"{what}: translation syntax is invalid")
    if PINYIN_STYLE_RE.search(translation):
        raise PackBuildError(f"{what}: pinyin ruby annotations are not allowed")
    # Ruby <style=pN> spans are optional in translations: dropping the
    # Japanese reading / pinyin annotation must not count as a tag mismatch.
    src_tags = _collect_tags(utf16_units(_without_style_spans(source), f"{what}.source"))
    dst_tags = _collect_tags(utf16_units(_without_style_spans(translation), f"{what}.translation"))
    if src_tags != dst_tags:
        raise PackBuildError(f"{what}: TMP tag tokens differ")
    if Counter(_collect_composite(su)) != Counter(_collect_composite(tu)):
        raise PackBuildError(f"{what}: composite placeholder multiset differs")
    if _collect_printf(su) != _collect_printf(tu):
        raise PackBuildError(f"{what}: printf placeholder sequence differs")


# ---- Package loader/assembler ----

def load_protected(path: str | None) -> list[str]:
    if not path:
        return []
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        if data.get("schema") not in (None, "kosuzu.protected_terms.v1"):
            raise PackBuildError("protected: unsupported schema")
        terms = data.get("terms")
    else:
        terms = data
    if not isinstance(terms, list):
        raise PackBuildError("protected: expected array or {terms:[...]}")
    seen: set[str] = set()
    result: list[str] = []
    for i, term in enumerate(terms):
        if not isinstance(term, str):
            raise PackBuildError(f"protected[{i}]: expected string")
        utf16_units(term, f"protected[{i}]")
        if term not in seen:
            seen.add(term)
            result.append(term)
    return result


def build_pack(translations_path: str, source_cache_path: str | None,
               protected_path: str | None, out_path: str) -> dict:
    doc = json.loads(Path(translations_path).read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or doc.get("schema") != "kosuzu.translations.v1":
        raise PackBuildError("translations: schema must be 'kosuzu.translations.v1'")
    if doc.get("language") != "zh-Hans":
        raise PackBuildError("translations: language must be 'zh-Hans'")
    if doc.get("source_language") != "ja-JP":
        raise PackBuildError("translations: source_language must be 'ja-JP'")
    raw_entries = doc.get("entries")
    if not isinstance(raw_entries, list):
        raise PackBuildError("translations: entries must be an array")

    source_cache: dict[str, str] = {}
    if source_cache_path:
        cache_doc = json.loads(Path(source_cache_path).read_text(encoding="utf-8"))
        if not isinstance(cache_doc, dict):
            raise PackBuildError("source cache must be a JSON object")
        for key, value in cache_doc.items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise PackBuildError("source cache: expected string map")
            source_cache[key.lower()] = value

    protected_terms = load_protected(protected_path)
    protected_units: dict[tuple[int, ...], str] = {}
    for term in protected_terms:
        units = utf16_units(term, "protected term")
        protected_units[units] = term

    entries: list[dict] = []
    seen_keys: set[tuple[int, tuple[int, ...]]] = set()
    skipped_protected: list[str] = []
    for index, raw in enumerate(raw_entries):
        where = f"entries[{index}]"
        if not isinstance(raw, dict):
            raise PackBuildError(f"{where}: expected object")
        if raw.get("status") != "approved":
            raise PackBuildError(f"{where}: status must be 'approved'")
        layer = raw.get("layer")
        if layer == "template":
            label = raw.get("label")
            translation = raw.get("translation")
            if not isinstance(label, str) or not label:
                raise PackBuildError(f"{where}: label must be a non-empty string")
            if not isinstance(translation, str):
                raise PackBuildError(f"{where}: translation must be a string")
            validate_template_syntax(translation, where)
            key_units = utf16_units(label, f"{where}.label")
            identity = (FLAG_TEMPLATE, key_units)
            if identity in seen_keys:
                raise PackBuildError(f"{where}: duplicate template label {label!r}")
            seen_keys.add(identity)
            entries.append({
                "flags": FLAG_TEMPLATE,
                "kind": HASH_KIND_TEMPLATE,
                "key": label,
                "key_units": key_units,
                "value": translation,
                "value_units": utf16_units(translation, f"{where}.translation"),
            })
        elif layer == "display":
            source_sha = raw.get("source_sha256")
            translation = raw.get("translation")
            if not isinstance(source_sha, str) or not HEX64.match(source_sha):
                raise PackBuildError(f"{where}: source_sha256 must be 64 lowercase hex chars")
            if not isinstance(translation, str):
                raise PackBuildError(f"{where}: translation must be a string")
            source = source_cache.get(source_sha)
            if source is None:
                raise PackBuildError(f"{where}: source not found in local source cache ({source_sha})")
            if hashlib.sha256(source.encode("utf-16-le")).hexdigest() != source_sha:
                raise PackBuildError(f"{where}: source cache hash mismatch")
            if not source:
                raise PackBuildError(f"{where}: empty source")
            validate_display_pair(source, translation, where)
            key_units = utf16_units(source, f"{where}.source")
            identity = (FLAG_DISPLAY, key_units)
            if identity in seen_keys:
                raise PackBuildError(f"{where}: duplicate display source")
            seen_keys.add(identity)
            if key_units in protected_units:
                skipped_protected.append(source_sha)
                continue
            entries.append({
                "flags": FLAG_DISPLAY,
                "kind": HASH_KIND_DISPLAY,
                "key": source,
                "key_units": key_units,
                "value": translation,
                "value_units": utf16_units(translation, f"{where}.translation"),
            })
        else:
            raise PackBuildError(f"{where}: layer must be 'display' or 'template'")

    if len(entries) > MAX_ENTRIES:
        raise PackBuildError("too many entries")
    if not entries and not protected_terms:
        raise PackBuildError("package would be empty")

    entries.sort(key=lambda e: (e["flags"], e["key_units"]))
    protected_sorted = sorted(protected_units.items())
    if len(protected_sorted) > MAX_ENTRIES:
        raise PackBuildError("too many protected terms")

    blob = bytearray()

    def add_blob(units: tuple[int, ...]) -> tuple[int, int]:
        offset = len(blob)
        for u in units:
            blob.extend(struct.pack("<H", u))
        return offset, len(units) * 2

    entry_records = bytearray()
    for e in entries:
        key_off, key_bytes = add_blob(e["key_units"])
        val_off, val_bytes = add_blob(e["value_units"])
        h = fnv1a_u16(e["kind"], e["key_units"])
        entry_records.extend(struct.pack(
            "<QIIIIII", h, key_off, key_bytes, val_off, val_bytes, e["flags"], 0))

    protected_records = bytearray()
    for units, _term in protected_sorted:
        off, nbytes = add_blob(units)
        protected_records.extend(struct.pack(
            "<QII", fnv1a_u16(HASH_KIND_PROTECTED, units), off, nbytes))

    if len(blob) > MAX_BLOB_BYTES:
        raise PackBuildError(f"blob too large: {len(blob)} > {MAX_BLOB_BYTES}")
    entries_offset = HEADER_SIZE
    protected_offset = entries_offset + len(entry_records)
    blob_offset = protected_offset + len(protected_records)
    total_size = blob_offset + len(blob)
    if total_size > MAX_PACKAGE_BYTES:
        raise PackBuildError(f"package too large: {total_size} > {MAX_PACKAGE_BYTES}")

    payload = bytes(entry_records) + bytes(protected_records) + bytes(blob)
    crc = zlib.crc32(payload) & 0xFFFFFFFF
    source_set_id = int.from_bytes(
        hashlib.sha256(b"KZTP-set-v1\0" + payload).digest()[:8], "little")
    if source_set_id == 0:
        source_set_id = 1
    header = bytearray(HEADER_SIZE)
    struct.pack_into("<4sHHIIIIIIIIIIQII", header, 0,
                     MAGIC, VERSION, HEADER_SIZE, total_size, 0,
                     len(entries), len(protected_sorted),
                     entries_offset, protected_offset, blob_offset, len(blob),
                     crc, 0, source_set_id, 0, 0)
    assert len(header) == HEADER_SIZE
    package = bytes(header) + payload
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(package)
    return {
        "adapter": "KZTP v1",
        "output": str(out),
        "size": len(package),
        "sha256": hashlib.sha256(package).hexdigest(),
        "source_set_id": source_set_id,
        "display": sum(1 for e in entries if e["flags"] == FLAG_DISPLAY),
        "template": sum(1 for e in entries if e["flags"] == FLAG_TEMPLATE),
        "protected": len(protected_sorted),
        "skipped_protected": skipped_protected,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--translations", required=True)
    parser.add_argument("--source-cache")
    parser.add_argument("--protected")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        report = build_pack(args.translations, args.source_cache, args.protected, args.out)
    except (PackBuildError, OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
