#!/usr/bin/env python3
"""Stage 1 spike: turn the stock common.xab TMP font into a dynamic Chinese font.

Replaces the legacy OTF embedded in the FOT-UDKakugo_LargePro-M Font asset with
Noto Sans CJK SC, points the main TMP font (FOT-RodinNTLGPro-M SDF) at it, and
switches that TMP font to dynamic atlas population. The main atlas Texture2D
must be made readable AND inlined as a zero-initialized bitmap (copying the
stock .resS pixels leaves old Japanese glyph fragments that show up as broken
thin lines around dynamic glyphs), otherwise TMP either silently renders only
boxes (unreadable), the player crashes while loading a readable-but-streamed
texture, or stale atlas pixels bleed into the new glyphs.

This script is a spike, not the production font pipeline; it requires UnityPy
and the Noto CJK OTF supplied separately (not committed).
"""
import argparse
import time

import UnityPy

MAIN_TMP = -7746764781936930980      # FOT-RodinNTLGPro-M SDF
LEGACY_FONT = 8532019825240129219    # FOT-UDKakugo_LargePro-M
MAIN_ATLAS = -4547251761660863194    # 4096x4096 Alpha8 atlas of MAIN_TMP


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--common-xab", required=True, help="stock assets/font/common.xab")
    ap.add_argument("--font-otf", required=True, help="Noto Sans CJK SC Regular OTF")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    noto = open(args.font_otf, "rb").read()
    t = time.time()
    env = UnityPy.load(args.common_xab)
    print("load", round(time.time() - t, 3), "s, font bytes", len(noto))

    tex = next(o for o in env.objects if o.path_id == MAIN_ATLAS)
    td = tex.read_typetree()
    reskey = next(k for k in env.file.files.keys() if k.endswith(".resS"))
    resbytes = env.file.files[reskey].bytes
    st = td["m_StreamData"]
    off, sz = st["offset"], st["size"]
    assert len(resbytes) >= off + sz, (len(resbytes), off, sz)
    zero_atlas = bytes(sz)
    td["m_IsReadable"] = True
    td["image data"] = zero_atlas
    td["m_StreamData"] = {"offset": 0, "size": 0, "path": ""}
    tex.save_typetree(td)
    print("main atlas inlined+readable+zeroed", len(zero_atlas))

    obj = next(o for o in env.objects if o.path_id == LEGACY_FONT)
    d = obj.read_typetree()
    d["m_FontData"] = noto
    d["m_FontNames"] = ["Noto Sans CJK SC"]
    obj.save_typetree(d)
    print("saved legacy font object")

    obj = next(o for o in env.objects if o.path_id == MAIN_TMP)
    d = obj.read_typetree()
    d["m_SourceFontFile"] = {"m_FileID": 0, "m_PathID": LEGACY_FONT}
    d["m_AtlasPopulationMode"] = 1
    d["m_GlyphTable"] = []
    d["m_CharacterTable"] = []
    d["m_UsedGlyphRects"] = []
    d["m_FreeGlyphRects"] = [{"m_X": 0, "m_Y": 0, "m_Width": 4096, "m_Height": 4096}]
    d["m_FaceInfo"]["m_FamilyName"] = "Noto Sans CJK SC"
    obj.save_typetree(d)
    print("saved main TMP font")

    t = time.time()
    data = env.file.save(packer="original")
    open(args.out, "wb").write(data)
    print("saved", args.out, len(data), "bytes in", round(time.time() - t, 3), "s")

    env2 = UnityPy.load(args.out)
    obj = next(o for o in env2.objects if o.path_id == LEGACY_FONT)
    d = obj.read_typetree()
    print("verify legacy font bytes", len(d["m_FontData"]))
    obj = next(o for o in env2.objects if o.path_id == MAIN_TMP)
    d = obj.read_typetree()
    print("verify main TMP", d["m_SourceFontFile"], d["m_AtlasPopulationMode"],
          len(d["m_GlyphTable"]), d["m_FreeGlyphRects"])


if __name__ == "__main__":
    main()
