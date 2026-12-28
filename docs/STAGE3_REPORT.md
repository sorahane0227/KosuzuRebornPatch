# Stage 3 报告：正式补丁器 CLI 与版本适配工具

- 日期：2026-12-27
- 状态：**Stage 3 核心 CLI、离线重签与适配工具完成并在模拟器验证；跨平台三端构建、运行时符号化定位、W^X 加固与完整内容回归留待后续；跨平台 GUI 已按用户 2026-12-28 决定取消，仅保留跨平台 CLI**
- 目标版本：`com.dena.a12026801` 2.1.0 / versionCode 2092 / arm64-v8a
- 相关文档：[开发计划](DEVELOPMENT_PLAN.md)、[Stage 4 普查报告](STAGE4_CENSUS_REPORT.md)、[KZTP 格式](TRANSLATION_PACK.md)、[技术基线](TECHNICAL_BASELINE.md)

> 本报告不记录原版 APK、原版资源、原始日文缓存、解密 tar 或密钥材料。实际 APK、keystore、日志和备份只保存在 gitignored 的 `_local/`。
>
> 历史说明：本报告中的 10 条译文/1106 B KZTP 为 Stage 3 CLI 验证用试点包；Stage 4 已在主机侧完成全量正式翻译生产并重建最终包（16,666 条译文），见 `docs/STAGE4_PRODUCTION_REPORT.md`。

## 1. 结论

- 新增 Rust workspace（`crates/patch-core` + `crates/patcher-app`）实现离线补丁器 CLI `kosuzu-reborn-patch`：`inspect`、`doctor`、`patch`、`verify`、`key`（show/generate/export/import/rotate）、`bundle`（create/verify）、`export-logs`。
- 补丁器校验原版 APK/游戏版本/库指纹/适配器/bundle/翻译包/字体，改写 APK（替换 wrapper `libmain.so`、保留原库为 `liborig.so`、注入原生模块与载荷）、zipalign 等价对齐，并用本机 ECDSA P-256 密钥生成 v1（minSdk<24）+ v2 + v3 签名。
- 补丁输出自动自检，`verify` 可独立校验签名、嵌入清单、注入文件与翻译包。真实原版 APK 产物已通过 `verify` 与 `apksigner verify`，在 Android 14 arm64 模拟器以新签名安装、迁移旧数据后正常启动并联网获取服务器内容。
- `tools/adapter-gen` 完成 `validate`、`generate-native`、`bootstrap` 与漂移报告：可从新 APK 静态生成候选适配器、报告新增/变更/删除的 label/模板/受保护值哈希和翻译复核清单，缺失或多重命中时 fail-closed 拒绝输出。
- 翻译包仍只有 **10 条验证译文**，全量翻译生产属于 Stage 4；本阶段不修改任何网络请求、master tar、缓存或 `CheckSchemaHash` 逻辑。

## 2. 任务对照

| # | 计划任务（Stage 3） | 状态 | 说明 |
|---:|---|---|---|
| 1 | `patch-core` 清单/指纹/载荷/翻译包/Android 后端 | 完成 | 适配器、APK 解析、AXML、ELF、KZTP、bundle、keystore、签名、patcher 模块 |
| 2 | APK 重写与临时输出 | 完成 | 清除旧 V1 签名条目、替换/注入条目、对齐、原子输出与失败清理；源 APK 不修改 |
| 3 | ELF 注入与载荷装载 | 完成（绕加载链，无需改 libil2cpp） | wrapper `libmain.so` + 原库改名 `liborig.so`（等长替换 SONAME/name）+ `libkosuzu_patch.so` + assets 载荷 |
| 4 | 本机密钥管理与 v1/v2/v3 签名 | 完成 | ECDSA P-256/SHA-256；0600 权限；`apksigner` 自动交叉校验通过 |
| 5 | bundle 打包与验证 | 完成 | `bundle create/verify`；固定 5 个角色文件、SHA-256、嵌入 manifest |
| 6 | `tools/adapter-gen` 初版 | 完成（静态指纹/重定位；反射符号解析未做） | 支持混合 `rva_exact` / `anchor_relative` / `prologue_scan_unique`、漂移报告与输出路径保护 |
| 7 | CLI 与机器可读输出/退出码 | 完成 | 所有命令支持 `--json` 单 JSON 信封；退出码见 §3.2 |
| 8 | 合成夹具测试与端到端脚本 | 完成 | Stage 3 Python 集成测试 11 项、adapter-gen 7 项、census 9 项、C++ host 74 项 |

