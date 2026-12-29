#!/usr/bin/env python3
"""Bake the two downloaded Japanese-style TMP font bundles to a Chinese font.

Stock game uses two downloaded bundles for decorative/story text:
  * font/matissevpro.xab  (FOT-MatisseVPro-DB SDF)
  * font/tsukuminpr6nb.xab (FOT-TsukuMinPr6N-B SDF)

Both are static TMP fonts whose baked atlases lack Simplified Chinese glyphs.
This tool converts each TMP_FontAsset to dynamic mode sourced from the supplied
``极影毁片辉宋.ttf`` (Bold, OFL 1.1) and replaces the legacy Font payload.
The font covers all codepoints used by the current translation payload, so the
fallback merge step is skipped and the TTF is embedded byte-for-byte.  When a
future base font is missing payload codepoints, ``--fallback-otf`` (for example
the OFL-licensed Noto Sans CJK SC OTF) can still be supplied to merge just those
missing glyphs plus any configured ``fallback_ranges``.

Requires UnityPy and fontTools (plain ``python3``, not ``-I``). Input stock
bundles and the supplied TTF stay local under ``_local/`` and are never
committed.

Usage:
  python3 tools/font-baker/bake_localized_font_xab.py \
      --profiles payload/fonts/localized_font_profiles.json \
      --source-dir _local/stage4/prod_v19/source_fonts \
      --font-ttf _local/stage1/JiyingHuisong-Bold.ttf \
      --translations payload/translations/zh_Hans.json \
      --out-dir _local/stage4/prod_v19/fonts \
      --merged-ttf _local/stage4/prod_v19/fonts/JiyingHuisong.ttf
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import time
from pathlib import Path


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_input(path: Path, expected_sha: str, expected_size: int, what: str) -> bytes:
    if not path.is_file():
        raise SystemExit(f"{what}: file not found: {path}")
    data = path.read_bytes()
    if len(data) != expected_size:
        raise SystemExit(f"{what}: size mismatch: got {len(data)}, expected {expected_size}")
    if hashlib.sha256(data).hexdigest() != expected_sha.lower():
        raise SystemExit(f"{what}: sha256 mismatch (unexpected source file)")
    return data


def load_translation_text(path: Path) -> list[str]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    if doc.get("schema") != "kosuzu.translations.v1" or not isinstance(doc.get("entries"), list):
        raise SystemExit("translations: unsupported schema or missing entries")
    texts = []
    for entry in doc["entries"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("translation"), str):
            raise SystemExit("translations: malformed entry")
        texts.append(entry["translation"])
    return texts


def build_merged_font(base_path: Path, fallback_path: Path | None,
                      translations_path: Path,
                      ranges: list[list[int]]) -> tuple[bytes, dict]:
    from fontTools.pens.cu2quPen import Cu2QuPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont

    base = TTFont(str(base_path))
    base_cmap = base.getBestCmap() or {}
    texts = load_translation_text(translations_path)
    required: set[int] = set()
    for text in texts:
        for ch in text:
            cp = ord(ch)
            if cp < 0x20 or cp == 0x7F:
                continue  # layout control characters are not drawn from cmap
            if cp not in base_cmap:
                required.add(cp)

    fallback_cmap: dict[int, str] = {}
    if fallback_path is not None:
        fallback = TTFont(str(fallback_path))
        fallback_cmap = fallback.getBestCmap() or {}
        for cp in fallback_cmap:
            if cp in base_cmap:
                continue
            if any(lo <= cp <= hi for lo, hi in ranges):
                required.add(cp)

    if required and fallback_path is None:
        sample = "".join(chr(cp) for cp in sorted(required)[:30])
        raise SystemExit("base font lacks required codepoints and no fallback font was provided: "
                         f"{sorted(required)[:30]} ({sample!r})")

    payload_codepoints = {ord(ch) for text in texts for ch in text
                          if ord(ch) >= 0x20 and ord(ch) != 0x7F}
    if not required:
        merged = base_path.read_bytes()
        return merged, {
            "base_glyphs": len(base.getGlyphOrder()),
            "fallback_glyphs_added": 0,
            "fallback_used": False,
            "merged_ttf_sha256": sha256_bytes(merged),
            "merged_size": len(merged),
            "merged_cmap_codepoints": len(base_cmap),
            "payload_codepoints_checked": len(payload_codepoints),
            "fallback_codepoints_first": [],
        }

    assert fallback_path is not None
    fallback = TTFont(str(fallback_path))
    fallback_cmap = fallback.getBestCmap() or {}
    fallback_glyph_set = fallback.getGlyphSet()
    unsupported = sorted(cp for cp in required if cp not in fallback_cmap)
    if unsupported:
        sample = "".join(chr(cp) for cp in unsupported[:30])
        raise SystemExit(f"fallback font lacks required codepoints: {unsupported[:30]} ({sample!r})")

    order = list(base.getGlyphOrder())
    glyf = base["glyf"]
    hmtx = base["hmtx"]
    # Copying advances assumes matching units/em; verify before merging.
    if int(base["head"].unitsPerEm) != int(fallback["head"].unitsPerEm):
        raise SystemExit("font unitsPerEm mismatch between base and fallback")
    added = []
    for cp in sorted(required):
        gname = f"kzfallback_{cp:04X}"
        if gname in glyf.glyphs:
            raise SystemExit(f"fallback glyph name collision: {gname}")
        src = fallback_glyph_set[fallback_cmap[cp]]
        tt_pen = TTGlyphPen(fallback_glyph_set)
        pen = Cu2QuPen(tt_pen, max_err=0.5, reverse_direction=True)
        src.draw(pen)
        glyph = tt_pen.glyph()
        glyph.recalcBounds(glyf)
        glyf[gname] = glyph
        hmtx.metrics[gname] = (int(src.width), int(getattr(glyph, "xMin", 0)))
        order.append(gname)
        for table in base["cmap"].tables:
            if table.isUnicode() and cp not in table.cmap:
                table.cmap[cp] = gname
        added.append(cp)
    base.setGlyphOrder(order)
    base["maxp"].numGlyphs = len(order)

    buf = io.BytesIO()
    base.save(buf)
    merged = buf.getvalue()

    # Self-verify: every character used in the payload must now be present.
    check = TTFont(io.BytesIO(merged))
    merged_cmap = check.getBestCmap() or {}
    missing = sorted({ord(ch) for text in texts for ch in text
                      if ord(ch) >= 0x20 and ord(ch) != 0x7F and ord(ch) not in merged_cmap})
    if missing:
        raise SystemExit(f"merged font still lacks payload codepoints: {missing[:30]}")
    stats = {
        "base_glyphs": len(order) - len(added),
        "fallback_glyphs_added": len(added),
        "fallback_used": True,
        "merged_ttf_sha256": sha256_bytes(merged),
        "merged_size": len(merged),
        "merged_cmap_codepoints": len(merged_cmap),
        "payload_codepoints_checked": len(payload_codepoints),
        "fallback_codepoints_first": added[:20],
    }
    return merged, stats


def bake_bundle(profile: dict, source_path: Path, merged_ttf: bytes,
                out_path: Path) -> dict:
    import UnityPy

    t0 = time.time()
    env = UnityPy.load(str(source_path))
    tmp_id = int(profile["tmp_font_path_id"])
    legacy_id = int(profile["legacy_font_path_id"])
    atlas_id = int(profile["atlas_texture_path_id"])
    width = int(profile["atlas_width"])
    height = int(profile["atlas_height"])
    family = profile["family_name"]

    atlas_obj = next((o for o in env.objects if o.path_id == atlas_id), None)
    legacy_obj = next((o for o in env.objects if o.path_id == legacy_id), None)
    tmp_obj = next((o for o in env.objects if o.path_id == tmp_id), None)
    if atlas_obj is None or legacy_obj is None or tmp_obj is None:
        raise SystemExit(f"{profile['id']}: expected font objects not found")

    atlas = atlas_obj.read_typetree()
    if atlas.get("m_Width") != width or atlas.get("m_Height") != height:
        raise SystemExit(f"{profile['id']}: atlas dimensions differ from profile")
    if atlas.get("m_TextureFormat") != 1:
        raise SystemExit(f"{profile['id']}: atlas is not Alpha8")
    zero_atlas = bytes(width * height)
    if len(atlas.get("image data", b"")) not in (0, width * height):
        raise SystemExit(f"{profile['id']}: unexpected inline atlas payload size")
    atlas["m_IsReadable"] = True
    atlas["image data"] = zero_atlas
    atlas["m_StreamData"] = {"offset": 0, "size": 0, "path": ""}
    atlas_obj.save_typetree(atlas)

    legacy = legacy_obj.read_typetree()
    legacy["m_FontData"] = merged_ttf
    legacy["m_FontNames"] = [family]
    legacy_obj.save_typetree(legacy)

    tmp = tmp_obj.read_typetree()
    tmp["m_SourceFontFile"] = {"m_FileID": 0, "m_PathID": legacy_id}
    tmp["m_AtlasPopulationMode"] = 1
    tmp["m_GlyphTable"] = []
    tmp["m_CharacterTable"] = []
    tmp["m_UsedGlyphRects"] = []
    tmp["m_FreeGlyphRects"] = [{"m_X": 0, "m_Y": 0, "m_Width": width, "m_Height": height}]
    tmp["m_FaceInfo"]["m_FamilyName"] = family
    tmp_obj.save_typetree(tmp)

    data = env.file.save(packer="original")
    if not data.startswith(b"UnityFS\0"):
        raise SystemExit(f"{profile['id']}: saved bundle lacks UnityFS header")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)

    # Self-verification reload.
    env2 = UnityPy.load(str(out_path))
    atlas2 = next(o for o in env2.objects if o.path_id == atlas_id).read_typetree()
    legacy2 = next(o for o in env2.objects if o.path_id == legacy_id).read_typetree()
    tmp2 = next(o for o in env2.objects if o.path_id == tmp_id).read_typetree()
    if atlas2["m_IsReadable"] is not True or bytes(atlas2["image data"]) != zero_atlas:
        raise SystemExit(f"{profile['id']}: atlas verification failed")
    if atlas2.get("m_StreamData", {}).get("size") != 0:
        raise SystemExit(f"{profile['id']}: atlas stream still populated")
    if bytes(legacy2["m_FontData"]) != merged_ttf or legacy2["m_FontNames"] != [family]:
        raise SystemExit(f"{profile['id']}: legacy font verification failed")
    if (tmp2["m_AtlasPopulationMode"] != 1 or
            int(tmp2["m_SourceFontFile"]["m_PathID"]) != legacy_id or
            tmp2["m_FaceInfo"]["m_FamilyName"] != family or
            tmp2["m_GlyphTable"] or tmp2["m_CharacterTable"]):
        raise SystemExit(f"{profile['id']}: TMP font verification failed")
    extra_files = sorted(env2.file.files.keys())
    report = {
        "id": profile["id"],
        "display_name": profile["display_name"],
        "source_file": profile["source_file"],
        "output_file": out_path.name,
        "output_size": len(data),
        "output_sha256": sha256_bytes(data),
        "bundle_files": extra_files,
        "tmp_font_name": tmp2.get("m_Name"),
        "family_name": family,
        "atlas_width": width,
        "atlas_height": height,
        "atlas_inlined_zeroed": True,
        "seconds": round(time.time() - t0, 2),
    }
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profiles", required=True, type=Path)
    ap.add_argument("--source-dir", required=True, type=Path)
    ap.add_argument("--font-ttf", required=True, type=Path)
    ap.add_argument("--fallback-otf", type=Path,
                    help="optional fallback OTF, only needed if the base TTF misses payload codepoints")
    ap.add_argument("--translations", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--merged-ttf", type=Path)
    ap.add_argument("--only", choices=["matissevpro", "tsukuminpr6nb"],
                    help="bake only one font profile")
    args = ap.parse_args(argv)

    try:
        import fontTools  # noqa: F401
        import UnityPy  # noqa: F401
    except ImportError as exc:
        raise SystemExit("fontTools and UnityPy are required; run with plain python3 (not -I)") from exc

    doc = json.loads(args.profiles.read_text(encoding="utf-8"))
    if doc.get("schema") != "kosuzu.localized_font_profiles.v1":
        raise SystemExit("profiles: unsupported schema")
    sf = doc["source_font"]
    ff = doc.get("fallback_font")
    check_input(args.font_ttf, sf["sha256"], int(sf["size"]), f"{sf.get('file_label', 'base')} TTF")
    fallback_path = args.fallback_otf
    if ff and fallback_path is not None:
        check_input(fallback_path, ff["sha256"], int(ff["size"]), "fallback OTF")
    args.out_dir.mkdir(parents=True, exist_ok=True)

    merged, merge_stats = build_merged_font(
        args.font_ttf, fallback_path, args.translations, doc.get("fallback_ranges", []))
    if args.merged_ttf:
        args.merged_ttf.parent.mkdir(parents=True, exist_ok=True)
        args.merged_ttf.write_bytes(merged)
    print(f"merged font: {len(merged)} bytes sha256={merge_stats['merged_ttf_sha256']} "
          f"fallback_used={merge_stats['fallback_used']} "
          f"fallback_glyphs={merge_stats['fallback_glyphs_added']}")

    reports = []
    for profile in doc["fonts"]:
        if args.only and profile["id"] != args.only:
            continue
        src = args.source_dir / profile["source_file"]
        check_input(src, profile["source_xab"]["sha256"], int(profile["source_xab"]["size"]),
                    f"{profile['id']} source xab")
        out = args.out_dir / profile["source_file"]
        rep = bake_bundle(profile, src, merged, out)
        rep["merged_ttf_sha256"] = merge_stats["merged_ttf_sha256"]
        reports.append(rep)
        print(f"wrote {out} ({rep['output_size']} bytes) sha256={rep['output_sha256']}")

    report_path = args.out_dir / "bake_report.json"
    report_doc = {
        "schema": "kosuzu.localized_font_bake.v1",
        "source_font_sha256": sf["sha256"],
        "fallback_font_sha256": ff["sha256"] if ff else None,
        "translations": str(args.translations),
        "merge": merge_stats,
        "fonts": reports,
    }
    report_path.write_text(json.dumps(report_doc, ensure_ascii=False, indent=1) + "\n",
                           encoding="utf-8")
    print(f"wrote {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
