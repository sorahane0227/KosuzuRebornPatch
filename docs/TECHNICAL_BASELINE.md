# 技术基线（来自前期静态研究）

> 记录当前已分析的原版 APK 的关键事实，作为开发起点。
> **所有 RVA 仅对本次分析的版本有效**，正式实现必须通过版本适配器校验原版指纹后才能使用；不得直接硬编码作为唯一保护。

## 原版基本信息

- 单 APK，仅 `arm64-v8a`。
- Unity 版本：`2020.3.33f1`。
- 关键 native 库：
  - `libil2cpp.so`（约 112 MB）
  - `libunity.so`
  - `libmain.so`（约 10.5 KB）
- `libsigner.so` 导出：
  - `Java_com_adjust_sdk_sig_NativeLibHelper_nSign`
  - `Java_com_adjust_sdk_sig_NativeLibHelper_nOnResume`
  属于 Adjust SDK 归因签名库，不是 APK 完整性校验。
- 元数据中未发现明显的 Play Integrity 校验逻辑；仍需真机网络回归。

## 文本显示路径

- 布局 prefab 的 `TextMeshProUGUI.m_text` 为空或零宽字符，运行时由代码设置文本。
- 核心显示底层入口（当前版本 RVA）：

| 函数 | RVA |
|---|---:|
| `TMP_Text.PopulateTextBackingArray(string, int, int)` | `0x2975BF0` |
| `TMP_Text.PopulateTextBackingArray(StringBuilder, int, int)` | `0x2975D10` |
| `TMP_Text.PopulateTextBackingArray(char[], int, int)` | `0x2975E54` |
| `TMP_Text.set_text` | `0x29715DC` |
| `TMP_Text.SetText(string, bool)` | `0x29772B4` |

`SetText` 不一定经过 `set_text`，因此需要覆盖 `PopulateTextBackingArray` 族，而不是只 hook 属性 setter。

### 可维护定位线索（Stage 1 验证）

- 当前 `libil2cpp.so` 通过动态符号表导出 `il2cpp_class_from_name`、`il2cpp_class_get_method_from_name`、`il2cpp_class_get_methods`、`il2cpp_domain_get`、`il2cpp_domain_get_assemblies`、`il2cpp_method_get_name`、`il2cpp_resolve_icall` 等反射 API（以符号名导入，不依赖固定地址）。
- 导出表中未见 `il2cpp_method_get_pointer`；从 `MethodInfo`/代码注册表取得 native 入口的方法须在 Stage 1 验证，作为符号化定位目标；不可行时以离线元数据+prologue 模式生成版本适配器。
- 因此上表 RVA 只作为当前版本快速路径与交叉校验，不应成为唯一版本兼容机制；详见开发计划 §4.6。

## 静态消息与文本解析

- `XeApp.Game.Net.MessageMapAccessor`
  - `GetRomMessage`：`0x251E618`（约 515 个调用点）
  - `GetMasterMessage`：`0x251E5AC`
  - `GetMenuMessage`：`0x251DB98`
  - `GetMessageByLabel`：`0x251E3A4`
- `MessageMap` 为 FlatBuffers，identifier `D4AO`，字段为 `ID / Label / Value`。
- 本地嵌入资源 `Master/MessageMap-Rom` 约 196 条 label，覆盖引导/账号/退款/错误/公告等；不包含游戏主体文本。
- 数据传输与校验：
  - `MasterDataProvider.LoadFromTar`：`0x24BA64C`
  - `MasterDataProvider.CheckSchemaHash`：`0x24B7880`
  - 远程 master tar 经解密与 gzip 处理，承载 Master/Menu message map 等主体数据。
- **补丁方案不修改远程 tar/cache，也不触碰 `CheckSchemaHash` 或网络请求。**

## 字体现状

- `assets/font/common.xab` 含 4 个 TMP_FontAsset，均为日文字体：
  - `FOT-RodinNTLGPro-M SDF`：主字体，7126 字符/6356 CJK，Static，带 fallback；
  - `FOT-UDKakugo_LargePro-M SDF`：20 字符，Dynamic；
  - `FOT-UDKakugo_LargePr6-H SDF`：23 字符；
  - `FOT-RodinProN-M SDF`：1 字符。
- 主字体缺大量常见简体字（前期抽样 72 个常用字缺 27 个）。
- 需要 OFL 中文 TMP SDF 主字体替换 + 原日文字体 fallback；仅 fallback 会有日式汉字/字重混用问题。

## 网络/完整性相关边界

- 不修改 `lcx.json`、服务器域名、登录/鉴权、下载 URL。
- 不修改 master tar、本地缓存、`CheckSchemaHash`。
- 补丁模块只改显示字符缓冲/字体呈现；原始 `m_text` 与网络 payload 尽可能保持不变。
- 修改后 APK 重签名是 PC 离线改包方案不可避免的差异，须在真机验证后确认无强制签名校验。

## iOS 基线状态

- 尚未分析任何 iOS IPA：无样本、无二进制/元数据/签名基线，不能假定其 IL2CPP 布局、TMP 字体资产或网络行为与 Android 相同。
- 未来 iOS 后端的前置条件、复用边界与 Stage 7 决策门见 `docs/DEVELOPMENT_PLAN.md` §12；v1 不实现。

## Stage 1 Spike 实测补充（2026-12-27）

- 指纹与完整验证记录见 `docs/SPIKE_REPORT.md`；原版 APK SHA-256：`ef1a3a171c95e503398151d4c4e6ff8e45920a1a65b49b14f4290e54a2653fad`。
- 加载链实测：替换 `lib/arm64-v8a/libmain.so` 为 wrapper，原库改名 `liborig.so`（同名，原位 SONAME 等长替换），wrapper 转发原 `JNI_OnLoad` 后加载 `libkosuzu_patch.so`；无需改动 `libunity.so`/`libil2cpp.so` 文件。
- Hook 实测：4 个目标均按 RVA + 前 4 条指令 prologue 精确校验 + `il2cpp_string_new_utf16` 导出地址核对后安装；Android 14 SELinux 下修改文件页代码需一次性 `mprotect(RWX)` 并保持 RWX（写后恢复 RX 报 `EACCES/execmod`）。
- `GetMessageByLabel` 为实例方法：`this=x0, IMessageMapContext=x1, label=x2`；label 为 System.String（长度 `+0x10`，UTF-16 数据 `+0x14`）。
- `TMP_Text` backing 字段：`m_TextBackingArray` `+0x6A8`，count `+0x6B0`，IL2CPP 数组 data `+0x20`；3 个 `PopulateTextBackingArray` 重载均需 hook。
- 字体：离线改 `common.xab` 已实测可行——主 TMP 字体 `FOT-RodinNTLGPro-M SDF`（path_id `-7746764781936930980`）切 Dynamic、`m_SourceFontFile` 指向替换了 Noto Sans CJK SC OTF 的 legacy Font `8532019825240129219`、主 atlas Texture2D `-4547251761660863194` 必须 `m_IsReadable=True` 且将 16,777,216 B 像素内联进 `image data`、清空 `m_StreamData`；仅可读但保留流式会启动崩溃，仅 Dynamic 但不可读只会显示方框。内联像素必须清零（不能复制 stock `.resS` 的旧日文字形）：旧像素残留会让动态字形周边/行间出现断断续续的灰黑细线伪影。
- 动态 Noto 字体下所有样例界面正常渲染；4096x4096 alpha8 单图集容量与多图集策略、长时/生僻字/1600 万像素外溢仍待 Stage 2/4 压测。
- 网络回归在 Android 14 模拟器通过（WebView TOS、访客注册、185 MB master 下载、重启留存）；未实测物理真机与 16 KB 页设备；期间一次 `Curl error 60` 经同刻原版 APK 复现，为环境/服务端证书链抖动，非补丁导致。
- **本地存档与 Android Keystore 依赖（开发调试发现）**：卸载重装后若仅恢复 `/data/data` 与 `/data/media/0/Android/data` 的文件，启动会报 `エラーコード (10017-SDK_CORE_UNDEFINED_ERROR)`（`LCX_SDK_CORE_UNDEFINED_ERROR`），日志伴随 `keystore2` 的 `KeystoreOperation::finish` / `Error::Km(r#UNKNOWN_ERROR)`。原因是 LCX SDK 在 Android Keystore（`/data/misc/keystore/persistent.sqlite`）创建了 `lcxsdk_alias`、`key2` 两个密钥，卸载 APK 会删除它们；重装后新 UID 生成新密钥，无法解密旧 UID 的加密本地存档。开发期迁移旧 UID 密钥条目到新 UID 后可正常启动并联网加载玩家数据，详见 `docs/DEV_WORKFLOW.md` 与 `scripts/dev/`。这仅影响“卸载重装后保留本地数据”的开发/回退场景，不是联网协议或服务端校验。

## Stage 2 运行时 MVP 补充（2026-12-27）

- 离线 `common.xab` 动态中文字体路线定稿：主 TMP 字体 `path_id -7746764781936930980` 设 `m_AtlasPopulationMode=1`、`m_SourceFontFile` 指向替换 OTF 的 legacy Font `8532019825240129219`（Noto Sans CJK SC）、清空 glyph/字符表、`m_FreeGlyphRects=(0,0,4096,4096)`；atlas `-4547251761660863194` 设 `m_IsReadable=True` 并内联 16,777,216 B **清零** Alpha8 像素、清空 `m_StreamData`。结果 `common.xab` 21,996,998 B，字体烘焙脚本与 profile 入库、字体文件不入库。
- 4 个 hook 运行时守卫：`libil2cpp.so` build-id `023521ffd0783295d8623955988431ac6db03820`、`libunity.so` build-id `a06894828cdbc9ef7d5123e46b12058f1eb5503c`、`il2cpp_string_new_utf16` 导出地址 `base+0x1471D18`、4 个目标 prologue 4 字逐一比对；任一不符不安装 hook。`GetMessageByLabel` 模板替换对原消息做 TMP 标签/复合占位符/printf 占位符绑定校验，失败保留原文。
- 运行时诊断：属性 `debug.kosuzu_patch.log`（0 off/1 error/2 warn/3 info 默认/4 verbose），logcat tag `KosuzuPatch`。
- 实测平台：Android 14 arm64 模拟器（swiftshader）、Android 16 物理真机（页面 4096 B）。物理机 wrapper begin→ACTIVE 约 26 ms；启动后 PSS 530,781 KB、RSS 689,600 KB（Android 16；无原版对照基线）。完整数据见 `docs/STAGE2_REPORT.md`。
- 运行时当前仍以“精确构建指纹 + 缓存 RVA + 锚点/prologue 校验”定位，IL2CPP 反射/元数据符号定位与 `mprotect(RWX)` 的 W^X 加固尚未实现；16 KB 页设备未实测。

