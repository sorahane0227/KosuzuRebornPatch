# Stage 2 报告：补丁运行时 MVP

- 日期：2026-12-27
- 状态：**运行时 MVP 完成；全量内容覆盖与完整真机回归尚未完成**（分别属于 Stage 4 与 Stage 3/6）
- 目标版本：`com.dena.a12026801` 2.1.0 / versionCode 2092 / arm64-v8a
- 相关文档：[开发计划](DEVELOPMENT_PLAN.md)、[KZTP 格式](TRANSLATION_PACK.md)、[技术基线](TECHNICAL_BASELINE.md)、[Stage 1 Spike](SPIKE_REPORT.md)

> 本报告不记录原版 APK、原版资源、原始日文缓存或密钥。测试截图/日志保存在 gitignored 的 `_local/stage2/evidence/`。

## 1. 结论

Stage 2 将 Stage 1 的固定 RVA spike 整理为可版本化、fail-safe 的运行时模块：

- `native/kosuzu_patch/` 使用 CMake + NDK 构建 C++17 `libkosuzu_patch.so` 与 `libmain.so` wrapper；无异常/RTTI/STL 依赖；
- 首份正式适配器 `payload/adapters/dankagu_android_2.1.0_2092_arm64.json` 锁定 APK、库哈希、build-id、anchor 导出、4 个 hook 的 RVA 与 prologue；
- 运行时在 patch 任何代码前校验 `libil2cpp.so`/`libunity.so` build-id、`il2cpp_string_new_utf16` 导出地址、全部目标 prologue，再加载并完整校验 KZTP 翻译包；任一失败不安装 hook；
- KZTP v1 翻译引擎实现显示层精确匹配 + message label 模板层双层替换、TMP 富文本标签/占位符校验、受保护原文拦截、零分配 O(1) 查询；
- 字体管线 `tools/font-baker/bake_font_xab.py` 按 `font_profile.json` 重建 `common.xab`：主 TMP 字体改为 Dynamic Noto Sans CJK SC，图集内联可读并清零（避免旧日文字形像素残留），保留原日文字体 fallback；
- 合成夹具测试 `74 checks passed`；负向指纹测试正确拒绝安装 hook；Android 14 模拟器与 Android 16 物理真机（4 KB 页）均成功加载并显示中文 `版本 2.1.0`；
- 当前翻译包只有 **10 条验证译文**（display 8 + template 2），不是全量汉化；分类覆盖与全部文案翻译属于 Stage 4。

## 2. 任务对照

| # | 计划任务 | 状态 | 说明 |
|---:|---|---|---|
| 1 | native 架构与适配器 schema | 完成 | `payload/adapters/dankagu_android_2.1.0_2092_arm64.json`（`kosuzu.adapter.v1`），`tools/adapter-gen/adapter_gen.py validate/generate-native` |
| 2 | 整理运行时模块、版本守卫、失败安全、日志 | 完成（含在册遗留项） | 4 hook、build-id/anchor/prologue 守卫、翻译包预校验、失败回滚、属性可控日志；`mprotect(RWX)` 加固留 Stage 3/6 |
| 3 | 翻译引擎与自定义包 | 完成 | KZTP v1 + 校验器 + 开放寻址表；host 单测 + 1,000,000 次查询微基准 |
| 4 | 中文字体替换 + 可复现烘焙 | 完成（路线为离线改 `common.xab`） | `font_profile.json` 校验 stock `common.xab`/OTF 哈希；产出 21,996,998 B 清零动态字体 bundle；生成测试 APK 111,617,745 B |
| 5 | 首个适配器与载荷构建脚本 | 完成（Stage 3 将产品化） | 适配器 + `render native` + `build_translation_pack.py` + `bake_font_xab.py` + `scripts/stage2/build_test_apk.py` |
| 6 | 真机文本替换与网络回归 | 部分完成 | 已实测：模拟器 title 模板/玩家数据联网加载、物理 Android 16 启动/标题/登录选择；全类别（菜单/公告/错误）与全新 185 MB 下载未在 Stage 2 二进制下逐项重跑 |
| 7 | 性能基线 | 初步建立 | 模块初始化 26 ms（物理），标题可见 ~3s 内完成模板替换，PSS ~531 MB；详见 §5 |

