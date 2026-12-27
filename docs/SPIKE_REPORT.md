# Stage 1 技术 Spike 报告

- 日期：2026-12-27
- 状态：**已在 Android 14 arm64 模拟器上通过核心验证**；未在物理真机验证，详见“未闭环项”。
- 结论：**继续进入 Stage 2**（但先完成本文列出的真机/版本定位前置项；不改变“不改网络/校验/远程数据”的约束）。
- 产物位置：spike 源码与构建脚本在 `native/`、`scripts/spike/`；所有原版资源、构建产物、截图与密钥在 gitignored 的 `_local/`，未入库。
- 证据截图：`_local/stage1/evidence/`（本机，不在 git 内）。

## 1. 验证环境与基线指纹

- 原版 APK：`dankagu-reborn-final-release.apk`，包名 `com.dena.a12026801`，versionName `2.1.0`，versionCode `2092`，仅 `arm64-v8a`，Unity `2020.3.33f1`。
- 设备：AVD `kosuzu_api34`（Pixel 6，Android 14 arm64-v8a，Google APIs，userdebug），2400x1080 横屏，4 cores/4 GB。
- 工具链：Android SDK build-tools 35.0.0（zipalign/apksigner）、NDK `27.3.13750724`、clang `aarch64-linux-android23`、JDK 17。
- SHA-256：

| 文件 | SHA-256 | 大小 (bytes) |
|---|---|---:|
| 原版 APK | `ef1a3a171c95e503398151d4c4e6ff8e45920a1a65b49b14f4290e54a2653fad` | 106,145,270 |
| `lib/arm64-v8a/libil2cpp.so` | `9214875c8dda3fd1786c240af538ae3ee72cfe291d9529768c6526e2a38ec8ef` | 112,191,408 |
| `lib/arm64-v8a/libunity.so` | `83d42216c2fd263c0512511f958336da4bb0caa001592997c77626a0e1deff7c` | 17,794,976 |
| `lib/arm64-v8a/libmain.so` | `d47b967975371ecb3945d08e8c30bd7a9e7d5d33f6b06f22e310b5eb9b61f2f6` | 10,520 |
| `assets/font/common.xab` | `c93027698bf026a532515518962d8b5ea8d59faedaf8e5dd0abffe64efaf1a4a` | 16,595,838 |
| Noto Sans CJK SC Regular OTF（v2.004，SIL OFL 1.1） | `2c76254f6fc379fddfce0a7e84fb5385bb135d3e399294f6eeb6680d0365b74b` | 16,437,364 |

Noto 字体不提交仓库；构建脚本从 `_local/stage1/NotoSansCJKsc-Regular.otf` 读取。

## 2. Stage 1 任务逐项结果

