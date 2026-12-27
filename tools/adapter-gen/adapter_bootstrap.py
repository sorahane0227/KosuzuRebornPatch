#!/usr/bin/env python3
"""Offline fingerprinting, adapter bootstrap and drift analysis helpers.

Standard library only.  The tool inspects user-provided APKs locally and
produces only sanitized adapter metadata and hash/label level reports: it never
copies original game strings into the generated adapter or drift report.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import struct
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

SNAPSHOT_SCHEMA = "kosuzu.master_text_snapshot.v1"
TRANSLATIONS_SCHEMA = "kosuzu.translations.v1"
DRIFT_SCHEMA = "kosuzu.adapter_drift.v1"
REPO_ROOT = Path(__file__).resolve().parents[2]

RES_XML_TYPE = 0x0003
RES_STRING_POOL_TYPE = 0x0001
RES_XML_START_ELEMENT_TYPE = 0x0102
NO_INDEX = 0xFFFFFFFF
TYPE_STRING = 0x03
TYPE_INT_DEC = 0x10
TYPE_INT_HEX = 0x11
TYPE_INT_BOOLEAN = 0x12

HEX64 = re.compile(r"^[0-9a-f]{64}$")


class BootstrapError(ValueError):
    pass


# ---------------------------------------------------------------------------
# Android binary XML manifest parser
# ---------------------------------------------------------------------------


def _u16(data: bytes, off: int, what: str = "u16") -> int:
    if off < 0 or off + 2 > len(data):
        raise BootstrapError(f"truncated {what}")
    return struct.unpack_from("<H", data, off)[0]


def _u32(data: bytes, off: int, what: str = "u32") -> int:
    if off < 0 or off + 4 > len(data):
        raise BootstrapError(f"truncated {what}")
    return struct.unpack_from("<I", data, off)[0]


def _u64(data: bytes, off: int, what: str = "u64") -> int:
    if off < 0 or off + 8 > len(data):
        raise BootstrapError(f"truncated {what}")
    return struct.unpack_from("<Q", data, off)[0]


def _decode_len8(data: bytes, pos: int) -> tuple[int, int]:
    if pos >= len(data):
        raise BootstrapError("truncated string length")
    b0 = data[pos]
    pos += 1
    if b0 & 0x80:
        if pos >= len(data):
            raise BootstrapError("truncated string length")
        b1 = data[pos]
        pos += 1
        return (((b0 & 0x7F) << 8) | b1), pos
    return b0, pos


def _decode_len16(data: bytes, pos: int) -> tuple[int, int]:
    if pos + 2 > len(data):
        raise BootstrapError("truncated UTF-16 string length")
    first = struct.unpack_from("<H", data, pos)[0]
    pos += 2
    if first & 0x8000:
        if pos + 2 > len(data):
            raise BootstrapError("truncated UTF-16 string length")
        second = struct.unpack_from("<H", data, pos)[0]
        pos += 2
        return (((first & 0x7FFF) << 16) | second), pos
    return first, pos


def _parse_string_pool(data: bytes, start: int, header_size: int, chunk_size: int) -> list[str]:
    end = start + chunk_size
    if header_size < 28 or start + header_size > end or end > len(data):
        raise BootstrapError("invalid string pool header")
    chunk = data[start:end]
    string_count = _u32(chunk, 8, "string_count")
    style_count = _u32(chunk, 12, "style_count")
    flags = _u32(chunk, 16, "pool flags")
    strings_start = _u32(chunk, 20, "strings_start")
    styles_start = _u32(chunk, 24, "styles_start")
    offsets_bytes = string_count * 4
    styles_bytes = style_count * 4
    if header_size + offsets_bytes + styles_bytes > chunk_size:
        raise BootstrapError("string pool offset table out of bounds")
    strings_end = styles_start if styles_start != 0 else chunk_size
    if (
        strings_start < header_size + offsets_bytes + styles_bytes
        or strings_start > strings_end
        or strings_end > chunk_size
    ):
        raise BootstrapError("invalid string pool data range")
    utf8 = bool(flags & 0x100)
    str_data = chunk[strings_start:strings_end]
    out: list[str] = []
    for i in range(string_count):
        off = _u32(chunk, header_size + i * 4, "string offset")
        if off >= len(str_data):
            if off == len(str_data) and not str_data:
                out.append("")
                continue
            raise BootstrapError("string pool entry offset out of bounds")
        if utf8:
            _, pos = _decode_len8(str_data, off)
            byte_len, pos = _decode_len8(str_data, pos)
            s_end = pos + byte_len
            if s_end > len(str_data):
                raise BootstrapError("string data exceeds pool")
            try:
                out.append(str_data[pos:s_end].decode("utf-8"))
            except UnicodeDecodeError as exc:
                raise BootstrapError("invalid UTF-8 in string pool") from exc
        else:
            units, pos = _decode_len16(str_data, off)
            nbytes = units * 2
            if pos + nbytes > len(str_data):
                raise BootstrapError("UTF-16 string exceeds pool")
            try:
                out.append(str_data[pos:pos + nbytes].decode("utf-16-le"))
            except UnicodeDecodeError as exc:
                raise BootstrapError("invalid UTF-16 in string pool") from exc
    return out


def _string_at(strings: list[str], idx: int, what: str = "string") -> str:
    if idx >= len(strings):
        raise BootstrapError(f"{what} index out of bounds")
    return strings[idx]


def _as_i64(val: tuple) -> int | None:
    kind, value = val
    if kind == "int":
        return value
    if kind == "str":
        try:
            return int(value.strip(), 10)
        except ValueError:
            return None
    return None


def _as_bool(val: tuple) -> bool | None:
    kind, value = val
    if kind == "bool":
        return value
    if kind == "str":
        s = value.strip()
        if s in ("true", "1"):
            return True
        if s in ("false", "0"):
            return False
        return None
    if kind == "int":
        return value != 0
    return None


def parse_axml_manifest(data: bytes) -> dict:
    """Parse enough of Android binary XML for package/version/sdk attributes."""
    if len(data) < 8:
        raise BootstrapError("AndroidManifest.xml too small")
    root_type = _u16(data, 0, "root type")
    root_header = _u16(data, 2, "root header")
    root_size = _u32(data, 4, "root size")
    if root_type != RES_XML_TYPE or root_header < 8 or root_size > len(data) or root_size < 8:
        raise BootstrapError("not a binary AndroidManifest.xml")

    strings: list[str] | None = None
    pos = root_header
    package = version_code = version_name = None
    min_sdk = target_sdk = extract_native_libs = debuggable = split = None
    saw_manifest = False

    while pos + 8 <= root_size:
        ctype = _u16(data, pos, "chunk type")
        chsz = _u16(data, pos + 2, "chunk header size")
        csize = _u32(data, pos + 4, "chunk size")
        if chsz < 8 or csize < chsz or pos + csize > root_size:
            raise BootstrapError("malformed XML chunk")
        if ctype == RES_STRING_POOL_TYPE:
            if strings is not None:
                raise BootstrapError("duplicate string pool")
            strings = _parse_string_pool(data, pos, chsz, csize)
        elif ctype == RES_XML_START_ELEMENT_TYPE:
            if strings is None:
                raise BootstrapError("element before string pool")
            if chsz < 16 or pos + chsz > pos + csize:
                raise BootstrapError("malformed start element chunk")
            ext = pos + chsz
            if ext + 20 > pos + csize:
                raise BootstrapError("truncated start element")
            name_idx = _u32(data, ext + 4, "element name")
            attr_start = _u16(data, ext + 8, "attribute start")
            attr_size = _u16(data, ext + 10, "attribute size")
            attr_count = _u16(data, ext + 12, "attribute count")
            attrs_base = ext + attr_start
            if attr_size < 20 or attrs_base + attr_count * attr_size > pos + csize:
                raise BootstrapError("attributes exceed element chunk")
            tag = _string_at(strings, name_idx, "element name")
            attrs: dict[str, tuple] = {}
            for i in range(attr_count):
                a = attrs_base + i * attr_size
                aname_raw = _string_at(strings, _u32(data, a + 4, "attr name"), "attr name")
                raw = _u32(data, a + 8, "attr raw value")
                dtype = data[a + 15]
                adata = _u32(data, a + 16, "attr data")
                if dtype == TYPE_STRING:
                    val = ("str", _string_at(strings, adata, "attr string"))
                elif dtype == TYPE_INT_DEC:
                    signed = struct.unpack("<i", struct.pack("<I", adata))[0]
                    val = ("int", signed)
                elif dtype == TYPE_INT_HEX:
                    val = ("int", adata)
                elif dtype == TYPE_INT_BOOLEAN:
                    val = ("bool", adata != 0)
                elif raw != NO_INDEX:
                    val = ("str", _string_at(strings, raw, "attr raw string"))
                else:
                    val = ("other", None)
                short = aname_raw.rsplit(":", 1)[-1]
                attrs[short] = val

            if tag == "manifest":
                if saw_manifest:
                    raise BootstrapError("duplicate manifest element")
                saw_manifest = True
                for required in ("package", "versionCode", "versionName"):
                    if required not in attrs:
                        raise BootstrapError(f"manifest missing android:{required}")
                pkg_val = attrs["package"]
                if pkg_val[0] != "str" or not pkg_val[1]:
                    raise BootstrapError("manifest package is not a string")
                pkg = pkg_val[1]
                if any(ch.isspace() or ch in "/\\" for ch in pkg):
                    raise BootstrapError("invalid package name")
                package = pkg
                vc = _as_i64(attrs["versionCode"])
                if vc is None or vc <= 0 or vc > 0xFFFFFFFF:
                    raise BootstrapError("manifest versionCode out of range")
                version_code = vc
                vn = attrs["versionName"]
                if vn[0] != "str" or not vn[1]:
                    raise BootstrapError("manifest versionName is empty")
                version_name = vn[1]
                if "split" in attrs:
                    sv = attrs["split"]
                    if sv[0] != "str":
                        raise BootstrapError("manifest split is not a string")
                    if sv[1]:
                        split = sv[1]
            elif tag == "uses-sdk":
                if "minSdkVersion" in attrs:
                    v = _as_i64(attrs["minSdkVersion"])
                    if v is None or v < 1 or v > 10000:
                        raise BootstrapError("minSdkVersion out of range")
                    if min_sdk is None:
                        min_sdk = v
                elif min_sdk is None:
                    min_sdk = 1
                if "targetSdkVersion" in attrs:
                    v = _as_i64(attrs["targetSdkVersion"])
                    if v is None or v < 1 or v > 10000:
                        raise BootstrapError("targetSdkVersion out of range")
                    target_sdk = v
            elif tag == "application":
                if "extractNativeLibs" in attrs:
                    b = _as_bool(attrs["extractNativeLibs"])
                    if b is None:
                        raise BootstrapError("invalid extractNativeLibs")
                    extract_native_libs = b
                if "debuggable" in attrs:
                    b = _as_bool(attrs["debuggable"])
                    if b is None:
                        raise BootstrapError("invalid debuggable")
                    debuggable = b
        pos += csize

    if not saw_manifest:
        raise BootstrapError("manifest element not found")
    if package is None or version_code is None or version_name is None:
        raise BootstrapError("manifest is missing package/version attributes")
    if min_sdk is None:
        raise BootstrapError("missing uses-sdk minSdkVersion")
    return {
        "package": package,
        "version_code": version_code,
        "version_name": version_name,
        "min_sdk": min_sdk,
        "target_sdk": target_sdk,
        "extract_native_libs": extract_native_libs,
        "debuggable": debuggable,
        "split": split,
    }


# ---------------------------------------------------------------------------
# Minimal ELF64 AArch64 parsing for fingerprints and hook relocation
# ---------------------------------------------------------------------------


def parse_elf(data: bytes, label: str) -> dict:
    if len(data) < 64:
        raise BootstrapError(f"{label}: ELF header too small")
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1 or data[6] != 1:
        raise BootstrapError(f"{label}: not ELF64 little-endian")
    e_type = _u16(data, 16, f"{label}: e_type")
    e_machine = _u16(data, 18, f"{label}: e_machine")
    if e_type != 3 or e_machine != 183:
        raise BootstrapError(f"{label}: expected AArch64 ELF shared object")
    e_phoff = _u64(data, 32, f"{label}: e_phoff")
    e_shoff = _u64(data, 40, f"{label}: e_shoff")
    e_phentsize = _u16(data, 54, f"{label}: e_phentsize")
    e_phnum = _u16(data, 56, f"{label}: e_phnum")
    e_shentsize = _u16(data, 58, f"{label}: e_shentsize")
    e_shnum = _u16(data, 60, f"{label}: e_shnum")
    if e_phentsize < 56 or e_phoff + e_phnum * e_phentsize > len(data):
        raise BootstrapError(f"{label}: invalid program headers")
    segments = []
    for i in range(e_phnum):
        o = e_phoff + i * e_phentsize
        ph = {
            "type": _u32(data, o, f"{label}: p_type"),
            "flags": _u32(data, o + 4, f"{label}: p_flags"),
            "offset": _u64(data, o + 8, f"{label}: p_offset"),
            "vaddr": _u64(data, o + 16, f"{label}: p_vaddr"),
            "filesz": _u64(data, o + 32, f"{label}: p_filesz"),
            "memsz": _u64(data, o + 40, f"{label}: p_memsz"),
        }
        if ph["type"] in (1, 4) and (
            ph["offset"] + ph["filesz"] > len(data)
            or ph["offset"] + ph["filesz"] < ph["offset"]
        ):
            raise BootstrapError(f"{label}: segment exceeds file bounds")
        segments.append(ph)
    if not any(p["type"] == 1 and p["flags"] & 1 and p["filesz"] > 0 for p in segments):
        raise BootstrapError(f"{label}: no executable PT_LOAD segment")

    build_id = None
    for p in segments:
        if p["type"] != 4:
            continue
        seg = data[p["offset"]:p["offset"] + p["filesz"]]
        pos = 0
        while pos + 12 <= len(seg):
            namesz, descsz, ntype = struct.unpack_from("<III", seg, pos)
            pos += 12
            name_end = pos + namesz
            next_name = pos + ((namesz + 3) & ~3)
            desc_start = pos + ((namesz + 3) & ~3)
            desc_end = desc_start + descsz
            next_desc = desc_start + ((descsz + 3) & ~3)
            if name_end > len(seg) or next_desc > len(seg) or next_name > len(seg) or desc_end > len(seg):
                raise BootstrapError(f"{label}: malformed PT_NOTE")
            name = seg[pos:name_end]
            desc = seg[desc_start:desc_end]
            pos = next_desc
            if ntype == 3 and name.split(b"\x00", 1)[0] == b"GNU" and 1 <= descsz <= 64:
                build_id = desc.hex()
                break
        if build_id is not None:
            break

    sections = []
    if e_shoff != 0 and e_shnum > 0:
        if e_shentsize < 64 or e_shoff + e_shnum * e_shentsize > len(data):
            raise BootstrapError(f"{label}: invalid section headers")
        for i in range(e_shnum):
            o = e_shoff + i * e_shentsize
            sections.append({
                "type": _u32(data, o + 4, f"{label}: sh_type"),
                "offset": _u64(data, o + 24, f"{label}: sh_offset"),
                "size": _u64(data, o + 32, f"{label}: sh_size"),
                "link": _u32(data, o + 40, f"{label}: sh_link"),
                "entsize": _u64(data, o + 56, f"{label}: sh_entsize"),
            })
    return {
        "label": label,
        "segments": segments,
        "sections": sections,
        "build_id": build_id,
    }


def symbol_rva(elf: dict, name: str) -> int | None:
    sections = elf["sections"]
    found = None
    for sh in sections:
        if sh["type"] != 11:
            continue
        if sh["entsize"] != 24:
            raise BootstrapError(f"{elf['label']}: unexpected .dynsym entry size")
        if sh["link"] >= len(sections):
            raise BootstrapError(f"{elf['label']}: invalid .dynsym string table link")
        strsh = sections[sh["link"]]
        if sh["size"] % 24 != 0 or sh["offset"] + sh["size"] > elf["_size"]:
            raise BootstrapError(f"{elf['label']}: invalid .dynsym bounds")
        if strsh["offset"] + strsh["size"] > elf["_size"]:
            raise BootstrapError(f"{elf['label']}: invalid dynstr bounds")
        data = elf["_data"]
        strtab = data[strsh["offset"]:strsh["offset"] + strsh["size"]]
        for i in range(sh["size"] // 24):
            o = sh["offset"] + i * 24
            st_name = _u32(data, o, f"{elf['label']}: st_name")
            if st_name >= len(strtab):
                raise BootstrapError(f"{elf['label']}: dynamic symbol name out of bounds")
            nul = strtab.find(b"\x00", st_name)
            if nul < 0:
                raise BootstrapError(f"{elf['label']}: unterminated dynamic symbol name")
            try:
                sym_name = strtab[st_name:nul].decode("utf-8")
            except UnicodeDecodeError as exc:
                raise BootstrapError(f"{elf['label']}: invalid dynamic symbol name") from exc
            st_shndx = _u16(data, o + 6, f"{elf['label']}: st_shndx")
            st_value = _u64(data, o + 8, f"{elf['label']}: st_value")
            if sym_name == name and st_shndx != 0 and st_value != 0:
                if found is None:
                    found = st_value
                elif found != st_value:
                    raise BootstrapError(f"{elf['label']}: ambiguous dynamic symbol {name}")
    return found


def bytes_at_rva(elf: dict, rva: int, length: int) -> bytes | None:
    data = elf["_data"]
    end = rva + length
    for p in elf["segments"]:
        if p["type"] != 1:
            continue
        p_end = p["vaddr"] + p["filesz"]
        if p["vaddr"] <= rva and end <= p_end:
            off = p["offset"] + (rva - p["vaddr"])
            return data[off:off + length]
    return None


def find_prologue_matches(elf: dict, words: list[int]) -> list[int]:
    needle = struct.pack("<4I", *words)
    data = elf["_data"]
    out: set[int] = set()
    for p in elf["segments"]:
        if p["type"] != 1 or not (p["flags"] & 1) or p["filesz"] < 16:
            continue
        seg = data[p["offset"]:p["offset"] + p["filesz"]]
        pos = 0
        while True:
            i = seg.find(needle, pos)
            if i < 0:
                break
            if i % 4 == 0:
                out.add(p["vaddr"] + i)
            pos = i + 1
    return sorted(out)


# ---------------------------------------------------------------------------
# APK target inspection
# ---------------------------------------------------------------------------


def _sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    total = 0
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
            total += len(chunk)
    return h.hexdigest(), total


def inspect_target_apk(apk_path: Path) -> dict:
    apk_path = Path(apk_path)
    apk_sha, apk_size = _sha256_file(apk_path)
    try:
        with zipfile.ZipFile(apk_path) as zf:
            infos = zf.infolist()
            names = [info.filename for info in infos]
            if len(names) != len(set(names)):
                raise BootstrapError("APK contains duplicate entry names")
            name_set = set(names)
            required_extra = ["AndroidManifest.xml"]
            for lib in ("libil2cpp.so", "libunity.so", "libmain.so"):
                required_extra.append(f"lib/arm64-v8a/{lib}")
            for name in required_extra:
                if name not in name_set:
                    raise BootstrapError(f"APK is missing {name}")
            manifest_bytes = zf.read("AndroidManifest.xml")
            lib_bytes = {
                lib: zf.read(f"lib/arm64-v8a/{lib}")
                for lib in ("libil2cpp.so", "libunity.so", "libmain.so")
            }
    except zipfile.BadZipFile as exc:
        raise BootstrapError("not a valid APK/ZIP") from exc
    manifest = parse_axml_manifest(manifest_bytes)
    libraries = {}
    elfs = {}
    for lib, data in lib_bytes.items():
        elf = parse_elf(data, lib)
        elf["_data"] = data
        elf["_size"] = len(data)
        elfs[lib] = elf
        entry = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
        if lib in ("libil2cpp.so", "libunity.so"):
            if elf["build_id"] is None:
                raise BootstrapError(f"{lib}: missing GNU build-id")
            entry["build_id"] = elf["build_id"]
        libraries[lib] = entry
    return {
        "path": apk_path,
        "apk": {"sha256": apk_sha, "size": apk_size},
        "manifest": manifest,
        "libraries": libraries,
        "elfs": elfs,
    }


def _rva_value(value: object, what: str) -> int:
    if isinstance(value, bool):
        raise BootstrapError(f"{what}: invalid RVA")
    if isinstance(value, int):
        n = value
    elif isinstance(value, str) and value.lower().startswith("0x"):
        try:
            n = int(value, 16)
        except ValueError as exc:
            raise BootstrapError(f"{what}: invalid RVA") from exc
    else:
        raise BootstrapError(f"{what}: invalid RVA")
    if n < 0 or n > 0xFFFFFFFF:
        raise BootstrapError(f"{what}: RVA out of range")
    return n


def _derive_adapter_id(previous: dict, manifest: dict) -> str:
    prev_id = str(previous.get("adapter_id", ""))
    prefix = None
    m = re.match(r"^(.+)-android-[^-]+-\d+-arm64$", prev_id)
    if m:
        prefix = m.group(1)
    elif "-android-" in prev_id:
        prefix = prev_id.split("-android-", 1)[0]
    if not prefix:
        prefix = "game"
    version_name = re.sub(r"[^A-Za-z0-9._-]", "_", manifest["version_name"]) or "unknown"
    return f"{prefix}-android-{version_name}-{manifest['version_code']}-arm64"


def bootstrap_adapter(apk_path: Path, previous: dict, *, adapter_id: str | None = None) -> tuple[dict, list[dict], dict]:
    """Generate a candidate adapter and per-hook relocation records.

    All hooks must resolve unambiguously using one of:
      rva_exact, anchor_relative, prologue_scan_unique.
    Any missing/ambiguous symbol or changed prologue is a hard failure.
    """
    target = inspect_target_apk(apk_path)
    libil2cpp_elf = target["elfs"]["libil2cpp.so"]
    manifest = target["manifest"]

    old_anchor = _rva_value(previous["anchors"]["il2cpp_string_new_utf16"], "previous anchor")
    new_anchor = symbol_rva(libil2cpp_elf, "il2cpp_string_new_utf16")
    if new_anchor is None:
        raise BootstrapError("new libil2cpp.so does not export il2cpp_string_new_utf16")
    if new_anchor > 0xFFFFFFFF:
        raise BootstrapError("new anchor RVA out of 32-bit range")

    resolutions: list[dict] = []
    new_hooks: list[dict] = []
    for hook in previous["hooks"]:
        hook_id = str(hook.get("id", "unknown"))
        old_rva = _rva_value(hook["rva"], f"{hook_id}.rva")
        try:
            words = [int(str(w), 0) for w in hook["prologue"]]
        except (KeyError, TypeError, ValueError) as exc:
            raise BootstrapError(f"{hook_id}: invalid prologue") from exc
        if len(words) != 4 or any(w < 0 or w > 0xFFFFFFFF for w in words):
            raise BootstrapError(f"{hook_id}: invalid prologue")
        needle = struct.pack("<4I", *words)
        resolution = None
        new_rva = None
        if bytes_at_rva(libil2cpp_elf, old_rva, 16) == needle:
            resolution, new_rva = "rva_exact", old_rva
        else:
            rel = new_anchor + old_rva - old_anchor
            if 0 <= rel <= 0xFFFFFFFF and bytes_at_rva(libil2cpp_elf, rel, 16) == needle:
                resolution, new_rva = "anchor_relative", rel
            else:
                matches = find_prologue_matches(libil2cpp_elf, words)
                if len(matches) == 1:
                    resolution, new_rva = "prologue_scan_unique", matches[0]
                elif not matches:
                    raise BootstrapError(
                        f"{hook_id}: prologue not found (old RVA 0x{old_rva:x}, anchor-relative 0x{rel & 0xffffffff:x})"
                    )
                else:
                    raise BootstrapError(
                        f"{hook_id}: prologue is ambiguous ({len(matches)} matches); refusing to guess"
                    )
        new_hook = copy.deepcopy(hook)
        new_hook["rva"] = f"0x{new_rva:x}"
        new_hooks.append(new_hook)
        resolutions.append({
            "id": hook_id,
            "old_rva": f"0x{old_rva:x}",
            "new_rva": f"0x{new_rva:x}",
            "resolution": resolution,
            "prologue_unchanged": True,
            "enabled": bool(hook.get("enabled")),
        })

    candidate = copy.deepcopy(previous)
    candidate_id = adapter_id or _derive_adapter_id(previous, manifest)
    if not candidate_id or candidate_id == previous.get("adapter_id"):
        raise BootstrapError(
            "derived adapter_id equals the previous adapter_id; pass --adapter-id for a distinct build id"
        )
    candidate["adapter_id"] = candidate_id
    candidate["game"] = {
        "package": manifest["package"],
        "version_code": manifest["version_code"],
        "version_name": manifest["version_name"],
        "min_sdk": manifest["min_sdk"],
    }
    candidate["apk"] = {
        "sha256": target["apk"]["sha256"],
        "size": target["apk"]["size"],
    }
    candidate["libraries"] = {
        "libil2cpp.so": target["libraries"]["libil2cpp.so"],
        "libunity.so": target["libraries"]["libunity.so"],
        "libmain.so": target["libraries"]["libmain.so"],
    }
    candidate["anchors"] = {"il2cpp_string_new_utf16": f"0x{new_anchor:x}"}
    candidate["hooks"] = new_hooks
    return candidate, resolutions, target


# ---------------------------------------------------------------------------
# Snapshot / template drift report
# ---------------------------------------------------------------------------


def guard_raw_report_path(path: Path) -> Path:
    target = Path(path).resolve()
    try:
        rel = target.relative_to(REPO_ROOT)
    except ValueError:
        return target
    if not rel.parts or rel.parts[0] != "_local":
        raise BootstrapError(
            "refusing to write a drift report containing label/hash metadata "
            "inside the repository outside _local/"
        )
    return target


def _load_snapshot(path: Path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BootstrapError(f"cannot read snapshot {path}: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema") != SNAPSHOT_SCHEMA:
        raise BootstrapError(f"snapshot schema must be {SNAPSHOT_SCHEMA}")
    maps = data.get("maps")
    if not isinstance(maps, dict):
        raise BootstrapError("snapshot.maps must be an object")
    raw = data.get("raw_only_strings", {})
    if not isinstance(raw, dict):
        raise BootstrapError("snapshot.raw_only_strings must be an object")
    return data


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _label_map_entries(map_name: str, entries: object) -> dict[str, list[str]] | None:
    """Return label -> sorted value hashes, or None for raw ErrorMessage rows."""
    if not isinstance(entries, list):
        raise BootstrapError(f"snapshot map {map_name}: expected array")
    if map_name == "ErrorMessage":
        return None
    groups: dict[str, list[str]] = defaultdict(list)
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise BootstrapError(f"snapshot map {map_name}[{i}]: expected object")
        label = entry.get("label")
        value = entry.get("value")
        if not isinstance(label, str) or not isinstance(value, str):
            raise BootstrapError(f"snapshot map {map_name}[{i}]: expected label/value strings")
        groups[label].append(_sha256_text(value))
    return {k: sorted(v) for k, v in groups.items()}


def _error_message_hashes(entries: object) -> list[str]:
    if not isinstance(entries, list):
        raise BootstrapError("snapshot map ErrorMessage: expected array")
    hashes = []
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise BootstrapError(f"snapshot map ErrorMessage[{i}]: expected object")
        title = entry.get("title", "")
        message = entry.get("message", "")
        if not isinstance(title, str) or not isinstance(message, str):
            raise BootstrapError(f"snapshot map ErrorMessage[{i}]: expected title/message strings")
        hashes.append(_sha256_text(title + "\x1f" + message))
    return sorted(hashes)


def _diff_label_maps(old_map: dict[str, list[str]], new_map: dict[str, list[str]]) -> dict:
    old_keys, new_keys = set(old_map), set(new_map)
    common = old_keys & new_keys
    changed = [
        {
            "label": label,
            "old_value_sha256": old_map[label],
            "new_value_sha256": new_map[label],
        }
        for label in sorted(common)
        if old_map[label] != new_map[label]
    ]
    return {
        "old_labels": len(old_keys),
        "new_labels": len(new_keys),
        "added_labels": sorted(new_keys - old_keys),
        "removed_labels": sorted(old_keys - new_keys),
        "changed_labels": changed,
        "unchanged_labels": len(common) - len(changed),
    }


def _collect_label_hashes(snapshot: dict, label: str) -> list[str]:
    found: list[str] = []
    for map_name in sorted(snapshot["maps"]):
        if map_name == "ErrorMessage":
            continue
        entries = snapshot["maps"][map_name]
        groups = _label_map_entries(map_name, entries)
        if label in groups:
            found.extend(groups[label])
    return sorted(found)


def _load_template_labels(path: Path) -> list[str]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BootstrapError(f"cannot read translations {path}: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema") != TRANSLATIONS_SCHEMA:
        raise BootstrapError(f"translations schema must be {TRANSLATIONS_SCHEMA}")
    entries = data.get("entries")
    if not isinstance(entries, list):
        raise BootstrapError("translations.entries must be an array")
    labels = []
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise BootstrapError(f"translations.entries[{i}]: expected object")
        if entry.get("layer") == "template":
            label = entry.get("label")
            if not isinstance(label, str) or not label:
                raise BootstrapError(f"translations.entries[{i}]: template label required")
            labels.append(label)
    return labels


def _raw_only_summary(snapshot: dict) -> tuple[Counter, dict[str, Counter]]:
    raw = snapshot.get("raw_only_strings", {})
    per_file: dict[str, Counter] = {}
    total: Counter = Counter()
    for name, strings in raw.items():
        if not isinstance(name, str) or not isinstance(strings, list):
            raise BootstrapError("snapshot.raw_only_strings must map file names to string arrays")
        c: Counter = Counter()
        for s in strings:
            if not isinstance(s, str):
                raise BootstrapError(f"snapshot.raw_only_strings[{name}] contains non-string")
            h = _sha256_text(s)
            c[h] += 1
            total[h] += 1
        per_file[name] = c
    return total, per_file


def _compare_snapshots(old_snapshot: dict, new_snapshot: dict) -> dict:
    old_maps, new_maps = old_snapshot["maps"], new_snapshot["maps"]
    map_reports: dict[str, dict] = {}
    for map_name in sorted(set(old_maps) | set(new_maps)):
        old_entries = old_maps.get(map_name, [])
        new_entries = new_maps.get(map_name, [])
        if map_name == "ErrorMessage":
            old_h = Counter(_error_message_hashes(old_entries))
            new_h = Counter(_error_message_hashes(new_entries))
            added = sorted((new_h - old_h).elements())
            removed = sorted((old_h - new_h).elements())
            map_reports[map_name] = {
                "old_entries": len(old_entries),
                "new_entries": len(new_entries),
                "old_unique_hashes": len(old_h),
                "new_unique_hashes": len(new_h),
                "added_value_hashes": added,
                "removed_value_hashes": removed,
                "note": "ErrorMessage rows are raw display strings; only hashes are reported",
            }
        else:
            old_groups = _label_map_entries(map_name, old_entries)
            new_groups = _label_map_entries(map_name, new_entries)
            assert old_groups is not None and new_groups is not None
            report = _diff_label_maps(old_groups, new_groups)
            report["old_entries"] = len(old_entries)
            report["new_entries"] = len(new_entries)
            map_reports[map_name] = report

    old_total, old_files = _raw_only_summary(old_snapshot)
    new_total, new_files = _raw_only_summary(new_snapshot)
    files_changed = {}
    for name in sorted(set(old_files) | set(new_files)):
        oc = old_files.get(name, Counter())
        nc = new_files.get(name, Counter())
        if oc == nc:
            continue
        files_changed[name] = {
            "added_value_hashes": sorted((nc - oc).elements()),
            "removed_value_hashes": sorted((oc - nc).elements()),
        }
    return {
        "compared": True,
        "maps": map_reports,
        "raw_only": {
            "old_files": len(old_files),
            "new_files": len(new_files),
            "files_added": sorted(set(new_files) - set(old_files)),
            "files_removed": sorted(set(old_files) - set(new_files)),
            "files_changed": files_changed,
            "old_occurrences": sum(old_total.values()),
            "new_occurrences": sum(new_total.values()),
            "added_value_hashes": sorted((new_total - old_total).elements()),
            "removed_value_hashes": sorted((old_total - new_total).elements()),
        },
    }


def _template_review(
    old_snapshot: dict | None,
    new_snapshot: dict | None,
    translations_path: Path | None,
) -> dict:
    if translations_path is None:
        return {"provided": False, "templates": []}
    labels = _load_template_labels(translations_path)
    templates = []
    for label in labels:
        if old_snapshot is None or new_snapshot is None:
            templates.append({"label": label, "status": "not_checked"})
            continue
        old_h = _collect_label_hashes(old_snapshot, label)
        new_h = _collect_label_hashes(new_snapshot, label)
        if not old_h and not new_h:
            status = "not_found"
        elif old_h and not new_h:
            status = "removed"
        elif not old_h and new_h:
            status = "new"
        elif old_h == new_h:
            status = "unchanged"
        else:
            status = "changed"
        templates.append({
            "label": label,
            "status": status,
            "old_value_sha256": old_h,
            "new_value_sha256": new_h,
            "review_required": status != "unchanged",
        })
    return {"provided": True, "templates": templates}


def build_drift_report(
    old_adapter: dict,
    new_adapter: dict,
    resolutions: list[dict],
    *,
    old_snapshot_path: Path | None = None,
    new_snapshot_path: Path | None = None,
    translations_path: Path | None = None,
) -> dict:
    if (old_snapshot_path is None) != (new_snapshot_path is None):
        raise BootstrapError("--old-snapshot and --new-snapshot must be provided together")
    old_snap = _load_snapshot(old_snapshot_path) if old_snapshot_path else None
    new_snap = _load_snapshot(new_snapshot_path) if new_snapshot_path else None

    libs_report = {}
    old_libs = old_adapter.get("libraries", {})
    new_libs = new_adapter.get("libraries", {})
    for name in sorted(set(old_libs) | set(new_libs)):
        old_entry = old_libs.get(name) or {}
        new_entry = new_libs.get(name) or {}
        libs_report[name] = {
            "changed": old_entry != new_entry,
            "old_sha256": old_entry.get("sha256"),
            "new_sha256": new_entry.get("sha256"),
            "old_size": old_entry.get("size"),
            "new_size": new_entry.get("size"),
            "old_build_id": old_entry.get("build_id"),
            "new_build_id": new_entry.get("build_id"),
        }

    old_anchor = _rva_value(old_adapter["anchors"]["il2cpp_string_new_utf16"], "old anchor")
    new_anchor = _rva_value(new_adapter["anchors"]["il2cpp_string_new_utf16"], "new anchor")
    report = {
        "schema": DRIFT_SCHEMA,
        "adapter": {
            "previous_id": old_adapter.get("adapter_id"),
            "candidate_id": new_adapter.get("adapter_id"),
            "previous_game": old_adapter.get("game"),
            "candidate_game": new_adapter.get("game"),
            "previous_apk": old_adapter.get("apk"),
            "candidate_apk": new_adapter.get("apk"),
        },
        "libraries": libs_report,
        "anchors": {
            "il2cpp_string_new_utf16": {
                "old_rva": f"0x{old_anchor:x}",
                "new_rva": f"0x{new_anchor:x}",
                "changed": old_anchor != new_anchor,
            }
        },
        "hooks": resolutions,
        "snapshots": (
            _compare_snapshots(old_snap, new_snap) if old_snap and new_snap else {"compared": False}
        ),
        "translations": _template_review(old_snap, new_snap, translations_path),
    }
    return report
