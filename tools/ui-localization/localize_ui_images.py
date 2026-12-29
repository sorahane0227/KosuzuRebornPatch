#!/usr/bin/env python3
"""Localize the reviewed baked-text UI icon and episode-banner textures.

Only the textures listed in TAB_SPECS / CIRCLE_SPECS / LARGE_BUTTONS /
EVENT_ICON_SPECS / BANNER_SPECS / M_CLOUD_BUTTON are rewritten.  For the tab and circle icons the old baked label is erased inside
the icon's existing plaque area, then Simplified Chinese text is drawn with a
matching ink height, stroke and sampled text colour.  For the four episode
banners both original Japanese lines are left untouched and a Chinese line
(translation of the main title) is added above the main title using the
subtitle's visual size and colour, left-aligned with the title.

The encoded ETC2_RGBA8 blocks are spliced back into the bundle's ``.resS``
stream at the original offsets, so every other texture and all serialized
metadata remain byte-for-byte untouched.

The tool expects original (decrypted, UnityFS) bundles, e.g. the stock
``layout/c_ui/img.xab`` extracted from the APK and the downloaded
``layout/hako/img.xab`` / ``layout/m_ep/img.xab`` / ``layout/m_event/img.xab`` /
``layout/m_cloud/img.xab`` from the device asset cache.
It is an offline build tool; generated bundles contain game artwork and stay
under gitignored ``_local/``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import UnityPy
from PIL import Image, ImageDraw, ImageFont
from UnityPy.enums import TextureFormat
from UnityPy.export import Texture2DConverter

REPORT_SCHEMA = "kosuzu.ui_image_localization.v1"

# Top/home tabs (100x80): cream icon tile + ribbon plaque at the bottom.
# (translation, center_x, center_y, ink_height_px, max_width_px)
TAB_SPECS = {
    "btn_c_ui_hako_1": ("编辑", 50, 66, 17, 82),
    "btn_c_ui_hako_2": ("剧情", 50, 66, 17, 82),
    "btn_c_ui_hako_3": ("同好圈", 50, 66, 17, 82),
    "btn_c_ui_hako_4": ("剧情", 50, 66, 17, 82),
    "btn_hako_obj_1": ("装饰物", 49, 66, 17, 82),
    "btn_hako_obj_2": ("角色", 49, 66, 17, 82),
    "btn_hako_obj_3": ("主题", 49, 66, 17, 82),
    "btn_hako_obj_4": ("一键收纳", 49, 66, 17, 82),
    "btn_hako_obj_5": ("我的预设", 47, 66, 17, 82),
    "btn_hako_obj_6": ("主页设置", 49, 66, 17, 82),
    "btn_hako_obj_8": ("主页BGM", 49, 66, 17, 82),
}

TAB_STYLE = {"color": (102, 85, 68), "stroke": 1, "max_width": 82}

# Bottom circular buttons: icon + gold plaque.  rows/x_range delimit the
# original text mask used for background inpainting.
# (translation, center_x, center_y, ink_height_px, rows, x_range)
CIRCLE_SPECS = {
    "btn_c_ui_home_br_1": ("弹幕神乐", 96, 150, 21, (125, 173), (48, 146)),
    "btn_c_ui_home_br_2": ("幻想箱庭", 90, 150, 21, (139, 165), (40, 140)),
    "btn_c_ui_home_br_3": ("外出", 60, 89, 17, (78, 99), (25, 97)),
    "btn_c_ui_home_br_4": ("角色", 60, 89, 17, (78, 99), (25, 97)),
    "btn_c_ui_home_br_5": ("梦见签", 60, 89, 17, (78, 100), (25, 97)),
    "btn_c_ui_home_br_6": ("商店", 60, 89, 17, (78, 99), (25, 97)),
}

CIRCLE_STYLE = {"color": (85, 68, 51), "stroke": 2}

# Extra large circular buttons (180x180) with a lower gold plaque.  Their
# single-line translations are scaled from the main 「弹幕神乐」 button
# (btn_c_ui_home_br_1, ring diameter 183, ink 21, centre 96/150, max width
# 150, stroke 2) by each button's ring diameter so both sizes look identical
# on screen:
#   br_7 ring 169x168 centred (90, 91.5) -> ink 19, centre (91, 143)
#   br_8 ring 170x171 centred (89.5, 90) -> ink 19, centre (91, 143)
# rows/x_range delimit the original baked label used for inpainting.
LARGE_BUTTONS = {
    "btn_c_ui_home_br_7": {
        "translation": "外出",
        "lines": [("外出", 91, 143)],
        "ink_height_px": 19,
        "rows": (128, 152),
        "x_range": (48, 136),
        "max_width_px": 150,
        "smooth_iters": 120,
    },
    "btn_c_ui_home_br_8": {
        "translation": "神乐连奏",
        "lines": [("神乐连奏", 91, 143)],
        "ink_height_px": 19,
        "rows": (120, 165),
        "x_range": (58, 136),
        "max_width_px": 150,
        "smooth_iters": 120,
    },
}
LARGE_BUTTON_STYLE = {"color": (85, 68, 51), "stroke": 2}

# Event screen bottom-left icons (100x100): cream tile + ribbon plaque with
# original text ink rows 68..84, core colour (102, 85, 68).
# (translation, center_x, center_y, ink_height_px, max_width_px)
EVENT_ICON_SPECS = {
    "btn_m_event_sub_1": ("角色详情", 50, 76, 17, 74),
    "btn_m_event_sub_2": ("奖励", 50, 76, 17, 74),
    "btn_m_event_sub_3": ("排行榜", 50, 76, 17, 74),
    "btn_m_event_sub_4": ("说明", 50, 76, 17, 74),
    "btn_m_event_sub_5": ("详情", 50, 76, 17, 74),
}
EVENT_ICON_STYLE = {"color": (102, 85, 68), "stroke": 1}

# Nakayoshi Cloud character-select round button (m_cloud/img.xab, 120x120):
# icon + gold plaque.  Original baked label 「キャラ選択」 has ink bbox
# x=21..94, rows 80..97 (18 px tall), core text colour (85, 68, 51).
M_CLOUD_BUTTON = {
    "btn_m_cloud_br": {
        "translation": "选择角色",
        "render_center": (58, 89),
        "ink_height_px": 18,
        "rows": (78, 101),
        "x_range": (12, 112),
        "max_width_px": 92,
        "smooth_iters": 120,
    },
}
M_CLOUD_STYLE = {"color": (85, 68, 51), "stroke": 2}

# Episode menu banners (736x140).  The original main title and subtitle stay
# untouched; a new Chinese line translating the main title is inserted in the
# blank band above the main title, left-aligned at the title's ink origin.
# Values below were sampled from the original subtitle band: ink rows 84..98
# (15 px tall), title/subtitle left ink edge x=62, subtitle core colour ~
# (115, 110, 104).
BANNER_SPECS = {
    "btn_m_ep_top_1": "主线故事",
    "btn_m_ep_top_2": "地标剧情",
    "btn_m_ep_top_3": "角色剧情",
    "btn_m_ep_top_4": "活动剧情",
}
BANNER_STYLE = {"color": (115, 110, 104), "stroke": 0, "ink_height": 15,
                "left_x": 62, "top_y": 19, "max_width": 240}


class UiLocalizeError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_textures(path: Path) -> dict[str, Image.Image]:
    env = UnityPy.load(str(path))
    out: dict[str, Image.Image] = {}
    for obj in env.objects:
        if obj.type.name != "Texture2D":
            continue
        data = obj.read()
        name = data.m_Name
        if name in out:
            raise UiLocalizeError(f"{path.name}: duplicate Texture2D name {name}")
        out[name] = data.image.convert("RGBA")
    return out


def render_text_mask(text: str, ink_h: int, font_path: Path, stroke: int,
                     max_w: int | None, ss: int = 6) -> Image.Image:
    """Rasterize text to an exact ink height using supersampling."""
    lo, hi = 8 * ss, 90 * ss
    for _ in range(16):
        mid = (lo + hi) // 2
        f = ImageFont.truetype(str(font_path), mid)
        probe = Image.new("L", (10, 10))
        bb = ImageDraw.Draw(probe).textbbox((0, 0), text, font=f, stroke_width=stroke)
        if bb[3] - bb[1] > ink_h * ss:
            hi = mid
        else:
            lo = mid
    f = ImageFont.truetype(str(font_path), lo)
    canvas = Image.new("L", (3000, 600))
    ImageDraw.Draw(canvas).text((30, 30), text, font=f, fill=255,
                                stroke_width=stroke, stroke_fill=255)
    bb = canvas.getbbox()
    if bb is None:
        raise UiLocalizeError(f"empty text mask for {text!r}")
    crop = canvas.crop(bb)
    w = max(1, round(crop.width * ink_h * ss / crop.height))
    mask = crop.resize((w, ink_h * ss), Image.LANCZOS)
    mask = mask.resize((max(1, round(w / ss)), ink_h), Image.LANCZOS)
    if max_w and mask.width > max_w:
        nw = max_w
        nh = max(1, round(mask.height * nw / mask.width))
        mask = mask.resize((nw, nh), Image.LANCZOS)
    return mask


def paint_text(img: Image.Image, text: str, cx: int, cy: int, ink_h: int,
               color: tuple[int, int, int], font_path: Path, stroke: int,
               max_w: int | None) -> tuple[int, int]:
    mask = render_text_mask(text, ink_h, font_path, stroke, max_w)
    layer = Image.new("RGBA", mask.size, color + (0,))
    layer.putalpha(mask)
    img.alpha_composite(layer, (round(cx - mask.width / 2), round(cy - mask.height / 2)))
    return mask.size


def paint_text_left(img: Image.Image, text: str, left_x: int, top_y: int,
                    ink_h: int, color: tuple[int, int, int], font_path: Path,
                    stroke: int, max_w: int | None) -> tuple[int, int]:
    mask = render_text_mask(text, ink_h, font_path, stroke, max_w)
    layer = Image.new("RGBA", mask.size, color + (0,))
    layer.putalpha(mask)
    img.alpha_composite(layer, (left_x, top_y))
    return mask.size


def clean_tab(img: Image.Image) -> tuple[Image.Image, tuple[int, int, int]]:
    """Erase baked text inside the plaque interior, preserving its outline."""
    arr = np.array(img).copy()
    inner = arr[58:74, 10:90, :3].reshape(-1, 3)
    vals, counts = np.unique(inner, axis=0, return_counts=True)
    bg = tuple(int(v) for v in vals[counts.argmax()])
    # Text-bearing rows only; outline rows/columns (y<=56, y>=76, x<=8, x>=91)
    # are never touched.
    arr[57:76, 9:91, :3] = bg
    arr[57:76, 9:91, 3] = 255
    return Image.fromarray(arr), bg


def clean_event_tab(img: Image.Image) -> tuple[Image.Image, tuple[int, int, int]]:
    """Erase baked label ink from an event icon's lower ribbon plaque."""
    arr = np.array(img).copy()
    inner = arr[67:84, 12:88, :3].reshape(-1, 3)
    vals, counts = np.unique(inner, axis=0, return_counts=True)
    bg = tuple(int(v) for v in vals[counts.argmax()])
    # Original ink rows 68..84; outline rows (y<=65, y>=87, x<=9, x>=90)
    # stay untouched.
    arr[66:86, 10:90, :3] = bg
    arr[66:86, 10:90, 3] = 255
    return Image.fromarray(arr), bg


