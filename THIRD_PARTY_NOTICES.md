# Third-Party Notices

KosuzuRebornPatch（含 `kosuzu-reborn-patch` 补丁器、原生补丁模块、翻译数据与构建脚本）源代码采用 MIT License，全文见仓库根目录 `LICENSE`。
本文件列出发行二进制中使用的第三方 Rust crate 与内嵌字体声明；各第三方组件仍适用其自身许可证，游戏原作及其素材版权归各自权利人所有（详见 `README.md` 版权说明）。

## Rust crates

以下列表由 `cargo metadata --locked` 导出并固定在 `scripts/release/third_party_crates.json`；版本与 `Cargo.lock` 一致。许可证全文与版权声明见各 crate 仓库或 crates.io 发布包。

| Crate | Version | License expression | Repository |
| --- | --- | --- | --- |
| `adler2` | `2.0.1` | 0BSD OR MIT OR Apache-2.0 | https://github.com/oyvindln/adler2 |
| `anstream` | `1.0.1` | MIT OR Apache-2.0 | https://github.com/rust-cli/anstyle.git |
| `anstyle` | `1.0.15` | MIT OR Apache-2.0 | https://github.com/rust-cli/anstyle.git |
| `anstyle-parse` | `1.0.1` | MIT OR Apache-2.0 | https://github.com/rust-cli/anstyle.git |
| `anstyle-query` | `1.1.6` | MIT OR Apache-2.0 | https://github.com/rust-cli/anstyle.git |
| `anstyle-wincon` | `3.0.12` | MIT OR Apache-2.0 | https://github.com/rust-cli/anstyle.git |
| `base16ct` | `0.2.0` | Apache-2.0 OR MIT | https://github.com/RustCrypto/formats/tree/master/base16ct |
| `base64` | `0.22.1` | MIT OR Apache-2.0 | https://github.com/marshallpierce/rust-base64 |
| `base64ct` | `1.8.3` | Apache-2.0 OR MIT | https://github.com/RustCrypto/formats |
| `bitflags` | `2.13.2` | MIT OR Apache-2.0 | https://github.com/bitflags/bitflags |
| `block-buffer` | `0.10.4` | MIT OR Apache-2.0 | https://github.com/RustCrypto/utils |
| `cfg-if` | `1.0.5` | MIT OR Apache-2.0 | https://github.com/rust-lang/cfg-if |
| `clap` | `4.6.10` | MIT OR Apache-2.0 | https://github.com/clap-rs/clap |
| `clap_builder` | `4.6.10` | MIT OR Apache-2.0 | https://github.com/clap-rs/clap |
| `clap_derive` | `4.6.9` | MIT OR Apache-2.0 | https://github.com/clap-rs/clap |
| `clap_lex` | `1.1.2` | MIT OR Apache-2.0 | https://github.com/clap-rs/clap |
| `colorchoice` | `1.0.6` | MIT OR Apache-2.0 | https://github.com/rust-cli/anstyle.git |
| `const-oid` | `0.9.6` | Apache-2.0 OR MIT | https://github.com/RustCrypto/formats/tree/master/const-oid |
| `cpufeatures` | `0.2.17` | MIT OR Apache-2.0 | https://github.com/RustCrypto/utils |
| `crc32fast` | `1.5.6` | MIT OR Apache-2.0 | https://github.com/srijs/rust-crc32fast |
| `crypto-bigint` | `0.5.5` | Apache-2.0 OR MIT | https://github.com/RustCrypto/crypto-bigint |
| `crypto-common` | `0.1.6` | MIT OR Apache-2.0 | https://github.com/RustCrypto/traits |
| `der` | `0.7.10` | Apache-2.0 OR MIT | https://github.com/RustCrypto/formats/tree/master/der |
| `digest` | `0.10.7` | MIT OR Apache-2.0 | https://github.com/RustCrypto/traits |
| `ecdsa` | `0.16.9` | Apache-2.0 OR MIT | https://github.com/RustCrypto/signatures/tree/master/ecdsa |
| `elliptic-curve` | `0.13.8` | Apache-2.0 OR MIT | https://github.com/RustCrypto/traits/tree/master/elliptic-curve |
| `errno` | `0.3.15` | MIT OR Apache-2.0 | https://github.com/lambda-fairy/rust-errno |
| `fastrand` | `2.5.0` | Apache-2.0 OR MIT | https://github.com/smol-rs/fastrand |
| `ff` | `0.13.1` | MIT/Apache-2.0 | https://github.com/zkcrypto/ff |
| `flate2` | `1.1.11` | MIT OR Apache-2.0 | https://github.com/rust-lang/flate2-rs |
| `generic-array` | `0.14.9` | MIT | https://github.com/fizyk20/generic-array.git |
| `getrandom` | `0.2.17` | MIT OR Apache-2.0 | https://github.com/rust-random/getrandom |
| `getrandom` | `0.4.4` | MIT OR Apache-2.0 | https://github.com/rust-random/getrandom |
| `group` | `0.13.0` | MIT/Apache-2.0 | https://github.com/zkcrypto/group |
| `heck` | `0.5.0` | MIT OR Apache-2.0 | https://github.com/withoutboats/heck |
| `hex` | `0.4.3` | MIT OR Apache-2.0 | https://github.com/KokaKiwi/rust-hex |
| `hmac` | `0.12.1` | MIT OR Apache-2.0 | https://github.com/RustCrypto/MACs |
| `is_terminal_polyfill` | `1.70.2` | MIT OR Apache-2.0 | https://github.com/polyfill-rs/is_terminal_polyfill |
| `itoa` | `1.0.19` | MIT OR Apache-2.0 | https://github.com/dtolnay/itoa |
| `libc` | `0.2.192` | MIT OR Apache-2.0 | https://github.com/rust-lang/libc |
| `linux-raw-sys` | `0.12.1` | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT | https://github.com/sunfishcode/linux-raw-sys |
| `memchr` | `2.8.4` | Unlicense OR MIT | https://github.com/BurntSushi/memchr |
| `miniz_oxide` | `0.9.1` | MIT OR Zlib OR Apache-2.0 | https://github.com/Frommi/miniz_oxide/tree/master/miniz_oxide |
| `once_cell` | `1.21.4` | MIT OR Apache-2.0 | https://github.com/matklad/once_cell |
| `once_cell_polyfill` | `1.70.2` | MIT OR Apache-2.0 | https://github.com/polyfill-rs/once_cell_polyfill |
| `p256` | `0.13.2` | Apache-2.0 OR MIT | https://github.com/RustCrypto/elliptic-curves/tree/master/p256 |
| `pem-rfc7468` | `0.7.0` | Apache-2.0 OR MIT | https://github.com/RustCrypto/formats/tree/master/pem-rfc7468 |
| `pkcs8` | `0.10.2` | Apache-2.0 OR MIT | https://github.com/RustCrypto/formats/tree/master/pkcs8 |
| `ppv-lite86` | `0.2.21` | MIT OR Apache-2.0 | https://github.com/cryptocorrosion/cryptocorrosion |
| `primeorder` | `0.13.6` | Apache-2.0 OR MIT | https://github.com/RustCrypto/elliptic-curves/tree/master/primeorder |
| `proc-macro2` | `1.0.112` | MIT OR Apache-2.0 | https://github.com/dtolnay/proc-macro2 |
| `quote` | `1.0.47` | MIT OR Apache-2.0 | https://github.com/dtolnay/quote |
| `r-efi` | `7.2.0` | MIT OR Apache-2.0 OR LGPL-2.1-or-later | https://github.com/r-efi/r-efi |
| `rand` | `0.8.8` | MIT OR Apache-2.0 | https://github.com/rust-random/rand |
| `rand_chacha` | `0.3.1` | MIT OR Apache-2.0 | https://github.com/rust-random/rand |
| `rand_core` | `0.6.4` | MIT OR Apache-2.0 | https://github.com/rust-random/rand |
| `rfc6979` | `0.4.0` | Apache-2.0 OR MIT | https://github.com/RustCrypto/signatures/tree/master/rfc6979 |
| `rustix` | `1.1.7` | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT | https://github.com/bytecodealliance/rustix |
| `sec1` | `0.7.3` | Apache-2.0 OR MIT | https://github.com/RustCrypto/formats/tree/master/sec1 |
| `serde` | `1.0.230` | MIT OR Apache-2.0 | https://github.com/serde-rs/serde |
| `serde_core` | `1.0.230` | MIT OR Apache-2.0 | https://github.com/serde-rs/serde |
| `serde_derive` | `1.0.230` | MIT OR Apache-2.0 | https://github.com/serde-rs/serde |
| `serde_json` | `1.0.157` | MIT OR Apache-2.0 | https://github.com/serde-rs/json |
| `sha2` | `0.10.9` | MIT OR Apache-2.0 | https://github.com/RustCrypto/hashes |
| `signature` | `2.2.0` | Apache-2.0 OR MIT | https://github.com/RustCrypto/traits/tree/master/signature |
| `simd-adler32` | `0.3.10` | MIT | https://github.com/mcountryman/simd-adler32 |
| `spki` | `0.7.3` | Apache-2.0 OR MIT | https://github.com/RustCrypto/formats/tree/master/spki |
| `strsim` | `0.11.1` | MIT | https://github.com/rapidfuzz/strsim-rs |
| `subtle` | `2.6.1` | BSD-3-Clause | https://github.com/dalek-cryptography/subtle |
| `syn` | `2.0.119` | MIT OR Apache-2.0 | https://github.com/dtolnay/syn |
| `syn` | `3.0.10` | MIT OR Apache-2.0 | https://github.com/dtolnay/syn |
| `tempfile` | `3.27.0` | MIT OR Apache-2.0 | https://github.com/Stebalien/tempfile |
| `typenum` | `1.20.1` | MIT OR Apache-2.0 | https://github.com/paholg/typenum |
| `unicode-ident` | `1.0.27` | (MIT OR Apache-2.0) AND Unicode-3.0 | https://github.com/dtolnay/unicode-ident |
| `utf8parse` | `0.2.2` | Apache-2.0 OR MIT | https://github.com/alacritty/vte |
| `version_check` | `0.9.5` | MIT/Apache-2.0 | https://github.com/SergioBenitez/version_check |
| `wasi` | `0.11.1+wasi-snapshot-preview1` | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT | https://github.com/bytecodealliance/wasi |
| `windows-link` | `0.101.0` | MIT OR Apache-2.0 | https://github.com/microsoft/windows-rs |
| `windows-link` | `0.2.1` | MIT OR Apache-2.0 | https://github.com/microsoft/windows-rs |
| `windows-sys` | `0.101.0` | MIT OR Apache-2.0 | https://github.com/microsoft/windows-rs |
| `windows-sys` | `0.61.2` | MIT OR Apache-2.0 | https://github.com/microsoft/windows-rs |
| `zerocopy` | `0.8.66` | BSD-2-Clause OR Apache-2.0 OR MIT | https://github.com/google/zerocopy |
| `zerocopy-derive` | `0.8.66` | BSD-2-Clause OR Apache-2.0 OR MIT | https://github.com/google/zerocopy |
| `zeroize` | `1.9.2` | Apache-2.0 OR MIT | https://github.com/RustCrypto/utils |
| `zlib-rs` | `0.6.10` | Zlib | https://github.com/trifectatechfoundation/zlib-rs |
| `zmij` | `1.0.23` | MIT | https://github.com/dtolnay/zmij |

