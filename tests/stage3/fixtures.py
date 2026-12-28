"""Synthetic Android APK / ELF / KZTP / AXML fixtures for Stage 3 tests.

All bytes are generated at test time in temporary directories. No real game
APK, binaries, fonts, or game text are stored in the repository.
"""

from __future__ import annotations

import hashlib
import json
import struct
import zipfile
import zlib
from pathlib import Path

MASK64 = 0xFFFFFFFFFFFFFFFF
FNV_OFFSET = 14695981039346656037
FNV_PRIME = 1099511628211

# Synthetic hook RVAs inside libil2cpp.so fixture.
HOOK_RVAS = {
    "populate_string": 0x800,
    "populate_stringbuilder": 0x820,
    "populate_chararray": 0x840,
    "getmessage_by_label": 0x860,
}
ANCHOR_RVA = 0x1000

HOOK_PROLOGUES = {
    "populate_string": [0xD10143FF, 0xA9017BFD, 0xA9025FF8, 0xA90357F6],
    "populate_stringbuilder": [0xD10143FF, 0xA9017BFD, 0xA9025FF8, 0xA90357F6],
    "populate_chararray": [0xD10183FF, 0xA9017BFD, 0xA90267FA, 0xA9035FF8],
    "getmessage_by_label": [0xD10103FF, 0xA9017BFD, 0xA90257F6, 0xA9034FF4],
}


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _align(value: int, alignment: int) -> int:
    return (value + alignment - 1) & ~(alignment - 1)


def fnv1a_u16(kind: int, text: str) -> int:
    h = FNV_OFFSET
    h = ((h ^ kind) * FNV_PRIME) & MASK64
    raw = text.encode("utf-16-le")
    for i in range(0, len(raw), 2):
        unit = raw[i] | (raw[i + 1] << 8)
        h = ((h ^ unit) * FNV_PRIME) & MASK64
    return 1 if h == 0 else h


# ---------------------------------------------------------------------------
# KZTP v1 translation pack
# ---------------------------------------------------------------------------


def build_kztp(
    display_pairs=(("同意する", "同意"), ("次へ", "下一步")),
    template_pairs=(("title_version", "版本 {0}"),),
    protected=("東方Project",),
    source_set_id: int = 0x1122334455667788,
) -> bytes:
    blob = bytearray()

    def put(text: str):
        raw = text.encode("utf-16-le")
        off = len(blob)
        blob.extend(raw)
        return off, len(raw)

    entries = []
    for src, dst in display_pairs:
        k_off, k_len = put(src)
        v_off, v_len = put(dst)
        entries.append((fnv1a_u16(1, src), k_off, k_len, v_off, v_len, 1))
    for key, tmpl in template_pairs:
        k_off, k_len = put(key)
        v_off, v_len = put(tmpl)
        entries.append((fnv1a_u16(2, key), k_off, k_len, v_off, v_len, 2))

    protected_recs = []
    for text in protected:
        k_off, k_len = put(text)
        protected_recs.append((fnv1a_u16(0, text), k_off, k_len))

    entries_bytes = b"".join(struct.pack("<QIIIIII", *e, 0) for e in entries)
    protected_bytes = b"".join(struct.pack("<QII", *p) for p in protected_recs)
    payload = entries_bytes + protected_bytes + bytes(blob)

    entries_offset = 64
    protected_offset = entries_offset + len(entries_bytes)
    blob_offset = protected_offset + len(protected_bytes)
    total_size = blob_offset + len(blob)
    crc = zlib.crc32(payload) & 0xFFFFFFFF

    header = struct.pack(
        "<4sHHIIIIIIIIIIQII",
        b"KZTP",
        1,
        64,
        total_size,
        0,
        len(entries),
        len(protected_recs),
        entries_offset,
        protected_offset,
        blob_offset,
        len(blob),
        crc,
        0,
        source_set_id,
        0,
        0,
    )
    assert len(header) == 64
    return header + payload


# ---------------------------------------------------------------------------
# Minimal AArch64 ELF64 shared-object builder
# ---------------------------------------------------------------------------