def clean_circle(img: Image.Image, rows: tuple[int, int],
                 xr: tuple[int, int], smooth_iters: int = 0) -> Image.Image:
    """Remove dark label ink from the gold plaque and inpaint row-wise.

    A large erased area can show faint horizontal banding from row-wise
    interpolation; ``smooth_iters`` applies harmonic (4-neighbour) relaxation
    inside the mask so the gradient blends into the surrounding plaque.
    """
    a = np.array(img).astype(int)
    height, width = a.shape[:2]
    r, g, b, alpha = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    core = (alpha > 200) & (r < 185) & (g < 165) & (b < 130)
    sub = np.zeros_like(core)
    y0, y1 = rows
    x0, x1 = xr
    sub[y0:y1, x0:x1] = core[y0:y1, x0:x1]
    mask = sub.copy()
    for _ in range(2):  # 2 px dilation covers the anti-aliased fringe
        n = mask.copy()
        n[1:] |= mask[:-1]
        n[:-1] |= mask[1:]
        n[:, 1:] |= mask[:, :-1]
        n[:, :-1] |= mask[:, 1:]
        n[1:, 1:] |= mask[:-1, :-1]
        n[:-1, :-1] |= mask[1:, 1:]
        n[1:, :-1] |= mask[:-1, 1:]
        n[:-1, 1:] |= mask[1:, :-1]
        mask = n
    mask &= alpha > 128
    yellow = (alpha > 200) & (r >= 228) & ((r - b) >= 125)
    out = a.astype(float).copy()
    for y in np.where(mask.any(1))[0]:
        xs = np.where(mask[y])[0]
        if len(xs) == 0:
            continue
        left = None
        for x in range(int(xs.min()) - 1, -1, -1):
            if yellow[y, x] and not mask[y, x]:
                left = x
                break
        right = None
        for x in range(int(xs.max()) + 1, width):
            if yellow[y, x] and not mask[y, x]:
                right = x
                break
        for x in xs:
            if left is not None and right is not None:
                t = (x - left) / (right - left)
                c = out[y, left, :3] * (1 - t) + out[y, right, :3] * t
            elif left is not None:
                c = out[y, left, :3]
            elif right is not None:
                c = out[y, right, :3]
            else:
                continue
            out[y, x, :3] = c
            out[y, x, 3] = 255
    if smooth_iters > 0 and mask.any():
        cur = out[..., :3].copy()
        for _ in range(smooth_iters):
            p = np.pad(cur, ((1, 1), (1, 1), (0, 0)), mode="edge")
            avg = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) * 0.25
            cur[mask] = avg[mask]
        out[..., :3] = cur
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


