#!/usr/bin/env python3
"""Validate Kosuzu version adapters and generate native hook glue.

Usage:
  adapter_gen.py validate <adapter.json>
  adapter_gen.py generate-native --adapter <adapter.json> --out-dir <dir>
  adapter_gen.py bootstrap --apk <new.apk> --previous <old adapter.json> \
      --out <candidate.json> [--report <drift.json>] [--adapter-id <id>] \
      [--old-snapshot <old.json> --new-snapshot <new.json>] \
      [--translations <zh_Hans.json>] [--force]

Generated files (not committed):
  kosuzu_adapter_config.h
  kosuzu_adapter_trampolines.S
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import adapter_bootstrap  # noqa: E402

SCHEMA = "kosuzu.adapter.v1"
KNOWN_HOOKS = {
    "populate_string": 0,
    "populate_stringbuilder": 1,
    "populate_chararray": 2,
    "getmessage_by_label": 3,
    "set_command_list": 4,
    "is_embedded_bundle": 5,
    "set_target_frame_rate": 6,
}
# The original four hooks remain mandatory so older fixtures stay valid; the
# story script hook is optional until an adapter enables it.
REQUIRED_HOOKS = {
    "populate_string",
    "populate_stringbuilder",
    "populate_chararray",
    "getmessage_by_label",
}
HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX32 = re.compile(r"^(?:0x)?[0-9a-fA-F]{1,8}$")


class AdapterError(ValueError):
    pass


def parse_u32(value: object, what: str, *, require_hex_string: bool = False) -> int:
    if isinstance(value, bool):
        raise AdapterError(f"{what}: boolean is not a number")
    if isinstance(value, int):
        n = value
    elif isinstance(value, str) and value.lower().startswith("0x"):
        try:
            n = int(value, 16)
        except ValueError as exc:
            raise AdapterError(f"{what}: invalid hex value {value!r}") from exc
    elif require_hex_string and isinstance(value, str):
        try:
            n = int(value, 16)
        except ValueError as exc:
            raise AdapterError(f"{what}: invalid hex value {value!r}") from exc
    else:
        raise AdapterError(f"{what}: expected integer or 0x-hex string")
    if n < 0 or n > 0xFFFFFFFF:
        raise AdapterError(f"{what}: out of 32-bit range: {value!r}")
    return n


def require_str(obj: dict, key: str, where: str, *, pattern: re.Pattern | None = None) -> str:
    value = obj.get(key)
    if not isinstance(value, str) or not value:
        raise AdapterError(f"{where}.{key}: expected non-empty string")
    if pattern is not None and not pattern.match(value):
        raise AdapterError(f"{where}.{key}: invalid format {value!r}")
    return value


def require_int(obj: dict, key: str, where: str, minimum: int = 0) -> int:
    value = obj.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise AdapterError(f"{where}.{key}: expected integer >= {minimum}")
    return value


def validate_adapter(data: object) -> dict:
    if not isinstance(data, dict):
        raise AdapterError("adapter root must be an object")
    if data.get("schema") != SCHEMA:
        raise AdapterError(f"schema must be {SCHEMA!r}")
    require_str(data, "adapter_id", "adapter")
    if require_str(data, "platform", "adapter") != "android":
        raise AdapterError("platform must be 'android'")
    if require_str(data, "abi", "adapter") != "arm64-v8a":
        raise AdapterError("abi must be 'arm64-v8a'")
    if require_int(data, "module_abi", "adapter", 1) != 1:
        raise AdapterError("module_abi must be 1")
    if require_int(data, "translation_abi", "adapter", 1) != 1:
        raise AdapterError("translation_abi must be 1")
    require_str(data, "font_profile", "adapter")

    game = data.get("game")
    if not isinstance(game, dict):
        raise AdapterError("game must be an object")
    require_str(game, "package", "game")
    require_int(game, "version_code", "game", 1)
    require_str(game, "version_name", "game")
    require_int(game, "min_sdk", "game", 1)

    apk = data.get("apk")
    if not isinstance(apk, dict):
        raise AdapterError("apk must be an object")
    require_str(apk, "sha256", "apk", pattern=HEX64)
    require_int(apk, "size", "apk", 1)

    libraries = data.get("libraries")
    if not isinstance(libraries, dict):
        raise AdapterError("libraries must be an object")
    for name in ("libil2cpp.so", "libunity.so", "libmain.so"):
        lib = libraries.get(name)
        if not isinstance(lib, dict):
            raise AdapterError(f"libraries.{name}: expected object")
        require_str(lib, "sha256", f"libraries.{name}", pattern=HEX64)
        require_int(lib, "size", f"libraries.{name}", 1)
        if name in ("libil2cpp.so", "libunity.so"):
            require_str(lib, "build_id", f"libraries.{name}", pattern=HEX40)

    anchors = data.get("anchors")
    if not isinstance(anchors, dict):
        raise AdapterError("anchors must be an object")
    parse_u32(anchors.get("il2cpp_string_new_utf16"), "anchors.il2cpp_string_new_utf16")
    if set(anchors) != {"il2cpp_string_new_utf16"}:
        raise AdapterError("anchors currently supports only il2cpp_string_new_utf16")

    hooks = data.get("hooks")
    if not isinstance(hooks, list) or not hooks:
        raise AdapterError("hooks must be a non-empty array")
    seen_ids: set[str] = set()
    seen_rvas: set[int] = set()
    for index, hook in enumerate(hooks):
        where = f"hooks[{index}]"
        if not isinstance(hook, dict):
            raise AdapterError(f"{where}: expected object")
        hook_id = require_str(hook, "id", where)
        if hook_id not in KNOWN_HOOKS:
            raise AdapterError(f"{where}.id: unknown hook id {hook_id!r}")
        if hook_id in seen_ids:
            raise AdapterError(f"{where}.id: duplicate hook id {hook_id!r}")
        seen_ids.add(hook_id)
        if not isinstance(hook.get("enabled"), bool):
            raise AdapterError(f"{where}.enabled: expected boolean")
        rva = parse_u32(hook.get("rva"), f"{where}.rva")
        if (rva & 3) != 0:
            raise AdapterError(f"{where}.rva: must be 4-byte aligned")
        if rva in seen_rvas:
            raise AdapterError(f"{where}.rva: duplicate RVA")
        seen_rvas.add(rva)
        prologue = hook.get("prologue")
        if not isinstance(prologue, list) or len(prologue) != 4:
            raise AdapterError(f"{where}.prologue: expected 4 instruction words")
        for w_index, word in enumerate(prologue):
            if not isinstance(word, str) or not HEX32.match(word):
                raise AdapterError(f"{where}.prologue[{w_index}]: expected 32-bit hex string")
            parse_u32(word, f"{where}.prologue[{w_index}]")
        metadata = hook.get("metadata")
        if not isinstance(metadata, dict):
            raise AdapterError(f"{where}.metadata: expected object")
        for key in ("assembly", "namespace", "type", "method"):
            require_str(metadata, key, f"{where}.metadata")
        params = metadata.get("params")
        if not isinstance(params, list) or not all(isinstance(p, str) and p for p in params):
            raise AdapterError(f"{where}.metadata.params: expected string array")
    missing = REQUIRED_HOOKS - seen_ids
    if missing:
        raise AdapterError(f"missing required hooks: {', '.join(sorted(missing))}")
    enabled = [h for h in hooks if h["enabled"]]
    if not enabled:
        raise AdapterError("at least one hook must be enabled")
    return data


def c_string(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def generate_header(adapter: dict) -> str:
    il2cpp = adapter["libraries"]["libil2cpp.so"]
    unity = adapter["libraries"]["libunity.so"]
    anchor = parse_u32(adapter["anchors"]["il2cpp_string_new_utf16"], "anchor")
    lines = [
        "// Generated by tools/adapter-gen/adapter_gen.py. Do not edit or commit.",
        "#pragma once",
        "#include <stdint.h>",
        "namespace kosuzu {",
        "namespace generated {",
        f"constexpr char kAdapterId[] = {c_string(adapter['adapter_id'])};",
        f"constexpr char kExpectedIl2CppBuildId[] = {c_string(il2cpp['build_id'])};",
        f"constexpr char kExpectedUnityBuildId[] = {c_string(unity['build_id'])};",
        f"constexpr uint32_t kAnchorIl2CppStringNewUtf16Rva = 0x{anchor:08x}u;",
        "struct HookDescriptor {",
        "    uint32_t handler;",
        "    const char* id;",
        "    uint32_t rva;",
        "    uint32_t prologue[4];",
        "    bool enabled;",
        "};",
        "constexpr HookDescriptor kHooks[] = {",
    ]
    for hook in adapter["hooks"]:
        kind = KNOWN_HOOKS[hook["id"]]
        rva = parse_u32(hook["rva"], f"{hook['id']}.rva")
        words = ", ".join(f"0x{parse_u32(w, 'prologue'):08x}u" for w in hook["prologue"])
        enabled = "true" if hook["enabled"] else "false"
        lines.append(f"    {{{kind}u, {c_string(hook['id'])}, 0x{rva:08x}u, {{{words}}}, {enabled}}},")
    lines += [
        "};",
        "constexpr uint32_t kHookCount = sizeof(kHooks) / sizeof(kHooks[0]);",
        "}  // namespace generated",
        "}  // namespace kosuzu",
        "",
    ]
    return "\n".join(lines)


def generate_trampolines(adapter: dict) -> str:
    lines = [
        "// Generated by tools/adapter-gen/adapter_gen.py. Do not edit or commit.",
        "// Replays each target's first four instructions, then branches to the",
        "// caller-populated return slot (target + 16).",
        ".text",
        "",
    ]
    for hook in adapter["hooks"]:
        hook_id = hook["id"]
        tramp = f"kp_tramp_{hook_id}"
        ret = f"kp_ret_{hook_id}"
        lines += [
            f".global {tramp}",
            f".hidden {tramp}",
            f".type {tramp}, %function",
            f"{tramp}:",
        ]
        for word in hook["prologue"]:
            lines.append(f"    .word 0x{parse_u32(word, 'prologue'):08x}")
        lines += [
            f"    adrp x17, {ret}",
            f"    ldr x17, [x17, :lo12:{ret}]",
            "    br x17",
            f".size {tramp}, .-{tramp}",
            "",
        ]
    lines.append('.section .note.GNU-stack,"",%progbits')
    lines.append("")
    return "\n".join(lines)


def cmd_validate(args: argparse.Namespace) -> int:
    data = json.loads(Path(args.adapter).read_text(encoding="utf-8"))
    adapter = validate_adapter(data)
    enabled = [h["id"] for h in adapter["hooks"] if h["enabled"]]
    print(f"valid adapter: {adapter['adapter_id']} (hooks={len(adapter['hooks'])}, enabled={','.join(enabled)})")
    return 0


def cmd_bootstrap(args: argparse.Namespace) -> int:
    previous = validate_adapter(
        json.loads(Path(args.previous).read_text(encoding="utf-8"))
    )
    out_path = Path(args.out)
    report_path = Path(args.report) if args.report else out_path.with_name(
        out_path.stem + ".drift.json"
    )
    report_path = adapter_bootstrap.guard_raw_report_path(report_path)
    if out_path.exists() and not args.force:
        raise AdapterError(f"output exists (pass --force to overwrite): {out_path}")
    if report_path.exists() and not args.force:
        raise AdapterError(f"report exists (pass --force to overwrite): {report_path}")
    candidate, resolutions, _ = adapter_bootstrap.bootstrap_adapter(
        Path(args.apk), previous, adapter_id=args.adapter_id
    )
    candidate = validate_adapter(candidate)
    old_snapshot = Path(args.old_snapshot) if args.old_snapshot else None
    new_snapshot = Path(args.new_snapshot) if args.new_snapshot else None
    translations = Path(args.translations) if args.translations else None
    report = adapter_bootstrap.build_drift_report(
        previous,
        candidate,
        resolutions,
        old_snapshot_path=old_snapshot,
        new_snapshot_path=new_snapshot,
        translations_path=translations,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(candidate, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"bootstrapped adapter: {candidate['adapter_id']}")
    for item in resolutions:
        state = "enabled" if item["enabled"] else "disabled"
        print(
            f"  {item['id']}: 0x{int(item['new_rva'], 16):x} "
            f"({item['resolution']}, {state})"
        )
    print(f"generated {out_path}")
    print(f"generated {report_path}")
    return 0


def cmd_generate(args: argparse.Namespace) -> int:
    data = json.loads(Path(args.adapter).read_text(encoding="utf-8"))
    adapter = validate_adapter(data)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    header = out_dir / "kosuzu_adapter_config.h"
    trampolines = out_dir / "kosuzu_adapter_trampolines.S"
    header.write_text(generate_header(adapter), encoding="utf-8")
    trampolines.write_text(generate_trampolines(adapter), encoding="utf-8")
    print(f"generated {header}")
    print(f"generated {trampolines}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p_validate = sub.add_parser("validate")
    p_validate.add_argument("adapter")
    p_validate.set_defaults(func=cmd_validate)
    p_generate = sub.add_parser("generate-native")
    p_generate.add_argument("--adapter", required=True)
    p_generate.add_argument("--out-dir", required=True)
    p_generate.set_defaults(func=cmd_generate)
    p_bootstrap = sub.add_parser("bootstrap")
    p_bootstrap.add_argument("--apk", required=True)
    p_bootstrap.add_argument("--previous", required=True)
    p_bootstrap.add_argument("--out", required=True)
    p_bootstrap.add_argument("--report")
    p_bootstrap.add_argument("--adapter-id")
    p_bootstrap.add_argument("--old-snapshot")
    p_bootstrap.add_argument("--new-snapshot")
    p_bootstrap.add_argument("--translations")
    p_bootstrap.add_argument("--force", action="store_true")
    p_bootstrap.set_defaults(func=cmd_bootstrap)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (AdapterError, adapter_bootstrap.BootstrapError, OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