**总体判断：** 运行时、翻译引擎、适配与字体管线可作为 Stage 3 的输入；不能把“10 条验证译文”当作本地化完成。下一步应由用户确认后进入 Stage 3 补丁器 CLI，并并行/随后进入 Stage 4 翻译采集。

## 3. 交付物

```
native/kosuzu_patch/
  CMakeLists.txt
  include/kosuzu_patch.h            # C ABI: init/shutdown/is_active/abi_version
  core/                             # 平台无关 C++17
    hash.h                          # FNV-1a 64
    utf16.{h,cpp}
    text_validator.{h,cpp}          # TMP 标签 / .NET 复合 / printf 占位符校验
    translation_pack.h              # TranslationEngine
    translation_pack.cpp
    translation_pack_format.h       # KZTP v1 常量与偏移
  platform/android/
    asset_loader.{h,cpp}            # JNI ActivityThread -> AAssetManager
    elf_guard.{h,cpp}               # dl_iterate_phdr / PT_NOTE build-id
    hook.{h,cpp}                    # AArch64 inline hook（mprotect RWX）
    log.{h,cpp}                     # logcat + debug.kosuzu_patch.log 属性
    patch_runtime.cpp               # 版本守卫 + 安装/回滚 + 4 个 hook
  wrapper/libmain_wrapper.cpp       # 替换 libmain.so，转发原 JNI_OnLoad
  src/                              # Stage 1 spike 原型（不参与 Stage 2 CMake）
payload/
  adapters/dankagu_android_2.1.0_2092_arm64.json
  fonts/font_profile.json
  translations/zh_Hans.json         # 译文 + 源 SHA-256 / label，无原始日文
scripts/stage2/build_test_apk.py    # 测试 APK 组装+对齐+重签（产物在 _local/）
tools/
  adapter-gen/adapter_gen.py        # validate / generate-native
  font-baker/bake_font_xab.py       # stock common.xab -> 动态中文 TMP 字体 bundle
  translation-pack/build_translation_pack.py
tests/host/
  test_core.cpp                     # 74 项检查（合成夹具）
  bench_lookup.cpp                  # 查询微基准
  run_host_tests.sh / run_bench.sh
```

生成文件（`kosuzu_adapter_config.h`、`kosuzu_adapter_trampolines.S`、测试 APK、KZTP 二进制、烘焙字体）均在 `_local/`，不提交。

## 4. 运行时设计

### 4.1 启动与加载

1. 启动链不变：`lib/arm64-v8a/libmain.so` 是 wrapper，原库改名 `liborig.so`（SONAME 等长替换 `libmain.so`→`liborig.so`）。wrapper 转发原 `JNI_OnLoad`，再 `dlopen` 同目录 `libkosuzu_patch.so` 并调用 `kosuzu_patch_init(java_vm)`。
2. `kosuzu_patch_init` 只启动异步 loader 线程（5 ms 轮询等待 `libil2cpp.so`，最长约 30 秒），不在 JNI_OnLoad/游戏线程做阻塞等待。
3. loader 在补丁任何代码前依次验证：
   - 当前 `libil2cpp.so` 的 GNU build-id == `023521ffd0783295d8623955988431ac6db03820`；
   - `libunity.so` build-id == `a06894828cdbc9ef7d5123e46b12058f1eb5503c`；
   - `dlsym("il2cpp_string_new_utf16") == libil2cpp.base + 0x1471D18`；
   - 适配器启用的每个 hook 的 RVA 处前 4 条指令 == 适配器记录值；
   - KZTP 包加载成功且所有 CRC/布局/条目/校验通过。
4. 任一守卫失败：不写入任何目标代码，游戏原样运行；良好版本继续安装 4 个 inline hook，安装中途失败会按逆序回滚已安装项。
5. 成功后记录 `ACTIVE adapter=... hooks=4 translation=enabled`；`kosuzu_patch_shutdown()` 可停用并还原 hook。