def build_elf(
    *,
    build_id: bytes | None = None,
    symbols: dict[str, int] | None = None,
    code_at: dict[int, bytes] | None = None,
    payload: bytes = b"",
    with_sections: bool = False,
) -> bytes:
    """Builds a minimal little-endian ELF64 ET_DYN EM_AARCH64 with one RX PT_LOAD."""
    if symbols is not None:
        with_sections = True
    symbols = symbols or {}
    code_at = code_at or {}

    phnum = 2 if build_id is not None else 1
    note = b""
    note_off = 0
    if build_id is not None:
        # PT_NOTE must be 4-byte aligned relative to file offset.
        ph_end = 64 + 56 * phnum
        note_off = _align(ph_end, 4)
        descsz = len(build_id)
        note = struct.pack("<III", 4, descsz, 3) + b"GNU\0" + build_id + b"\0" * ((-descsz) % 4)
        after_note = note_off + len(note)
    else:
        after_note = 64 + 56 * phnum

    dynstr = b""
    dynsym = b""
    dynstr_off = 0
    dynsym_off = 0
    cursor = after_note
    if with_sections:
        dynstr = bytearray(b"\0")
        name_offsets: list[tuple[int, int]] = []
        for name, rva in symbols.items():
            off = len(dynstr)
            dynstr.extend(name.encode("ascii") + b"\0")
            name_offsets.append((off, rva))
        dynstr = bytes(dynstr)
        dynstr_off = _align(after_note, 4)
        sym_entries = [bytes(24)]
        for name_off, rva in name_offsets:
            sym_entries.append(struct.pack("<IBBHQQ", name_off, 0x12, 0, 1, rva, 0))
        dynsym = b"".join(sym_entries)
        dynsym_off = _align(dynstr_off + len(dynstr), 8)
        cursor = dynsym_off + len(dynsym)

    payload_off = _align(max(cursor, 0x400), 16)
    assert payload_off + len(payload) <= min(code_at) if code_at else True
    content_end = payload_off + len(payload)
    for rva, data in code_at.items():
        content_end = max(content_end, rva + len(data))
    content_end = max(content_end, 0x480)
    file_size = _align(content_end, 8)
    shoff = _align(file_size, 8) if with_sections else 0
    shnum = 3 if with_sections else 0
    total_size = shoff + shnum * 64 if with_sections else file_size

    buf = bytearray(total_size)
    if build_id is not None and note:
        buf[note_off:note_off + len(note)] = note
    if with_sections:
        buf[dynstr_off:dynstr_off + len(dynstr)] = dynstr
        buf[dynsym_off:dynsym_off + len(dynsym)] = dynsym
    if payload:
        buf[payload_off:payload_off + len(payload)] = payload
    for rva, data in code_at.items():
        buf[rva:rva + len(data)] = data

    # ELF header
    e_ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8)
    header = e_ident + struct.pack(
        "<HHIQQQIHHHHHH",
        3,          # e_type = ET_DYN
        183,        # e_machine = EM_AARCH64
        1,          # e_version
        0,          # e_entry
        64,         # e_phoff
        shoff,      # e_shoff
        0,          # e_flags
        64,         # e_ehsize
        56,         # e_phentsize
        phnum,      # e_phnum
        64,         # e_shentsize
        shnum,      # e_shnum
        0,          # e_shstrndx
    )
    assert len(header) == 64
    buf[0:64] = header

    # Program headers
    load_ph = struct.pack("<IIQQQQQQ", 1, 5, 0, 0, 0, file_size, file_size, 0x1000)
    buf[64:64 + 56] = load_ph
    if build_id is not None:
        note_ph = struct.pack(
            "<IIQQQQQQ", 4, 4, note_off, note_off, note_off, len(note), len(note), 4
        )
        buf[64 + 56:64 + 112] = note_ph

    if with_sections:
        null_sh = bytes(64)
        str_sh = struct.pack(
            "<IIQQQQIIQQ", 1, 3, 0, dynstr_off, dynstr_off, len(dynstr), 0, 0, 1, 0
        )
        sym_sh = struct.pack(
            "<IIQQQQIIQQ", 0, 11, 0, dynsym_off, dynsym_off, len(dynsym), 1, 1, 8, 24
        )
        buf[shoff:shoff + 64] = null_sh
        buf[shoff + 64:shoff + 128] = str_sh
        buf[shoff + 128:shoff + 192] = sym_sh
    return bytes(buf)


def build_simple_elf(marker: bytes = b"") -> bytes:
    return build_elf(payload=marker)


# ---------------------------------------------------------------------------
# Minimal Android binary XML (AXML) manifest builder
# ---------------------------------------------------------------------------


def _pool_len(value: int) -> bytes:
    if value > 0x7F:
        return bytes([0x80 | (value >> 8), value & 0xFF])
    return bytes([value])