## Stage 4 远程文本普查补充（2026-12-27）

- 远程 master 实际缓存样本：`files/data/4/41/83/0b/830b1953386ff8f89754adb3de7d989c506be4e0`（1,343,248 B，sha256 `514f422817b423a23e8c82731ccd078f6aa11655bf4a8fcfa445079e8c9ec628`）；缓存格式为 LightWeight key registry 2003 → Rijndael/AES-128-CBC key registry 1501 → gzip → POSIX tar。解密后 tar 6,092,800 B，sha256 `eb5828ca7485c579c1c40b8a39957e13a7de06a3d0d30f5dae01188fd237c778`，590 成员 = 589 个 `.raw` + `SchemaHash.json`（13,914 B）。密钥材料、明文 tar、原始 `.raw` 与快照只保存在本地 `_local/stage4/census/`，不进仓库；本补充不包含任何原始文本或密钥。
- 只读普查工具：`tools/census/master_census.py`（stdlib；schema `kosuzu.master_census.v1`），精确解析 5 张消息/错误 FlatBuffer 表（`MessageMap` / `MessageMap-Menu` / `MessageMap-Refund` / `MessageMap-Rom` / `ErrorMessage`，标识 `D4AO`），对 589 个 raw 做通用候选字符串扫描并分类/碰撞/标记统计；输出仅统计计数与字段形态，不带原文。合成夹具测试 `tests/census/test_master_census.py`（9 项）与 `tests/census/run_census_tests.sh`。脱敏报告：`docs/STAGE4_CENSUS_REPORT.md`。
- 普查摘要：消息/错误表 30,329 条、23,374 个非空文本字段、5 表去重 12,650 条日文唯一值 / 250,251 全字符；全量 589 raw 唯一日文值 17,484 条 / 400,061 全字符 / 316,138 日文字符（68 个文件含日文，28,084 次日文出现）。可翻译候选 15,617 条 / 379,827 全字符 / 301,435 日文字符（UI/系统/帮助 2,432；剧情/角色台词 6,271；内容元数据 4,954；社交推文/叙事 1,960）；受保护字段 1,040 条 / 13,560 全字符（10 类 Music/Card/Heroine/Creater 字段形态，含混合角色前缀的 `Music_PartN_N`，普查时整串保护，用户随后确认允许仅译审核角色前缀）。
- 受保护碰撞：21 个受保护值与非受保护字段精确重值（另按 shape 对计 22 对）；309 条可翻译值包含受保护值子串；消息表跨分类重值示例：内容+受保护 30、内容+推文 338、内容+UI 44、读音+内容 6、声优待确认+受保护+UI 1。后续翻译流水线必须按字段形态/上下文和哈希审计，不能全局无上下文替换。
- 范围确认（2026-12-27，报告 §8/§9）：声优/演员名 `Character_ActorName_N` 89 条与 `EventRaidBot-1.raw` 展示名 125 条可翻译；社交推文/叙事 1,960 条可翻译但降优先级；读音 Yomi 606 条保留原文；内部/非展示 7 条排除；`Character_NameDispText_N` Ruby 注音 95 条单独批次并保留 `<style=pN>` 结构；`Music_PartN_N` 允许按分隔符只译审核角色前缀，姓名/分隔符/顺序保持，无法识别则整串保留并进漂移报告；先 UI/系统/内容元数据，后剧情/配音台词；WebView、服务器动态公告与图片文本不纳入。调整后正式候选 15,831 条 / 380,667 全字符 / 302,265 日文字符；运行时显示层仍对未知串保留原文兜底，受保护字段精确匹配抑制翻译。

## Stage 3 正式补丁器补充（2026-12-27）

- Rust workspace：`crates/patch-core`（adapter/APK/AXML/ELF/KZTP/bundle/keystore/signing/patcher）与 `crates/patcher-app` CLI `kosuzu-reborn-patch`（inspect/doctor/patch/verify/key/bundle/export-logs，全部支持 `--json`）。
- APK 重写：替换 `lib/arm64-v8a/libmain.so` 为 wrapper；由原 libmain 等长生成 `liborig.so`；注入 `libkosuzu_patch.so`、adapter、嵌入 manifest、KZTP、替换已清零动态 atlas 的 `assets/font/common.xab`；去除旧签名并对齐；本地 ECDSA P-256 密钥生成 v1（minSdk<24）+ v2 + v3 签名（`apksigner` 交叉验证，无 anti-stripping warning）。**不修改**网络逻辑、tar、缓存或 `CheckSchemaHash`。
- Bundle schema `kosuzu.bundle.v1`：`manifest.json` 锁定 5 个角色文件（adapter/module/wrapper/translation/font）的 SHA-256/size/apk_path、游戏/APK 身份与平台/ABI；`bundle verify` 校验完整形态与文件内容。
- `tools/adapter-gen` 新增 `bootstrap` 与漂移报告：静态解析新 APK 的 manifest、ELF build-id、anchor 与 prologue；重定位 `rva_exact` → `anchor_relative` → `prologue_scan_unique`；缺失/多命中 fail-closed；报告只有 label/哈希/状态、不含原文或译文，仓库内报告路径只允许 `_local/`。反射/元数据符号解析仍未实现，运行时仍依赖 build-id+RVA+anchor+prologue 精确守卫。
- 真实原版 APK 自检：4 hook 全为 `rva_exact`，除临时 adapter_id 外输出与原适配器字段一致；真实构建输出本地 `_local/stage3/patched_stage3_real.apk`（111,619,444 B，SHA-256 `c00d7d554016ccd75e5431be198b6f92fc425f1a767d19e38e8f21f3b2a7fc3e`），`verify` 通过（v1/v2/v3、5 files、package/version 2092/2.1.0、entries=10 display=8 template=2、source_set_id `1372143664784787508`）；密钥和 APK 仅本地不入库。
- Android 14 模拟器验证：新签名 APK 安装（新 UID）+ `scripts/dev/game_data.sh restore` 迁移旧数据与 2 个 keystore key 后启动成功，日志 `ACTIVE adapter=dankagu-android-2.1.0-2092-arm64 hooks=4 translation=enabled`，中文模板/显示译文应用；启动后从服务器获取内容并显示下载确认（695.61 MB），返回标题，无新 Curl/FATAL/SIGSEGV；完整 695.61 MB 下载与全业务回归未执行。物理 Android 16、16 KB 页、Windows/Linux 尚未用 Stage 3 补丁器复测。
- 自动化：Stage 3 集成测试 11 项 + adapter-gen 7 项（同一 runner）、census 9 项、host C++ 74 项通过；Rust 侧暂无独立单测。详见 `docs/STAGE3_REPORT.md`。

## Stage 4 正式翻译生产补充（2026-12-27）

- 主机侧正式生产（未操作模拟器/设备，下载期间零打断）：83 批 / 15,823 条新增待译项（UI 2,424、内容 4,859、声优/演员 89、活动 bot 125、推文 1,960、剧情 6,271、Ruby 95；与既有 8 条试点 display 合计 15,831 条范围）；全部校验 0 errors，警告 339（kana 13、受保护子串变化 160、未改原文 166），逐项复核为受保护原文/切词巧合。合并 `payload/translations/zh_Hans.json` 共 16,666 条（display 15,831 / template 835），3,924,048 B，SHA-256 `2ac38e13a62214842f7927dd0b5b645534613cb1bd38c91c0ef98620df37e772`，仅含译文/哈希/label。
- 字形审计（fontTools；Noto Sans CJK SC Regular）：16,666 条 / 358,641 去重码点 / 缺失 0；推文译文中 1 个字体缺失符号（U+2252）已替换为字体已有的 `≈`（U+2248）。
- `Music_PartN_N`：仅运行时按 label 匹配（`Music_Part<digits>_<digits>`），39 条审核角色前缀（`native/kosuzu_patch/core/music_part.{h,cpp}`），最长前缀 + 必填 `:`/`：` + 非空后缀原样保留；无分隔符/未知前缀保持原文。离线审计 425 唯一值 / 969 行：409 匹配、16 无分隔符保持原文并输出本地漂移报告；完整原值仍留在受保护集，不生成整串译文条目。
- 三端 KZTP 校验器同步：Python 构建器、C++ 运行时、Rust 补丁器均支持命名 `{Name}` 花括号 + 数字花括号 + printf + `@N`/`?N`/`$`/URL 校验。修复 Rust `as u8` 截断误把非 ASCII 字节判为 printf 格式符的问题（曾导致 `bundle create` 校验失败），并补齐 Rust 命名花括号；Rust 单测 `composite_placeholders_include_named_braces` 通过。
- 最终 KZTP `kosuzu_zh_hans.bin`：2,126,602 B，SHA-256 `25f98dcf8bb4ae18c76ef78a9e9ba8df9649b6ca42ce40c85bdd753b449d7674`，display 15,831 / template 835 / protected 1,040，source_set_id `8630750948355409537`，CRC32 `1869099418`；C++ 主机加载校验通过。Stage 4 bundle v0.2.0（`dankagu-zh-hans-2092`）与本地重签 APK（112,566,648 B，SHA-256 `4dfd5694c6aeb8327c2040af324ee00e0bac0b08faad8d372adbe1ed767ce8c0`）验证通过，均仅存 `_local/`。
- 测试：host 82 checks + Music_Part 113 checks；translation-prod 16；census 9；Stage 3 11 + adapter-gen 7；Rust 1；`apksigner` 与 CLI `verify` 通过。**尚未进行 Stage 4 译文量的设备安装/联网回归、长时动态 atlas 压测、物理 Android 16 与 16 KB 页复测；译文为程序化校验 + 抽检的首轮正式稿，未做逐条母语人工审校。**


## Stage 4 v2 修订与剧情脚本路径补充（2026-12-28）

