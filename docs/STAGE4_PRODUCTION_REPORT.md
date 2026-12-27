# Stage 4 报告：简体中文正式翻译生产（主机侧完成）

- 日期：2026-12-27
- 状态：**主机侧正式翻译生产与离线补丁产物完成；设备安装/启动/联网回归待模拟器下载结束后执行**
- 目标版本：`com.dena.a12026801` 2.1.0 / versionCode 2092 / arm64-v8a
- 相关文档：[Stage 4 普查报告](STAGE4_CENSUS_REPORT.md)、[翻译生产工作流](TRANSLATION_WORKFLOW.md)、[翻译风格指南](TRANSLATION_STYLE_GUIDE.md)、[KZTP 格式](TRANSLATION_PACK.md)、[Stage 3 报告](STAGE3_REPORT.md)、[开发计划](DEVELOPMENT_PLAN.md)、[技术基线](TECHNICAL_BASELINE.md)

> 本报告不记录原版 APK、原始日文/解密 master、工作台原文、密钥、私钥或完整翻译源文。原文与中间产物只保存在 gitignored 的 `_local/`；仓库只接收译文、源文哈希、模板 label 与脱敏统计。

## 1. 结论

- 在**不触碰模拟器下载/联网**的前提下，基于 `docs/STAGE4_CENSUS_REPORT.md` §8 已确认范围，在主机完成全部 83 个翻译批次（15,823 条新增待译项）的翻译、自动校验与合并。
- 合并后的 `payload/translations/zh_Hans.json` 共 **16,666 条**：15,831 条 display（源文精确哈希映射）+ 835 条 template（按 `GetMessageByLabel` label 的模板译文），包含原有 10 条试点译文（8 display + 2 template）和新增 15,823 + 833 条。
- 翻译包构建成功：`kosuzu_zh_hans.bin` 2,126,602 B，display 15,831 / template 835 / protected 1,040 / source_set_id `8630750948355409537` / CRC32 `1869099418`，`skipped_protected` 为空。
- 全部 16,666 条译文通过 Noto Sans CJK SC Regular 字形覆盖审计（358,641 个去重码点，缺字 0）。
- 使用 Stage 3 正式 CLI 生成并验证 Stage 4 载荷包 `dankagu-zh-hans-2092` v0.2.0 与真实原版 APK 的本地补丁产物（112,566,648 B）；CLI 自检与 `apksigner` 交叉验证均通过。
- **尚未**在 Android 模拟器/物理设备上安装或运行本 Stage 4 补丁 APK；按用户指示，模拟器正在下载 695.61 MB 数据期间不执行任何 adb/快照/重装操作。

## 2. 范围与排除项（按 2026-12-27 用户确认）

| 分类/字段 | 处理 |
|---|---|
| 固定 UI 文本、系统/帮助、模板 label | 翻译；label 模板层按 `GetMessageByLabel` 绑定校验 |
| 游戏内容元数据（任务/技能/卡牌/商店等说明） | 翻译（优先批次） |
| 剧情/角色剧情/CV 文本（`story_dialogue`） | 翻译（较大批次） |
| 社交推文/叙事（`tweets_narrative`） | 翻译，优先级降低 |
| 声优/演员名（`Character_ActorName_N`） | 翻译（89 条） |
| 活动 Raid Bot 展示名 | 翻译（125 条） |
| `Character_NameDispText_N` Ruby 注音 | 单独批次，保留 `<style=pN>` 结构与标签顺序 |
| `Music_PartN_N` | 仅运行时按已审核的 39 个角色前缀词表拆分前缀翻译；姓名、分隔符与顺序原样；无法识别/无分隔符保持原文 |
| 读音（`*Yomi*`，606 条） | 保留原样，不进入批次 |
| 内部/非展示数据（7 条） | 排除，不进入批次 |
| 受保护专有名词（1,040 条唯一值） | 两层均保留原文：歌曲名/原曲名、编曲者及社团、作词、歌手、谱面作者、插画作者 |
| WebView、服务器动态公告、图片内文字 | 不纳入本次翻译范围 |

## 3. 工作台与批次统计

