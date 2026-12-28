# Stage 6：加固、合规检查与首次发布报告

- 日期：2026-12-29
- 范围：Stage 6 主机侧加固、合规审计、术语一致性审计、最终 CLI 0.11.0 构建、三端 CI、发布归档与首个 GitHub Release。
- 结论：**主机侧 Stage 6 已完成并发布首个公开版本 v0.11.0；设备/模拟器实测项按用户约束列为待用户验收，不伪造结果。**
- 交付版本：CLI `0.11.0`、补丁载荷 bundle `0.11.0`（翻译载荷仍为 v10：90,660 条；原生模块仍为 v6/v7 起沿用的 6 hook 版本，本轮未改运行时逻辑）。

## 1. 范围与用户约束

用户在本阶段明确的约束（延续此前决定）：

- 2026-12-28 用户 m16668：停止运行模拟器（电脑在用电池，模拟器功耗高）；物理真机虽已连接，但未经用户明确同意不得操作（公开文档不记录设备序列号）。
- 用户 m16861：确认游戏专有名词翻译一致性；将补丁器输出的 App 名称改为“东方弹幕神乐 Reborn”；然后开始 Stage 6。
- 用户 m16950：“网卡了，继续”。
- 项目总体约束不变：仅简体中文本地化，不破坏联网/登录/master tar/`CheckSchemaHash`；受保护专有名词保留原文；不随发布包分发 APK；仓库不提交原版 APK、原版字体、解密资源、真实密钥或原始日文全文；仅跨平台 CLI（GUI 已取消）；`_local/` 下内容全部 gitignored。

因此，本轮所有改动均为**主机侧**验证：Rust/Stage3/发布打包/原生 host 测试、合规扫描、CI 三端构建、真实原版 APK 离线打补丁与签名交叉验证；需要运行模拟器或操作物理真机的项目列入 §6 待验收。

## 2. CLI 0.11.0：输出 APK 应用名称改写

- 新增 AXML 修改：`crates/patch-core/src/axml.rs` 解析 `AndroidManifest.xml` 并在 `ManifestInfo` 暴露 `app_label`；`set_application_label(data, label)` 重建 UTF-16 字符串池并保留资源映射、权限、组件等其它 chunks；已存在 `application@label` 时替换其字符串引用，不存在时追加带 Android 命名空间的 `label` 属性并更新属性计数/chunk 大小；编码后重新解析自检。
- 补丁流程：`crates/patch-core/src/patcher.rs` 新增常量 `PATCHED_APP_LABEL = "东方弹幕神乐 Reborn"`；`patch_apk_bytes` 改写 manifest 并以 deflate 方式写回 APK；`VerifyReport.app_label` 输出应用名，且 `verify` 强制要求 patched APK 的 `app_label == PATCHED_APP_LABEL`（不一致返回 `integrity_failure`）。
- 保留不变：包名 `com.dena.a12026801`、versionCode `2092`、versionName `2.1.0`、minSdk `23`、targetSdk `31`、权限、组件、签名校验与联网逻辑；APK 仍使用本地 ECDSA P-256 密钥重新签名。
- CLI 人类可读输出在 `patch`/`verify` 显示“应用名称：东方弹幕神乐 Reborn”；JSON 输出结构保持兼容（仅增加 `app_label` 字段）。
- 测试：`tests/stage3/fixtures.py` 的合成 AXML 夹具支持已有 `application@label`（默认 `Fixture App`），覆盖“替换已有 label”与“无 label 追加”两条路径；`tests/stage3/test_stage3.py` 12 项通过。
- 真实原版 APK 打补丁产物：`_local/stage6/patched_stage6_v11.apk`，**120,128,949 B**，SHA-256 `155fa44d28a167aa2e9cef6883071b21f64796635caaa8e4ffd9ac4b17381ae9`；`aapt2 dump badging` 显示 `application-label:'东方弹幕神乐 Reborn'`，`package name='com.dena.a12026801' versionCode='2092' versionName='2.1.0'`；CLI `verify`：`valid=true`、`files_verified=8`、`app_label=东方弹幕神乐 Reborn`、v1/v2/v3 均 `true`；`apksigner` v1/v2/v3 验证通过，证书 SHA-256 `078b07a26595817eb0b9a196167377d6a169636b5275a3f3c8dacbf992282857`、公钥 SHA-256 `168b87d6b490bdffa5ca0a050d4bdaa1cc253452f4c0405c7c1dcad6715bf6c1`。
- 版本号升级：`Cargo.toml` / `Cargo.lock` / `.github/workflows/cli-cross-platform.yml` 统一为 `0.11.0`；`kosuzu-reborn-patch --version` 输出 `kosuzu-reborn-patch 0.11.0`。