- v2 译文修订：Club（片假名原文）→“俱乐部”、Circle（片假名原文）→“社团”；`女主角培养`→`女主角养成`；6 条道具名统一加“的”。全部可译 `GetMessageByLabel` label（含无占位符静态 label）均生成 template 条目，解决游戏在 label 返回值上再做拼接/`String.Format` 形成“女主角+列表”等拼接串未命中 display 整串哈希的问题（`CharacterMenuTitleInfo_List` 模板 `确认已持有的{0}吧` + `CharacterMenuStr_Heroine` 模板 `女主角`、`CharacterMenuButtonStr_List` 模板 `列表`）。
- v2 载荷：`payload/translations/zh_Hans.json` 33,953 条（15,831 display + 18,122 template），6,918,511 B，SHA-256 `bbf66765245c9762165c8354c14821eade4d3b9b2ecbb81bd5641752b06f0509`；KZTP `kosuzu_zh_hans.bin` 3,982,822 B，SHA-256 `5543c39685e36c3f46f64299d004e0c5237abdf075edf9283f9f80ef6771ab2d`，source_set_id `13363674107514495733`，display 15,831 / template 18,122 / protected 1,040 / CRC32 `2843307782`（`bundle verify` 报告值）。字形审计 33,953 条 / 597,870 去重码点 / 缺字 0。bundle v0.2.1 与本地补丁 APK（113,068,263 B，SHA-256 `88b1ccef4b4e4fac5547ea3234c1d9396cc4b3a2ac768c35694644561751d247`）已生成、签名 v1/v2/v3 通过，并在 Android 14 模拟器覆盖安装（UID 10196/原数据保留）启动验证；日志 `entries=33953 display=15831 template=18122`、4 hooks ACTIVE、10,626 次 template 应用，无 Curl/FATAL/SIGSEGV/10017。截图回归：标题版本号、首页剩余次数/对话、干劲消耗设置:神乐、神乐设置、道具列表等中文显示；角色菜单菱形图片字仍为日文（图片内嵌文字不在范围）。
- 剧情脚本对话：开场台词等不在 master 快照（`MessageMap`/raw 表）中；由 `GameEventScriptPlay.ContLoadScript`（0x2F0AC2C）→ `RawFileProvider.LoadRequest`（0x1EEEEB8）加载独立下载脚本（`<Co_LoadFromStorage>d__13.MoveNext` 0x193A660，`AssetPathProvider.GetPlatformAssetPathEntry` 0x292A73C，`GetLocalHashedPath` 0x292E56C，密钥选择按 `DownloadOption` bit 0x10：clear→2002，set→1003；salt=`DownloadOption & 0xfff`），经 `ComMesDisp.InitDispStart`（RVA 0x2397B58，prologue words `0xd100c3ff 0xfd000be8 0xa901fbfd 0xf90017f3`）启动逐字显示；`GameUiEventScriptMain` 通过 `ComMesDisp.GetTextMessage` 每次返回增长中的带 TMP 前缀（`<line-height=1.8em><voffset=.85em><size=100%>　</size></voffset><space=-1em>`）部分串交给 `AdvMessageBoxDisp.SetMessage` 0x2D5E5D0 → `UIWrapperTextMeshPro.set_text` 0x263C8C4 → TMP，因此现有 display 整串精确匹配未命中。计划新增第 5 个 hook 于 `ComMesDisp.InitDispStart`，在逐字处理前把完整源串替换为中文译文；并需另行提取/翻译下载脚本语料。v2 未实现该 hook，也未交付剧情译文。原始剧情日志/脚本缓存仍在 `_local/`。


## Stage 4 v3 术语修订与模拟器实装（2026-12-28）

- Heroine（原文片假名）按用户确认由“女主角”全局改译为“少女”；规则 `heroine_term_to_shaonu`（`payload/translations/term_replacements_zh_Hans.json`），只替换译文词面，变更 487 条 / 567 处（display 215、template 272），残留“女主角”为 0；`docs/TRANSLATION_STYLE_GUIDE.md` 术语表已更新为“少女”（少女碎片、少女养成、少女升华分解等）。
- 当前载荷 `payload/translations/zh_Hans.json`：33,953 条（display 15,831 / template 18,122），6,916,810 B，SHA-256 `c07283e63d97b44945df18e2e4ac0c46a0938e49fffb975fc8b0d6998c7030a2`；字形审计（Noto Sans CJK SC Regular）33,953 条 / 597,303 去重码点 / 缺字 0。
- 当前 KZTP `_local/stage4/prod_v3/payload/kosuzu_zh_hans.bin`：3,981,688 B，SHA-256 `41f5935b4f26a5f0767730fc1a27933089d62e1d0616dd94716978793ff6063a`，source_set_id `1260360269448448028`，CRC32 `2154911610`，display 15,831 / template 18,122 / protected 1,040。
- Bundle `_local/stage4/prod_v3/bundle`：version `0.3.0`，结果同 5 个角色文件与模块/wrapper/字体哈希；本地 APK `_local/stage4/prod_v3/patched_stage4_v3.apk` 113,067,904 B，SHA-256 `9b06649f05ddd740099ab33e22eefb45b9707c381becf8787509b3f0e29c6cfd`，CLI verify 5 files + v1/v2/v3 签名通过。
- Android 14 模拟器 `emulator-5554` 覆盖安装（`install -r`，10:39:01），UID 仍 10196，外部数据约 1.1G 保留；启动日志 `pack ok: entries=33953 display=15831 template=18122 protected=1040 source_set=1260360269448448028`、4 hooks、`ACTIVE`；日志扫描无 Curl/UNITYTLS/FATAL/SIGSEGV/10017；日志可见“少女碎片”等新译名应用，个人资料页/首页弹窗中文正常。


## Stage 4 v4 全量剧情脚本实装（2026-12-28）

- 剧情脚本：1,543 个 `/common/scenario/**` 加密资源解密后，纳入 1,398 个脚本（排除 `evtest*`、`_999_`）/ 67,706 行 / 56,467 条唯一日文行；143 批（`storyline_001..142` + `storyspeaker_001`）共 56,677 条全部完成、0 errors；597 条警告为 `protected_substring_changed` 559 + `unchanged_jp_source` 38（短假名/共有汉字误报），人工复核良性。工作台与原始脚本只在 `_local/stage4/story_prod/`、`_local/stage4/story/`。
- 第 5 个原生 hook：`XeApp.Game.GameEventScriptCommandList.SetCommandList(XeSys.Net.StringDownloadFile)`，RVA `0x2efbaa0`，prologue `d10343ff a9077bfd a9086ffc a90967fa`，kind 4 / `kHandlerSetCommandList`（kind `0x84` 日志 `apply story: lines=%u speakers=%u bytes=%u`）；直接替换 `StringDownloadFile.mStringData`（`file+0x10`）并调用 `il2cpp_gc_wbarrier_set_field`。`native/kosuzu_patch/core/story_script.{h,cpp}` 按行替换 TALK 说话人/文本块；`adapter set_command_list` 已启用；`KNOWN_HOOKS` 5 项、`REQUIRED_HOOKS` 仍 4 项。clang/Python 交叉校验 1,398 脚本 / 67,706 行 / 22,376 speakers 0 mismatch；host 13 story-script checks。
- 最终载荷 `payload/translations/zh_Hans.json`：90,630 条（display 72,508 / template 18,122；protected 1,040），18,239,251 B，SHA-256 `06bbc17646713ebc67d68bc7883693ce8f48555117f49eeb32ddee70f32df35f`；字形审计 90,630 条 / 1,525,046 去重码点 / 缺字 0。KZTP `_local/stage4/prod_v4/payload/kosuzu_zh_hans.bin` 9,973,866 B，SHA-256 `b6fa5e10d8df6f2182619fc9824ba51d83849c14c4cdf1f5f45c362e14ba5a70`，source_set_id `17615590073396698752`，CRC32 `3687335123`。Bundle v0.4.0（module 225,536 B/`7bc256e8…`，wrapper 15,040 B/`7473eab2…`，adapter 3,543 B/`11d169b6…`，font 21,996,998 B/`681263c5…`）；本地 APK `_local/stage4/prod_v4/patched_stage4_v4.apk` 115,917,639 B，SHA-256 `6be9d6df680ace01ee075c7aafc75234a7809fd3b7ed78608aef4ebf48230fef`，CLI verify + apksigner v1/v2/v3 通过。
- Android 14 模拟器 `emulator-5554`：`install -r` 覆盖安装，UID 10196、数据 3.0G 保留；启动日志 `pack ok: entries=90630 display=72508 template=18122 protected=1040 source_set=17615590073396698752`、`ACTIVE hooks=5`、`apply story: lines=11 speakers=0 bytes=2034`、`apply story: lines=47 speakers=25 bytes=9746`；无 Curl/UNITYTLS/FATAL/SIGSEGV/10017。界面确认标题「版本 2.1.0」、剧情列表/章节/阅读弹窗及主线开场简体中文（「哎呀……？是从哪里迷路进来的呢？」等）。图片内嵌字、服务器动态公告、WebView 仍不在范围。


## Stage 4 v5/v6 去拼音、剧情风格润色与换行整理（2026-12-28）

- **v5 去拼音 ruby**：按用户决定，简体版完全移除拼音注音。`tools/translation-prod/strip_pinyin_ruby.py` 按 schema 移除含拉丁字母的 `<style=pN>…</style>` span（保留唯一一处强调点为 `·`）；共清理 96 文件 / 2,526 字段。Python `build_translation_pack.py`、Rust `kztp.rs`、C++ `text_validator.cpp` 三端校验器同步：允许译文省略整个 style span，但拒绝译文含拼音注音 span；模板语法同样拒绝拼音。v5 产物：KZTP 9,891,314 B / `0e14a60e…`，bundle v0.5.0，APK 115,893,963 B / `f5f45763…`；模拟器实装后网络正常、排版修复获用户确认。
- **v6 剧情风格润色**：143 批 / 56,677 条全部完成并校验 0 errors（594 条良性告警：`protected_substring_changed` 559 + `unchanged_jp_source` 35）；标点规范化 `normalize_style_punctuation.py` 处理 `……。`→`……` 144 处、中文标点后 U+3000 5,023 处（保留字面首尾空白）。最终 90,630 条全包中仍有少量 master 基线非剧情条目的旧标点/直角引号/曲名 `...`，未纳入本次剧情 style pass。
- **气泡与剧本多行块换行规则**：上一行译文以句末标点 `。！？…`（忽略尾随空白/闭引号/TMP 标签）结束时保留换行，否则移除句中硬换行。`tools/translation-prod/reflow_bubble_newlines.py` 只处理 `CharacterVoiceMotionText-1/2.raw`、`CharacterParameter.raw` 来源 display（4,693 条中变更 3,225 条，移除 4,030 处硬换行、保留 3,078 处句末换行，去除 `……。` 246 处）。原生 `native/kosuzu_patch/core/story_script.cpp` 对 TALK/TALK_SD/SET_TALK_POPUP 2–16 行块应用同一规则并改写 count，缺行/嵌入换行/超容量回退逐行；host story-script checks 增至 18。
- **v6 最终产物**：`payload/translations/zh_Hans.json` 90,630 条（display 72,508 / template 18,122；protected 1,040），18,226,075 B，SHA-256 `59338dcc73773a68aa504d3d4002dbd8010caf51e77348000e18dc06f8ae704c`；字形审计 1,498,930 去重码点 / 缺字 0。KZTP `_local/stage4/prod_v6/payload/kosuzu_zh_hans.bin` 9,909,438 B，SHA-256 `bc469644225c06609c2178b24078d1dd82aeb2fe8462b2bb38aa6b5662aa736b`，source_set_id `13650252762148322182`，CRC32 `2881304828`。Native module 242,584 B / `802fbfab71f1207f53f6884f24c77c5373335cd8417d5a6d234fc10fb18cc796`；wrapper 15,040 B / `7473eab2…`；adapter 3,543 B / `11d169b6…`；font 21,996,998 B / `681263c5…`。Bundle v0.6.0；APK `_local/stage4/prod_v6/patched_stage4_v6.apk` 115,926,192 B / `db8e6268a10a9e1552c562ccfd945c49eb3afabfea54a344c34aa17116c09a2e`，CLI verify（v1/v2/v3 true、5 files）与 apksigner v1/v2/v3 通过。
- **Android 14 模拟器**：最终 APK `install -r` 保留 UID 10196 / 3.0G 数据；日志 `pack ok: entries=90630 ... source_set=13650252762148322182`、`ACTIVE hooks=5`、`apply story: lines=11 speakers=0 bytes=2038`、`apply story: lines=47 speakers=25 bytes=9734`，无 Curl/UNITYTLS/FATAL/SIGSEGV/10017。首页气泡庭渡久侘歌由 4 行碎断变为两行（首句 `。` 处保留换行）；主线开场「哎呀……？这是从哪里迷路进来的呢？」「这种地方居然会有猫来。」中文自然、无拼音重叠，后续「复兴起来，可以吗？用你的双手。」等正常。图片内嵌按钮字仍为日文（不在范围）。
- **测试**：host 89 core + 113 music-part + 18 story-script；translation-prod 27；story-prod 16；census 9；stage3 11 + adapter-gen 7；Rust 2；全部通过。