| # | 计划任务 | 结果 | 说明 |
|---|---|---|---|
| 1 | 最小 NDK 库加载链 | **通过** | 替换 APK 内 `libmain.so` 为 wrapper；原 `libmain.so` 改名 `liborig.so`（原位修改 SONAME 字节，保持长度）；wrapper `JNI_OnLoad` 先 `dlopen` 同目录 `liborig.so` 并转发原 `JNI_OnLoad`（返回 `0x10006`），再加载 `libkosuzu_patch.so` 调 `kosuzu_patch_init`。日志 `KosuzuPatch` 确认链完整。 |
| 2 | 3 个 `PopulateTextBackingArray` 重载 inline hook | **通过** | 4 个 hook 全部安装；实机替换 TOS 对话框文字并正常渲染；游戏流程无崩溃。 |
| 3 | 符号化定位 + prologue 校验 | **部分** | 已做：固定 RVA + 4 指令 prologue 精确校验 + 导出符号 `il2cpp_string_new_utf16` 地址核对（任一不符拒绝安装，fail-closed）。未做：通过 IL2CPP 反射 `MethodInfo` 读取 native 入口（导出无直接 API，留 Stage 2/3 实现并用离线元数据/签名回退）。 |
| 4 | `GetMessageByLabel` 模板层 hook | **通过** | 修正调用约定后为实例方法 `(this=x0, IMessageMapContext=x1, string label=x2)`。按 label 命中覆盖返回值，保留 `{0}` 占位符；`title_version` 覆盖为 `版本 {0}`，标题画面右上角实际显示 `版本 2.1.0`；`permit` 覆盖为 `下一步`。未命中返回原值。 |
| 5 | 中文 TMP 字体方案 | **通过（备选路线）** | 验证离线修改 `common.xab` 可行：主 TMP 字体改 Dynamic + Noto 源字体 + 主 atlas 可读/内联，动态生成简体字形成功。运行时注入方案未做。 |
| 6 | APK 重签/安装/网络回归 | **通过（模拟器）** | `zipalign` + `apksigner`（v1/v2/v3，测试 debug key）安装启动；完成：TOS WebView 联网、访客注册、185.28 MB master 数据下载（缓存约 213 MB）、进入开场剧情、杀进程重启后从存档回到标题画面。全程未改 tar/未绕过 TLS/校验。 |
| 7 | 指纹、RVA、时序记录 | **通过** | 见第 1 节、`docs/TECHNICAL_BASELINE.md` 与本报告第 3 节。仅模拟器 API 34，物理机待补。 |
| 8 | `docs/SPIKE_REPORT.md` 与继续/放弃结论 | **通过** | 本文件；结论：继续，但进入 Stage 2 前补真机与定位验证。 |

## 3. Spike 实现细节

### 3.1 加载链与 APK 重写

- `native/kosuzu_patch/wrapper/libmain_wrapper.cpp`：导出 `JNI_OnLoad`/`JNI_OnUnload`（按原 libmain 行为转发）。确保 `liborig.so` 以 `dlopen` 加载，不依赖 `DT_NEEDED`。
- `scripts/spike/build_spike_apk.py`：
  - 原 `libmain.so` 中唯一 `libmain.so\0` 替换为等长 `liborig.so\0` 作为 `liborig.so` 写入；wrapper 写为 `libmain.so`；`libkosuzu_patch.so` 写入；
  - 可选 `--common-xab` 替换 `assets/font/common.xab`；
  - 剔除旧签名、`zipalign -f -p 4`、`apksigner sign`（测试 key `_local/stage1/debug.keystore`，alias `kosuzu_debug`，密码仅本地测试用，不入库）。
- Spike 结果 APK 约 106 MB（原字体）/约 111 MB（修改后 `common_dyn.xab` 27,028,885 B）。

### 3.2 Inline hook 与 Trampoline

- `native/kosuzu_patch/src/patch.cpp` 启动后轮询 `dlopen("libil2cpp.so", RTLD_NOLOAD|RTLD_NOW)`，经 `dl_iterate_phdr` 取 base，核对 `dlsym(il2cpp_string_new_utf16) == base + 0x1471D18`，再校验并安装 4 个 hook。
- 覆盖 16 字节（4 条指令）：`ldr x17, #8; br x17; .quad hook`（机器码 `58000051 D61F0220 lo hi`）。
- `native/kosuzu_patch/src/trampolines.S`：每个目标一组静态 AArch64 stub，重放目标前 4 条 prologue 指令后跳到 `target+16`；无运行时新分配可执行内存。
- 目标与校验：

| 函数 | RVA | 期望前 4 条指令 |
|---|---:|---|
| `TMP_Text.PopulateTextBackingArray(string,int,int)` | `0x2975BF0` | `D10143FF A9017BFD A9025FF8 A90357F6` |
| `TMP_Text.PopulateTextBackingArray(StringBuilder,int,int)` | `0x2975D10` | 同上 |
| `TMP_Text.PopulateTextBackingArray(char[],int,int)` | `0x2975E54` | `D10183FF A9017BFD A90267FA A9035FF8` |
| `MessageMapAccessor.GetMessageByLabel` | `0x251E3A4` | `D10103FF A9017BFD A90257F6 A9034FF4` |