提交：`e8002dd feat(cli): rename patched app to 东方弹幕神乐 Reborn`（已推送 `origin/main`）。

## 3. 合规与完整性检查

### 3.1 自动化合规审计

新增 `scripts/release/audit_release.py`（纯标准库，报告 schema `kosuzu.release_audit.v1`）：

- 仓库检查：扫描 `git ls-files`，拒绝 `_local/`、`target/` 跟踪路径，拒绝 `.apk/.aab/.jar/.so/.dll/.dylib/.exe/.bin/.xab/.otf/.ttf/.ttc` 等禁止二进制/归档扩展名，检查疑似私钥文件名与私钥文本特征（PEM 私钥头、含私钥字段的 JSON 文本等），检查必需发布文件（`LICENSE`、`THIRD_PARTY_NOTICES.md`、`licenses/OFL-NotoSansCJKsc.txt`、`scripts/release/README-INSTALL.md`；`LICENSE` 为 2026-12-29 公开准备时新增并纳入必查）。
- 归档检查：遍历发布目录中每个归档成员，拒绝任何 `.apk/.xapk/.apks/.aab/.jar`，扫描成员内私钥特征；`patch-bundle-*.zip` 必须包含 `bundle/PAYLOAD_MANIFEST.json` 且 `apk_included` 必须为 `false`；校验 `SHA256SUMS` 行格式、缺失文件、哈希不一致与未列入校验和的文件；归档内部问题会汇总到顶层 `issues` 并使退出码非零。
- 测试：`tests/release/test_package_release.py` 新增 `ReleaseAuditTests` 3 项，覆盖拦截 APK、拦截私钥材料、校验 `apk_included=false` 与未列入文件；总计 9 项通过。

实际审计结果（`_local/stage6/release_audit.json`，退出码 0）：

- 仓库：最终（全部 Stage 6 文档提交后）126 个跟踪文件，0 个问题；无禁止二进制、无真实私钥、无 `_local/` 跟踪文件。文档中仅出现本地密钥路径文字（`_local/stage3/stage3_real_key.json`），非密钥材料。
- 发布归档（Stage 6 最终 `dist/` 4 个归档）：CLI 归档各 4 个成员，载荷归档 13 个成员，0 个问题；`PAYLOAD_MANIFEST.json` 声明 `apk_included=false`；0 个 `.apk`；`SHA256SUMS` 全部匹配。

### 3.2 第三方声明与许可

- `THIRD_PARTY_NOTICES.md` 列出 86 个 Rust 依赖与 Noto Sans CJK SC OFL 1.1 声明；`licenses/OFL-NotoSansCJKsc.txt` 包含 OFL 1.1 全文与版权/保留字体名声明。
- 发布归档（CLI 三端与补丁载荷）均包含 `README-INSTALL.md`、`THIRD_PARTY_NOTICES.md`、`licenses/OFL-NotoSansCJKsc.txt`；载荷归档另含 `PAYLOAD_MANIFEST.json`。
- **许可证历史说明**：v0.11.0 发布时项目许可证尚未确定，因此已发布的 v0.11.0 归档**不含 `LICENSE`**。2026-12-29 公开准备已确定 **MIT License** 并加入 `LICENSE`、`Cargo.toml`、第三方声明生成、发布打包与合规审计/测试；历史 v0.11.0 归档与 Release 资产不重写，下一次发布起归档包含 `LICENSE`。