## Stage 4 v7 补漏修订（2026-12-28）

- 依据 master 快照与模拟器文本日志修复 v6 遗漏：6 个被 Yomi 标签遮蔽的项目名补译（ぼんぼり→灯笼、ししおどし→添水、かまど→灶台、こいのぼり→鲤鱼旗、のれん→暖帘、黒球→黑球，并绑定对应模板 label）；运行时默认队伍名 `パーティ1`…`パーティ10` 补译为 `队伍1`…`队伍10`；`幻想回帰 参`（`Shop_ShopName_106`）统一为“幻想回归 叁”。
- 新增 `tools/translation-prod/apply_additions.py`（`kosuzu.translation_additions.v1`）幂等追加译文并校验；`prepare_inventory.py` 修正 `aux_reading` 遮蔽可显示值的分类规则；translation-prod 测试增至 30 项。
- v7 最终载荷：90,660 条（display 72,524 / template 18,136；protected 1,040），18,230,631 B，SHA-256 `ac5d5940e60d58fc691e9e064349cc9cb6d6f2c6c357de55c52e8072d8ef3351`；字形审计 90,660 条 / 1,499,001 去重码点 / 缺字 0。KZTP `_local/stage4/prod_v7/payload/kosuzu_zh_hans.bin` 9,911,444 B，SHA-256 `5488290f86e388b0ce9a72ca29699498f4a27c5d6304015fc8d6c4be823de92d`，`source_set_id` `17345884320347879598`，CRC32 `1539188213`。Bundle v0.7.0（module/wrapper/adapter/font 同 v6）；APK `_local/stage4/prod_v7/patched_stage4_v7.apk` 115,926,708 B，SHA-256 `c19810aac931f721c2269c7152caacfb1525beb2c01c4ee110f1e88ac298bdee`，CLI verify v1/v2/v3 true、5 files。Android 14 模拟器覆盖安装保留 UID 10196 / 约 3.0G 数据，5 hooks ACTIVE，实机确认“队伍1”“幻想回归 叁/贰”与联网正常。

## Stage 4 v8 术语与图片烘焙图标本地化（2026-12-28）

- 用户决定取消跨平台 GUI、只保留跨平台 CLI；计划/README/CLAUDE/Stage 3 报告已同步，仅 Stage 5 跨平台 CLI 发布验证保留。
- “俱乐部”→“同好圈”全局替换：规则 `club_to_tonghaoquan` 仅替换源文含 `クラブ` 的条目（display+template），90,660 条中变更 368 条 / 428 处；保留源为 `秘封倶楽部` 的规范专有名词“秘封俱乐部”12 条（6 组 display+template）。规则追加到 `payload/translations/term_replacements_zh_Hans.json`。
- 图片烘焙文字调查：首页顶部 3 标签、编辑栏 7 标签、底部 6 圆钮不走 TMP/MessageMap（日志无这些字符串），也不由 prefab TMP 文本渲染；文字烘焙在 Texture2D 中，uGUI 实际渲染 SpriteAtlas 打包图：`c_ui/img.xab` 的 `sactx-0-2048x2048-ETC2-pack_c_ui-bcd7d845`（2048×2048，38 sprites 目标等）与 `hako/img.xab` 的 `sactx-1-1024x1024-ETC2-pack_hako-44a8d0bb`（1024×1024）。按 Sprite 的 `m_RenderDataKey` → SpriteAtlas `m_RenderDataMap` 的 `atlasRectOffset` 定位图集矩形；只改动覆盖的 ETC2 16 字节块，其余字节保留。
- 工具 `tools/ui-localization/localize_ui_images.py`：Noto Sans CJK SC Regular 按原字色/视觉字高/描边/中心重绘 17 个图标（`btn_c_ui_hako_1..4`、`btn_c_ui_home_br_1..6`、`btn_hako_obj_1..6,8`）；其中 `ガチャ`→梦见签；输出 `layout_c_ui_img.xab`（2,085,923 B / `6fec6d99…`）、`layout_hako_img.xab`（2,791,829 B / `eca3332a…`）。
- 运行时通过第 6 个原生 hook `AssetBundleProvider.IsEmbeddedBundle`（kind 5，RVA `0x292a504`，adapter_gen 已收录）仅对两个布局图片 bundle 返回 true，使原版 `LoadRequest` 从 APK 内嵌资源加载；新增 `platform::asset_exists` 检测。Rust bundle 扩展可选角色 `ui_c_ui_img` / `ui_hako_img`（bundle 内 `ui/layout/...`，APK `assets/layout/...`，ZIP STORED），CLI `bundle create --ui-c-ui-image --ui-hako-image`；不修改原版联网/下载/校验路径。
- v8.1 最终产物：`payload/translations/zh_Hans.json` 90,660 条（display 72,524 / template 18,136；protected 1,040），18,230,631 B，SHA-256 `67ac61f1fb99a8b7d3ab2266e8eb560a1b5cbac0f5a37b100dd085765a6f1f09`；字形审计 1,499,001 去重码点 / 缺字 0。KZTP 9,911,444 B / `0aece5efbf0099465da569e90df93b9bfef65b070df33235f3204ad20a568fa2`（source_set `13985206876550151488`，CRC32 `466499326`）。原生模块 251,864 B / `dbe4729b88b2d17dcc7079d00164a6617c6dbe87d32aa52592cf6dfd3150eaf8`；adapter 6 hooks（3,994 B，`b0ad8614…`）；bundle v0.8.1（7 文件）；APK `_local/stage4/prod_v8/patched_stage4_v8.apk` 118,732,531 B / `6bd1330766d366efbe098c9bb27b4a31b1a71fef2a821392550fe95ae76c8884`；CLI verify v1/v2/v3 true、7 files；apksigner 通过。
- 模拟器 `emulator-5554` 覆盖安装保留 UID 10196 / 约 3.0G 数据；日志 `pack ok entries=90660 ... source_set=13985206876550151488`、`ui overrides: c_ui=present hako=present`、`ACTIVE ... hooks=6`、`ui override embedded: layout/c_ui/img.xab` / `layout/hako/img.xab`；实机截图确认顶部“编辑/同好圈/剧情”、底部“商店/梦见签/角色/外出/箱庭/弹幕神乐”、编辑栏 7 个中文标签。无 Curl/UNITYTLS/FATAL/SIGSEGV/10017。
- 测试：host 89 core + 113 music-part + 18 story-script；translation-prod 30；story-prod 16；census 9；stage3 12 + adapter-gen 7；Rust 2；全部通过。

## Stage 4 v9 术语修订、按钮字号与剧情入口横幅（2026-12-28）

- 全局术语（display+template）：`景点`→`地标`（186 条 / 198 处）、`箱庭`→`幻想箱庭`（72 条 / 80 处）；剧情选择 `はい` 的 display 条目由“是”→“好”（仅 display，`btn_yes` 模板保持“是”）；共变更 245 条（display 118 / template 127）。
- UI 图标：`btn_c_ui_home_br_1` 弹幕神乐 ink 19→21；`btn_c_ui_home_br_2` 改为“幻想箱庭”并采用与弹幕神乐相同的字号/字色/描边/中心（cx 96、cy 150、ink 21、stroke 2）。工具 `tools/ui-localization/localize_ui_images.py` 新增 `--m-ep-img` 与 `BANNER_SPECS`：`btn_m_ep_top_1..4`（SpriteAtlas `pack_m_ep`）保留原主/副标题，在主标题上方新增同副标题字号/颜色、左对齐中文行 主线故事/地标剧情/角色剧情/活动剧情；支持 `atlasRectOffset.x=-1` 的贴图仅回写落在图集内的变化像素。
- 运行时：第 6 个 hook `IsEmbeddedBundle` 增加 `layout/m_ep/img.xab` 内嵌覆盖（仍为 6 个 hook）；启动日志 `ui overrides: c_ui=present hako=present m_ep=present`。Rust bundle 新增可选角色 `ui_m_ep_img`（`ui/layout/m_ep/img.xab` → `assets/layout/m_ep/img.xab`，ZIP STORED），总角色 8；CLI 新增 `--ui-m-ep-image`。
- v9 最终产物：`payload/translations/zh_Hans.json` 90,660 条（display 72,524 / template 18,136；protected 1,040），18,231,111 B，SHA-256 `230bd6658ec6ef9c3b3cde3bd446d5aca229092a3146e2a9f916784032991aa2`；字形审计 1,499,161 去重码点 / 缺字 0。KZTP 9,911,764 B / `d341b53d620370f4a1942b79400859c4217779dace979db616b3f03fb2c38e35`（source_set `16834690783564021723`，CRC32 `1314940257`）。原生模块 252,696 B / `99ae6b977b8148220a7ba4498b5251025aa88050c4e116ed6a7b0934c01d6824`；adapter 6 hooks（3,994 B，`b0ad8614…`）；UI bundle 输出：c_ui 2,086,035 B `dd926ab7…`、hako 2,791,829 B `eca3332a…`、m_ep 1,394,929 B `5a5addad…`；bundle v0.9.0（8 文件）；APK `_local/stage4/prod_v9/patched_stage4_v9.apk` 120,128,354 B / `f98a6eb82d5b8f49188a0ba0212dc9d4432ec93c1c9dd2536da6b2cda932a036`；CLI verify v1/v2/v3 true、8 files；apksigner 通过。
- 模拟器 `emulator-5554` 覆盖安装保留 UID 10196 / 约 3.0G 数据；日志 `pack ok entries=90660 ... source_set=16834690783564021723`、`ui overrides: c_ui=present hako=present m_ep=present`、`ACTIVE ... hooks=6`、`ui override embedded: layout/{c_ui,hako,m_ep}/img.xab`；实机截图确认底部“幻想箱庭”与“弹幕神乐”同字号居中、“弹幕神乐”字号增大、编辑栏 7 图标正常、4 张剧情横幅原主/副标题保留且上方新增“主线故事/地标剧情/角色剧情/活动剧情”。无 Curl/UNITYTLS/FATAL/SIGSEGV/10017。

