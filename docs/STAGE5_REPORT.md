# Stage 5：跨平台 CLI 发布与三端验证报告

- 日期：2026-12-28
- 范围：仅跨平台 CLI（用户 2026-12-28 决定取消跨平台 GUI，不提供 GUI/TUI 实现）
- CLI 版本：`0.10.0`（载荷 bundle `0.10.0`；游戏版本 2.1.0 / versionCode 2092）
- 结论：**Stage 5 主机侧与 CI 已完成**。Linux x86_64、Windows x86_64、macOS universal 三端均通过 Rust 单元测试、Stage 3 CLI 端到端测试、adapter-gen 测试与发布打包；Linux 可移植引擎 job 通过 translation-prod / story-prod / census Python 测试与原生 host 测试。发布归档只含 CLI 与补丁载荷，不含游戏 APK。

## 1. 交付内容

| 内容 | 位置 | 说明 |
|---|---|---|
| CLI 中文交互 | `crates/patcher-app/src/main.rs` | 中文 about/long_about/after_help、参数帮助、`print_human` 结果输出、错误提示 `提示：…`；错误格式 `错误 [code]（退出码 N）：…`；JSON 输出结构不变（`--json`） |
| 中文提示覆盖 | 同上 `error_hint` | 密钥错误、非法输入（多数可加 `--force`）、不支持的 APK、完整性校验失败、IO 错误、内部错误 |
| 版本对齐 | `Cargo.toml` / `Cargo.lock` | workspace 版本 `0.10.0`；`kosuzu-reborn-patch --version` 输出 `0.10.0` |
| 第三方声明 | `THIRD_PARTY_NOTICES.md`、`scripts/release/generate_notices.py`、`scripts/release/third_party_crates.json` | 86 个 Rust 依赖清单 + Noto Sans CJK SC OFL 声明 |
| 字体许可 | `licenses/OFL-NotoSansCJKsc.txt` | OFL 1.1 全文与版权/保留字体名声明 |
| 安装说明 | `scripts/release/README-INSTALL.md` | 中文安装、命令用法、密钥备份、退出码、Windows SmartScreen / macOS quarantine / Linux musl 说明 |
| 发布打包脚本 | `scripts/release/package_release.py` | 纯标准库、确定性归档（固定 2026-01-01 时间戳/uid/gid 0/排序/原子 `.part`）；`cli`、`bundle`、`sums` 三个子命令；`SHA256SUMS` 强制 LF |
| 发布包内容 | `scripts/release/package_release.py` 生成的归档 | 每个 CLI 归档根目录包含可执行文件、`README-INSTALL.md`、`THIRD_PARTY_NOTICES.md`、`licenses/OFL-NotoSansCJKsc.txt`；载荷归档包含 `PAYLOAD_MANIFEST.json`、`bundle/…`、说明与许可证，校验并拒绝任何 `.apk`。**历史说明：v0.10.0 归档形成于许可证确定前，未含 `LICENSE`；2026-12-29 公开准备已新增 MIT `LICENSE` 成员与审计要求，下次发布生效。** |
| 自动化 CI | `.github/workflows/cli-cross-platform.yml` | 触发：push `main`、pull_request、workflow_dispatch；权限仅 `contents: read`；`PYTHONUTF8=1`、`RELEASE_VERSION=0.10.0` |

### 1.1 发布归档命名

- Windows：`KosuzuRebornPatch-0.10.0-windows-x64.zip`
- macOS：`KosuzuRebornPatch-0.10.0-macos-universal.zip`
- Linux：`KosuzuRebornPatch-0.10.0-linux-x64.tar.gz`
- 载荷：`patch-bundle-0.10.0.zip`
- 校验和：`SHA256SUMS`

## 2. CI 流水线

`.github/workflows/cli-cross-platform.yml` 包含 4 个 job：