## Fonts

- **极影毁片辉宋（Bold）**（用于本地化字体资产 `assets/font/matissevpro.xab`、`assets/font/tsukuminpr6nb.xab` 的生产构建，覆盖原字体缺失的简体中文字形）：
  - 字体内嵌名称表保留原始版权与许可声明：Copyright © 2017 Adobe Systems Incorporated (http://www.adobe.com/).；字体名 `极影毁片辉宋 Bold`（PostScript 名 `KTXP Kaguya Serif Bold`），Noto is a trademark of Google Inc.。
  - 当前内嵌字体含 30,542 个字形 / 30,996 个 cmap 码点，覆盖全部 3,923 个译文码点（无需合并后备字形）。
  - Licensed under the SIL Open Font License, Version 1.1（字体包 `LICENSE.txt`；其全文与 `licenses/OFL-NotoSansCJKsc.txt` 所载 OFL 1.1 相同，字体包另附 `IPA.txt`）。
  - 本项目的字体构建脚本不随补丁载荷分发原版字体文件；使用方应自行取得字体。
- **Noto Sans CJK SC**（内嵌于本地化字体资产 `common.xab`；`bake_localized_font_xab.py` 也保留可选的后备字符合并能力；发行载荷 `patch-bundle` 同时附带完整许可证文本 `licenses/OFL-NotoSansCJKsc.txt`）：
  - Copyright 2014-2021 Adobe (http://www.adobe.com/), with Reserved Font Name 'Source'.
  - Noto is a trademark of Google Inc.
  - Licensed under the SIL Open Font License, Version 1.1 (https://openfontlicense.org / http://scripts.sil.org/OFL).

## Other bundled components

- 补丁载荷还包含本项目构建的原生补丁模块 `libkosuzu_patch.so`、包装器 `libmain.so`、版本适配器、翻译载荷 `kosuzu_zh_hans.bin`、本地化字体 bundle（`font/matissevpro.xab`、`font/tsukuminpr6nb.xab`）及本地化界面图片 bundle；不含完整游戏 APK，也不分发原版字体。
- 构建与测试脚本使用 Python 标准库、fontTools（仅开发期字形审计，不随 CLI 发行）等工具；其各自许可证见对应项目。