## Stage 4 v10 主数据标点清理（2026-12-28）

- 工具 `tools/translation-prod/cleanup_master_punctuation.py` 对非保护文本清理：`…+。`→`……`、`「」/『』`→`“”/‘’`、中文标点后 `U+3000` 去除；保护专名（1,040）、TMP 标签、`{...}` 占位符与字面首尾空白保持不变。v9→v10 变更 1,879 条（省略号句号 31、引号 3,516、标点后空格 430；保护片段保留 64 处）；剧情 56,677 条沿用 v6 相同规则。
- 最终 payload `payload/translations/zh_Hans.json`：90,660 条（display 72,524 / template 18,136），18,229,737 B，SHA-256 `b430bc953bba0fc46c8485065da733ac5b23de5e8ac25a6ba1e83404b6567056`；字形审计 1,498,703 去重码点 / 缺字 0。KZTP 9,910,848 B / `03308cd108f1ff4c4fd60b18e9758fb55e6cd85364d16d83509556f613b4c6ce`，`source_set_id` `2951952190501079516`，CRC32 `2898047230`。
- 原生模块仅移除 GCC `-Wunused-but-set-variable` 触发的多行合并临时变量（`line_starts`/`line_lens`），行为不变：252,648 B / `90931ac180a3d7768ab5404280b5b895bd1794f69c2b7a4742b8cb21f2f3168e`。bundle v0.10.0（8 文件，manifest 2,384 B `f553a966…`）；APK `_local/stage4/prod_v10/patched_stage4_v10.apk` 120,128,944 B / `766f5a912d046184c89006a17ff149ddd2c9a767497052e32bb1b137f9a5cae8`，CLI/apksigner v1/v2/v3 通过。
- 模拟器 `emulator-5554` 覆盖安装保留 UID 10196 / 3.0G，日志 `pack ok entries=90660 ... source_set=2951952190501079516`、`ui overrides: c_ui=present hako=present m_ep=present`、`hooks=6`，无网络/崩溃错误；随后按用户电池要求关闭模拟器，物理真机未操作。
- 跨平台 CLI 0.10.0 发布与 CI 见 `docs/STAGE5_REPORT.md`。

## Stage 4 v11：Clear 语义、地标气泡与活动页图标（2026-12-29）

- 语义与新增文本：`replace_terms.py` 新增 `label_exact`（仅 template 层按精确 label 过滤）；v11 修订 3 条模板（`PresetMenuPanel01`、`PresetClearDialogTitle`、`Cacheclear_button` →“清除”，保留 `ClearMusicNum` 与 display `クリア` 的“通关”），追加 3 条 display 下载变体（`ダウンロード中.`/`..`/`...`→`下载中.`/`..`/`...`）。地标角色气泡从 `sd_episode_*.dat`（33）与 `sd_random_episode_*.dat`（90）解密提取 9,764 出现 / 9,736 唯一（待译 9,712，24 已存在），25 批完成（400×24 + 末批 112），结果位于 `_local/stage4/spot_prod/results/spot_001..025.json`，严格换行规则（仅句末 `。！？…` 或其后闭引号可换行）全 0 errors；合并后总 **100,375 条**（display 82,239 / template 18,136；protected 1,040）。
- 最终 payload：20,355,844 B，SHA-256 `abc36fb55ff676d0c026cced20626b77c53e34b8bea2b8007c2ca6fba471292a`；字形审计 100,375 / 1,666,843 去重码点 / 缺字 0；术语审计 error 0，warning 1（`narrative_heroine`，已复核）。KZTP `_local/stage4/prod_v11/payload/kosuzu_zh_hans.bin`：11,003,370 B，SHA-256 `abb42661595e3ba372ace6a674cdc2e17c459f9e05b3b3642fc19f617515e1f5`，source_set_id `16217986433265707005`，CRC32 `3340669850`（条目上限由 100,000 提高到 500,000，Python/C++/Rust/文档同步）。
- 烘焙图标：`tools/ui-localization/localize_ui_images.py` 新增 `--m-event-img`、`EVENT_ICON_SPECS`（`btn_m_event_sub_2..5`=奖励/排行榜/说明/详情，100×100，ink17 cy76 cx50 max_w74，字色 (102,85,68) stroke1）与 `MEDLEY_BUTTON`（`btn_c_ui_home_br_8`=单行“神乐连奏”，ink21 stroke2 字色 (85,68,51) 中心 (96,150)，与 br_1“弹幕神乐”一致；清理范围 rows 120–165 / x 58–136，`smooth_iters=120`）。一次运行重写 26 个 Texture2D（c_ui 11 / hako 7 / m_ep 4 / m_event 4），输出 `_local/stage4/prod_v11/ui_built/`：c_ui 2,086,142 B `ba7095950a5a30f2aa3ef85819e5eff243faa35d9ccc6e018c68247fd77b43da`、hako 2,791,829 B `eca3332a4acd833d395279ef33d178871c76f757d2afdecfe7d259afd9828cde`、m_ep 1,394,929 B `5a5addad455ca897b340d605fc178128431e9b465ffc737862fe87c7ac33046b`、m_event 1,331,701 B `f74f03c1f3f5633650e862ff6e740eca7daf4611ce12121579ddce04e91802c5`。
- 运行时：`IsEmbeddedBundle` hook 新增第 4 个内嵌覆盖 `layout/m_event/img.xab`（hook 仍 6 个），日志 `ui overrides: c_ui=... hako=... m_ep=... m_event=...`；模块 253,488 B / `0a1e76a6a49b35c21ce32a60eb2228fc31f1fdd9facd577867e177731495d8c7`。Rust bundle 新增可选第 9 角色 `ui_m_event_img`（`ui/layout/m_event/img.xab` → `assets/layout/m_event/img.xab`，ZIP STORED），CLI `--ui-m-event-image`，版本 **0.12.0**。
- v11 产物：bundle `_local/stage4/prod_v11/bundle` v0.12.0（9 文件，adapter `b0ad8614…`、module `0a1e76a6…`、wrapper `7473eab2…`、translation `abb42661…`、font `681263c5…`、c_ui `ba709595…`、hako `eca3332a…`、m_ep `5a5addad…`、m_event `f74f03c1…`）；APK `_local/stage4/prod_v11/patched_stage4_v11.apk` 122,032,458 B / `d7da346a973dc91e028061380986aa1ce84af50803ee4fce01cd39cd89f8056d`，CLI verify valid、9 文件、v1/v2/v3 true，apksigner 通过（证书 `078b07a2…`）。**未在模拟器或真机实测**（模拟器按电池要求关闭，真机未授权），待用户真机验收。
- 测试：translation-prod 37；Rust workspace 3；host 89 core + 113 music-part + 18 story-script；stage3 12 + adapter-gen 7；story-prod 16；census 9；release 9。

## Stage 4 v12：偏好设置、活动名统一、角色详情与圆钮比例（2026-12-29）

- 文本：`replace_terms.py` 使用 `source_exact` 限定两条修订——`こだわり`“讲究”→“偏好设置”（display `e9dfd0ae…` + 模板 `Expedition_Setting_Button`）；`白き刃とジューンブライド・ゲーム、決戦！`→“纯白之刃与六月新娘游戏，决战！”（display `cccc1e20…` + 模板 `ExpeditionMission_Name_20003204`）；`apply_additions.py` 追加 display 字面量 `キャラ詳細`→角色详情（源哈希 `33b08c63…`）。规则追加至 `payload/translations/term_replacements_zh_Hans.json`（16 条）。
- 最终 payload：**100,376 条**（display 82,240 / template 18,136；protected 1,040），20,356,046 B，SHA-256 `65a9a90584140227616e627da0bae5f84c195c306cf79957833b9e3b4489e502`；字形审计 100,376 / 1,666,855 去重码点 / 缺字 0；术语审计 error 0、warning 1（已复核）。KZTP `_local/stage4/prod_v12/payload/kosuzu_zh_hans.bin`：11,003,436 B，SHA-256 `caf698f8bac63c1b4512ddde98f9dca94f04494f9d764f4ff8e9046e5496c355`，`source_set_id` `2840863476821790798`，CRC32 `3637052699`。
- UI 贴图：`tools/ui-localization/localize_ui_images.py` 将 `MEDLEY_BUTTON` 泛化为 `LARGE_BUTTONS`（`br_7` 外出、`br_8` 神乐连奏），按主界面 `btn_c_ui_home_br_1`（环径 183、ink 21、中心 (96,150)）等比缩放：`br_7`（环径约 168）与 `br_8`（约 170）均 **ink 19、中心 (91,143)**、stroke 2、字色 (85,68,51)、max_w 150；`EVENT_ICON_SPECS` 新增 `btn_m_event_sub_1` 角色详情（ink 17、中心 (50,76)、max_w 74、字色 (102,85,68)、stroke 1）。一次运行改写 28 个 Texture2D（c_ui 12 / hako 7 / m_ep 4 / m_event 5），输出 `_local/stage4/prod_v12/ui_built/`：c_ui 2,086,131 B `e5801059ae6b7f018071e06469f304410f52f1d5985c2303f841fd399206738f`、hako 2,791,829 B `eca3332a…`、m_ep 1,394,929 B `5a5addad…`、m_event 1,331,603 B `747b9210604efd27f58c113956db1ba02ad3f87fee772aeba3ed5bf9a94360bf`。
- 产物：版本 **0.13.0**；bundle `_local/stage4/prod_v12/bundle` v0.13.0（9 文件；adapter `b0ad8614…`、module `0a1e76a6…`、wrapper `7473eab2…`、translation `caf698f8…`、font `681263c5…`、c_ui `e5801059…`、hako `eca3332a…`、m_ep `5a5addad…`、m_event `747b9210…`）；APK `_local/stage4/prod_v12/patched_stage4_v12.apk` 122,032,370 B / `1c682798d72ce4b0e1ab1fabdf00dc637fb9218870f6def49893629595a02c68`，CLI verify valid、9 文件、v1/v2/v3 true、app_label `东方弹幕神乐 Reborn`，apksigner 通过（证书 `078b07a2…`）。**未在模拟器或真机实测**，待用户真机验收。
- 测试：Rust workspace 3；translation-prod 37；story-prod 16；census 9；release 9；stage3 12；adapter-gen 7；host 89 core + 113 music-part + 18 story-script。