### 4.2 Hook 语义

| hook id | 目标 | 行为 |
|---|---|---|
| `populate_string` | `TMP_Text.PopulateTextBackingArray(string,int,int)` RVA `0x2975BF0` | trampoline 先执行原函数（保留 TMP 内部状态），随后读取 backing 数组（`self+0x6A8` 指针、`+0x6B0` count、IL2CPP 数组 `+0x20` 数据），display 层精确匹配命中后用 `il2cpp_string_new_utf16` 创建托管串并调用原 Populate 替换显示；未命中/失败保留原状 |
| `populate_stringbuilder` | 同函数 `StringBuilder` 重载 `0x2975D10` | 同上 |
| `populate_chararray` | 同函数 `char[]` 重载 `0x2975E54` | 同上 |
| `getmessage_by_label` | `XeApp.Game.Net.MessageMapAccessor.GetMessageByLabel(IMessageMapContext,string)` `0x251E3A4` | 调用原函数取得原消息；以 label 查 template 层；对原消息做标签/占位符绑定校验；通过才返回中文模板的新托管串 |

约束：最大 TMP backing 码元 16384、label 码元 256、原消息码元 4096；超限、非法 UTF-16、受保护原文、模板绑定失败均不替换。hook 只在文本更新时执行，不逐帧调用。

### 4.3 日志

logcat tag `KosuzuPatch`。`log_init()` 读取系统属性 `debug.kosuzu_patch.log`（`0`=off，`1`=error，`2`=warn，`3`=info 默认，`4`=verbose）。`apply display:`/`apply template:` 为 INFO（按内容去重，上限 2048 条）；未翻译原文 `text:` 仅 DEBUG。

## 5. 验证结果

### 5.1 Host 自动化测试

- 命令：`bash tests/host/run_host_tests.sh`
- 结果：`ok: 74 checks passed`
- 覆盖：UTF-16 合法/孤立代理项/NUL；TMP 标签序列；.NET 复合占位符多重集合；printf 有序占位符；模板语法/绑定；坏魔数/版本/大小/CRC/偏移/重复项/保留位；protected 抑制两层替换；包加载失败不部分生效。
- 夹具全部为合成文本（`tests/host/fixtures/`），不含真实原版文本。

查询微基准（`tests/host/run_bench.sh 1000000`，Apple arm64 主机，-O2，合成 5 条包）：

| 查询 | ns/lookup |
|---|---:|
| display hit | 11.0 |
| display miss | 4.2 |
| template hit | 5.6 |
| template miss | 3.8 |

仅用于验证 O(1) 预计算表路径与相对开销；不是 Android 设备绝对性能保证。运行时每次显示层替换仍有一次托管串分配（`il2cpp_string_new_utf16`），只在文本更新时发生。

### 5.2 指纹负向测试

- 将 `_local/stage2/neg_adapter.json` 中 `libil2cpp.so` build-id 改为错误值，用 `adapter_gen generate-native` 生成独立配置并重新编译 `libkosuzu_patch.so`，再用 `build_test_apk.py --patch-so/--wrapper-so` 生成 `neg_bad_buildid.apk`。
- 安装启动：`kosuzu_patch_init returned 1`（loader 线程启动），随后 `guard: libil2cpp build-id mismatch (refusing hooks)`；未安装任何 hook，无 `ACTIVE`，无崩溃。恢复正式 APK 后 `guard: ... ok`、4 hooks、`ACTIVE`。
- 说明：init 返回值语义为“已启动异步 loader”，不是“补丁已生效”；是否生效以 `ACTIVE` / `kosuzu_patch_is_active()` 为准。

### 5.3 Android 14 模拟器（arm64）

环境：`kosuzu_api34`（Pixel 6 AVD，Android 14，2400×1080，4 核/4 GB，swiftshader_indirect，无窗口）。测试包 `_local/stage2/patched_stage2.apk`（111,617,745 B，debug 签名，替换字体/载荷/库）。