- **W^X / SELinux 关键发现（Android 14）**：对 `libil2cpp.so` 文件映射页先 `mprotect(RW)`、写入、再 `mprotect(RX)` 失败：`EACCES (errno 13)`，logcat 报 `avc: denied { execmod }`，随后游戏崩溃。探针结果：
  - 目标文件页 `RX → RWX` 一次 mprotect：**成功**；
  - 写入后 `RWX → RX`：**失败（execmod）**；
  - 未写入的 RWX 页恢复 RX：成功；
  - 匿名 RW→RX、memfd RW→RX、匿名 RWX mmap：成功。
  - 当前 spike 方案：一次性 `mprotect(RWX)`，写入 16 字节后 `__builtin___clear_cache` + `isb`，**保持该代码页 RWX**。运行稳定，无崩溃；但这是生产加固项（见第 6 节）。

### 3.3 文本显示层 hook

- `TMP_Text` backing array：对象偏移 `+0x6A8` 为 `uint[] m_TextBackingArray`，`+0x6B0` 为 count；IL2CPP 数组 data 在 `+0x20`。
- 流程：调 trampoline 执行原 `Populate*` 填充 backing → 读取 UTF-16 → 去重日志 → 精确匹配翻译表 → `il2cpp_string_new_utf16` 创建托管字符串 → 通过 string 重载 trampoline 重新 populate 整个 backing。
- 3 个重载均 hook，保证 `SetText(string/StringBuilder/char[])`、`set_text` 等路径都被覆盖；保留 TMP 原始 `m_text` 与上游逻辑。
- 当前 `spike_translations.inc` 只有 8 条最小样例（用于证明链路，不是生产翻译包）：
  - `トラッキング選択`→`追踪选择`、`次へ`→`下一步`、`同意する`→`同意`、`同意しない`→`不同意`、`利用規約確認`→`确认使用条款`、
  - `このアプリを遊ぶには「利用規約」への同意が必要です。\n開始前に必ず「利用規約」をご確認下さい。`→中文对应句、
  - `利用規約`→`使用条款`、
  - 117 字 `■ご注意...` 通知全文→85 字中文通知。
- `MessageMapAccessor.GetMessageByLabel`（实例方法）：
  - x0=this，x1=IMessageMapContext，x2=带 `\0` 位置的托管 string（读取：长度 `+0x10`，UTF-16 数据 `+0x14`）。
  - 先调 trampoline 得到原结果；label 命中 `kLabelTranslations` 时用 `il2cpp_string_new_utf16` 返回覆盖值，保留 `{0}` 等格式占位符，由调用方继续 `string.Format`。
  - 实测 label 列表（标题阶段）：`Billing_cautionmessage`、`IDFA_title`、`IDFA_message`、`permit`、`title_copyright1/2/3`、`title_version`；`title_version` 的原文为 `Ver.{0}`，覆盖后显示 `版本 2.1.0`。
  - 未翻译 label 回退原值；目前日志只打印前 24 次调用作诊断。

### 3.4 中文字体（关键坑）

- `common.xab` 含 4 个 TMP_FontAsset；主字体 `FOT-RodinNTLGPro-M SDF`（path_id `-7746764781936930980`）为 Static 图集，7126 字符/6356 CJK，缺大量简体字（72 字常用测试串缺 27 个，如 简/设/开/戏/录/确/认/关/闭/单/页/务/奖/卡/备/级/经/验/币/时/间/战/败/胜/击/值）。
- Spike 使用 `scripts/spike/build_dyn_font_xab.py` 修改原版 `common.xab`（不直接改原文件）：
  1. legacy `UnityEngine.Font` path_id `8532019825240129219`（FOT-UDKakugo_LargePro-M）：`m_FontData = Noto OTF bytes`，`m_FontNames=["Noto Sans CJK SC"]`；
  2. 主 TMP 字体 `-7746764781936930980`：`m_SourceFontFile` 指向上述 Font，`m_AtlasPopulationMode=1`（Dynamic），清空 `m_GlyphTable`/`m_CharacterTable`/`m_UsedGlyphRects`，`m_FreeGlyphRects=[(0,0,4096,4096)]`，`m_FaceInfo.m_FamilyName="Noto Sans CJK SC"`；保留原 FaceInfo 度量（PointSize 44、Scale 1、LineHeight 66、Ascent 38.72 等）与材质/纹理引用；
  3. 主图集 `Texture2D` path_id `-4547251761660863194`（4096x4096 Alpha8，原为不可读 + 外部 `.resS` 流）：
     - 必须 `m_IsReadable=True`；
     - 必须把 16,777,216 B 像素内联进 `image data`，并设 `m_StreamData={offset:0,size:0,path:""}`；内联像素必须清零（早期 spike 复制 stock `.resS` 旧像素虽可运行，但残留旧日文字形会让动态字形周边/行间出现断线伪影；脚本已改为清零）。