class _StringPool:
    def __init__(self) -> None:
        self.strings: list[str] = []
        self.index: dict[str, int] = {}

    def add(self, text: str) -> int:
        if text in self.index:
            return self.index[text]
        idx = len(self.strings)
        self.strings.append(text)
        self.index[text] = idx
        return idx

    def encode(self) -> bytes:
        offsets = []
        data = bytearray()
        for text in self.strings:
            offsets.append(len(data))
            raw = text.encode("utf-8")
            char_len = len(text.encode("utf-16-le")) // 2
            data.extend(_pool_len(char_len))
            data.extend(_pool_len(len(raw)))
            data.extend(raw)
            data.append(0)
        strings_start = 28 + 4 * len(self.strings)
        pad = (-len(data)) % 4
        size = strings_start + len(data) + pad
        header = struct.pack(
            "<HHIIIIII", 1, 28, size, len(self.strings), 0, 0x100, strings_start, 0
        )
        return header + b"".join(struct.pack("<I", o) for o in offsets) + bytes(data) + bytes(pad)


def build_axml(
    *,
    package: str = "com.example.kosuzu",
    version_code: int = 42,
    version_name: str = "1.2.3",
    min_sdk: int = 23,
    target_sdk: int = 31,
    extract_native_libs: bool = True,
    app_label: str = "Fixture App",
) -> bytes:
    pool = _StringPool()

    def start_element(tag: str, attrs: list[tuple[str, int, int]]) -> bytes:
        body = bytearray()
        for attr_name, dtype, data in attrs:
            body.extend(
                struct.pack(
                    "<IIIHBBI",
                    0xFFFFFFFF,
                    pool.add(attr_name),
                    0xFFFFFFFF,
                    8,
                    0,
                    dtype,
                    data & 0xFFFFFFFF,
                )
            )
        size = 16 + 20 + len(body)
        node = struct.pack("<HHIII", 0x0102, 16, size, 0, 0xFFFFFFFF)
        ext = struct.pack(
            "<IIHHHHHH",
            0xFFFFFFFF,
            pool.add(tag),
            20,
            20,
            len(attrs),
            0,
            0,
            0,
        )
        return node + ext + bytes(body)

    T_STRING = 0x03
    T_INT_DEC = 0x10
    T_BOOL = 0x12

    elements = bytearray()
    elements.extend(
        start_element(
            "manifest",
            [
                ("package", T_STRING, pool.add(package)),
                ("versionCode", T_INT_DEC, version_code),
                ("versionName", T_STRING, pool.add(version_name)),
            ],
        )
    )
    elements.extend(
        start_element(
            "uses-sdk",
            [
                ("minSdkVersion", T_INT_DEC, min_sdk),
                ("targetSdkVersion", T_INT_DEC, target_sdk),
            ],
        )
    )
    app_attrs = [("extractNativeLibs", T_BOOL, 0xFFFFFFFF if extract_native_libs else 0)]
    if app_label:
        app_attrs.append(("label", T_STRING, pool.add(app_label)))
    elements.extend(start_element("application", app_attrs))
    pool_chunk = pool.encode()
    total = 8 + len(pool_chunk) + len(elements)
    root = struct.pack("<HHI", 0x0003, 8, total)
    return root + pool_chunk + bytes(elements)


# ---------------------------------------------------------------------------
# Synthetic APK builder and fixture bundle
# ---------------------------------------------------------------------------


def build_apk(
    path: Path,
    *,
    package: str = "com.example.kosuzu",
    version_code: int = 42,
    version_name: str = "1.2.3",
    min_sdk: int = 23,
    target_sdk: int = 31,
    extract_native_libs: bool = True,
    app_label: str = "Fixture App",
    libil2cpp: bytes,
    libunity: bytes,
    libmain: bytes,
    font: bytes = b"UnityFS\0fixture-font-asset",
    include_old_signatures: bool = True,
) -> Path:
    manifest = build_axml(
        package=package,
        version_code=version_code,
        version_name=version_name,
        min_sdk=min_sdk,
        target_sdk=target_sdk,
        extract_native_libs=extract_native_libs,
        app_label=app_label,
    )

    def add(zf: zipfile.ZipFile, name: str, data: bytes, stored: bool = False) -> None:
        info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
        info.external_attr = 0o100644 << 16
        zf.writestr(info, data)

    with zipfile.ZipFile(path, "w") as zf:
        add(zf, "AndroidManifest.xml", manifest)
        add(zf, "classes.dex", b"dex\n035\x00synthetic-fixture")
        add(zf, "resources.arsc", b"synthetic-resources")
        add(zf, "lib/arm64-v8a/libil2cpp.so", libil2cpp)
        add(zf, "lib/arm64-v8a/libunity.so", libunity)
        add(zf, "lib/arm64-v8a/libmain.so", libmain)
        add(zf, "lib/arm64-v8a/libextra.so", b"extra-stored-fixture-so" * 4, stored=True)
        add(zf, "assets/font/common.xab", font, stored=True)
        add(zf, "META-INF/androidx.core_core.version", b"1")
        add(zf, "META-INF/fixture.kotlin_module", b"kotlin")
        if include_old_signatures:
            add(zf, "META-INF/MANIFEST.MF", b"Manifest-Version: 1.0\r\n\r\n")
            add(zf, "META-INF/FIXTURE.SF", b"Signature-Version: 1.0\r\n")
            add(zf, "META-INF/FIXTURE.RSA", b"fake-signature")
    return path