### 3.3 原生库 16 KB 页对齐（静态检查）

- `native/kosuzu_patch/CMakeLists.txt` 的 `kosuzu_patch` 与 `kosuzu_libmain` 两个共享库 target 均链接 `-Wl,-z,max-page-size=16384`。
- 用 NDK 27.3.13750724 `llvm-readelf -lW` 检查 `_local/stage2/build_native/libkosuzu_patch.so`（252,648 B）与 `libmain.so`（15,040 B）：全部 `LOAD` 段 `Align` 为 `0x4000`（16 KB）。满足 Android 15+ 16 KB 页设备的静态 ELF 对齐要求；真机 16 KB 页运行仍未实测（见 §6）。

### 3.4 术语一致性审计

新增 `tools/translation-prod/audit_terminology.py`（报告 schema `kosuzu.terminology_audit.v1`，只检查中文译文，不涉及原始日文）：

- 规则（error）：`legacy_club`（`俱乐部` 但非专名 `秘封俱乐部`）、`legacy_spot`（`景点`）、`bare_hakoniwa`（裸 `箱庭`，排除 `幻想箱庭`）。
- 规则（warn）：`narrative_heroine`（`女主角` 用于普通叙事时，需人工确认不是系统术语 Heroine=“少女”）。
- 对 `payload/translations/zh_Hans.json`（90,660 条）运行结果（`_local/stage6/terminology_audit.json`）：error 0；warning 1，为剧情叙事句中的“成为女主角”（display sha256 `1958ee0cfc2da3ae1d254173099f81562a44a07ee3f97eb2423adc3f74b824c8`），经人工复核为自然叙事用法，非系统术语，保留。
- 复核残留统计：`秘封俱乐部` 12 条（6 组 display/template，来源 `秘封倶楽部` 为东方 Project 固定专名，故意保留“俱乐部”）；`社团` 3 条（来源 `サークル` 与模板 `Club/ClubName`）；`扭蛋` 47 条（普通扭蛋券/卡池文本，与底部烘焙按钮“梦见签”区分）；独立裸 `箱庭` 0 条。
- 测试：`tests/translation-prod/test_translation_prod.py` 新增 `TerminologyAuditTests` 1 项，总计 35 项通过。

提交：`738f93b test(stage6): add release compliance and terminology audits`（含扩展后的 `README-INSTALL.md`：安装/升级/回退、FAQ、故障排查、代码签名、开发者构建摘要）。

## 4. 最终版本 v0.11.0 产物与校验

### 4.1 补丁载荷 bundle 0.11.0

本地目录 `_local/stage6/bundle`，`bundle create` 与 `bundle verify` 均 `ok`，8 个文件（`manifest.json` 2,384 B SHA-256 `bfa764e199efe6d2f7792ff7b7a808016a36d1b48012254f93f2e41715d2778d`）：

| 角色 | 路径 | 大小（B） | SHA-256 |
|---|---|---:|---|
| adapter | `adapters/dankagu-android-2.1.0-2092-arm64.json` | 3,994 | `b0ad861436d056e7f870f68b6efd299600e91cfe570cc970792dc36978fc5f4e` |
| module | `lib/arm64-v8a/libkosuzu_patch.so` | 252,648 | `90931ac180a3d7768ab5404280b5b895bd1794f69c2b7a4742b8cb21f2f3168e` |
| wrapper | `lib/arm64-v8a/libmain.so` | 15,040 | `7473eab2b2263d964393baaabffbc40d8914cf35ad70fb24a5646d26df80c19a` |
| translation | `assets/kosuzu_zh_hans.bin` | 9,910,848 | `03308cd108f1ff4c4fd60b18e9758fb55e6cd85364d16d83509556f613b4c6ce` |
| font | `assets/font/common.xab` | 21,996,998 | `681263c5b57ff0e5a6d21c1fd159027d99e72be19601b0f69de0e0579be9ad50` |
| ui_c_ui_img | `ui/layout/c_ui/img.xab` | 2,086,035 | `dd926ab79ab08e62eb706136824eb02ef26d03d43d53b4c8d6b434b803fb1a78` |
| ui_hako_img | `ui/layout/hako/img.xab` | 2,791,829 | `eca3332a4acd833d395279ef33d178871c76f757d2afdecfe7d259afd9828cde` |
| ui_m_ep_img | `ui/layout/m_ep/img.xab` | 1,394,929 | `5a5addad455ca897b340d605fc178128431e9b465ffc737862fe87c7ac33046b` |