- 日志：build-id 两者 ok、`pack ok: entries=10 display=8 template=2 protected=0 source_set=1372143664784787508`、`source_set` 值与构建器一致，4 hooks installed，`ACTIVE adapter=dankagu-android-2.1.0-2092-arm64 hooks=4 translation=enabled`。
- 标题画面中文 `版本 2.1.0`（template `title_version`），界面图形/字体正常无方框；随后点击 `TOUCH TO START`，游戏显示「プレイヤーデータ取得中 41.85%」联网加载页并进入原日文剧情（当前包只含 10 条验证译文，剧情不在 Stage 2 覆盖）。
- 字体伪影修复（2026-12-27 晚）：若动态字体图集保留 stock 静态字体的旧日文字形像素，新动态字形周边/行间会出现断断续续的灰黑细线（主界面角色对话、角色名处可见）。将初始图集 16,777,216 B 全部清零后重新烘焙，在同一模拟器/同一账号数据上以 `adb install -r` 更新（保留 UID 10195、全部下载数据与账号），主界面对话（庭渡 久侘歌）、角色列表/详情（博麗 霊夢）文字干净，无 Curl/TLS/崩溃日志。
- 证据（gitignored）：`_local/stage2/evidence/stage2-emulator-title-version.png`、`stage2-emulator-playerdata-loading.png`、`stage2-emulator-story-original.png`、`stage2-font-zero-home-dialog.png`、`stage2-font-zero-character-detail.png`。

### 5.4 Android 16 物理真机

设备：Android 16（SDK 36）物理真机，arm64-v8a，页面大小 4096 B（公开文档不记录具体机型/序列号）；APK 版本 2.1.0/2092（Stage 2 包，调试签名）。

- 启动日志：wrapper begin → original JNI_OnLoad 0x10006 → init 返回 1 → module start → 两库 build-id ok → pack ok → 4 hooks → ACTIVE；从 wrapper begin 到 ACTIVE 共 **约 26 ms**（模块 start 至 ACTIVE 约 19 ms）。`am start -W` 冷启动 Activity 报告 142 ms（仅 Activity 启动，不是 Unity 完整首帧）。
- 界面：标题画面右上角 `版本 2.1.0` 中文显示；登录账号选择对话框正常（`ログインアカウントの選択` 等尚未翻译，属内容管线），无崩溃/无 TLS 错误。标签/模板日志显示 `apply template: 下一步`、`追踪选择`、`版本 {0}` 与通知译文。
- 内存：启动后 `dumpsys meminfo` `TOTAL PSS 530,781 KB`、`TOTAL RSS 689,600 KB`、Graphics 97,960 KB、GL mtrack 46,316 KB、EGL mtrack 21,992 KB（Android 16 物理；原版同设备未做对照，后续 Stage 6 补基线对比）。
- 证据（gitignored）：`_local/stage2/evidence/stage2-physical16-title-version.png`、`stage2-physical16-login-dialog.png`、`stage2-physical16-coldstart.log`。

### 5.5 网络回归范围

- Stage 1 已在同一 hook/字体路线上完成 Android 14 模拟器完整回归：TOS WebView、访客注册、185.28 MB master 下载、重启保留账号与下载数据。
- Stage 2 未修改任何网络协议、URL、tar/cache、`CheckSchemaHash` 或服务器数据；当前二进制实测连接服务器显示玩家数据加载页，物理机启动无网络错误。**Stage 2 未重新执行全新安装后的完整 185 MB 下载回归**；建议在 Stage 3 端到端测试/Stage 6 发布前用干净状态重跑并记录。

## 6. 已知限制与后续

