#!/usr/bin/env python3
"""Generate THIRD_PARTY_NOTICES.md from the pinned Cargo dependency snapshot.

The snapshot (third_party_crates.json) is produced from `cargo metadata` and
keeps release packaging deterministic and offline: no network or Cargo registry
access is needed during CI packaging.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = Path(__file__).resolve().parent / "third_party_crates.json"
DEFAULT_OUT = ROOT / "THIRD_PARTY_NOTICES.md"


def generate_notices(snapshot_path: Path = SNAPSHOT) -> str:
    crates = json.loads(snapshot_path.read_text(encoding="utf-8"))
    if not isinstance(crates, list) or not crates:
        raise ValueError("third-party crate snapshot is empty or malformed")
    lines: list[str] = [
        "# Third-Party Notices",
        "",
        "KosuzuRebornPatch（含 `kosuzu-reborn-patch` 补丁器、原生补丁模块、翻译数据与构建脚本）源代码采用 MIT License，全文见仓库根目录 `LICENSE`。",
        "本文件列出发行二进制中使用的第三方 Rust crate 与内嵌字体声明；各第三方组件仍适用其自身许可证，游戏原作及其素材版权归各自权利人所有（详见 `README.md` 版权说明）。",
        "",
        "## Rust crates",
        "",
        "以下列表由 `cargo metadata --locked` 导出并固定在 `scripts/release/third_party_crates.json`；"
        "版本与 `Cargo.lock` 一致。许可证全文与版权声明见各 crate 仓库或 crates.io 发布包。",
        "",
        "| Crate | Version | License expression | Repository |",
        "| --- | --- | --- | --- |",
    ]
    for c in crates:
        name = str(c.get("name", "")).replace("|", "\\|")
        version = str(c.get("version", "")).replace("|", "\\|")
        lic = str(c.get("license") or "UNKNOWN").replace("|", "\\|")
        repo = str(c.get("repository") or "").replace("|", "\\|")
        lines.append(f"| `{name}` | `{version}` | {lic} | {repo} |")
    lines += [
        "",
        "## Fonts",
        "",
        "- **极影毁片辉宋（Bold）**（用于本地化字体资产 `assets/font/matissevpro.xab`、`assets/font/tsukuminpr6nb.xab` 的生产构建，覆盖原字体缺失的简体中文字形）：",
        "  - 字体内嵌名称表保留原始版权与许可声明：Copyright © 2017 Adobe Systems Incorporated (http://www.adobe.com/).；字体名 `极影毁片辉宋 Bold`（PostScript 名 `KTXP Kaguya Serif Bold`），Noto is a trademark of Google Inc.。",
        "  - 当前内嵌字体含 30,542 个字形 / 30,996 个 cmap 码点，覆盖全部 3,923 个译文码点（无需合并后备字形）。",
        "  - Licensed under the SIL Open Font License, Version 1.1（字体包 `LICENSE.txt`；其全文与 `licenses/OFL-NotoSansCJKsc.txt` 所载 OFL 1.1 相同，字体包另附 `IPA.txt`）。",
        "  - 本项目的字体构建脚本不随补丁载荷分发原版字体文件；使用方应自行取得字体。",
        "- **Noto Sans CJK SC**（内嵌于本地化字体资产 `common.xab`；`bake_localized_font_xab.py` 也保留可选的后备字符合并能力；发行载荷 `patch-bundle` 同时附带完整许可证文本 `licenses/OFL-NotoSansCJKsc.txt`）：",
        "  - Copyright 2014-2021 Adobe (http://www.adobe.com/), with Reserved Font Name 'Source'.",
        "  - Noto is a trademark of Google Inc.",
        "  - Licensed under the SIL Open Font License, Version 1.1 (https://openfontlicense.org / http://scripts.sil.org/OFL).",
        "",
        "## Other bundled components",
        "",
        "- 补丁载荷还包含本项目构建的原生补丁模块 `libkosuzu_patch.so`、包装器 `libmain.so`、版本适配器、翻译载荷 `kosuzu_zh_hans.bin`、本地化字体 bundle（`font/matissevpro.xab`、`font/tsukuminpr6nb.xab`）及本地化界面图片 bundle；不含完整游戏 APK，也不分发原版字体。",
        "- 构建与测试脚本使用 Python 标准库、fontTools（仅开发期字形审计，不随 CLI 发行）等工具；其各自许可证见对应项目。",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate third-party notices Markdown.")
    ap.add_argument("--snapshot", type=Path, default=SNAPSHOT)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    text = generate_notices(args.snapshot)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    print(f"wrote {args.out} ({len(text)} chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