输入快照为本地 `_local/stage4/census/snapshot_20261227.json`（17,484 个唯一日文源值，1,040 个受保护值）。翻译工作台通过 `tools/translation-prod/prepare_inventory.py` 生成，原文仅存于 `_local/stage4/prod/`。

| 批次桶 | 条数 | 全字符 | 批次数 | 批次命名 |
|---|---:|---:|---:|---|
| `ui_system_help` | 2,424 | 73,135 | 13 | `ui_001`–`ui_013`（末批 24） |
| `content_metadata` | 4,859 | 78,869 | 25 | `content_001`–`content_025`（末批 59） |
| `pending_voice_actor_names` | 89 | 378 | 1 | `actor_001` |
| `pending_raid_bot_names` | 125 | 462 | 1 | `raidbot_001` |
| `tweets_narrative` | 1,960 | 18,903 | 10 | `tweets_001`–`tweets_010`（末批 160） |
| `story_dialogue` | 6,271 | 205,197 | 32 | `story_001`–`story_032`（末批 71） |
| `ruby_name` | 95 | 3,529 | 1 | `ruby_001` |
| **合计待译** | **15,823** | **380,473** | **83** | 每批 ≤ 200 |

已有试点译文 8 条 display 不进入批次；另有 834 个待译源串附着 833 个唯一模板 label（唯一多变体 label 为 `BirthConfirmMsg`，2 个源变体）；`title_version` 与 `permit` 为既有试点 label。

## 4. 翻译执行与校验结果

- 83 个批次由多个独立翻译代理/步骤在主机本地完成，仅写入 `_local/stage4/prod/results/<batch>.json`；所有批次遵循 `docs/TRANSLATION_STYLE_GUIDE.md` 与本地术语表，保留 `<...>` TMP 标签、`{0}`/命名 `{Name}` 占位符、`%` 格式符、`@N`/`?N`、`$` 指令行、URL 与换行。
- 所有结果通过 `tools/translation-prod/validate_result.py` 与 `audit_results.py`：
  - 完成批次 **83 / 83**，条目 **15,823 / 15,823**；
  - 错误 **0**；
  - 警告 **339**：`kana_remaining` 13、`protected_substring_changed` 160、`unchanged_jp_source` 166；无 `expansion_gt_2x`。
- 警告逐项复核：
  - 13 条残留假名/日文符号均来自原样保留的受保护歌曲/专辑/版权字符串，或验证器将含假名的尖括号 token 视为不可改角度标签的结构约束；
  - 160 条受保护子串变化警告的最长缺失受保护词长度分布为 2/3/4 字（129/25/1 条），均为普通词中的短词巧合（如助词、词内片段），无真实专有名词被改动；
  - 166 条未改原文为共享汉字姓名、相同写法术语、版权串或受保护原文整串保留。
- 校验器一致性修复：合并脚本最初未像单批校验器那样排除保留受保护词内的假名，且警告名不同（给出 456 条）；已修正 `merge_translations.py` 的抑制逻辑与警告名，并新增测试 `test_merge_warning_parity_preserved_protected_kana`。最终合并报告与审计报告一致（339 条）。
- 模板绑定审计：待译批次附着 834 次/833 个唯一 label，加上既有 2 个 label 均通过 `validate_display_pair`；479 个源串带 label，跨源变体校验 834 次，失败 0。

## 5. 合并结果

最终合并输出（`merge_translations.py`）：

- `payload/translations/zh_Hans.json`：3,924,048 B，SHA-256 `2ac38e13a62214842f7927dd0b5b645534613cb1bd38c91c0ef98620df37e772`；
- 新增加 display 15,823 / template 833；总 entries **16,666**（display **15,831**，template **835**）；
- protected_terms **1,040**，warning_count **339**（与审计一致）；
- 文件 schema 为 `kosuzu.translations.v1`、`language: zh-Hans`、`source_language: ja-JP`；每条 display 仅含 `layer/source_sha256/translation/status`，模板条目仅含 `layer/label/translation/status`，**不含日文原文**。

### 5.1 `Music_Part` 审核前缀实现