## 3. 交付物

### 3.1 Rust 补丁器

```text
Cargo.toml / Cargo.lock
crates/patch-core/src/
  error.rs        # 错误分类与稳定错误码
  util.rs         # SHA-256 等基础工具
  der.rs / crypto.rs   # DER/ECDSA/AES 等本地签名所需密码学
  keystore.rs     # 本机签名密钥（JSON，0600）、生成/导入导出/轮换
  axml.rs         # AndroidManifest 解析
  elf.rs          # ELF64 AArch64、build-id、符号/prologue、等长替换
  apk.rs          # ZIP/APK 读取、签名条目识别、对齐重建
  adapter.rs      # kosuzu.adapter.v1 校验
  kztp.rs         # KZTP v1 校验/摘要（与原生模块一致）
  signing.rs      # V1 JAR（KOSUZU）、V2/V3 APK Signing Block 生成与验证
  bundle.rs       # kosuzu.bundle.v1 manifest、bundle create/verify
  patcher.rs      # inspect/patch/verify 核心流程
crates/patcher-app/src/main.rs  # clap CLI + JSON envelope + doctor
```

- 密钥：`ecdsa-p256-sha256`；默认路径 macOS `~/Library/Application Support/KosuzuRebornPatch/keystore.json`、Windows `%APPDATA%/KosuzuRebornPatch/keystore.json`、Linux `$XDG_CONFIG_HOME/kosuzu-reborn-patch/keystore.json`（或 `~/.config/...`）。已存在的密钥若权限非 `0600` 拒绝加载。
- 签名：自行生成 v1 JAR 签名（仅 `minSdk < 24`）、APK Signing Block v2/v3；测试中用 `apksigner` 交叉验证。不使用外部 `apksigner` 作为运行时依赖。
- 兼容性检查：APK SHA-256/size、package、versionCode/versionName、minSdk、arm64 库哈希/build-id、anchor 导出地址与全部 hook prologue、翻译包完整性、字体 profile 绑定；不匹配一律拒绝，不输出半成品。
- 补丁包目录（`bundle create` 输出）实际布局：

```text
manifest.json                              # schema kosuzu.bundle.v1, format_version 1
adapters/<adapter_id>.json                 # -> APK assets/kosuzu_adapter.json
lib/arm64-v8a/libkosuzu_patch.so           # -> 同路径
lib/arm64-v8a/libmain.so                   # wrapper -> 同路径（替换原条目）
lib/arm64-v8a/liborig.so                   # 由原 libmain.so 改名生成，仅注入 APK，不在 bundle 文件列表
assets/kosuzu_zh_hans.bin                  # -> 同路径
assets/font/common.xab                     # -> 同路径（替换原条目）
assets/kosuzu_bundle_manifest.json         # 嵌入 APK 的 manifest 副本
```

> 旧版计划中的 GZIP/zstd 字体 bundle 与运行时注入草稿未采用；当前确定路线是离线烘焙 `common.xab`（清零动态 atlas）并由补丁器替换该资产，与 Stage 1/2 实测一致。

### 3.2 CLI 与退出码

```text
kosuzu-reborn-patch [--json] inspect <apk> [--adapter <json>]
kosuzu-reborn-patch [--json] doctor [--bundle <dir>] [--key <json>]
kosuzu-reborn-patch [--json] patch <apk> --bundle <dir> --output <apk> [--key <json>] [--force]
kosuzu-reborn-patch [--json] verify <apk> [--bundle <dir>]
kosuzu-reborn-patch [--json] key show|generate|export|import|rotate [...]
kosuzu-reborn-patch [--json] bundle create --adapter ... --module ... --wrapper ... --translation ... --font ... --out <dir> [--bundle-id ...] [--bundle-version ...] [--force]
kosuzu-reborn-patch [--json] bundle verify <dir>
kosuzu-reborn-patch [--json] export-logs --out <json> [...]
```