- bundle ID `dankagu-zh-hans-2092`，版本 `0.11.0`；翻译统计：entry 90,660、display 72,524、template 18,136、protected 1,040、source_set_id `2951952190501079516`、CRC32 `2898047230`。
- 与 v10 bundle 相比仅 bundle 版本号变更；payload、字体、模块、adapter、wrapper、3 个 UI bundle 均沿用已验证的 v10 哈希，本轮未改运行时或译文。
- `payload/translations/zh_Hans.json` 保持 18,229,737 B SHA-256 `b430bc953bba0fc46c8485065da733ac5b23de5e8ac25a6ba1e83404b6567056`；术语审计 error 0、warning 1（人工复核）。

### 4.2 发布归档与 CI

- CI 运行：GitHub Actions run `52331870069`（提交 `738f93b`），4 个 job 全部 `success`：Portable engine tests (Linux)、CLI build/test (linux-x64)、CLI build/test (macos-universal)、CLI build/test (windows-x64)。三端 CLI 归档由 CI 构建并上传，下载后逐一通过 CI `SHA256SUMS` 校验；载荷归档在本机由 `package_release.py bundle` 打包（内置最新 `README-INSTALL.md`、`THIRD_PARTY_NOTICES.md`、`licenses/OFL-NotoSansCJKsc.txt`、`PAYLOAD_MANIFEST.json` 与 8 个 bundle 文件）。
- 最终发布目录 `_local/stage6/dist/`（5 个文件）：

| 文件 | 大小（B） | SHA-256 |
|---|---:|---|
| `KosuzuRebornPatch-0.11.0-linux-x64.tar.gz` | 777,474 | `ae0afb3a16b0d2a3bb96a15e86cae7b98157bdb27ad33b6e9346a7dad08dd1bc` |
| `KosuzuRebornPatch-0.11.0-macos-universal.zip` | 1,326,923 | `31f037b25c9e16a13dff6d0dfb3e905b98572ddda8e3c7ed8f7418a99625989f` |
| `KosuzuRebornPatch-0.11.0-windows-x64.zip` | 673,166 | `477b4f2c952098280831ede2337a48297200df347a7621a03055e1f90b8be7b1` |
| `patch-bundle-0.11.0.zip` | 32,096,449 | `03f94d992dae21202caa5ffaf6f7456526fb1c7be7f5f391598e53a3a3f4039a` |
| `SHA256SUMS` | 416 | `9080164795bd0e247861a12674116d1107bc529e0049089a1b3b77a75484165d` |