## Stage 4 v13：可选非默认高帧率模式（2026-12-29）

- 需求与决策：用户 m19535 调查“菜单 30 fps / 游戏内 60 fps”与渲染帧率解耦；全可执行节调用扫描确认游戏业务代码不按 `frameCount` 推进节奏（节奏由音频播放位置与 `Time.deltaTime` 驱动，`Time.fixedDeltaTime` 固定 0.02 s），`QualitySettings.vSyncCount` 在当前画质档为 0，帧率上限主要由 `Application.targetFrameRate` 决定；用户 m19704 决定“先采用简单映射，开始实现，最后由我来真机验证，通过后再发布”。
- 原生策略：新增 `native/kosuzu_patch/core/frame_rate_policy.h`（`kDefaultMenuTargetFrameRate=30`、`kHighMenuTargetFrameRate=60`、`kDefaultGameTargetFrameRate=60`、`kHighGameTargetFrameRate=120`，`map_target_frame_rate(requested, enabled)`：仅在启用时 30→60、60→120，其余值原样返回）。该模式为**可选非默认**：默认补丁不安装高帧率 hook。
- 适配器第 7 hook：`set_target_frame_rate`（kind 6，RVA `0x33e86f0`，prologue `d100c3ff a9017bfd a9024ff4 910043fd`，`UnityEngine.CoreModule` / `UnityEngine.Application.set_targetFrameRate(System.Int32)`；前 4 字无 PC 相对指令，trampoline 回放后跳转 `target+16 = 0x33e8700`）；`tools/adapter-gen/adapter_gen.py` 的 `KNOWN_HOOKS` 与 `crates/patch-core/src/adapter.rs` 的 `KNOWN_HOOKS` 同步加入（`REQUIRED_HOOKS` 仍为 4）。
- `native/kosuzu_patch/platform/android/patch_runtime.cpp`：`kHandlerSetTargetFrameRate = 6`、`kp_tramp/ret_set_target_frame_rate`、handler `kosuzu_hook_set_target_frame_rate(int)`；loader 检测 APK 资源 `assets/kosuzu_feature_high_fps` 存在后才校验该 hook 入口并安装（否则跳过，默认仍 `hooks=6`；启用后 `hooks=7`），日志 `optional features: high_fps=enabled|disabled`，首次实际映射时 INFO 去重日志 `apply high-fps: targetFrameRate 30 -> 60` / `60 -> 120`；shutdown 清标志。映射值传给原 setter，`get_targetFrameRate` 与 4 处 UI 的 `1.0f/targetFrameRate` 增量逻辑读取到同一值，不改变动画速度。
- 重新生成 native 配置（7 hooks）并构建 `_local/stage2/build_native/libkosuzu_patch.so`：**255,208 B**，SHA-256 `2bb43f7bda9905c4e72990f4c056899e1a01b7487a42ec1661af22660e2d90fc`；反汇编确认 `kp_tramp_set_target_frame_rate` 回放 4 条 prologue 后经 `kp_ret_set_target_frame_rate` 跳回原函数。
- Rust/CLI：`crates/patch-core/src/patcher.rs` 新增 `FEATURE_HIGH_FPS="high-fps"`、`normalize_features`（未知功能报 `invalid_input`、去重并规范化）、标记资源 `assets/kosuzu_feature_high_fps`（27 B，内容 `kosuzu.feature.high_fps.v1\n`），`patch_apk_bytes(..., features)` 仅在高帧率启用时写入标记；`VerifyReport.features` 强制校验标记内容；`crates/patcher-app/src/main.rs` 新增可重复 `--feature <FEATURE>`，patch/verify 的 JSON 与人类输出均报告 `features` / “可选功能：高帧率模式（high-fps）”或“无”。版本号升至 **0.14.0**（`Cargo.toml`、`Cargo.lock`、`.github/workflows/cli-cross-platform.yml`）。
- 测试：Rust workspace **4** 项（含 `optional_features_are_validated_and_canonicalized`）；host **100** core（含 `test_frame_rate_policy` 11 项断言）+ 113 music-part + 18 story-script；Stage 3 **13** 项（新增 `test_optional_high_fps_feature`：默认无标记/features=[]，`--feature high-fps` 嵌入 27 B 标记且 verify 返回 `["high-fps"]`、重复参数去重、未知功能 `turbo` 报 `invalid_input` 且不生成输出、人类输出显示可选功能）；adapter-gen **7** 项；其余未改动的测试保持通过。
- 构建产物（payload/KZTP/UI 沿用 v12，无译文改动）：bundle `_local/stage4/prod_v13/bundle` **v0.14.0**（id `dankagu-zh-hans-2092`，9 文件）：adapter **4,446 B** `e695cbb46f789eafd5c4f0538328bb8918e06f0b51a32a36dffeef0e1fc2fd76`（7 hooks）、module **255,208 B** `2bb43f7bda9905c4e72990f4c056899e1a01b7487a42ec1661af22660e2d90fc`、wrapper 15,040 B `7473eab2b2263d964393baaabffbc40d8914cf35ad70fb24a5646d26df80c19a`、translation 11,003,436 B `caf698f8bac63c1b4512ddde98f9dca94f04494f9d764f4ff8e9046e5496c355`、font 21,996,998 B `681263c5b57ff0e5a6d21c1fd159027d99e72be19601b0f69de0e0579be9ad50`、c_ui 2,086,131 B `e5801059ae6b7f018071e06469f304410f52f1d5985c2303f841fd399206738f`、hako 2,791,829 B `eca3332a4acd833d395279ef33d178871c76f757d2afdecfe7d259afd9828cde`、m_ep 1,394,929 B `5a5addad455ca897b340d605fc178128431e9b465ffc737862fe87c7ac33046b`、m_event 1,331,603 B `747b9210604efd27f58c113956db1ba02ad3f87fee772aeba3ed5bf9a94360bf`；`bundle verify` valid，file_count 9，entry 100376。
- 高帧率 APK：`target/release/kosuzu-reborn-patch patch <原版APK> --bundle _local/stage4/prod_v13/bundle --key _local/stage3/stage3_real_key.json --feature high-fps --output _local/stage4/prod_v13/patched_stage4_v13_highfps.apk` → **122,033,424 B**，SHA-256 `e6020cbc432e385a2e711d61adf62c3633f8f352845af1e5ddce249257f62128`；CLI verify valid=true、files_verified=9、features `["high-fps"]`、app_label `东方弹幕神乐 Reborn`、v1/v2/v3 true；`apksigner` v1/v2/v3 通过（证书 SHA-256 `078b07a26595817eb0b9a196167377d6a169636b5275a3f3c8dacbf992282857`）；APK 内确认存在 `assets/kosuzu_feature_high_fps`（27 B）、`assets/kosuzu_adapter.json`、`assets/kosuzu_zh_hans.bin`、`lib/arm64-v8a/libkosuzu_patch.so`。
- **未运行模拟器或真机**（遵守用户电池要求与真机需授权；用户将亲自真机验证高帧率 APK，通过后再发布）。

## Stage 4 v14：对话段末句号省略（2026-12-29）

- 用户需求：剧情与气泡对话的一段话结尾若为 `。` 则只省略最后一个（段内句号保留）；若结尾是 `！`、`？`、`…`、闭引号/括号等其他标点则保持不动；由脚本/运行时处理。
- Python 工具 `tools/translation-prod/trim_dialogue_period.py`（报告 schema `kosuzu.dialogue_period_trim_report.v1`）：选取 `_local/stage4/prod_v2/inventory.json` 中 `raw:CharacterVoiceMotionText-1.raw` / `-2.raw` / `raw:CharacterParameter.raw` 与 `_local/stage4/spot_prod/inventory.json` 全部地标气泡，仅对 `layer=="display"` 的选中条目，在跳过尾部空格/制表/U+3000 和 TMP `<...>` 标签但不跳过闭引号/括号后，若末字符为 `。` 则删除该单字符并保留其余后缀；受保护词末尾 `。` 跳过。运行结果：selected 14,429（bubble 4,693 + spot 9,736），changed 6,844（bubble 2,911 + spot 3,933），无 skipped protected；payload 20,335,514 B SHA-256 `d4ec6e65d90fd40eead406572cfcc14cd188a9d5ca32a61ab14ec86ac3522b3f`（100,376 条，display 82,240 / template 18,136 / protected 1,040）。
- 原生运行时 `native/kosuzu_patch/core/story_script.cpp`：新增 `find_trailing_full_stop` / `append_dialogue_line` / `is_last_marker_text_line`；每个文本块最后一行译文（合并块末尾、`kCount` 末行、`kMarker` 最后一个译文行）省略末尾可见 `。`；同一 display 条目在段中仍保留句中句号。模板层不改。`tests/host/test_story_script.cpp` 扩充到 19 项。
- 产物：模块 `_local/stage2/build_native/libkosuzu_patch.so` 258,896 B `772d879ad6f22658602f28e7733873601961948fa3785c5988d6bd9db246d57d`；KZTP `_local/stage4/prod_v14/payload/kosuzu_zh_hans.bin` 10,989,748 B `fdd62b5331857e81011b8d2ad3e7517e7d8a31c067bc81e898a164dfd61e61d3`，source_set_id `693236827069934507`，CRC32 `2030143298`；本地开发 bundle `_local/stage4/prod_v14/bundle` 版本 `0.15.0-dev`（9 文件，manifest `9909b64c…`），APK `_local/stage4/prod_v14/patched_stage4_v14.apk` 122,034,559 B `8d9aff9c565866e15250ff60bc157aeadec14dd5b51d90da8d17199668baf1d1`（含 `--feature high-fps`，verify valid、9 文件、v1/v2/v3 true、app_label 东方弹幕神乐 Reborn；apksigner 通过）。仓库版本号保持 0.14.0，未建 Release；未运行模拟器或真机，待用户真机验收。
- 测试：Rust workspace 4；host 100 core + 113 music-part + 19 story-script；translation-prod 40；story-prod 16；census 9；stage3 13；adapter-gen 7；release 9；字形审计 1,660,011 去重码点 / 缺字 0；术语审计 error 0 / warning 1（已知人工复核保留 `narrative_heroine`）。