class _BytesEntry:
    """UnityPy file-table shim for a replaced .resS resource stream."""
    flags = 0

    def __init__(self, data: bytes):
        self._data = data

    def save(self) -> bytes:
        return self._data


def _render_data_key(key) -> tuple:
    guid = key[0]
    return (int(guid.data_0_), int(guid.data_1_), int(guid.data_2_), int(guid.data_3_), int(key[1]))


def _stream_name(tex_data) -> str:
    return str(tex_data.m_StreamData.path).split("/")[-1]


def edit_bundle(src: Path, dst: Path, edits: dict[str, Image.Image],
                bundle_name: str, report_textures: list[dict],
                preview_dir: Path | None) -> None:
    """Patch the SpriteAtlas textures that the runtime actually renders.

    The standalone texture of each target button is not what uGUI displays:
    the prefab holds sprites packed into a SpriteAtlas (``pack_c_ui`` /
    ``pack_hako``).  For every target we copy the changed pixels into its
    rectangle inside the packed atlas, re-encode the atlas, and splice back
    only the 16-byte ETC2 blocks touched by those pixels.  All other atlas
    blocks, standalone textures and serialized metadata stay byte-identical.
    """
    env = UnityPy.load(str(src))
    bf = env.file
    res_original: dict[str, bytes] = {}
    res_buffers: dict[str, bytearray] = {}
    allowed_masks: dict[str, np.ndarray] = {}
    textures: dict[str, object] = {}
    texture_objs: dict[int, object] = {}
    sprites: dict[str, object] = {}
    atlases: list = []
    for obj in env.objects:
        if obj.type.name == "Texture2D":
            d = obj.read()
            if d.m_Name in textures:
                raise UiLocalizeError(f"{bundle_name}: duplicate texture {d.m_Name}")
            textures[d.m_Name] = d
            texture_objs[obj.path_id] = obj
        elif obj.type.name == "Sprite":
            d = obj.read()
            sprites[d.m_Name] = d
        elif obj.type.name == "SpriteAtlas":
            atlases.append(obj.read())

    atlas_map: dict[tuple, object] = {}
    for atlas in atlases:
        for key, rd in atlas.m_RenderDataMap:
            atlas_map[_render_data_key(key)] = rd

    def stream_buffer(tex_data):
        res_name = _stream_name(tex_data)
        if res_name not in res_buffers:
            if res_name not in bf.files:
                raise UiLocalizeError(f"{bundle_name}: missing resource stream {res_name}")
            raw = bytes(bf.files[res_name].bytes)
            res_original[res_name] = raw
            res_buffers[res_name] = bytearray(raw)
        return res_name

    atlas_edits: dict[str, dict] = {}
    target_info: dict[str, dict] = {}
    for name, edited in edits.items():
        if name not in sprites:
            raise UiLocalizeError(f"{bundle_name}: sprite not found for target {name}")
        if name not in textures:
            raise UiLocalizeError(f"{bundle_name}: target texture not found: {name}")
        sprite = sprites[name]
        rd = atlas_map.get(_render_data_key(sprite.m_RenderDataKey))
        if rd is None or int(rd.texture.path_id) == 0:
            raise UiLocalizeError(f"{name}: no packed SpriteAtlas entry")
        atlas_tex_id = int(rd.texture.path_id)
        atlas_obj = texture_objs.get(atlas_tex_id)
        if atlas_obj is None:
            raise UiLocalizeError(f"{name}: atlas texture path_id {atlas_tex_id} not found")
        atlas_data = atlas_obj.read()
        atlas_name = atlas_data.m_Name
        if int(atlas_data.m_TextureFormat) != 47:
            raise UiLocalizeError(f"{atlas_name}: expected ETC2_RGBA8 (47), got {int(atlas_data.m_TextureFormat)}")
        aw, ah = int(atlas_data.m_Width), int(atlas_data.m_Height)
        if aw % 4 or ah % 4:
            raise UiLocalizeError(f"{atlas_name}: dimensions {aw}x{ah} not multiple of 4")

        source = textures[name]
        if int(source.m_TextureFormat) != 47:
            raise UiLocalizeError(f"{name}: expected ETC2_RGBA8 (47), got {int(source.m_TextureFormat)}")
        if int(source.m_Width) % 4 or int(source.m_Height) % 4:
            raise UiLocalizeError(f"{name}: source texture dimensions not multiple of 4")
        orig_img = source.image.convert("RGBA")
        edit_img = edited.convert("RGBA")
        sw, sh = orig_img.size
        if edit_img.size != (sw, sh) or (sw, sh) != (int(source.m_Width), int(source.m_Height)):
            raise UiLocalizeError(f"{name}: edited size {edit_img.size} differs from {source.m_Width}x{source.m_Height}")
        orig_arr = np.array(orig_img)
        edit_arr = np.array(edit_img)
        changed = np.any(orig_arr != edit_arr, axis=2)
        if not changed.any():
            raise UiLocalizeError(f"{name}: edit did not change any pixel")

        dx = int(round(float(rd.atlasRectOffset.x)))
        dy_top = ah - int(round(float(rd.atlasRectOffset.y))) - sh
        if dx + sw <= 0 or dx >= aw or dy_top + sh <= 0 or dy_top >= ah:
            raise UiLocalizeError(f"{name}: atlas rect ({dx},{dy_top},{sw},{sh}) outside {aw}x{ah}")
        # Some sprites (btn_m_ep_top_1/_4) are packed at atlasRectOffset.x=-1,
        # so the untouched outer border is clipped by the atlas edge.  Only
        # changed pixels need to fall inside the atlas.
        ch_y, ch_x = np.nonzero(changed)
        at_x, at_y = dx + ch_x, dy_top + ch_y
        if len(at_x) == 0 or int(at_x.min()) < 0 or int(at_x.max()) >= aw or int(at_y.min()) < 0 or int(at_y.max()) >= ah:
            raise UiLocalizeError(f"{name}: changed pixels fall outside {aw}x{ah} atlas")

        if atlas_name not in atlas_edits:
            atlas_edits[atlas_name] = {
                "data": atlas_data,
                "image": np.array(atlas_data.image.convert("RGBA")),
                "changed": np.zeros((ah, aw), dtype=bool),
                "width": aw,
                "height": ah,
            }
        st = atlas_edits[atlas_name]
        if st["width"] != aw or st["height"] != ah:
            raise UiLocalizeError(f"{atlas_name}: inconsistent atlas dimensions")
        st["image"][at_y, at_x] = edit_arr[ch_y, ch_x]
        st["changed"][at_y, at_x] = True
        target_info[name] = {
            "bundle": bundle_name,
            "texture": name,
            "sprite": name,
            "rendered_from": "SpriteAtlas",
            "atlas_texture": atlas_name,
            "atlas_width": aw,
            "atlas_height": ah,
            "atlas_rect_x": dx,
            "atlas_rect_y": dy_top,
            "source_width": sw,
            "source_height": sh,
            "changed_source_pixels": int(changed.sum()),
        }

    for atlas_name, st in sorted(atlas_edits.items()):
        dat = st["data"]
        aw, ah = st["width"], st["height"]
        res_name = stream_buffer(dat)
        buf = res_buffers[res_name]
        offset = int(dat.m_StreamData.offset)
        if offset < 0 or offset + aw * ah > len(buf):
            raise UiLocalizeError(f"{atlas_name}: stream range out of bounds")
        encoded, _fmt = Texture2DConverter.image_to_texture2d(
            Image.fromarray(st["image"], "RGBA"), TextureFormat.ETC2_RGBA8)
        if len(encoded) != aw * ah or len(encoded) != int(dat.m_StreamData.size):
            raise UiLocalizeError(f"{atlas_name}: encoded size {len(encoded)} != stream size {dat.m_StreamData.size}")
        blocks_w = aw // 4
        blocks_h = ah // 4
        ys, xs = np.nonzero(st["changed"])
        # UnityPy's ETC2 encoder emits blocks bottom-row first; atlas pixel
        # coordinates are top-down, so flip the block row index.
        block_ids = np.unique((blocks_h - 1 - (ys // 4)) * blocks_w + (xs // 4))
        if res_name not in allowed_masks:
            allowed_masks[res_name] = np.zeros(len(res_original[res_name]), dtype=bool)
        for bid in block_ids.tolist():
            src_off = bid * 16
            dst_off = offset + src_off
            buf[dst_off:dst_off + 16] = encoded[src_off:src_off + 16]
            allowed_masks[res_name][dst_off:dst_off + 16] = True
        for info in target_info.values():
            if info["atlas_texture"] == atlas_name:
                info.update({
                    "stream_resource": res_name,
                    "stream_offset": offset,
                    "atlas_stream_size": aw * ah,
                    "atlas_blocks_written": int(len(block_ids)),
                })

    for res_name, buf in res_buffers.items():
        bf.files[res_name] = _BytesEntry(bytes(buf))
    out_bytes = bf.save(packer="original")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(out_bytes)

    # Reload and assert only the declared 16-byte ETC2 blocks changed.
    reloaded = UnityPy.load(str(dst))
    rbf = reloaded.file
    expected_atlases = {n: (s["width"], s["height"]) for n, s in atlas_edits.items()}
    reloaded_atlas_images: dict[str, Image.Image] = {}
    for o in reloaded.objects:
        if o.type.name == "Texture2D":
            d = o.read()
            if d.m_Name in expected_atlases:
                ew, eh = expected_atlases[d.m_Name]
                if (int(d.m_TextureFormat), int(d.m_Width), int(d.m_Height)) != (47, ew, eh):
                    raise UiLocalizeError(f"{d.m_Name}: reloaded atlas metadata mismatch")
                reloaded_atlas_images[d.m_Name] = d.image.convert("RGBA")
    for res_name, orig_bytes in res_original.items():
        orig = np.frombuffer(orig_bytes, dtype=np.uint8)
        now = np.frombuffer(bytes(rbf.files[res_name].bytes), dtype=np.uint8)
        if orig.shape != now.shape:
            raise UiLocalizeError(f"{bundle_name}: resource stream size changed")
        diff = orig != now
        allowed = allowed_masks.get(res_name)
        if allowed is None:
            if diff.any():
                raise UiLocalizeError(f"{bundle_name}: unexpected resource stream changes")
        elif np.any(diff & ~allowed):
            raise UiLocalizeError(f"{bundle_name}: bytes outside target atlas blocks changed")
    if preview_dir is not None:
        for name, info in target_info.items():
            img = reloaded_atlas_images.get(info["atlas_texture"])
            if img is None:
                raise UiLocalizeError(f"{name}: could not decode reloaded atlas {info['atlas_texture']}")
            x, y, w, h = info["atlas_rect_x"], info["atlas_rect_y"], info["source_width"], info["source_height"]
            preview_dir.mkdir(parents=True, exist_ok=True)
            img.crop((x, y, x + w, y + h)).save(preview_dir / f"{name}.png")
            info["preview"] = f"{name}.png"
    for name in edits:
        report_textures.append(target_info[name])

def localize(c_ui_src: Path, hako_src: Path, font_path: Path, out_dir: Path,
             report_path: Path | None = None, preview_dir: Path | None = None,
             m_ep_src: Path | None = None,
             m_event_src: Path | None = None,
             m_cloud_src: Path | None = None) -> dict:
    if not font_path.exists():
        raise UiLocalizeError(f"font not found: {font_path}")
    if m_ep_src is not None and not m_ep_src.exists():
        raise UiLocalizeError(f"m_ep bundle not found: {m_ep_src}")
    if m_event_src is not None and not m_event_src.exists():
        raise UiLocalizeError(f"m_event bundle not found: {m_event_src}")
    if m_cloud_src is not None and not m_cloud_src.exists():
        raise UiLocalizeError(f"m_cloud bundle not found: {m_cloud_src}")
    c_textures = load_textures(c_ui_src)
    h_textures = load_textures(hako_src)

    c_edits: dict[str, Image.Image] = {}
    h_edits: dict[str, Image.Image] = {}
    meta: dict[str, dict] = {}
    for name, (text, cx, cy, ink_h, max_w) in TAB_SPECS.items():
        source = c_textures if name.startswith("btn_c_ui_") else h_textures
        if name not in source:
            raise UiLocalizeError(f"target tab texture not found: {name}")
        img, bg = clean_tab(source[name])
        size = paint_text(img, text, cx, cy, ink_h, TAB_STYLE["color"], font_path,
                          TAB_STYLE["stroke"], max_w)
        (c_edits if name.startswith("btn_c_ui_") else h_edits)[name] = img
        meta[name] = {"translation": text, "color_rgb": list(TAB_STYLE["color"]),
                      "ink_height_px": ink_h, "stroke_px": TAB_STYLE["stroke"],
                      "max_width_px": max_w, "rendered_width": size[0],
                      "rendered_height": size[1], "plaque_bg_rgb": list(bg)}
    for name, (text, cx, cy, ink_h, rows, xr) in CIRCLE_SPECS.items():
        if name not in c_textures:
            raise UiLocalizeError(f"target circle texture not found: {name}")
        img = clean_circle(c_textures[name], rows, xr)
        max_w = 150 if name.endswith(("_1", "_2")) else None
        size = paint_text(img, text, cx, cy, ink_h, CIRCLE_STYLE["color"], font_path,
                          CIRCLE_STYLE["stroke"], max_w)
        c_edits[name] = img
        meta[name] = {"translation": text, "color_rgb": list(CIRCLE_STYLE["color"]),
                      "ink_height_px": ink_h, "stroke_px": CIRCLE_STYLE["stroke"],
                      "max_width_px": max_w, "render_center": [cx, cy],
                      "rendered_width": size[0], "rendered_height": size[1]}

    for button_name, spec in LARGE_BUTTONS.items():
        if button_name not in c_textures:
            raise UiLocalizeError(f"target large button texture not found: {button_name}")
        button_img = clean_circle(c_textures[button_name], spec["rows"],
                                  spec["x_range"],
                                  spec.get("smooth_iters", 0))
        button_sizes = []
        for line, cx, cy in spec["lines"]:
            button_sizes.append(paint_text(
                button_img, line, cx, cy, spec["ink_height_px"],
                LARGE_BUTTON_STYLE["color"], font_path, LARGE_BUTTON_STYLE["stroke"],
                spec["max_width_px"]))
        c_edits[button_name] = button_img
        meta[button_name] = {
            "translation": spec["translation"],
            "translation_lines": [line for line, _, _ in spec["lines"]],
            "color_rgb": list(LARGE_BUTTON_STYLE["color"]),
            "ink_height_px": spec["ink_height_px"],
            "stroke_px": LARGE_BUTTON_STYLE["stroke"],
            "max_width_px": spec["max_width_px"],
            "render_centers": [[cx, cy] for _, cx, cy in spec["lines"]],
            "rendered_sizes": [list(sz) for sz in button_sizes],
        }

    mevent_edits: dict[str, Image.Image] = {}
    if m_event_src is not None:
        mevent_textures = load_textures(m_event_src)
        for name, (text, cx, cy, ink_h, max_w) in EVENT_ICON_SPECS.items():
            if name not in mevent_textures:
                raise UiLocalizeError(f"target event icon texture not found: {name}")
            img, bg = clean_event_tab(mevent_textures[name])
            size = paint_text(img, text, cx, cy, ink_h, EVENT_ICON_STYLE["color"],
                              font_path, EVENT_ICON_STYLE["stroke"], max_w)
            mevent_edits[name] = img
            meta[name] = {
                "translation": text, "color_rgb": list(EVENT_ICON_STYLE["color"]),
                "ink_height_px": ink_h, "stroke_px": EVENT_ICON_STYLE["stroke"],
                "max_width_px": max_w, "render_center": [cx, cy],
                "rendered_width": size[0], "rendered_height": size[1],
                "plaque_bg_rgb": list(bg),
            }

    mcloud_edits: dict[str, Image.Image] = {}
    if m_cloud_src is not None:
        mcloud_textures = load_textures(m_cloud_src)
        for name, spec in M_CLOUD_BUTTON.items():
            if name not in mcloud_textures:
                raise UiLocalizeError(f"target cloud button texture not found: {name}")
            img = clean_circle(mcloud_textures[name], spec["rows"],
                               spec["x_range"], spec.get("smooth_iters", 0))
            cx, cy = spec["render_center"]
            size = paint_text(img, spec["translation"], cx, cy,
                              spec["ink_height_px"], M_CLOUD_STYLE["color"],
                              font_path, M_CLOUD_STYLE["stroke"],
                              spec["max_width_px"])
            mcloud_edits[name] = img
            meta[name] = {
                "translation": spec["translation"],
                "color_rgb": list(M_CLOUD_STYLE["color"]),
                "ink_height_px": spec["ink_height_px"],
                "stroke_px": M_CLOUD_STYLE["stroke"],
                "max_width_px": spec["max_width_px"],
                "render_center": [cx, cy],
                "rendered_width": size[0], "rendered_height": size[1],
            }

    mep_edits: dict[str, Image.Image] = {}
    if m_ep_src is not None:
        m_textures = load_textures(m_ep_src)
        for name, text in BANNER_SPECS.items():
            if name not in m_textures:
                raise UiLocalizeError(f"target banner texture not found: {name}")
            img = m_textures[name].copy()
            size = paint_text_left(
                img, text, BANNER_STYLE["left_x"], BANNER_STYLE["top_y"],
                BANNER_STYLE["ink_height"], BANNER_STYLE["color"], font_path,
                BANNER_STYLE["stroke"], BANNER_STYLE["max_width"])
            # The insertion band must be untouched original artwork: opaque
            # background only, with no dark ink that the new line could overpaint.
            arr = np.array(m_textures[name])
            lx, ly = BANNER_STYLE["left_x"], BANNER_STYLE["top_y"]
            roi = arr[ly:ly + size[1], lx:lx + size[0]]
            if int(roi[..., 3].min()) < 255:
                raise UiLocalizeError(f"{name}: insertion band is not opaque background")
            comp = (roi[..., :3].astype(int) * roi[..., 3:4].astype(int)
                    + 255 * (255 - roi[..., 3:4].astype(int))) // 255
            if float(comp.mean(2).min()) < 210:
                raise UiLocalizeError(f"{name}: insertion band already contains artwork/ink")
            mep_edits[name] = img
            meta[name] = {"translation": text, "color_rgb": list(BANNER_STYLE["color"]),
                          "ink_height_px": BANNER_STYLE["ink_height"],
                          "stroke_px": BANNER_STYLE["stroke"],
                          "max_width_px": BANNER_STYLE["max_width"],
                          "placement": "added_above_original_title",
                          "left_x": lx, "top_y": ly,
                          "rendered_width": size[0], "rendered_height": size[1],
                          "original_lines_preserved": ["main_title", "subtitle"]}

    out_dir.mkdir(parents=True, exist_ok=True)
    c_out = out_dir / "layout_c_ui_img.xab"
    h_out = out_dir / "layout_hako_img.xab"
    textures: list[dict] = []
    edit_bundle(c_ui_src, c_out, c_edits, "c_ui/img.xab", textures, preview_dir)
    edit_bundle(hako_src, h_out, h_edits, "hako/img.xab", textures, preview_dir)
    m_out = None
    if m_ep_src is not None:
        m_out = out_dir / "layout_m_ep_img.xab"
        edit_bundle(m_ep_src, m_out, mep_edits, "m_ep/img.xab", textures, preview_dir)
    mevent_out = None
    if m_event_src is not None:
        mevent_out = out_dir / "layout_m_event_img.xab"
        edit_bundle(m_event_src, mevent_out, mevent_edits, "m_event/img.xab", textures, preview_dir)
    mcloud_out = None
    if m_cloud_src is not None:
        mcloud_out = out_dir / "layout_m_cloud_img.xab"
        edit_bundle(m_cloud_src, mcloud_out, mcloud_edits, "m_cloud/img.xab", textures, preview_dir)
    for t in textures:
        t.update(meta[t["texture"]])
    inputs = {
        "c_ui_img": {"file": c_ui_src.name, "sha256": sha256_file(c_ui_src), "size": c_ui_src.stat().st_size},
        "hako_img": {"file": hako_src.name, "sha256": sha256_file(hako_src), "size": hako_src.stat().st_size},
    }
    outputs = {
        "c_ui_img": {"file": c_out.name, "sha256": sha256_file(c_out), "size": c_out.stat().st_size,
                     "apk_path": "assets/layout/c_ui/img.xab"},
        "hako_img": {"file": h_out.name, "sha256": sha256_file(h_out), "size": h_out.stat().st_size,
                     "apk_path": "assets/layout/hako/img.xab"},
    }
    if m_ep_src is not None and m_out is not None:
        inputs["m_ep_img"] = {"file": m_ep_src.name, "sha256": sha256_file(m_ep_src),
                              "size": m_ep_src.stat().st_size}
        outputs["m_ep_img"] = {"file": m_out.name, "sha256": sha256_file(m_out),
                               "size": m_out.stat().st_size,
                               "apk_path": "assets/layout/m_ep/img.xab"}
    if m_event_src is not None and mevent_out is not None:
        inputs["m_event_img"] = {"file": m_event_src.name, "sha256": sha256_file(m_event_src),
                                 "size": m_event_src.stat().st_size}
        outputs["m_event_img"] = {"file": mevent_out.name, "sha256": sha256_file(mevent_out),
                                  "size": mevent_out.stat().st_size,
                                  "apk_path": "assets/layout/m_event/img.xab"}
    if m_cloud_src is not None and mcloud_out is not None:
        inputs["m_cloud_img"] = {"file": m_cloud_src.name, "sha256": sha256_file(m_cloud_src),
                                 "size": m_cloud_src.stat().st_size}
        outputs["m_cloud_img"] = {"file": mcloud_out.name, "sha256": sha256_file(mcloud_out),
                                  "size": mcloud_out.stat().st_size,
                                  "apk_path": "assets/layout/m_cloud/img.xab"}
    report = {
        "schema": REPORT_SCHEMA,
        "font": {"file": font_path.name, "sha256": sha256_file(font_path), "size": font_path.stat().st_size},
        "inputs": inputs,
        "outputs": outputs,
        "textures": textures,
    }
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--c-ui-img", required=True, type=Path,
                        help="original UnityFS layout/c_ui/img.xab (contains home buttons and top tabs)")
    parser.add_argument("--hako-img", required=True, type=Path,
                        help="original UnityFS layout/hako/img.xab (contains edit toolbar tabs)")
    parser.add_argument("--m-ep-img", type=Path,
                        help="original UnityFS layout/m_ep/img.xab (contains four episode menu banners)")
    parser.add_argument("--m-event-img", type=Path,
                        help="original UnityFS layout/m_event/img.xab (contains event helper icons)")
    parser.add_argument("--m-cloud-img", type=Path,
                        help="original UnityFS layout/m_cloud/img.xab (contains Nakayoshi Cloud character-select button)")
    parser.add_argument("--font", required=True, type=Path, help="Noto Sans CJK SC OTF used to draw zh-Hans labels")
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--preview-dir", type=Path)
    args = parser.parse_args(argv)
    try:
        report = localize(args.c_ui_img, args.hako_img, args.font, args.out_dir,
                          args.report, args.preview_dir, m_ep_src=args.m_ep_img,
                          m_event_src=args.m_event_img, m_cloud_src=args.m_cloud_img)
    except (UiLocalizeError, OSError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"outputs": report["outputs"], "textures_changed": len(report["textures"])},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