- 归档内容：CLI 归档各 4 个成员（二进制、`README-INSTALL.md`、`THIRD_PARTY_NOTICES.md`、`licenses/OFL-NotoSansCJKsc.txt`）；`patch-bundle-0.11.0.zip` 13 个成员（8 个 bundle 文件 + `PAYLOAD_MANIFEST.json` + 3 个文档/许可 + OFL），`PAYLOAD_MANIFEST.json` 的 `apk_included=false`、无任何 APK。**（历史记录：v0.11.0 归档不含 `LICENSE`；MIT 许可证与 `LICENSE` 成员在随后公开准备提交中加入，见 §9。）**
- 最终发布目录运行 `audit_release.py --repo . --dist _local/stage6/dist --out _local/stage6/release_audit.json`：`ok=true`，仓库 126 个跟踪文件 0 问题，4 个归档 0 问题（`KosuzuRebornPatch-0.11.0-linux-x64.tar.gz` 4 项、`KosuzuRebornPatch-0.11.0-macos-universal.zip` 4 项、`KosuzuRebornPatch-0.11.0-windows-x64.zip` 4 项、`patch-bundle-0.11.0.zip` 13 项），`SHA256SUMS` 全部匹配。（首次把报告提交后重跑时，报告里对审计规则的说明文字触发了私钥文本特征误报，已改写该句并复核通过。）
- 解包冒烟：解压 macOS CLI 归档执行 `kosuzu-reborn-patch --version` 输出 `kosuzu-reborn-patch 0.11.0`；解压载荷归档执行 `bundle verify` 输出 `valid=true`、bundle `0.11.0`、8 个文件、`entry_count=90660`、`display_count=72524`、`template_count=18136`、`protected_count=1040`、`crc32=2898047230`、`source_set_id=2951952190501079516`；`PAYLOAD_MANIFEST.json` 的 `apk_included=false`。
- 可复现性说明沿用 Stage 5 结论：Linux/macOS 归档可复现；Windows 可执行文件不逐字节可复现（链接器时间戳等），以最终 `SHA256SUMS` 为准。

### 4.3 GitHub Release

- 已创建首个公开 GitHub Release：**v0.11.0**，地址 https://github.com/sorahane0227/KosuzuRebornPatch/releases/tag/v0.11.0 （非草稿、非预发布；tag `v0.11.0` 指向提交 `738f93b`）。
- Release 资产（5 个，与上表一致；GitHub 记录的 SHA-256 digest 全部与本地一致）：
  - `KosuzuRebornPatch-0.11.0-linux-x64.tar.gz`（777,474 B）
  - `KosuzuRebornPatch-0.11.0-macos-universal.zip`（1,326,923 B）
  - `KosuzuRebornPatch-0.11.0-windows-x64.zip`（673,166 B）
  - `patch-bundle-0.11.0.zip`（32,096,449 B）
  - `SHA256SUMS`（416 B）
- 发布说明明确：不含 APK/原版字体/密钥；使用户自备原版 APK 与本地签名密钥；说明安装/升级/回退注意事项、验证范围与待设备验收项、已知残余 W^X 与严格版本锁定。
- 发布说明文本保存在 gitignored `_local/stage6/release_notes.md`（含本地路径与操作摘要），未提交到仓库；仓库内本报告与 README/CLAUDE/开发计划提供公开文档。

## 5. 自动化测试汇总

| 测试 | 项数 | 结果 |
|---|---:|---|
| Rust workspace（`cargo test --workspace --locked`） | 2 | 通过 |
| `tests/stage3/test_stage3.py` | 12 | 通过（本地含真实 APK 与 `apksigner` 交叉验证；CI 无 apksigner 跳过签名交叉验证） |
| `tests/adapter-gen/test_adapter_gen.py` | 7 | 通过 |
| `tests/release/test_package_release.py` | 9 | 通过（含 3 项 release audit） |
| `tests/translation-prod/test_translation_prod.py` | 35 | 通过（含术语审计） |
| `tests/story-prod/test_story_prod.py` | 16 | 通过 |
| `tests/census/test_master_census.py` | 9 | 通过 |
| host 原生核心 | 89 core + 113 music-part + 18 story-script | 通过 |
| CI 三端 CLI + Portable engine tests（Linux） | 4 个 job | `success` |

## 6. 待用户验收的设备实测项

以下项目需要模拟器或物理真机；按用户约束（停止模拟器、物理真机未授权）本轮**未执行**，不将其标记为通过：