## Stage 4 v15：剧情“肥皂泡”→“泡泡”（2026-12-29）

- 用户反馈“肥皂泡”译法生硬，按确认改为更口语自然的“泡泡”。原文 `シャボン玉`，仅出现在剧情脚本 13 条 display 译文中；用 `_local/stage4/prod_v15/rules.json`（`replace "肥皂泡"→"泡泡"`, `source_contains:["シャボン玉"]`, `layers:["display"]`）跑 `tools/translation-prod/replace_terms.py`，entries_changed 13 / occurrences 13，模板层不动；未写入 `term_replacements_zh_Hans.json`（局部剧情用词修订）。逐条核对仅 1 处替换、元数据/顺序不变、残留 `肥皂泡` 0。
- `payload/translations/zh_Hans.json`：100,376 条（display 82,240 / template 18,136 / protected 1,040），20,335,475 B，SHA-256 `7108161211ba7a45c3cb8127fa5199eaabae8b9fa31f06eaf3a8c1d2c17c51df`；字形审计 1,659,998 去重码点 / 缺字 0；术语审计 error 0 / warning 1（`narrative_heroine` 已复核保留）。
- 构建：KZTP `_local/stage4/prod_v15/payload/kosuzu_zh_hans.bin` 10,989,722 B `e46e98967320733b750ad0a4f2e4be913e4c3948154bda6981b28811a5121b3a`，source_set_id `11303635888373522011`，CRC32 `825399441`；module/adapter/UI 贴图沿用 v14/v12。本地开发 bundle `_local/stage4/prod_v15/bundle` `0.15.0-dev.2`（9 文件，manifest `316df367…`），APK `_local/stage4/prod_v15/patched_stage4_v15.apk` 122,034,426 B `ebac5ce26079dd721cd921858f196d9f70a4ccdf50fc97077b2e3f2b039c4d5a`（含 `--feature high-fps`，verify valid、9 文件、v1/v2/v3 true、app_label 东方弹幕神乐 Reborn；apksigner 通过）。仓库发布版本号保持 0.14.0，未建 Release；未运行模拟器或真机，待用户验收。

## Stage 4 v16：术语统一、Shot 属性修正与 m_cloud UI 覆盖（2026-12-29）

- 术语：6 条局部规则（`_local/stage4/prod_v16/rules.json`）由 `replace_terms.py` 应用，改动 405 条（display 45 / template 360）：マイスペース→个人空间（319 条）；`ユメのしずく` 的梦之水滴/梦之滴/梦之露→梦之露水（64 条，统一后 65 条/68 处）；ナカヨシ 系统概念好友→友谊（20 条；真实玩家 `フレンド` 与叙述性“好友”保留）；`ショット`/`Shot_LB` 镜头→射击（2 条；相机语境保留）。payload `payload/translations/zh_Hans.json` 100,376 条（display 82,240 / template 18,136；protected 1,040），20,335,502 B `e83a10a15296b0a5830b2cf4540474eae662be45980195030d39bf2a7184f5a1`；字形审计 1,660,007 去重码点 / 缺字 0；术语审计 error 0 / warning 1（`narrative_heroine` 已复核保留）。
- UI：`layout_m_cloud_img.xab` 的 `btn_m_cloud_br`（キャラ選択→选择角色，120×120，SpriteAtlas `sactx-0-512x512-ETC2-pack_m_cloud-08292b2e`）由 `tools/ui-localization/localize_ui_images.py --m-cloud-img` 重绘，输出 50,631 B `1dfafac2e05155de7fe5393d5e4f7b622a68a84568368a7fa921e30f7871cce1`；本次 29 textures_changed；c_ui `e5801059…`、hako `eca3332a…`、m_ep `5a5addad…`、m_event `747b9210…` 沿用 v12。
- Native 第 5 个 UI 覆盖 `layout/m_cloud/img.xab`（`g_ui_m_cloud_override`/`g_ui_logged_m_cloud`，`AssetBundleProvider.IsEmbeddedBundle` 第 7 hook 不变，日志 `ui overrides: c_ui=… hako=… m_ep=… m_event=… m_cloud=…`）；模块 `_local/stage2/build_native/libkosuzu_patch.so` 259,736 B `dbaff4322e9cc34e132cbb3c482f65b2937d210dc07169cdceb224462026b2d1`。Rust bundle 可选角色 `ui_m_cloud_img`（`UiMCloudImg`，第 10 个角色）、CLI `--ui-m-cloud-image`；ZIP_STORED。Stage3 测试更新为 5 个 UI fixture / 10 文件。
- 构建：KZTP `_local/stage4/prod_v16/payload/kosuzu_zh_hans.bin` 10,989,740 B `1e564366d280fe2a2da17203d6febd3ab2ad75e6cd22abd0008f0fb5c36763a2`，source_set_id `12256390534543235218`，CRC32 `1386033010`。本地开发 bundle `_local/stage4/prod_v16/bundle` `0.16.0-dev`（10 文件，manifest `db2f8cd4…`），APK `_local/stage4/prod_v16/patched_stage4_v16.apk` 122,085,604 B `b7e01bf46c9aadc127fdce4a7a806095855284f15deb28028d92e67eb8c1a5f2`（含 `--feature high-fps`，verify valid、10 文件、v1/v2/v3 true、app_label 东方弹幕神乐 Reborn；apksigner 通过）。仓库发布版本号保持 0.14.0，未建 Release；未运行模拟器或真机，待用户验收。
- 测试：Rust workspace 4；host 100 core + 113 music-part + 19 story-script；translation-prod 40；story-prod 16；census 9；stage3 13；adapter-gen 7；release 9。

## Stage 4 v17：加成值统一与 v0.15.0 发布（2026-12-29）

- 术语：`_local/stage4/prod_v17/rules.json` 2 条规则（`source_contains:["補正値"]`，display+template）：补正值→加成值（58 条/74 处）、修正值→加成值（12 条/14 处）；合计 70 条改动（display 33 / template 37）、88 处；统一后“加成值”76 条/94 处，残留“补正值”“修正值”0；“高度补正计算”2 条（不含完整词形）保持。其余候选未改。payload `payload/translations/zh_Hans.json` 100,376 条（display 82,240 / template 18,136；protected 1,040），20,335,502 B `2fb7dbc455b4cb9b1a56f37f5478a62528657dda956458ffab1f4195f1af3e05`；字形审计 1,660,007 去重码点 / 缺字 0；术语审计 error 0 / warning 1（`narrative_heroine` 已复核保留）。
- 发布：版本号 **0.15.0**（`Cargo.toml`/`Cargo.lock`/workflow `RELEASE_VERSION` 同步）；KZTP `_local/stage4/prod_v17/payload/kosuzu_zh_hans.bin` 10,989,740 B `d2f10f8a540ec20fb506aa64c4be6a7d2de1f3d7596eea01beb6fbb86efff524`，source_set_id `14596272165884831640`，CRC32 `4050036304`；module `dbaff432…`（259,736 B，5 个 UI 覆盖）、adapter `e695cbb4…`、wrapper `7473eab2…`、font `681263c5…`、UI 贴图沿用 v16（c_ui `e5801059…`、hako `eca3332a…`、m_ep `5a5addad…`、m_event `747b9210…`、m_cloud `1dfafac2…`）。release bundle `_local/stage4/prod_v17/bundle` `0.15.0`（10 文件，manifest `9cb28b62…`），APK `_local/stage4/prod_v17/patched_stage4_v17.apk` 122,085,546 B `8ffcb82ab7fccd3bbfd7d1827c1f2c6d0b0c421f08867b9e3318ba3036ea8a3b`（含 `--feature high-fps`，verify valid、10 文件、v1/v2/v3 true、app_label 东方弹幕神乐 Reborn；apksigner 通过）。已按用户授权覆盖安装到 Android 17 真机（未卸载/清数据/操作界面），待验收。
- 发布资产与 CI：GitHub Release v0.15.0（tag `v0.15.0` → `f018a9b`）已发布，https://github.com/sorahane0227/KosuzuRebornPatch/releases/tag/v0.15.0 ；CI run `52464779288` 四 job 成功；`_local/stage4/prod_v17/dist/`：linux `KosuzuRebornPatch-0.15.0-linux-x64.tar.gz` 785,220 B `223fc15b…`、macOS zip 1,342,303 B `76c21c30…`、Windows zip 683,068 B `c7a74222…`、`patch-bundle-0.15.0.zip` 33,879,094 B `4116464e…`、`SHA256SUMS` 416 B `2db41d40…`；归档均含 `LICENSE`、无 APK，合规审计仓库 131 文件 0 问题、4 归档 0 问题。
- 测试：Rust workspace 4；host 100 core + 113 music-part + 19 story-script；translation-prod 40；story-prod 16；census 9；stage3 13；adapter-gen 7；release 9。

## Stage 4 v18：两套下载 TMP 字体替换为上图东观体（2026-12-29，本地开发）

- 需求：游戏仍使用日文字体的两处运行时下载 bundle `font/matissevpro.xab`（`FOT-MatisseVPro-DB SDF`）与 `font/tsukuminpr6nb.xab`（`FOT-TsukuMinPr6N-B SDF`）替换为用户提供的 `上图东观体-粗体.ttf`（`STDongGuanTi`，SHA-256 `868ce8d7…`，11,530,160 B）。
- 缺字回退：东观体 9,981 glyphs 缺 159 个 payload 使用码点（假名、部分符号、日文汉字专名）及范围内符号/假名；`tools/font-baker/bake_localized_font_xab.py` 从 OFL Noto Sans CJK SC OTF（`2c76254f…`）以 Cu2Qu 转曲并入缺失码点，共 448 个 fallback glyphs；合并 TTF 11,449,976 B `ada0d43f4b42ef1096ecf494b1d584d09740adb21f11424b1654ecf86ad7ab1b`；字形审计 100,376 条 / 1,660,007 码点 / 缺字 0；PIL 抽样渲染通过。
- 字体烘焙：输出 `_local/stage4/prod_v18/fonts/matissevpro.xab` 16,715,516 B `8e670e96389ac27bb9da83e8ff842c337520732f8889f5ba91c21a7e34f9213d`、`tsukuminpr6nb.xab` 5,219,138 B `a95c8176968244478a24d337ae3aa717c17098b09f60602acd7e0620edf4b0e2`；TMP 自动态、legacy Font 内嵌合并 TTF、4096² Alpha8 图集可读清零内联且 stream 清空；原 resS 小贴图保留。工具与 profile 入库，原版 bundle/字体文件仅 `_local/`。
- 原生/Rust：`AssetBundleProvider.IsEmbeddedBundle`（默认 6 hook 不变）增加 `font/matissevpro.xab`、`font/tsukuminpr6nb.xab` 覆盖；`patch_runtime.cpp` 以 `asset_exists` 启用并输出 `font overrides:`/`font override embedded:`；模块 261,816 B `0494183a7fbcab8e5e3821b1dc507c6db84eae4e24ce098ddd1c5fc8389e9dbf`。Rust `BundleRole` 新增 `FontMatissevpro`/`FontTsukuminpr6nb`（可选，UnityFS 校验，ZIP_STORED），`bundle create` 新增 `--font-matissevpro`/`--font-tsukuminpr6nb`；Stage3 新增可选字体用例（共 14 项）。
- 许可/声明：`THIRD_PARTY_NOTICES.md` 增补上图东观体（上海图书馆版权、免费用于非盈利场景说明、非 OFL）及 Noto 后备合并说明；`README-INSTALL.md` 同步。
- 构建（开发版，未发布）：bundle `_local/stage4/prod_v18/bundle` `0.16.0-dev.1`（12 文件，manifest `b1da350f55ec865b2e56d80a440ef4c2ba7d6b25012dc739a57e146672036aa4`）；APK `_local/stage4/prod_v18/patched_stage4_v18.apk` 144,021,553 B `1bf5b13c1b506e8d246966f5f1a0766e8436011b19bfa518f403c112e63ad693`（含 `--feature high-fps`，verify valid、12 文件、v1/v2/v3 true、app_label 东方弹幕神乐 Reborn、apksigner v1/v2/v3 通过）；KZTP/payload/UI 贴图沿用 v17。未启动模拟器、未操作真机，等待用户安装验收。
- 测试：Rust workspace 4；host 100 core + 113 music-part + 19 story-script；stage3 14；adapter-gen 7。