- `CLI build/test (linux-x64)`：Ubuntu；`cargo test --workspace --locked`、host release 构建、Stage 3 测试 12 项 + adapter-gen 7 项、release 打包测试 6 项；随后安装 `musl-tools`，交叉构建 `x86_64-unknown-linux-musl` 静态 CLI 并打包归档、生成 `SHA256SUMS`、上传 artifact `kosuzu-cli-linux-x64`。
- `CLI build/test (windows-x64)`：Windows；同样的 Rust/Stage 3/adapter-gen/release 打包测试；以 `RUSTFLAGS="-C target-feature=+crt-static"` 构建 `x86_64-pc-windows-msvc` 静态 CRT CLI 并打包归档，上传 `kosuzu-cli-windows-x64`。
- `CLI build/test (macos-universal)`：macOS；同样的测试；分别构建 `aarch64-apple-darwin` 与 `x86_64-apple-darwin`，`lipo -create` 合成 universal 二进制并打包归档，上传 `kosuzu-cli-macos-universal`。
- `Portable engine tests (Linux)`：运行 `tests/translation-prod`（34）、`tests/story-prod`（16）、`tests/census`（9）与 `tests/host/run_host_tests.sh`（host 89 core + 113 music-part + 18 story-script）。

### 2.1 首次运行与修复记录

- 首次运行 `52323675519`（`6ced035`）：Linux 与 macOS CLI job 通过；`Portable engine tests` 因 GCC `-Werror=unused-but-set-variable` 在 `native/kosuzu_patch/core/story_script.cpp` 的多行块合并临时变量 `line_starts` / `line_lens` 上失败；Windows CLI job 的 `Stage3 CLI and adapter tests` 因测试脚本未显式指定 UTF-8，子进程中文输出按 cp1252 解码抛 `UnicodeDecodeError` 失败。
- 修复提交 `b52bec2`：移除上述未使用变量与赋值（行为不变，18 项 story-script host 检查通过）；`tests/stage3/test_stage3.py` 7 处 `subprocess.run` 增加 `encoding="utf-8", errors="replace"`。
- 复跑运行 `52324386453`（`b52bec2`）：4 个 job 全部 `success`（linux-x64、windows-x64、macos-universal、Portable engine tests）。
- 后续发现 Windows 上 `package_release.py sums` 以文本模式写出的 `SHA256SUMS` 含 CRLF，已改为 `newline="\n"` 强制 LF（归档字节不含 `SHA256SUMS`，不影响归档哈希）；release 测试 6 项通过。
- 文档与 LF 修复提交 `9196cff` 的最终运行 `52325622571`：4 个 job 再次全部 `success`；Windows artifact 的 `SHA256SUMS` 已确认是 LF。Linux 与 macOS 归档字节与上一轮完全相同；Windows 归档因 MSVC 链接产物字节差异（两次构建的 1,423,360 B `.exe` 有 24 字节不同，其余归档内文件相同）而哈希不同，详见 §4。
- 提交顺序：`6ced035`（Stage 5 初始实现与 v10 清理）→ `b52bec2`（GCC 警告与 UTF-8 修复）→ `9196cff`（Stage 5 文档、v10 最终记录与 `SHA256SUMS` LF 修复）；本节各运行 ID 均对应远程 `main` 的已通过提交。

## 3. 测试

| 测试 | 项数 | 本地 macOS | CI Linux | CI Windows | CI macOS |
|---|---:|---|---|---|---|
| Rust workspace（`cargo test --workspace --locked`） | 2 | 通过 | 通过 | 通过 | 通过 |
| `tests/stage3/test_stage3.py` | 12 | 通过（含 apksigner 验证） | 通过（无 apksigner，跳过签名交叉验证） | 通过（UTF-8 修复后） | 通过 |
| `tests/adapter-gen/test_adapter_gen.py` | 7 | 通过 | 通过 | 通过 | 通过 |
| `tests/release/test_package_release.py` | 6 | 通过 | 通过 | 通过 | 通过 |
| host 原生核心（core + music-part + story-script） | 89 + 113 + 18 | 通过 | 通过（Portable job） | — | — |
| `tests/translation-prod/test_translation_prod.py` | 34 | 通过 | 通过（Portable job） | — | — |
| `tests/story-prod/test_story_prod.py` | 16 | 通过 | 通过（Portable job） | — | — |
| `tests/census/test_master_census.py` | 9 | 通过 | 通过（Portable job） | — | — |

说明：CI 运行器未安装 Android SDK/apksigner，Stage 3 真实 APK 的 apksigner v1/v2/v3 交叉验证在本地 macOS 完成；CI 的三端测试使用合成夹具覆盖 `inspect` / `doctor` / `bundle create|verify` / `patch` / `verify` / `key` / `export-logs` 与失败路径。