- 实验对照（很重要）：
  - 仅切 Dynamic/清表但 atlas 不可读流式：所有文本变方框，无报错；
  - 仅设 `m_IsReadable=True` 但仍流式：启动即 SIGSEGV（`libunity.so` +0x949ee0，null pointer dereference）；
  - 内联像素 + 可读：成功，简体中文与日文均正常渲染（Noto 覆盖假名/汉字），启动与重启稳定。
- 资产产物 `_local/stage1/common_dyn.xab` 27,028,885 B（早期复制旧像素版；清零后的生产字体 bundle 为 21,996,998 B）；Tip: UnityPy 读取 `.resS` 用 `env.file.files[<...>.resS].bytes`（是 reader 对象，不是 bytes）。
- 4096x4096 alpha8 动态图集容量约 1 万级字形；长期游玩/全量翻译下的图集占用与多图集策略需 Stage 2/4 压测。

### 3.5 翻译样例与字体协同验证

- 仅启用原字体时 TOS 翻译出现方框（缺字）；启用动态 Noto 后 TOS 对话框、条款按钮、通知全文均完整显示简体中文，无缺字/溢出异常。
- 动态字体后游戏内大量日文原生界面（标题、访客注意事项、年龄确认、下载进度/确认、开场剧情）均由同一 Noto 动态字体正常渲染，无崩溃。
- Label 层覆盖 `版本 {0}` 显示在标题版本号处，同时证明中文动态字形与格式化链路兼容。

## 4. 网络与登录回归

- 验证流程（使用原版 APK 重新打包后的测试签名 APK，包名相同，先卸载旧版清数据）：
  1. 启动到标题 → TOS 对话框（翻译生效）→ 打开 WebView 加载 `https://dankagu-cdn.anemoi.icu/...` 中文/英文 TOS 页面（联网正常）；
  2. 点“我同意/I Agree” → “確認しました” → 回游戏“同意”；
  3. 登录选择点 Google → GMS MinuteMaid UI → 返回得到“サインインエラー”，选择“ゲストモードでプレイ”；
  4. 访客注意事项滚到底勾选 → “新規データでプレイ” → 标题 TOUCH TO START → 填玩家名 `Kosuzu` → 年龄 1990年1月 → 确认；
  5. 联网加载进度 75% → 下载确认 185.28 MB → 点击下载（进度到 80%+，最终 `files/data` 约 213 MB）→ 自动进入开场剧情；
  6. 杀进程重启：直接从本地存档进入标题画面，无重新注册、无崩溃。
- **一次性 TLS 故障（非补丁导致）**：测试中途曾出现 `Curl error 60: Cert verify failed: UNITYTLS_X509VERIFY_FLAG_USER_ERROR1` 与错误码 `(30003-1000)`；同一时刻**未修改原版 APK 全新安装也同样报错**。排查：服务器证书链为 Let's Encrypt 新层级（leaf → YE2 → Root YE → ISRG Root X2 → ISRG Root X1，2026-12-11 起有效），Android 14 系统 CA 包含 X1/X2，证书链在 OpenSSL/Android CA 下验证通过；主机走 VPN 透明代理，期间模拟器网络本身也有探测失败/抖动。随后网络恢复，补丁 APK 全流程通过；没有跳过任何 TLS 校验。后续需在真机/其他网络复查并记录。
- 未改远程 tar、本地缓存、CheckSchemaHash、`lcx.json`、账号/登录接口；`libil2cpp.so` 与 `libunity.so` 本体未修改，只改 `libmain.so` 加载链、native 补丁库和 `assets/font/common.xab`。