| 项目 | 状态/说明 |
|---|---|
| 三端补丁器 × 真机 Android 版本 × 原版/patched 安装、覆盖升级、回退完整矩阵 | 待用户确认设备与备份方案后执行；本轮仅完成主机侧打包/签名/`aapt2`/`apksigner` 检查 |
| CLI 0.11.0 patched APK 实机安装验证应用名“东方弹幕神乐 Reborn” | 待验收；`aapt2` 与 CLI `verify` 已确认 manifest `application-label` 正确 |
| 完整网络回归（登录、公告、master 下载/更新、`CheckSchemaHash`、账号引继、商店/退款入口） | 待验收；本轮未改联网/签名校验逻辑；此前 v10 在 Android 14 模拟器已通过联网与覆盖安装（保留 UID 10196 / 约 3.0G 数据），但 v0.11.0（仅应用名改写）尚未实机联网复测 |
| 性能回归（帧率、启动、内存/显存、首字显示、无逐帧开销） | 待验收；本轮未改运行时模块（模块哈希与 v10 相同） |
| 16 KB 页真机运行 | 静态 ELF 对齐已确认（`Align 0x4000`），真机运行待测 |
| 物理 Android 16 真机（4 KB 页）安装/联调 | 未操作；需用户明确同意并先备份/迁移签名密钥 |
| 逐界面全量截图复核、长时字体 atlas 压力测试 | 待用户确认后进行 |
| W^X 收紧 | **未完成/已知残余**：原生 hook 当前对代码页执行 `mprotect(RWX)` 写入并保持 RWX（Android 14 SELinux 拒绝写后恢复 RX 的 execmod 路径）；不影响功能与联网，但属于后续可加固项 |
| 反射符号定位 | **未实现**：当前适配器仍使用精确 build-id/anchor/prologue + 缓存 RVA 的严格版本锁定；未匹配版本拒绝输出 |

## 7. 复现与维护

- 主机测试命令（仓库根目录）：
  - `$HOME/.cargo/bin/cargo test --workspace --locked`
  - `KOSUZU_PATCH_BIN=$PWD/target/release/kosuzu-reborn-patch KOSUZU_APKSIGNER=$HOME/Library/Android/sdk/build-tools/35.0.0/apksigner python3 -I tests/stage3/test_stage3.py`
  - `python3 -I tests/adapter-gen/test_adapter_gen.py`
  - `python3 -I tests/release/test_package_release.py`
  - `python3 -I tests/translation-prod/test_translation_prod.py`
  - `python3 -I tests/story-prod/test_story_prod.py`
  - `python3 -I tests/census/test_master_census.py`
  - `bash tests/host/run_host_tests.sh`
- 发布归档重建（本地凭据与载荷位于 gitignored `_local/`）：
  - `python3 -I scripts/release/package_release.py bundle --bundle-dir _local/stage6/bundle --version 0.11.0 --out-dir <dist>`
  - `python3 -I scripts/release/package_release.py sums --out-dir <dist>`
  - `python3 -I scripts/release/audit_release.py --repo . --dist <dist> --out <report.json>`
  - CLI 三端归档由 `.github/workflows/cli-cross-platform.yml` 在 Linux/Windows/macOS 分别构建并上传；下载后与载荷归档、`SHA256SUMS` 合并入发布目录。
- 代码签名：
  - patched APK 由本机 ECDSA P-256 密钥生成确定性 v1/v2/v3 签名；本地密钥位于 gitignored `_local/stage3/stage3_real_key.json`，**绝不提交/上传**；丢失后需卸载重装。
  - 发布用 CLI 二进制与载荷归档本身未做 Windows Authenticode / Apple 公证，靠 `SHA256SUMS` 校验；说明见 `README-INSTALL.md`。
- 合规：`scripts/release/audit_release.py` 在每次发布前运行；`payload/translations/zh_Hans.json` 运行 `tools/translation-prod/audit_terminology.py`（当前 error 0、warning 1 已复核）。

## 8. 已知限制