## 4. 三端归档（来自最终 CI 运行 `52325622571`，已本地下载核对）

| 平台/归档 | 大小（B） | SHA-256 | 二进制格式 |
|---|---:|---|---|
| `KosuzuRebornPatch-0.10.0-linux-x64.tar.gz` | 769,937 | `1871ec5b16e32e630ed8fbb5970df0b7a471b1c451fcd439c14ee2f2f1b79deb` | ELF 64-bit x86-64，static-pie，stripped |
| `KosuzuRebornPatch-0.10.0-macos-universal.zip` | 1,313,170 | `d62335369ba049a954fc3704538dcaea9ea17b2006bc6fca5662b28821ec5f1b` | Mach-O universal（x86_64 + arm64） |
| `KosuzuRebornPatch-0.10.0-windows-x64.zip` | 665,655 | `280e16d10d137fe8ac3ad35e26fc4286a791a95fe8eace3edc07e0913dbf7fab` | PE32+ console x86-64（静态 CRT） |
| `patch-bundle-0.10.0.zip` | 32,094,090 | `03f601e7f5e9883d6470d396ba33a45d2146b279a39ed5aec084353a06eeeab3` | 载荷归档（bundle 8 文件 + 清单 + 文档/许可，无 APK） |

- 本地核对：三端 CI artifact 自带 `SHA256SUMS`（均为 LF）与归档实际 SHA-256 一致；macOS 归档解压出的 universal 二进制 `--version` 输出 `kosuzu-reborn-patch 0.10.0`，`inspect` 原版 APK 的 JSON 输出与本地构建二进制逐字节一致；载荷归档解压后确认 `PAYLOAD_MANIFEST.json` 中 `apk_included` 为 `false`，8 个 bundle 文件与 v0.10.0 一致，归档内 0 个 `.apk`。
- 可复现性说明：Linux 与 macOS 归档在两次 CI 运行（`52324386453` 与 `52325622571`）中字节与哈希完全一致；Windows `.exe` 在两次构建间有 24 字节不同（1,423,360 B 中其余文件与说明/许可证相同），导致 Windows 归档哈希变化（首轮 `0e220b15…`，最终 `280e16d1…`）。归档打包脚本本身对同一输入是确定性的（固定时间戳/排序/权限），但当前 Windows 二进制尚未做到位级可复现，正式发布时应以最终 CI 归档及其校验和为准。
- 最终本地发布目录（gitignored，仅本地）：`_local/stage5/dist/`，包含上述 4 个归档与统一 `SHA256SUMS`（LF，4 行）。
- 归档可由任一提交重新构建：`python3 -I scripts/release/package_release.py cli --binary <bin> --platform <linux-x64|macos-universal|windows-x64> --version 0.10.0 --out-dir <dir>`；`python3 -I scripts/release/package_release.py bundle --bundle-dir _local/stage4/prod_v10/bundle --version 0.10.0 --out-dir <dir>`；`python3 -I scripts/release/package_release.py sums --out-dir <dir>`。

## 5. 未完成与边界

- 本阶段（0.10.0）未创建 GitHub Release、未上传归档到外部发布渠道；后续 Stage 6 已发布首个公开版本 v0.11.0（2026-12-29，见 `docs/STAGE6_REPORT.md`）。按项目交付决策，不随工具分发任何游戏 APK。
- 未对物理 Android 16 真机执行安装/联调（用户要求物理设备操作前须确认；模拟器已按用户电池要求停止）；真机/完整业务联网矩阵归入 Stage 6。
- 未做 macOS 代码签名/公证、Windows Authenticode 签名；`README-INSTALL.md` 已说明 SmartScreen 与 macOS quarantine 处理方式。
- 发布归档内的 CLI 为 CI 构建产物，未经独立可复现构建（reproducible builds）比对；归档本身是确定性打包脚本生成的固定格式，但 Windows 二进制当前不是位级可复现（见 §4）。
- 后续 Stage 6 主机侧已完成并发布 v0.11.0（应用名称改写、合规/术语审计、16 KB ELF 对齐静态检查、三端 CI 与发布归档；见 `docs/STAGE6_REPORT.md`）；设备实测项（W^X 收紧、反射符号定位、逐界面截图复核、长时字体 atlas、完整联网回归与物理真机）仍待用户确认后验收。