## 5. 构建与复现

```bash
cd KosuzuRebornPatch
export JAVA_HOME=$(/usr/libexec/java_home -v 17)
export ANDROID_HOME="$HOME/Library/Android/sdk"
export PATH="$ANDROID_HOME/platform-tools:$PATH"

# 1) native spike 库（输出 _local/stage1/build/）
bash scripts/spike/build_native.sh

# 2) 生成动态中文字体 bundle（需 Python UnityPy；提供 Noto OTF）
python3 scripts/spike/build_dyn_font_xab.py \
  --common-xab <原版解包>/assets/font/common.xab \
  --font-otf _local/stage1/NotoSansCJKsc-Regular.otf \
  --out _local/stage1/common_dyn.xab

# 3) 生成测试 APK（原 APK + wrapper + 补丁库 + 替换 common.xab；自动 zipalign/apksigner）
python3 scripts/spike/build_spike_apk.py <原版 APK> \
  --out _local/stage1/patched_sample_dynfont.apk \
  --common-xab _local/stage1/common_dyn.xab

# 4) 安装（签名与设备既有版本不同时先卸载）
adb install -r _local/stage1/patched_sample_dynfont.apk
adb shell am start -n com.dena.a12026801/jp.co.xeen.xeapp2.CustomPlayerActivity
adb logcat | grep -E 'KosuzuPatch|KosuzuText|Curl error'
```

- 日志：`KosuzuPatch`（安装/hook/label/APPLY_LABEL）、`KosuzuText`（`TEXT[n]` 去重原文捕获）、`APPLY (text)` 精确替换。
- 当前打包器仅支持 macOS 路径默认值（SDK/NDK 路径），属 spike 脚本；正式补丁器为 Rust 跨平台。

## 6. 未闭环项、风险与进入 Stage 2 的前置条件

1. **物理真机验证**：仅在 Android 14 arm64 模拟器（userdebug，Nextin VPN/代理主机环境）验证；需在 Android 10–15 实机（含 OEM SELinux、不同页大小/16 KB 页设备）复测加载链、RWX、字体和网络。
2. **W^X 加固**：代码页保持 RWX 非理想；Stage 2 需评估替代（例如仅对必要页、安装后立即禁写不可行需另想路径、匿名/双映射 trampoline 方案、或仅读写必要页并记录策略），并确认目标 Android 版本不因 SELinux 变化失效；当前方案作为已验证回退。
3. **Hook 定位的符号化/版本适配**：当前为固定 RVA + prologue + `il2cpp_string_new_utf16` 导出核对。计划中的反射 API 定位（读取 `MethodInfo` 入口）未验证，需在 Stage 2/3 补上；至少补齐离线元数据+签名扫描生成候选适配器 + 严格指纹守卫。
4. **字体路线选择**：已验证离线替换 `common.xab`（动态 Noto 主字体，内置 4096 alpha8 atlas 改为可读内联）。优点：无需运行时注入 IR/AssetBundle；缺点：补丁器需要能重打包/改写 Unity asset bundle，并要处理 `common.xab` 版本变化。Stage 2 应把它做成可复现的本地生成步骤（只分发 OFL 字体与脚本/参数，不分发原版 xab），并压测长时图集占用、多图集/fallback、生僻字、材质差异；运行时注入方案按需再评估。
5. **翻译覆盖**：仅 8 条精确显示层 + 2 条 label 模板样例；全量翻译、占位符/富文本校验、长文本溢出、输入框/旧 `UnityEngine.UI.Text`/烘焙图片文字处理属于 Stage 2/4。
6. **网络回归复测**：需在正常网络与不稳定网络下重复登录/下载/公告/断线重试，确认 TLS 抖动仅环境问题；保留不绕过校验原则。
7. **保护与合规**：本次测试使用自签 debug key；正式补丁器仅在本机生成并签名 patched APK，不下载/分发原版 APK、tar 或专有字体；`libsigner.so` 未见 APK 完整性校验，但真机/其他渠道仍需确认服务端风控/签名校验不影响。