错误类别与退出码：I/O/内部错误 `1`、不支持的输入/版本 `3`（`unsupported_target`）、完整性失败 `4`（`integrity_failure`）、无效参数/格式 `5`（`invalid_input`）、密钥错误 `6`（`key_error`）。`--json` 输出统一信封 `{"command":..., "ok":..., "result"|"error":...}`。

### 3.3 适配器生成工具

- `tools/adapter-gen/adapter_gen.py validate`：校验 `kosuzu.adapter.v1`。
- `generate-native --adapter --out-dir`：生成 C++ 常量头与 `kosuzu_adapter_trampolines.S`。
- `bootstrap --apk <new.apk> --previous <old-adapter> --out <candidate.json> [--adapter-id <id>] [--report <drift.json>] [--old-snapshot ... --new-snapshot ...] [--translations <zh_Hans.json>]`。
  - 解析新 APK 的 manifest、arm64 库哈希/build-id、`il2cpp_string_new_utf16` 锚点与 4 个 hook；
  - 重定位优先级：旧 RVA 精确命中 `rva_exact` → 新锚点相对偏移 `anchor_relative` → prologue 全 ELF 唯一扫描 `prologue_scan_unique`；缺失/多命中/旧新 adapter_id 相同（除非显式 `--adapter-id`）拒绝且不写输出；
  - 漂移报告 schema `kosuzu.adapter_drift.v1`：库/锚点/hook 变化、消息 map label 增删改、value 哈希集合变化、raw-only 变化、template 翻译按上下文复核（unchanged/changed/not_found）；不输出原文或译文；
  - 报告若写入仓库内，仅允许 `_local/`，否则拒绝。
- 真实原版 APK 自检：4 个 hook 均为 `rva_exact`、锚点/指纹/元数据与原适配器除临时 adapter_id 外全部一致，耗时约 0.25 秒。产物仅保存在 `_local/stage3/`。

## 4. 测试与验证

### 4.1 自动化

- `cargo test --workspace`：构建通过（当前 Rust 侧尚无单元测试，行为由 Python 集成测试与 `verify` 覆盖）。
- `tests/stage3/run_stage3_tests.sh`：11 项 Stage 3 集成测试通过，覆盖 inspect、兼容性拒绝、bundle create/verify、patch/verify 往返、minSdk<24 生成 V1 与 minSdk>=24 不生成、篡改 bundle 拒绝、密钥权限与不泄漏、doctor/export-logs、人类可读输出、`apksigner` 可选交叉验证；脚本随后运行 adapter-gen 7 项测试，共 18 项通过（本次运行结果）。
- `tests/host/run_host_tests.sh`：74 项 C++ 检查通过；`tests/census/run_census_tests.sh`：9 项通过。

### 4.2 真实原版 APK 产物（仅本地）

- 输入：原版 APK SHA-256 `ef1a3a171c95e503398151d4c4e6ff8e45920a1a65b49b14f4290e54a2653fad`。
- 输出：`_local/stage3/patched_stage3_real.apk`，111,619,444 B，SHA-256 `c00d7d554016ccd75e5431be198b6f92fc425f1a767d19e38e8f21f3b2a7fc3e`。
- `verify` 结果：`valid=true`，`files_verified=5`，package/version = `com.dena.a12026801` 2.1.0/2092，`min_sdk=23`，签名 v1/v2/v3 均为 true；bundle `dankagu-zh-hans-2092` version `0.1.0`；翻译包 entries=10（display=8、template=2、protected=0）、source_set_id `1372143664784787508`、crc32 `1995677574`、1106 B。
- `apksigner verify`：退出码 0，确认 v1/v2/v3；仅有 37 条 AndroidX/Kotlin 元数据条目未受签名保护的常规 warning，无 anti-stripping warning（SF 含 `X-Android-APK-Signed: 2, 3`）。
- 本地签名密钥：`_local/stage3/stage3_real_key.json`，mode `0600`，key_id `168b87d6b490bdffa5ca0a050d4bdaa1cc253452f4c0405c7c1dcad6715bf6c1`。同一密钥用于后续覆盖安装；丢失后只能卸载重装（会清本地数据）。