- 仓库历史记录与文档中出现的 `_local/...` 路径仅为本地工作目录说明，仓库中不存在这些文件。
- 本轮没有修改翻译或原生模块；v8–v10 的既定边界不变：仅用户指定图片烘焙文字已本地化，其他图片字、服务器动态公告、WebView 页面不在范围。
- 设备实测项完成前，不应把 Stage 6 标记为“全矩阵验收通过”；首个 GitHub Release 是“主机侧验证完成、设备实测待验收”的公开版本。

## 9. 公开仓库准备（2026-12-29）

- **许可证**：项目代码、脚本、文档与翻译数据采用 **MIT License**，新增根目录 `LICENSE`（Copyright (c) 2026 KosuzuRebornPatch contributors）；`Cargo.toml` 的 license 字段改为 `MIT`；`scripts/release/generate_notices.py` 与 `THIRD_PARTY_NOTICES.md` 说明 MIT + 游戏版权归属；Noto Sans CJK SC 保持 OFL-1.1。
- **发布管线**：`scripts/release/package_release.py` 的 CLI 与 bundle 归档均加入 `LICENSE`（`--license` 可覆盖来源）；`scripts/release/audit_release.py` 将 `LICENSE` 列入仓库必查文件，并要求以 `KosuzuRebornPatch-` / `patch-bundle-` 开头的发布归档包含含 `MIT License` 文本的 `LICENSE` 成员。`tests/release/test_package_release.py` 同步断言归档含 `LICENSE`、缺失时审计报错（9 项通过）。
- **说明文档**：
  - `README.md` 重写为项目简介（已译全部字符串 + 部分预烘焙贴图文字、仍欢迎贡献）、技术实现方案、详细使用教程、版权与许可四部分；明确**项目目前仅支持 Android 平台**、**应作者要求不二次分发任何游戏文件**、**原版→汉化包必须先卸载且卸载前创建/记录引继 ID**、**旧版补丁→新版补丁同密钥无须卸载**；版权归上海アリス幻樂団、Unknown X/AQUASTYLE、DeNA、xeen，项目与其无关联。
  - `scripts/release/README-INSTALL.md` 同步平台说明、再分发边界、引继 ID 提醒、LICENSE 与 MIT 许可说明。
  - 新增 `CONTRIBUTING.md`（翻译贡献与代码贡献详细指南、术语/格式规则、测试命令、Issue/PR 模板、隐私边界）与 `AGENTS.md`（AI/自动化贡献者强制规则）；`CLAUDE.md` 精简为快速入口并指向 `AGENTS.md`。
  - 更新 `docs/DEVELOPMENT_PLAN.md`（0.16，MIT、公开准备、Android-only 与未完成项）、`docs/STAGE3_REPORT.md` 许可项、`docs/STAGE5_REPORT.md` 归档许可说明、`docs/TRANSLATION_WORKFLOW.md` 顶部状态与 ruby 规则。
- **脱敏**：移除公开文档中的开发者本机绝对路径、物理真机序列号与具体机型（`docs/DEV_WORKFLOW.md`、`docs/STAGE6_REPORT.md`、`docs/STAGE4_PRODUCTION_REPORT.md`、`docs/STAGE2_REPORT.md`、`docs/TECHNICAL_BASELINE.md`）；测试用模拟器串口 `emulator-5554` 与历史 UID 仅作为测试环境标识保留。
- **历史归档说明**：已发布的 v0.11.0 Release 资产与归档生成于许可证确定前，**不含 `LICENSE`**，不重写历史资产；下一次发布起归档包含 `LICENSE`。
- **验证**：`python3 -I tests/release/test_package_release.py` 9 项通过；`python3 -I scripts/release/audit_release.py` 仓库审计 0 问题；`python3 -I tests/translation-prod/test_translation_prod.py` 35 项、`tests/story-prod` 16 项、`tests/census` 9 项通过；未运行模拟器或操作物理真机。