def make_libil2cpp_bytes(
    *,
    build_id: bytes = bytes(range(20)),
    prologues: dict[str, list[int]] | None = None,
    rvas: dict[str, int] | None = None,
    anchor_rva: int = ANCHOR_RVA,
) -> bytes:
    prologues = prologues or HOOK_PROLOGUES
    rvas = rvas or HOOK_RVAS
    code_at: dict[int, bytes] = {}
    for hook_id, words in prologues.items():
        code_at[rvas[hook_id]] = struct.pack("<4I", *words)
    code_at[anchor_rva] = b"\xc0\x03\x5f\xd6"  # ret
    return build_elf(
        build_id=build_id,
        symbols={"il2cpp_string_new_utf16": anchor_rva},
        code_at=code_at,
        payload=b"il2cpp-fixture",
        with_sections=True,
    )


def build_adapter(
    *,
    apk_sha256: str,
    apk_size: int,
    libil2cpp: bytes,
    libunity: bytes,
    libmain: bytes,
    il2cpp_build_id: str,
    unity_build_id: str,
    package: str = "com.example.kosuzu",
    version_code: int = 42,
    version_name: str = "1.2.3",
    min_sdk: int = 23,
    anchor_rva: int = ANCHOR_RVA,
    prologues: dict[str, list[int]] | None = None,
    rvas: dict[str, int] | None = None,
) -> dict:
    prologues = prologues or HOOK_PROLOGUES
    rvas = rvas or HOOK_RVAS
    metadata = {
        "populate_string": ("UnityEngine", "TMPro", "TMP_Text", "PopulateTextBackingArray", ["System.String", "System.Int32", "System.Int32"]),
        "populate_stringbuilder": ("UnityEngine", "TMPro", "TMP_Text", "PopulateTextBackingArray", ["System.Text.StringBuilder", "System.Int32", "System.Int32"]),
        "populate_chararray": ("UnityEngine", "TMPro", "TMP_Text", "PopulateTextBackingArray", ["System.Char[]", "System.Int32", "System.Int32"]),
        "getmessage_by_label": ("Assembly-CSharp", "XeApp.Game.Net", "MessageMapAccessor", "GetMessageByLabel", ["D4L.TakashoFes.DataContext.IMessageMapContext", "System.String"]),
    }
    hooks = []
    for hook_id in ("populate_string", "populate_stringbuilder", "populate_chararray", "getmessage_by_label"):
        assembly, namespace, type_name, method, params = metadata[hook_id]
        hooks.append(
            {
                "id": hook_id,
                "enabled": True,
                "rva": f"0x{rvas[hook_id]:x}",
                "prologue": [f"0x{w:08x}" for w in prologues[hook_id]],
                "metadata": {
                    "assembly": assembly,
                    "namespace": namespace,
                    "type": type_name,
                    "method": method,
                    "params": params,
                },
            }
        )
    return {
        "schema": "kosuzu.adapter.v1",
        "adapter_id": f"fixture-android-{version_name}-{version_code}-arm64",
        "platform": "android",
        "abi": "arm64-v8a",
        "module_abi": 1,
        "translation_abi": 1,
        "font_profile": "fixture-zh-hans",
        "game": {
            "package": package,
            "version_code": version_code,
            "version_name": version_name,
            "min_sdk": min_sdk,
        },
        "apk": {"sha256": apk_sha256, "size": apk_size},
        "libraries": {
            "libil2cpp.so": {"sha256": sha256_hex(libil2cpp), "size": len(libil2cpp), "build_id": il2cpp_build_id},
            "libunity.so": {"sha256": sha256_hex(libunity), "size": len(libunity), "build_id": unity_build_id},
            "libmain.so": {"sha256": sha256_hex(libmain), "size": len(libmain)},
        },
        "anchors": {"il2cpp_string_new_utf16": f"0x{anchor_rva:x}"},
        "hooks": hooks,
    }


