#!/usr/bin/env python3
"""Bake the Simplified Chinese dynamic TMP font bundle from stock common.xab.

Requires UnityPy in the running interpreter (use plain `python3`, not `-I`).
The stock common.xab and Noto CJK OTF are user-provided and never committed.

What it does (validated by the Stage 1 spike and by payload/fonts/font_profile.json):
  * main TMP font (FOT-RodinNTLGPro-M SDF) -> dynamic atlas population,
    m_SourceFontFile -> legacy font object, cleared glyph/character tables,
    full free-rect, face family renamed to Noto Sans CJK SC;
  * legacy font m_FontData -> Noto Sans CJK SC OTF bytes, m_FontNames updated;
  * main 4096x4096 Alpha8 atlas -> readable, inline and zero-initialized so
    runtime dynamic glyph generation starts from an empty bitmap. Copying the
    stock baked pixels instead leaves fragments of the old Japanese glyphs in
    atlas padding/edges, which show up as broken thin lines around new text.

Usage:
  python3 tools/font-baker/bake_font_xab.py \
      --profile payload/fonts/font_profile.json \
      --common-xab <stock assets/font/common.xab> \
      --font-otf <NotoSansCJKsc-Regular.otf> \
      --out _local/stage2/payload/common.xab
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_source(path: Path, expected_sha: str | None, expected_size: int | None,
                 what: str) -> bytes:
    if not path.is_file():
        raise SystemExit(f"{what}: file not found: {path}")
    data = path.read_bytes()
    if expected_size is not None and len(data) != expected_size:
        raise SystemExit(f"{what}: size mismatch: got {len(data)}, expected {expected_size}")
    if expected_sha is not None and hashlib.sha256(data).hexdigest() != expected_sha:
        raise SystemExit(f"{what}: sha256 mismatch (unexpected source file)")
    return data


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", required=True)
    ap.add_argument("--common-xab", required=True)
    ap.add_argument("--font-otf", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    profile = json.loads(Path(args.profile).read_text(encoding="utf-8"))
    if profile.get("schema") != "kosuzu.font_profile.v1":
        raise SystemExit("profile: unsupported schema")
    src = profile["source_common_xab"]
    font_meta = profile["source_font"]
    targets = profile["targets"]

    main_tmp = int(targets["main_tmp_font_path_id"])
    legacy_font = int(targets["legacy_source_font_path_id"])
    main_atlas = int(targets["main_atlas_texture_path_id"])
    atlas_w = int(targets["main_atlas_width"])
    atlas_h = int(targets["main_atlas_height"])
    font_name = font_meta["name"]
    otf_sha = str(font_meta["sha256"]).lower()
    otf_size = int(font_meta["size"])

    common_sha = sha256_file(Path(args.common_xab))
    if common_sha != src["sha256"].lower():
        raise SystemExit(f"common.xab: sha256 mismatch (got {common_sha}); "
                         "supply the stock unmodified asset bundle")
    noto = check_source(Path(args.font_otf), otf_sha, otf_size, "font OTF")

    try:
        import UnityPy
    except ImportError as exc:
        raise SystemExit("UnityPy is required; run with plain `python3` (not -I)") from exc

    t0 = time.time()
    env = UnityPy.load(args.common_xab)
    print(f"loaded bundle ({time.time() - t0:.2f}s)")

    tex = next((o for o in env.objects if o.path_id == main_atlas), None)
    if tex is None:
        raise SystemExit("main atlas texture not found")
    td = tex.read_typetree()
    if td.get("m_Width") != atlas_w or td.get("m_Height") != atlas_h:
        raise SystemExit("main atlas dimensions differ from profile")
    reskey = next((k for k in env.file.files.keys() if k.endswith(".resS")), None)
    if reskey is None:
        raise SystemExit("bundle .resS stream not found")
    resbytes = env.file.files[reskey].bytes
    st = td["m_StreamData"]
    off, sz = int(st["offset"]), int(st["size"])
    if sz != atlas_w * atlas_h:
        raise SystemExit(f"main atlas stream size {sz} != {atlas_w * atlas_h}")
    if len(resbytes) < off + sz:
        raise SystemExit("main atlas stream truncated")
    # Dynamic mode rebuilds the glyph table from scratch, so the stock baked
    # atlas is unused. Start from zeros: keeping the stock pixels leaks old
    # Japanese glyph edges into the new glyphs' padding as broken line artifacts.
    zero_atlas = bytes(sz)
    td["m_IsReadable"] = True
    td["image data"] = zero_atlas
    td["m_StreamData"] = {"offset": 0, "size": 0, "path": ""}
    tex.save_typetree(td)
    print(f"main atlas inlined + readable + zeroed ({len(zero_atlas)} bytes)")

    obj = next((o for o in env.objects if o.path_id == legacy_font), None)
    if obj is None:
        raise SystemExit("legacy font object not found")
    d = obj.read_typetree()
    d["m_FontData"] = noto
    d["m_FontNames"] = [font_name]
    obj.save_typetree(d)
    print("legacy font payload replaced")

    obj = next((o for o in env.objects if o.path_id == main_tmp), None)
    if obj is None:
        raise SystemExit("main TMP font object not found")
    d = obj.read_typetree()
    d["m_SourceFontFile"] = {"m_FileID": 0, "m_PathID": legacy_font}
    d["m_AtlasPopulationMode"] = 1
    d["m_GlyphTable"] = []
    d["m_CharacterTable"] = []
    d["m_UsedGlyphRects"] = []
    d["m_FreeGlyphRects"] = [{"m_X": 0, "m_Y": 0, "m_Width": atlas_w, "m_Height": atlas_h}]
    d["m_FaceInfo"]["m_FamilyName"] = font_name
    obj.save_typetree(d)
    print("main TMP font switched to dynamic")

    data = env.file.save(packer="original")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(f"wrote {out} ({len(data)} bytes)")

    # Self-verification pass.
    env2 = UnityPy.load(str(out))
    td2 = next(o for o in env2.objects if o.path_id == main_atlas).read_typetree()
    legacy2 = next(o for o in env2.objects if o.path_id == legacy_font).read_typetree()
    tmp2 = next(o for o in env2.objects if o.path_id == main_tmp).read_typetree()
    assert td2["m_IsReadable"] is True
    assert td2["image data"] == zero_atlas and len(td2["image data"]) == sz
    assert len(legacy2["m_FontData"]) == otf_size
    assert legacy2["m_FontNames"] == [font_name]
    assert tmp2["m_AtlasPopulationMode"] == 1
    assert tmp2["m_SourceFontFile"]["m_PathID"] == legacy_font
    assert tmp2["m_FaceInfo"]["m_FamilyName"] == font_name
    print("verified output bundle")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