## Stage 4 v19：两套下载 TMP 字体替换为极影毁片辉宋与 v0.16.0 发布（2026-12-29）

- 需求：按用户 m21521 指示，将 v18 的上图东观体替换为 `极影毁片辉宋.ttf`（27,898,044 B，SHA-256 `0cdd47224490fc0be4240cd5839437f9ab4230354dcc9c68181edce0cc993e40`，family `极影毁片辉宋` / PostScript `KTXP Kaguya Serif Bold`，30,542 glyphs / 30,996 cmap，unitsPerEm 1024，weight 700，OFL 1.1）。
- 覆盖：payload 100,376 条 / 3,923 个不同码点缺字 **0**；GB2312 7,445 对缺 0、Shift_JIS 14,880 对缺 0、Big5 13,710 对仅 2 个非译文符号映射缺失（U+02CD、U+223C）。无需 Noto 后备字形，原 TTF 原样嵌入（`fallback_used=false`、`fallback_glyphs_added=0`）；字形审计 100,376 条 / 1,660,007 去重码点 / 缺字 0（`_local/stage4/prod_v19/glyph_audit.json`）；PIL 抽样渲染通过。
- 工具：`tools/font-baker/bake_localized_font_xab.py` 支持可选 fallback（`--fallback-otf` 非必需；`fallback_font: null`、`fallback_ranges: []` 时直接嵌入 base TTF 并保留原哈希）；`payload/fonts/localized_font_profiles.json` 更新为极影毁片辉宋、family `极影毁片辉宋`。
- 字体烘焙：`_local/stage4/prod_v19/fonts/matissevpro.xab` 26,776,658 B `76365a54065f53644c36ebe02eb3d1adde578404affb6c0434835463aa6bab4d`；`tsukuminpr6nb.xab` 12,324,853 B `268089ab2911a7e8dd4d6f49159f9396215299c11e83e7437caf26e4cbfa3467`；TMP 自动态、legacy Font 内嵌原 TTF、4096² Alpha8 图集可读清零内联且 stream 清空、resS 小贴图保留；报告 `_local/stage4/prod_v19/fonts/bake_report.json`。`IsEmbeddedBundle` 两处字体覆盖、原生模块 261,816 B `0494183a…`、Rust 字体角色与 CLI 参数沿用 v18。
- 构建与发布：开发 bundle `_local/stage4/prod_v19/bundle` `0.16.0-dev.2`（12 文件，manifest `8c58c40b…`），APK `_local/stage4/prod_v19/patched_stage4_v19.apk` 161,188,403 B `d58323aa…`（按用户授权在 Android 17 真机 `adb install -r` 覆盖安装成功，保留首次安装时间/数据）。版本号升至 **0.16.0**（`Cargo.toml`/`Cargo.lock`/workflow，提交 `46fc679`），release bundle `_local/stage4/prod_v19/bundle_release` 版本 **0.16.0**（12 文件，manifest `378f1b7da3d875ac1752e593dbc89b89dddd9ff0690ab9f87d227988d38d8c9e`）；release APK `_local/stage4/prod_v19/patched_stage4_v19_release.apk` 161,188,402 B `9c8803fe84aade79c8aa000e523d620f9641f6eaeec308dbe674c624b8865c61`（含 `--feature high-fps`；CLI verify 12 文件/v1–v3 true/app_label 东方弹幕神乐 Reborn；apksigner 通过）；KZTP/payload/UI 沿用 v17。
- 许可/声明：`THIRD_PARTY_NOTICES.md` 改为极影毁片辉宋声明（OFL 1.1、Adobe 版权、Noto 商标、30,542 glyphs / 30,996 cmap、无需后备合并）；`README.md` 与 `scripts/release/README-INSTALL.md` 同步为 Noto Sans CJK SC 与极影毁片辉宋（均 OFL 1.1）。
- GitHub Release v0.16.0：https://github.com/sorahane0227/KosuzuRebornPatch/releases/tag/v0.16.0 （tag `v0.16.0` → `46fc679`，非草稿/非预发布，5 资产不含 APK）；`_local/stage4/prod_v19/dist/`：linux 787,297 B `07e20897…`、macOS 1,344,362 B `e75bf56b…`、Windows 684,502 B `aab4069b…`、patch-bundle 70,382,491 B `c1cdce3a…`、SHA256SUMS 416 B `009ffb7e…`；CI run `52498559434` 四 job 成功；审计 `ok=true`（仓库 133 文件、4 归档 0 问题）。
- 测试：Rust workspace 4；host 100 core + 113 music-part + 19 story-script；stage3 14；adapter-gen 7；translation-prod 40；story-prod 16；census 9；release 9。


## Stage 4 v20：高帧率严格模式（2026-12-29，开发版）

- 需求：解决进入游戏/歌曲信息 splash 消失后延迟较久才从 60 切换到 120 的问题，将可选 `--feature high-fps` 改为严格模式，App 全局锁定 120 fps。
- 策略：`native/kosuzu_patch/core/frame_rate_policy.h` 仅保留 `kStrictTargetFrameRate = 120`；`map_target_frame_rate(requested, true)` 对任何请求值恒返回 120，关闭时透传原值。`patch_runtime.cpp` 中 `kosuzu_hook_set_target_frame_rate` 每次调用把映射值传给原 setter；首次 INFO 日志 `apply high-fps strict: targetFrameRate %d -> %d`（单次原子标志 `g_feature_logged_fps_strict`），loader 日志 `optional features: high_fps=enabled(strict 120)`；第 7 hook 仍仅在 27 B 标记 `assets/kosuzu_feature_high_fps`（内容不变 `kosuzu.feature.high_fps.v1\n`）存在时安装；默认 6 hook 不变，不改时间缩放/音频/判定/联网。
- CLI/文档：`--feature` 帮助与人类可读功能名更新为“高帧率严格模式（high-fps，全局 120 fps）”；JSON `features` 仍为 `["high-fps"]`。README、`scripts/release/README-INSTALL.md`、`AGENTS.md`、`CLAUDE.md` 更新。
- 测试：`tests/host/test_core.cpp::test_frame_rate_policy` 严格断言；`tests/stage3/test_stage3.py` 更新人类输出断言。host 100 core + 113 music-part + 19 story-script、Rust workspace 4、stage3 14、adapter-gen 7 通过。
- 产物：模块 `_local/stage2/build_native/libkosuzu_patch.so` **261,056 B** `f0b91c100cf8d297dc90194ad00167064baea9f750e923af5d885c69ef54ab13`；bundle `_local/stage4/prod_v20/bundle` `0.17.0-dev.1`（12 文件，manifest `40b4f9df69aea67d04a3a2d6aad4250a0e5281216f5eb667b8e6d972e4451eaf`）；APK `_local/stage4/prod_v20/patched_stage4_v20_highfps.apk` **161,188,110 B** `12068435ea8dc4c215ed8c61ed98d30fbcd717f47f7ea0b3d60d79338dbf620a`（verify valid、12 文件、features `["high-fps"]`、v1–v3 true、apksigner 通过；KZTP/payload/UI/字体沿用 v19）。未运行模拟器或真机，等待用户安装验收。


## Stage 4 v20 发布：高帧率严格模式随 v0.17.0 发布（2026-12-29）

- 版本号 **0.17.0**（`Cargo.toml`/`Cargo.lock`/workflow/README 示例同步，提交 `3a1a3e2`）；release bundle `_local/stage4/prod_v20/bundle_release` 12 文件，manifest `65e56a10f3d7ee143741ec2da44351c3a3fec2804cc6b6764738eccac297fa62`；本地 release APK `_local/stage4/prod_v20/patched_stage4_v20_release.apk` 161,188,109 B `64f467809ca42dd1ce43b2518073ae79cf85751fd54cf37744e17ab8f96e91e3`（含 `--feature high-fps`；verify valid、12 文件、v1–v3 true、apksigner 通过，不随 Release 分发）。
- 真机验收：预发布 APK `12068435…` 覆盖安装成功（数据保留），启动日志 `optional features: high_fps=enabled(strict 120)`、`ACTIVE ... hooks=7`、`apply high-fps strict: targetFrameRate 100 -> 120`；用户确认可以 release。
- GitHub Release v0.17.0：https://github.com/sorahane0227/KosuzuRebornPatch/releases/tag/v0.17.0 （tag `v0.17.0` → `3a1a3e2`，非草稿/非预发布，5 资产不含 APK）；`_local/stage4/prod_v20/dist/`：linux 787,357 B `32fc325c…`、macOS 1,344,440 B `51f3d7cd…`、Windows 684,593 B `229926ab…`、patch-bundle 70,382,273 B `351ae786…`、SHA256SUMS 416 B `e4c7261f…`；CI run `52524626983` 四 job 成功；审计 `ok=true`（仓库 133 文件、4 归档 0 问题）。KZTP/译文/UI/字体沿用 v19。
- 测试：Rust 4；host 100 core + 113 music-part + 19 story-script；stage3 14；adapter-gen 7；release 9。