1. **内容覆盖与远程文本数量未验证**：仅 10 条验证条目；菜单、公告、错误、主界面等需要在 Stage 4 采集/翻译并通过同一 KZTP 包验证。登录后热更新下载的 master tar（Master/Menu MessageMap 与 master 各表）所承载的可翻译文本**尚未做解密/枚举普查**，具体条目数与占比未知；Stage 4 的首要交付是本地脱敏普查报告，采集原文仅写 gitignored `_local/`。不包含在 APK 内的字符串由运行时最终显示 hook + 远程 MessageMap label 模板层覆盖（策略见开发计划 §5.1.1）；翻译包未收录的新服务器文本保持原文，未知动态公告在更新补丁载荷前不会被翻译。protected 列表目前未包含实际受保护原文（构建器支持），需 Stage 4 从本地 master 字段生成并做碰撞审计；版本库中只提交必要的哈希/受保护元数据，不提交原始日文缓存。
2. **符号化定位**：适配器已保存 `assembly/namespace/type/method/params` 元数据，但 Stage 2 运行时仍以“build-id + RVA + 锚点导出校验 + prologue 校验”为准；尚未实现通过 IL2CPP 反射/元数据自动解析 MethodInfo 入口。未知版本会严格拒绝，不会猜偏移。
3. **W^X / SELinux**：Android 14 上 `PROT_READ|PROT_EXEC` 恢复失败（`execmod`），当前 `hook.cpp` 一次性 `mprotect(RWX)` 后保持 RWX；物理 Android 16 4 KB 页运行正常，但生产发布前需评估/实现更安全的匿名副本或代码页策略，并在 16 KB 页设备上验证。
4. **字体**：动态主字体 4096×4096 Alpha8 图集容量、多图集、生僻字/长时运行与首次缺字生成卡顿尚未压测；原日文字体仍作为 fallback 保留。实际中文字形为 Noto Sans CJK SC（OFL），发行需带许可证声明。
5. **性能**：只有一次物理启动与内存快照；没有同设备原版对照、帧时间/1% low 与首字生成时延。Stage 6 按计划完成对比基线。
6. **安全/发行**：测试使用 debug 密钥；Stage 3 将实现本机密钥管理、正式重签与校验。

## 7. 复现命令（开发机）

```bash
# 环境（本机）
export ANDROID_HOME="$HOME/Library/Android/sdk"
export JAVA_HOME="$(/usr/libexec/java_home -v 17)"
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"

# 1. 合成夹具 host 测试 / 基准
bash tests/host/run_host_tests.sh
bash tests/host/run_bench.sh 1000000

# 2. 验证并渲染适配器头/跳板
python3 -I tools/adapter-gen/adapter_gen.py validate \
  payload/adapters/dankagu_android_2.1.0_2092_arm64.json
python3 -I tools/adapter-gen/adapter_gen.py generate-native \
  --adapter payload/adapters/dankagu_android_2.1.0_2092_arm64.json \
  --out-dir _local/stage2/generated

# 3. 构建 KZTP 包（source_cache 为 gitignored 本机文件）
python3 -I tools/translation-pack/build_translation_pack.py \
  --translations payload/translations/zh_Hans.json \
  --source-cache _local/stage2/source_cache.json \
  --out _local/stage2/payload/kosuzu_zh_hans.bin

# 4. 烘焙字体（需要 UnityPy；不要用 -I）
python3 tools/font-baker/bake_font_xab.py \
  --profile payload/fonts/font_profile.json \
  --common-xab _analysis/apk/assets/font/common.xab \
  --font-otf _local/stage1/NotoSansCJKsc-Regular.otf \
  --out _local/stage2/payload/common.xab

# 5. NDK CMake 构建（Android arm64-v8a，API 23）
cmake -S native/kosuzu_patch -B _local/stage2/build_native -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$ANDROID_HOME/ndk/27.3.13750724/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-23 \
  -DKOSUZU_GENERATED_DIR="$PWD/_local/stage2/generated"
cmake --build _local/stage2/build_native

# 6. 组装测试 APK（输出到 _local/，调试签名）
python3 -I scripts/stage2/build_test_apk.py \
  --original-apk <原版 APK 路径> \
  --adapter payload/adapters/dankagu_android_2.1.0_2092_arm64.json \
  --translation-pack _local/stage2/payload/kosuzu_zh_hans.bin \
  --common-xab _local/stage2/payload/common.xab \
  --out _local/stage2/patched_stage2.apk
```

环境中的物理设备与模拟器同时连接时必须显式 `adb -s <serial>` / `ANDROID_SERIAL`；测试游戏时关闭主机 VPN（本网络环境 DNS/代理与游戏服务器冲突），推送 GitHub 时再按需开启。