- `native/kosuzu_patch/core/music_part.{h,cpp}`：39 条已审核角色前缀规则（如原曲、编曲、作词、主唱、吉他、贝斯、鼓、钢琴、弦乐等）；仅匹配 `Music_Part<digits>_<digits>` label；最长前缀匹配，必须紧跟 ASCII `:` 或全角 `：`，非空后缀逐字节保留；无法识别/无分隔符返回 false，原文继续透传。
- `patch_runtime.cpp` 的 `GetMessageByLabel` hook 仅在模板层未命中且 label 为 `Music_Part` 形态时调用；命中后以 `il2cpp_string_new_utf16` 构造并返回 managed string，日志 `apply music-part:`（种类码 `0x83`）。保护词表检查在 display/template 层先执行；`Music_Part` 完整原值不进翻译表，运行时不做子串/正则替换。
- 主机测试：`tests/host/test_music_part.cpp` 113 项检查通过（最长前缀、未知前缀、无分隔符、边界、逐字节后缀等）。
- 本地离线审计：425 个唯一 `Music_Part` 值 / 969 行；409 个匹配已审核前缀，39 种前缀类型；16 个无分隔符未匹配，全部保持原文并写入本地 `_local/stage4/prod/music_part_drift.json`（不入库）。

## 6. 字形审计与 KZTP 翻译包

- 新增 `tools/translation-prod/audit_glyphs.py`（需普通 `python3` 与 fontTools），逐条检查译文码点是否在 Noto Sans CJK SC Regular cmap 中。
- 首次发现 1 条推文译文使用 `≒`（U+2252，字体缺失），改为字体已有的 `≈`（U+2248）并重新校验；最终审计：
  - entries **16,666**；
  - checked_code_points **358,641**；
  - missing_distinct **0**。
- 最终 KZTP v1 包 `_local/stage4/prod/payload/kosuzu_zh_hans.bin`：
  - 大小 2,126,602 B，SHA-256 `25f98dcf8bb4ae18c76ef78a9e9ba8df9649b6ca42ce40c85bdd753b449d7674`；
  - display 15,831 / template 835 / protected 1,040 / source_set_id `8630750948355409537` / CRC32 `1869099418`；
  - `skipped_protected` 为空；C++ 主机端 `check_real_pack` 加载成功且 4/4 抽检命中，计数一致。
- 命名花括号占位符（如 `{yyyy}` 等字段）已在 Python 构建器、C++ 校验器、Rust 校验器三端同步支持；C++/Rust 测试覆盖。
- 构建 KZTP 时发现并修复 Rust 校验器缺陷（`crates/patch-core/src/kztp.rs`）：
  1. `validate_display_pair` 收集复合占位符时缺少命名 `{Name}` 花括号支持（原仅支持数字/printf）；
  2. `is_printf_flag/length/conv` 使用 `c as u8`，导致非 ASCII 字符被截断为低 8 位；例如 `%` 后接假名时低字节可能伪装成 `%g` 等格式符，误判占位符不一致（`bundle create` 报 `KZTP validation failed for entry 1637`）。
  - 已改为完整 `u16` 码点匹配，并新增 Rust 单测 `kztp::tests::composite_placeholders_include_named_braces`（覆盖该组合及畸形输入）；`cargo test -p kosuzu-patch-core --release` 通过。
- 构建产物哈希见第 7 节。

## 7. 载荷包与本地补丁 APK

- 原生模块与 wrapper 重新构建（NDK 27.3.13750724，CMake Release）：
  - `libkosuzu_patch.so` 195,832 B，SHA-256 `07fc40646b02debf53909c21024ac7fc274aa7d6e6d4bdad966c3ca08f2a14a4`；
  - `libmain.so`（wrapper）15,040 B，SHA-256 `7473eab2b2263d964393baaabffbc40d8914cf35ad70fb24a5646d26df80c19a`；
  - 字体 `common.xab` 21,996,998 B，SHA-256 `681263c5b57ff0e5a6d21c1fd159027d99e72be19601b0f69de0e0579be9ad50`（全零 4096×4096 atlas 修复版）。