## 7. 结论

Stage 1 技术路线在 Android 14 arm64 模拟器上成立：**加载链替换 + 4 个 native inline hook（显示层 + label 模板层）+ 离线动态中文字体 `common.xab` 替换 + 重签名** 可以实现简体中文文本显示，且在不修改网络请求/远程资源/校验逻辑的前提下，完成 TOS WebView 联网、访客注册、185 MB master 下载与重启存档流程。下一步应在用户确认后进入 Stage 2，并将上述真机、W^X、符号化定位与字体管线加固列为进入正式发布前的必过项。

## 8. 开发调试数据保留补充验证（2026-12-27）

为减少反复调试时重走访客注册与下载，验证了模拟器上的数据保留工作流（完整操作说明见 `docs/DEV_WORKFLOW.md`）：

- **AVD 快照**：在游戏客态、下载完成并回到稳定标题画面后保存 `patched_guest_ready`；`adb emu avd snapshot load patched_guest_ready` 可恢复原 UID 的数据、账号状态与 Keystore，启动后直接回到标题并能正常拉取玩家数据。快照仅用于同一 AVD。
- **跨 UID 数据恢复的阻塞与解决**：仅备份 `/data/data/com.dena.a12026801` 与 `/data/media/0/Android/data/com.dena.a12026801`，卸载重装并恢复文件后，游戏启动约 2–3 秒报 `エラーコード (10017-SDK_CORE_UNDEFINED_ERROR)`；日志在报错前出现 `keystore2` `KeystoreOperation::finish` → `Error::Km(r#UNKNOWN_ERROR)`。根因是游戏 LCX SDK 的 Android Keystore 密钥 `lcxsdk_alias`、`key2` 随卸载被删除，新 UID 生成新密钥无法解密旧存档。该错误并非联网请求或补丁 hook 引起。
- **方案与脚本**：新增 `scripts/dev/game_data.sh`（`backup` / `restore` / `list` / `snapshot-save` / `snapshot-list`）与 `scripts/dev/keystore_migrate.py`。`backup` 打包 `/data/data`、`/data/user_de/0`、`/data/media/0/Android/data` 并保存 Keystore DB 与原 UID；`restore` 按新安装 UID 修复属主、cache/外部存储组、SELinux 标签与 setgid，并停 `keystore2` 后把旧 UID 的 Keystore 条目迁移到新 UID。全部产物在 gitignored 的 `_local/dev_backups/`，含敏感数据，禁止入库/分享，且 Keystore blob 只能在同一 AVD/设备实例使用。
- **验证结果**：从稳定标题画面 `backup engtest`（UID 10195）→ 卸载 → 安装 `patched_sample_dynfont.apk`（新 UID 10196）→ `restore engtest`，日志 `keystore: migrated 2 key(s) from UID 10195 to UID 10196`；启动显示标题与 `APPLY_LABEL (title_version)`（「版本 2.1.0」），点击标题后正常进入「プレイヤーデータ取得中」并显示服务端返回文本（如「幻想郷って何?」），无 10017 或 TLS 错误。证明账号状态、已下载数据、本地设置与网络加载均保留。
- **注意**：只在稳定标题画面/空闲状态执行 `backup`；曾在「プレイヤーデータ取得中」过程中备份（`fulltest`），恢复后游戏黑屏（进程存活、约 30 fps、无报错），重新加载干净快照后恢复。该工作流仅用于开发模拟器（userdebug + `adb root`），不属于正式补丁器功能；正式发行版的回退仍需提示卸载重装可能清空数据。