class Stage3Fixture:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.libil2cpp_build_id = bytes(range(20))
        self.libunity_build_id = bytes(range(20, 40))
        self.package = "com.example.kosuzu"
        self.version_code = 42
        self.version_name = "1.2.3"
        self.min_sdk = 23

        self.libil2cpp = make_libil2cpp_bytes(build_id=self.libil2cpp_build_id)
        self.libunity = build_elf(build_id=self.libunity_build_id, payload=b"unity-fixture")
        self.libmain = build_elf(payload=b"libmain.so\0fixture-main")
        self.font = b"UnityFS\0synthetic-font-fixture"
        self.font_path = self.root / "font.xab"
        self.font_path.write_bytes(self.font)
        self.original_apk = self.root / "original.apk"
        build_apk(
            self.original_apk,
            package=self.package,
            version_code=self.version_code,
            version_name=self.version_name,
            min_sdk=self.min_sdk,
            libil2cpp=self.libil2cpp,
            libunity=self.libunity,
            libmain=self.libmain,
            font=self.font,
        )
        apk_bytes = self.original_apk.read_bytes()
        self.module = self.root / "libkosuzu_patch.so"
        self.module.write_bytes(build_simple_elf(marker=b"kosuzu-module-fixture"))
        self.wrapper = self.root / "libmain.so"
        self.wrapper.write_bytes(build_simple_elf(marker=b"kosuzu-wrapper-fixture"))
        self.translation = self.root / "kosuzu_zh_hans.bin"
        self.translation.write_bytes(build_kztp())
        self.adapter_path = self.root / "adapter.json"
        adapter = build_adapter(
            apk_sha256=sha256_hex(apk_bytes),
            apk_size=len(apk_bytes),
            libil2cpp=self.libil2cpp,
            libunity=self.libunity,
            libmain=self.libmain,
            il2cpp_build_id=self.libil2cpp_build_id.hex(),
            unity_build_id=self.libunity_build_id.hex(),
            package=self.package,
            version_code=self.version_code,
            version_name=self.version_name,
            min_sdk=self.min_sdk,
        )
        self.adapter_path.write_text(json.dumps(adapter, indent=2) + "\n", encoding="utf-8")
        self.adapter = adapter

    def variant_adapter(self, name: str, mutate=None) -> Path:
        data = json.loads(json.dumps(self.adapter))
        if mutate is not None:
            mutate(data)
        path = self.root / name
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        return path

    def rebuild_apk(self, name: str, *, min_sdk: int = 23, version_code: int = 42,
                    version_name: str = "1.2.3", extract_native_libs: bool = True,
                    libil2cpp: bytes | None = None) -> tuple[Path, Path]:
        """Builds a new APK and matching adapter; returns (apk_path, adapter_path)."""
        libil2cpp = self.libil2cpp if libil2cpp is None else libil2cpp
        apk_path = self.root / f"{name}.apk"
        build_apk(
            apk_path,
            package=self.package,
            version_code=version_code,
            version_name=version_name,
            min_sdk=min_sdk,
            extract_native_libs=extract_native_libs,
            libil2cpp=libil2cpp,
            libunity=self.libunity,
            libmain=self.libmain,
            font=self.font,
        )
        apk_bytes = apk_path.read_bytes()
        adapter = build_adapter(
            apk_sha256=sha256_hex(apk_bytes),
            apk_size=len(apk_bytes),
            libil2cpp=libil2cpp,
            libunity=self.libunity,
            libmain=self.libmain,
            il2cpp_build_id=bytes(range(20)).hex(),
            unity_build_id=self.libunity_build_id.hex(),
            package=self.package,
            version_code=version_code,
            version_name=version_name,
            min_sdk=min_sdk,
        )
        adapter_path = self.root / f"{name}_adapter.json"
        adapter_path.write_text(json.dumps(adapter, indent=2) + "\n", encoding="utf-8")
        return apk_path, adapter_path


def make_fixture(root: Path) -> Stage3Fixture:
    return Stage3Fixture(root)