- Stage 4 载荷包 `_local/stage4/prod/bundle`（本地，不入库）：
  - `bundle_id=dankagu-zh-hans-2092`，`version=0.2.0`，`adapter_id=dankagu-android-2.1.0-2092-arm64`，5 个角色文件：适配器 `abb76ea3…`（2,768 B）、模块 `07fc4064…`（195,832 B）、wrapper `7473eab2…`（15,040 B）、翻译包 `25f98dcf…`（2,126,602 B）、字体 `681263c5…`（21,996,998 B）；
  - `manifest.json` 同时锁定原版 APK SHA-256 `ef1a3a171c95e503398151d4c4e6ff8e45920a1a65b49b14f4290e54a2653fad`（106,145,270 B）；
  - `bundle create` 验证输出 `valid=true`，`bundle verify` 通过。
- 本地补丁产物 `_local/stage4/prod/patched_stage4_real.apk`（输入为原版 APK，签名密钥为本地 `_local/stage3/stage3_real_key.json`，key_id `168b87d6…`）：
  - 大小 112,566,648 B，SHA-256 `4dfd5694c6aeb8327c2040af324ee00e0bac0b08faad8d372adbe1ed767ce8c0`；
  - CLI `patch` 内置自检与独立 `verify --bundle`：`valid=true`、`files_verified=5`、v1/v2/v3 签名均为 true，翻译统计 15,831/835/1,040；
  - `apksigner verify --verbose --print-certs`：v1/v2/v3 均为 true（v3.1/v4/source stamp false），退出码 0；仅 AndroidX/Kotlin 元数据条目的良性 keep 警告；签名证书 SHA-256 `078b07a26595817eb0b9a196167377d6a169636b5275a3f3c8dacbf992282857`，签名者 `O=KosuzuRebornPatch, CN=KosuzuRebornPatch Local Signing`。
- 说明：该签名与 Stage 3 本地测试 APK 使用同一把本机密钥；只是本地验证产物，不提交、不分发。

## 8. 测试结果

| 测试 | 结果 |
|---|---|
| `bash tests/host/run_host_tests.sh` | `ok: 82 checks passed`；`ok: 113 music-part checks passed` |
| `python3 -I tests/translation-prod/test_translation_prod.py` | 16 tests OK |
| `python3 -I tests/census/test_master_census.py` | 9 tests OK |
| `./tests/stage3/run_stage3_tests.sh` | Stage 3 11 tests OK；adapter-gen 7 tests OK |
| `PATH="$HOME/.cargo/bin:$PATH" cargo test -p kosuzu-patch-core --release` | 1 test OK（`composite_placeholders_include_named_braces`） |
| `apksigner verify` + CLI `verify` | 通过（见 §7） |

## 9. 局限与待办

- **设备回归尚未执行**：按用户 2026-12-27 指示，模拟器正在下载 695.61 MB 资源期间不得操作 adb/快照/重装/打断联网；本阶段未连接或修改任何设备。待用户确认下载结束后，需执行：本地全量数据备份与 AVD 快照 → 安装/覆盖同签名 Stage 4 APK → 验证中文标题/公告/剧情/元数据文本、字体无缺字、日志无 FATAL/Curl/10017 → 网络账号/下载流程回归 → 物理 Android 16 设备复测（必要时迁移本机签名/重装并备份）。
- 本次译文为按风格指南与术语表批量产出的首轮正式译文，并通过结构/占位符/保护词/字形自动校验及抽样人工复核；**尚未经母语人工逐条审校**，正式公开发布前建议走一轮审校与少量 UI/长文抽检。
- 13 条 `kana_remaining` 与 160 条 `protected_substring_changed` 已核对为受保护原文/短词巧合；后续若改动保护词表或新增强制替换，需重跑审计。
- 16 个无分隔符 `Music_Part` 值保持原文；如需进一步覆盖，需要用户/审校确认规则后扩展前缀表，不能以整串子串/正则替换处理。
- 未验证：长时游玩下动态中文字体 atlas 填充/多图集表现；Android 16 物理机与 16 KB 页的新 APK 回归；跨宿主平台构建；完整 695.61 MB 下载后的全量数据备份与快照。
- 仓库不包含原版 APK、原始日文、解密 tar、字体二进制、密钥或本地工作台；相关文件保持在 gitignored `_local/`，不得提交/发布。