### 4.3 模拟器安装与数据迁移

- 设备：AVD `kosuzu_api34` / `emulator-5554`（Android 14 arm64，swiftshader）。从 Stage 2 快照恢复到稳定标题画面后，`scripts/dev/game_data.sh backup stage3test` 保存数据与 keystore DB（旧 UID 10195）。
- 卸载旧补丁 → 安装 `patched_stage3_real.apk` → `restore stage3test`（新 UID 10196，迁移 2 个 keystore key）→ 启动成功。
- 日志：21:47:25 原生模块启动、build-id 校验通过、pack entries=10、4 hook 安装、`ACTIVE adapter=dankagu-android-2.1.0-2092-arm64 hooks=4 translation=enabled`；21:47:28–36 模板「下一步」、显示「追踪选择」、公告确认文本与模板「版本 {0}」应用，无 10017/FATAL/SIGSEGV。
- 网络回归（新签名 APK）：启动后从服务器取得内容并弹出「追加データのダウンロードを行います。695.61 MB」确认框（背景可见服务器返回的标题/介绍文本），点击「タイトルに戻る」后回到标题画面；未出现新的 Curl/TLS 错误（logcat 仅残留 16:50 旧进程历史错误）。未执行 695.61 MB 完整下载。补丁器未改动任何网络逻辑、master tar、缓存或 `CheckSchemaHash`。

## 5. 未完成与已知限制

1. **运行时反射符号解析未实现**：原生模块仍要求精确 build-id + RVA + anchor 导出 + prologue；adapters 仅验证缓存 RVA。`bootstrap` 提供离线重定位候选，但候选仍需真机测试。
2. **W^X 加固未完成**：Android 14 上 `mprotect` 写后恢复 RX 被 SELinux 拒绝，当前保持 RWX；需研究匿名可执行副本或 trampoline 页等安全替代。
3. **跨平台**：Stage 3 时仅 macOS 主机构建/测试；后续 Stage 5 已补齐 Linux x86_64（musl 静态）、Windows x86_64（静态 CRT）、macOS universal CLI 的 CI 构建/测试与发布打包（见 `docs/STAGE5_REPORT.md`），跨平台 GUI 已取消。
4. **设备覆盖**：Stage 3 真实产物只在 Android 14 模拟器（4 KB 页）验证；Android 16 物理机此前验证的是 Stage 2 同源原生模块与旧测试打包脚本，16 KB 页设备未测试。
5. **翻译内容**：仅 10 条验证译文；全类别 UI/公告/错误/剧情/动态内容翻译与富文本/占位符回归属于 Stage 4。当前大量界面仍显示原文属预期。
6. **网络完整回归**：Stage 3 已验证启动/标题/服务器内容获取/下载确认；全新 185 MB 或 695.61 MB 完整下载、登录/引继/退款/公告全流程仍待后续专项测试。
7. **许可**：代码许可证已于 2026-12-29 确定为 **MIT License**（根目录 `LICENSE`）；Noto Sans CJK SC 为 OFL-1.1，第三方声明见 `THIRD_PARTY_NOTICES.md`。

## 6. 下一步

1. 按已确认范围进入 Stage 4 翻译生产：先 UI/系统/内容元数据（含碰撞审计、保护字段、占位符/富文本），后剧情/配音台词，推文低优先级，Ruby 注音单独批次；`Music_PartN` 仅译审核通过的角色前缀。
2. 维持 `_local/` 热更新快照与轻量 manifest；新版本先用 `adapter-gen bootstrap` 产出候选与漂移报告，再构建新 bundle。
3. Stage 5 跨平台 CLI 发布验证已完成（见 `docs/STAGE5_REPORT.md`）；Stage 6 主机侧加固、合规审计与首次发布已完成并发布 v0.11.0（见 `docs/STAGE6_REPORT.md`）；设备实测项（含 16 KB 页真机、W^X 收紧、逐界面截图、完整联网回归与物理真机）由用户另行确认；跨平台 GUI 已取消。
