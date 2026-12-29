# Stage 4 报告：简体中文正式翻译生产（主机侧完成）

- 日期：2026-12-27（v2–v12 更新至 2026-12-28–29；v14 对话段末句号省略、v15 剧情“肥皂泡”→“泡泡”、v16 术语统一与 m_cloud 贴图、v17“加成值”统一与 v0.15.0 发布更新至 2026-12-29；v18 两套下载 TMP 字体替换为东观体、v19 再替换为极影毁片辉宋、v20 高帧率严格模式与 v0.17.0 发布更新至 2026-12-29）
- 最新发布状态（**v0.17.0 / v20，已发布 2026-12-29**）：`--feature high-fps` 改为高帧率严格模式，启用后任何 `Application.set_targetFrameRate` 请求统一锁定 120 fps；payload 100,376 条、KZTP、5 个 UI 覆盖与极影毁片辉宋字体沿用 v19；release bundle `0.17.0`（12 文件，manifest `65e56a10…`）与本地 release APK `64f46780…` 通过 CLI/apksigner 校验；预发布 APK 已按用户授权在真机覆盖安装，日志确认 `optional features: high_fps=enabled(strict 120)`、`apply high-fps strict: targetFrameRate 100 -> 120`，用户验收后确认发布；GitHub Release https://github.com/sorahane0227/KosuzuRebornPatch/releases/tag/v0.17.0 已发布（三端 CLI、patch-bundle 70,382,273 B、SHA256SUMS，不含 APK，详见 §28）。
- 历史状态（v12）：**v12.0 开发版本（bundle v0.13.0，2026-12-29）：在 v11 基础上将源文 `こだわり`（display 与 `Expedition_Setting_Button`）由“讲究”改为“偏好设置”、统一活动名 `白き刃とジューンブライド・ゲーム、決戦！` 为“纯白之刃与六月新娘游戏，决战！”、新增 display 运行时字面量 `キャラ詳細`→角色详情；`btn_c_ui_home_br_8` 神乐连奏按主界面 `btn_c_ui_home_br_1` 环形直径等比缩放（ink 19、中心 (91,143)），`btn_c_ui_home_br_7` おでかけ→外出同规格重绘，`btn_m_event_sub_1` キャラ詳細→角色详情并入活动页图标。payload 共 100,376 条，字形缺字 0，KZTP / bundle v0.13.0（9 文件，28 个贴图改动）/ 重签 APK 通过 CLI 与 apksigner 校验；**尚未在模拟器或真机实测**（按用户要求模拟器保持关闭、物理真机未授权），待用户真机验收。历史：v9 于 Android 14 模拟器验证三处 UI 覆盖与联网通过，v10 为标点清理与最终模块修复，v11 新增地标气泡、Clear 修订、下载变体与 m_event 覆盖，见 §12–§18）**
- 历史状态（v14 开发中，2026-12-29，未发布新版本）：在 v12 文案与 UI 基础上，对剧情脚本（运行时）与角色语音/地标气泡（payload display）省略段落末尾可见 `。`，段内句号、`！？…` 及闭引号/括号结尾保留；payload 100,376 条（20,335,514 B，SHA-256 `d4ec6e65…`），修改 6,844 条（角色语音 2,911 + 地标气泡 3,933）；字形审计缺字 0；KZTP 10,989,748 B `fdd62b53…`、本地开发 bundle `0.15.0-dev`（9 文件）与 APK `8d9aff9c…` 通过 CLI/apksigner 校验；**未在模拟器或真机实测**，待用户真机验收，见 §21。
- 当前最新状态（**v0.15.0 / v17，已发布 2026-12-29**）：在 v15 基础上并入 v16 术语统一与第 5 个 UI 覆盖 `m_cloud`（详见 §23）及 v17“加成值”统一（详见 §24）；payload 100,376 条（20,335,502 B，SHA-256 `2fb7dbc4…`），字形缺字 0；KZTP 10,989,740 B `d2f10f8a…`、release bundle 0.15.0（10 文件）与 APK `8ffcb82a…`（含 `--feature high-fps`）通过 CLI/apksigner 校验，已按用户授权覆盖安装到 Android 17 真机（未卸载/清数据/操作界面），待用户验收；三端 CLI + 载荷归档已随 GitHub Release v0.15.0 发布（资产与校验和见 §24）。v15 开发阶段记录（已并入本次发布）：13 条 display 译文“肥皂泡”→“泡泡”，payload `71081612…`，见 §22。
- 目标版本：`com.dena.a12026801` 2.1.0 / versionCode 2092 / arm64-v8a
- 相关文档：[Stage 4 普查报告](STAGE4_CENSUS_REPORT.md)、[翻译生产工作流](TRANSLATION_WORKFLOW.md)、[翻译风格指南](TRANSLATION_STYLE_GUIDE.md)、[KZTP 格式](TRANSLATION_PACK.md)、[Stage 3 报告](STAGE3_REPORT.md)、[开发计划](DEVELOPMENT_PLAN.md)、[技术基线](TECHNICAL_BASELINE.md)

> 本报告不记录原版 APK、原始日文/解密 master、工作台原文、密钥、私钥或完整翻译源文。原文与中间产物只保存在 gitignored 的 `_local/`；仓库只接收译文、源文哈希、模板 label 与脱敏统计。

> **v13 更新（2026-12-29）**：新增**非默认可选功能** `--feature high-fps` 高帧率模式（菜单 30→60 fps、游戏内 60→120 fps，其他请求不变）；译文/KZTP/UI 贴图沿用 v12（payload 100,376 条、KZTP `caf698f8…` 不变），仅适配器/原生模块/CLI/文档与 APK 变化。用户已在 Android 17 真机覆盖安装验收通过，并已发布 GitHub Release v0.14.0。详见 §20。
>
> §1–§9 为 2026-12-27 v1 首轮生产记录；2026-12-28 v2 修订、全量 label 模板、新哈希与模拟器验证见 §10。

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


## 10. 2026-12-28 v2 修订：全量 label 模板、术语修正与模拟器验证

用户试用 v1 设备 APK 后反馈：女主角相关文案不自然、Club/Circle 术语混淆、道具名连接词不统一（“的/之/省略”）、部分拼接文本中间名词仍为日文、开场剧情仍为日文。v2 完成前四项修订并在模拟器验证；剧情为独立脚本资源，另见 §10.6。

### 10.1 术语与道具名修订

- 女主角培养线：对应日文源词原意为“女主角养成”；将 `女主角培养` 统一替换为 `女主角养成`（26 条 display/template 受影响）。对话框条件句（颜色标签保留）现为“女主角养成在满足以下条件后解锁。
<color=#ee290c>完成博丽神社的复兴，或玩家Lv9以上</color>”。
- Club/Circle：按用户确认，片假名 Club 统一译为“俱乐部”（不再用“社团”），Circle 统一译为“社团”（不再用“同好会”）；片假名 Club 源串→`俱乐部` 影响 108 条目 / 138 处，片假名 Circle 精确源串→`社团` 1 条。其他含 circle 的复合词（如“麦田怪圈”）不受影响。
- 道具名统一用“的”：修正 6 条不一致译文——`强化之紫铃`→`强化的紫铃`；`情感开花宝珠/至宝`→`情感开花的宝珠/至宝`；`浪漫开花宝珠/至宝`→`浪漫开花的宝珠/至宝`；`潇洒开花至宝`→`潇洒开花的至宝`。同族“强化的白/黄/赤/黑铃”“情感/浪漫/潇洒开花的勾玉/石片/结晶”等已一致。
- 新增 `tools/translation-prod/replace_terms.py`（stdlib）与 `payload/translations/term_replacements_zh_Hans.json`（`kosuzu.term_replacement_rules.v1`；9 条规则，可限定层与源串包含/精确匹配，支持源无日文的既有 pilot 条目且不改动则跳过）。在 v1 payload 上运行：16,666 条扫描、142 条变更（display 133、template 9），每条经 `validate_display_pair` + `validate_extra_tokens` 复核；与重新合并后的 15,831 条 display 译文逐条一致（diff 0）。`docs/TRANSLATION_STYLE_GUIDE.md` 术语表已同步更新并增加道具名规则。

### 10.2 全量 label 模板（修复拼接/格式化中间名词未译）

- 根因：v1 只为“源文含占位符”的 label 生成 template。女主角/御灵列表标题、`确认已持有的{0}吧` 参数、干劲消耗设置标题与“神乐”的冒号拼接串等由无占位符 label 的翻译结果在游戏侧拼接或格式化，产生 display 整串哈希查不到的混合串。
- 修复：
  1. `tools/translation-prod/prepare_inventory.py` 改为给**所有可译且非受保护的 `GetMessageByLabel` label** 附加模板映射（不再要求占位符；声优/活动 bot 也包含）。新工作台 `stats.json` 有 18,131 个 pending template label 映射（含跨源变体重复），去重后新增 18,120 条唯一 label 模板。
  2. `tools/translation-prod/merge_translations.py` 重新合并时，对既有 base display（8 条 pilot）也展开其 label 模板；所有模板走 `validate_template_syntax` + `validate_display_pair` + 额外 token 校验；已有 pilot 模板 `title_version`/`permit` 保留。零占位符字面模板在 Python/C++/Rust 校验器与 `validate_template_binding` 中合法（TMP 标签序列与占位符集合校验通过）。
  3. 本地 `_local/stage4/prod_v2/results/*.json` 为旧 83 批结果经 `replace_terms` 改写后的副本，重新合并；`_local/stage4/prod/` 旧工作台未改。
- 结果：合并条目 **33,953** = display **15,831** + template **18,122**（18,120 新增 + 2 pilot）。验证关键 label：`CharacterMenuTitleInfo_List`→`确认已持有的{0}吧`；`CharacterMenuStr_Heroine`→`女主角`；`CharacterMenuStr_SpelCard`→`御灵`；`CharacterMenuButtonStr_List`→`列表`；`title_version`→`版本 {0}`；`permit`→`下一步`。警告数维持 339（与人工复核过的 v1 一致）。
- 新增测试 `tests/translation-prod/test_translation_prod.py::TermReplaceTests`（上下文/全局替换、报告计数、源不匹配不改、占位符破坏报错）与既有 display 展开模板用例；`InventoryTests` 改为断言静态 label 也附加。当前 **19 tests OK**。

### 10.3 v2 产物与哈希（本地，不入库）

- 仓库 `payload/translations/zh_Hans.json`：6,918,511 B，SHA-256 `bbf66765245c9762165c8354c14821eade4d3b9b2ecbb81bd5641752b06f0509`，33,953 条。
- 字形审计（Noto Sans CJK SC Regular）：33,953 条 / 597,870 去重码点 / 缺字 0（`_local/stage4/prod_v2/glyph_audit.json`）。
- KZTP v1 `_local/stage4/prod_v2/payload/kosuzu_zh_hans.bin`：3,982,822 B，SHA-256 `5543c39685e36c3f46f64299d004e0c5237abdf075edf9283f9f80ef6771ab2d`，source_set_id `13363674107514495733`，display 15,831 / template 18,122 / protected 1,040，`skipped_protected` 为空。
- Bundle `_local/stage4/prod_v2/bundle`：id `dankagu-zh-hans-2092`，version `0.2.1`，adapter `dankagu-android-2.1.0-2092-arm64`，5 个角色文件（adapter 2,768 B；module 195,832 B/`07fc4064…`；wrapper 15,040 B/`7473eab2…`；translation 3,982,822 B/`5543c396…`；font 21,996,998 B/`681263c5…`）；`bundle create` 与 `bundle verify` 通过（Rust 校验 33,953 条：display 15,831 / template 18,122 / protected 1,040 / CRC32 2843307782）。
- 本地补丁 APK `_local/stage4/prod_v2/patched_stage4_fixes.apk`：113,068,263 B，SHA-256 `88b1ccef4b4e4fac5547ea3234c1d9396cc4b3a2ac768c35694644561751d247`；使用同一本机密钥 `_local/stage3/stage3_real_key.json`（key_id `168b87d6…`）；CLI `verify`：`valid=true`、5 files、v1/v2/v3 签名 true、翻译统计 33,953（15,831/18,122/1,040）。

### 10.4 主机测试（v2 后）

| 测试 | 结果 |
|---|---|
| `bash tests/host/run_host_tests.sh` | `ok: 82 checks passed`；`ok: 113 music-part checks passed` |
| `python3 -I tests/translation-prod/test_translation_prod.py`（及 `run_tests.sh`） | 19 tests OK |
| `python3 -I tests/census/test_master_census.py` | 9 tests OK（未受本次改动影响） |
| `./tests/stage3/run_stage3_tests.sh` | Stage 3 11 tests OK；adapter-gen 7 tests OK（本轮未改 Stage 3 代码） |
| `cargo test -p kosuzu-patch-core --release` | 1 test OK（composite named braces） |

### 10.5 Android 14 模拟器安装与验证（emulator-5554）

- 前置：开发模拟器 695.61 MB 下载已完成；`scripts/dev/game_data.sh backup stage4_full` 已保存全量备份 970,366,976 B（`_local/dev_backups/stage4_full.tar` + `.keystore.sqlite` 86,016 B + `.uid`=10196），并保存 AVD 快照 `stage4_full`（23:16:11）。
- `adb -s emulator-5554 install -r _local/stage4/prod_v2/patched_stage4_fixes.apk` 成功（lastUpdateTime 2026-12-27 23:59:22，版本 2.1.0/2092）；安装后 `/data/data/com.dena.a12026801` 与 `/data/media/0/Android/data/com.dena.a12026801` 属主仍为 **10196**，原账号/下载数据未清。
- 启动日志：wrapper JNI_OnLoad begin → original 0x10006 → init returned 1 → module start → libil2cpp/libunity build-id ok → `pack ok: entries=33953 display=15831 template=18122 protected=1040 source_set=13363674107514495733` → 4 hooks installed → `ACTIVE adapter=dankagu-android-2.1.0-2092-arm64 hooks=4 translation=enabled`。
- 运行验证：单次会话记录 10,626 次 `apply template`；关键日志包括 `女主角养成`、`女主角养成在满足以下条件后解锁。`、`女主角`、`俱乐部`、`社团`、`强化的紫铃`、`情感开花的宝珠`、`浪漫开花的至宝`、`潇洒开花的至宝`、`确认已持有的道具吧`、`干劲消耗设置`、`神乐`、`正在确认商店信息` 等；旧 v1 未覆盖的“干劲消耗设置:神乐”冒号拼接标题现实际显示完整中文。
- 截图回归（本地临时截图，不提交）：标题页右上“版本 2.1.0”；首页“剩余3次”“剩余 00:00”与中文对话；神乐设置弹窗（音符特效、御灵爆发特写、详情/简易等全中文）；干劲消耗设置弹窗全中文；道具列表（铜鼓/银鼓/金鼓、Ura Kagura解锁券、恢复干劲说明）全中文；关卡选择页头“关卡选择/筛选/登场”等中文。角色菜单菱形按钮、首页底部主按钮等**图片内嵌文字仍为日文**（属于范围外图片字）。
- 错误扫描：该次会话完整 `logcat` 无 `Curl error`/`UNITYTLS`/`FATAL EXCEPTION`/`SIGSEGV`/`10017`；重启后标题与联网加载正常。设备回归为初步 UI/联网验证，未重跑 695.61 MB 全量下载。

### 10.6 未完成：剧情脚本对话仍未翻译

- 开场台词等**不在** master 快照（`MessageMap`/raw 表）中，故不在 15,831 条范围；最早完整旧日志显示剧情确实经过 TMP hook，但 `ComMesDisp` 会逐字送入带 TMP 前缀（`<line-height=1.8em><voffset=.85em><size=100%>　</size></voffset><space=-1em>`）的递增部分串，且原文整串不在 display 哈希表，因此 v1/v2 均未命中。
- 已定位：`ComMesDisp.InitDispStart` RVA **0x2397B58**（prologue words `0xd100c3ff 0xfd000be8 0xa901fbfd 0xf90017f3`；参数 x0=this、x1=托管字符串、w2=iRuby、s0=speed；调用 `SearchRubyTag` 0x2397BD8；字段 m_TextMessage@0x10、m_TextLengthMax@0x18、m_TextLengthNow@0x1C、m_fDispSpeedFrm@0x24、m_isRuby@0x48）。显示链：`GameUiEventScriptMain.SetMainWindowTextReq`（0x290C8D8/0x290C8F4）→ `ComMesDisp.InitDispStart`；`GetTextMessage` 0x2398604 → `AdvMessageBoxDisp.SetMessage` 0x2D5E5D0 → `UIWrapperTextMeshPro.set_text` 0x263C8C4 → TMP。
- 计划：新增第 5 个原生 hook 到 `InitDispStart`，在逐字引擎启动前把完整源串用 display 翻译替换（译文长度变化时由类型机按新串运行）；同时建立剧情脚本语料的提取→翻译→KZTP 管线。脚本来源：`GameEventScriptPlay.ContLoadScript` 0x2F0AC2C 构造脚本路径 → `RawFileProvider.LoadRequest` 0x1EEEEB8 → `<Co_LoadFromStorage>d__13.MoveNext` 0x193A660（`AssetPathProvider.GetPlatformAssetPathEntry` 0x292A73C、`GetLocalHashedPath` 0x292E56C、`CriFsUtility.LoadFile`、`EncryptorManager.GetDecryptor` 0x25B6058）；解密密钥按 `DownloadOption` bit 0x10：clear→registry 2002，set→registry 1003；salt=`DownloadOption & 0xfff`。全量备份 tar 直接 grep 未命中明文（加密/压缩），语料提取方案待实现。**v2 不包含剧情译文。**

### 10.7 其他遗留

- 无占位符纯代码拼接的运行时字面量（例如队伍名中的片假名名词加数字 1..4、带点省略号变体等）仍未覆盖；`GetMessageByLabel` 全量模板已覆盖走 label 的动态文本。
- 160 条 `protected_substring_changed` 与 13 条 `kana_remaining` 复核结论同 v1（受保护歌名/版权/角度标签 token/短词巧合）；新增中文译文里“俱乐部”替换后无残留“社团”误用（仅 Circle 精确源 1 条为“社团”）。


## 11. 2026-12-28 v3 术语修订：Heroine 由“女主角”改译为“少女”

用户指出“女主角”译法不自然，确认其原文为片假名 Heroine，并选定统一改译为“少女”（如少女养成、少女碎片、少女列表、少女升华）。

- 规则：`payload/translations/term_replacements_zh_Hans.json` 新增 `heroine_term_to_shaonu`（`女主角`→`少女`，display/template 两层）；**仅对 v2 payload 应用本次新增规则**（避免重放既有的 Club/Circle 非幂等规则），并使用 `_local/stage4/prod_v2/inventory.json`（含全量 label 源映射）。替换报告 `_local/stage4/prod_v3/replace_report.json`：33,953 条扫描，487 条变更（display 215、template 272）、567 处（display 255、template 312），变更后残留“女主角”为 0，且每条均经 `validate_display_pair` + `validate_extra_tokens` + template 语法校验。
- 样式文档 `docs/TRANSLATION_STYLE_GUIDE.md` 同步改为“少女：可培养的东方角色（Heroine，源词 `ヒロイン`）；少女碎片、少女养成”；相关条目“少女升华分解”“召唤少女”已同步。`docs/TRANSLATION_WORKFLOW.md` 补充规则非幂等提示。
- 当前载荷 `payload/translations/zh_Hans.json`：33,953 条（15,831 display + 18,122 template），6,916,810 B，SHA-256 `c07283e63d97b44945df18e2e4ac0c46a0938e49fffb975fc8b0d6998c7030a2`；字形审计（Noto Sans CJK SC Regular）：33,953 条 / 597,303 去重码点 / 缺字 0（`_local/stage4/prod_v3/glyph_audit.json`）。
- KZTP v1 `_local/stage4/prod_v3/payload/kosuzu_zh_hans.bin`：3,981,688 B，SHA-256 `41f5935b4f26a5f0767730fc1a27933089d62e1d0616dd94716978793ff6063a`，source_set_id `1260360269448448028`，CRC32 `2154911610`，display 15,831 / template 18,122 / protected 1,040。
- Bundle `_local/stage4/prod_v3/bundle`：id `dankagu-zh-hans-2092`，version `0.3.0`，`bundle create`/`bundle verify` 通过；本地补丁 APK `_local/stage4/prod_v3/patched_stage4_v3.apk`：113,067,904 B，SHA-256 `9b06649f05ddd740099ab33e22eefb45b9707c381becf8787509b3f0e29c6cfd`，CLI `verify`：`valid=true`、5 files、v1/v2/v3 签名 true；使用同一本机密钥（key_id `168b87d6…`）。
- Android 14 模拟器 `emulator-5554`：`adb install -r` 成功（10:39:01），UID 仍为 **10196**，`/data/media/0/Android/data/com.dena.a12026801` 约 1.1G 数据保留；启动日志 `pack ok: entries=33953 display=15831 template=18122 protected=1040 source_set=1260360269448448028`、4 hooks installed、`ACTIVE adapter=dankagu-android-2.1.0-2092-arm64 hooks=4 translation=enabled`；完整 logcat 扫描无 `Curl error`/`UNITYTLS`/`FATAL EXCEPTION`/`SIGSEGV`/`10017`；日志显示“少女碎片”等新译名已应用，启动后进入个人资料页/首页弹窗，界面中文正常（个人资料页显示“个人资料”“称号”“更改”“队伍确认”等；首页“连奏大奖赛指南”弹窗中文）。图片内嵌字与尚未实现的剧情脚本对话不在本次修订范围。

## 12. 2026-12-28 v4：全量剧情脚本对话翻译与运行时实装

### 12.1 剧情语料与工作台

- 剧情脚本并非 master tar 成员，而是独立下载的加密资源：共定位并解密 **1,543** 个脚本（`/common/scenario/**`）；排除 `evtest*` 与 `_999_` 后纳入 **1,398** 个脚本 / 67,706 文本行 / 56,467 条唯一日文行 / 22,376 个 TALK、1,445 个 TALK_SD、21,985 个 SET_CARD_TEXT、1,072 个 INFO_BOARD 等块；317 个唯一说话人（86 个已有译文，231 个待译）。原始/解密脚本仅保存在 gitignored `_local/stage4/story/`。
- 解密：资源 `DownloadOption` bit `0x10` 选择 XorShift 注册表（clear→2002，set→1003），salt=`DownloadOption & 0xfff`，seed=`salt & 0x7fffffff` spin 13 生成 512 字节表，`Coef=(Next()&0xf)+3`、`Offset=(Next()&0x1f)+1`，`data[i]^=table[((salt+i)*Coef+Offset)&511]`；gzip→tar 内为单个 `<name>.bytes`。
- 工具 `tools/story-prod/`：`extract_story.py`（工作台 `_local/stage4/story_prod/`：inventory、`batches/storyline_001..142` 共 56,446 条 + `storyspeaker_001` 231 条 = **143 批 / 56,677 条**，每批≤400 条，schema 与 Stage 4 批次兼容）、`validate_story_result.py`（对齐数组 schema `kosuzu.story_batch_result.v1`，复用 `pack.validate_display_pair` 与额外替换符校验，保护专有名词精确原文）、`audit_story_results.py`、`merge_story.py`。Ruby 注音按既有规则转小写带调号拼音；TMP 标签、换行与边缘空白必须原样保留。

### 12.2 翻译与合并结果

- 143/143 批、**56,677** 条全部完成并严格校验 **0 errors**；警告 597 条全部人工复核为良性误报：`protected_substring_changed` 559（多为 2–4 假名短受保护词如 つか/つね/ごくう/にもし/あいに/ともー/により 出现在普通词中）+ `unchanged_jp_source` 38（共有汉字/短词）。
- `merge_story.py --work-dir _local/stage4/story_prod --base payload/translations/zh_Hans.json --out _local/stage4/prod_v4/payload/zh_Hans.json --report ...`：新增 display **56,677**，base display 33,953，总条目 **90,630**（display **72,508** + template **18,122**）；protected **1,040**；0 冲突。
- 仓库 `payload/translations/zh_Hans.json`：18,239,251 B，SHA-256 `06bbc17646713ebc67d68bc7883693ce8f48555117f49eeb32ddee70f32df35f`，90,630 条；合并用 source cache `_local/stage4/prod_v4/source_cache.json` 共 74,161 个源哈希（prod 17,484 全部包含在剧情缓存中，0 冲突）。
- 字形审计（Noto Sans CJK SC Regular）：**90,630 条 / 1,525,046 个去重码点 / 缺字 0**（`_local/stage4/prod_v4/glyph_audit.json`）。
- KZTP v1 `_local/stage4/prod_v4/payload/kosuzu_zh_hans.bin`：**9,973,866 B**，SHA-256 `b6fa5e10d8df6f2182619fc9824ba51d83849c14c4cdf1f5f45c362e14ba5a70`，`source_set_id` `17615590073396698752`，CRC32 `3687335123`，display 72,508 / template 18,122 / protected 1,040，`skipped_protected` 为空。

### 12.3 第 5 个原生 hook：`SetCommandList`

- 实际采用入口：`XeApp.Game.GameEventScriptCommandList.SetCommandList(XeSys.Net.StringDownloadFile)`，RVA **`0x2efbaa0`**，prologue `d10343ff a9077bfd a9086ffc a90967fa`；adapter hook id `set_command_list`（kind 4，`kHandlerSetCommandList`），`KNOWN_HOOKS` 扩展为 5 项，`REQUIRED_HOOKS` 仍为原 4 项以兼容旧 adapter。运行时修改 `StringDownloadFile.mStringData`（`file+0x10`）为 `il2cpp_string_new_utf16` 新串并用 `il2cpp_gc_wbarrier_set_field` 写屏障；成功日志 `apply story: lines=%u speakers=%u bytes=%u`（kind 0x84），缺失导出时告警并禁用该 hook（不破坏原 4 个 hook）。
- `native/kosuzu_patch/core/story_script.{h,cpp}`：按行扫描整份脚本、保留 CRLF/指令与未知行，仅替换 TALK 说话人与文本块（display 精确哈希查找），容量上限 source×4+1024，无变更或溢出返回 false。`tests/host/test_story_script.cpp` 13 checks；clang/Python 交叉校验 1,398 脚本 / 67,706 行 / 22,376 speakers **0 mismatch**。
- 原生模块 `_local/stage2/build_native/libkosuzu_patch.so`：**225,536 B**，SHA-256 `7bc256e88cf3a83575bcd0e439a8bf89abc268e25dab814c339b24cec306d3a7`；wrapper 15,040 B/`7473eab2…` 未变；adapter `payload/adapters/dankagu_android_2.1.0_2092_arm64.json` 3,543 B，SHA-256 `11d169b6cd45d1fbefad679745c5d85e89bcb11295b0c31517a683a73079ec71`。

### 12.4 Bundle、APK 与模拟器验收

- Bundle `_local/stage4/prod_v4/bundle`：id `dankagu-zh-hans-2092`，version **`0.4.0`**，5 个角色文件（adapter 3,543 B / module 225,536 B / wrapper 15,040 B / translation 9,973,866 B / font 21,996,998 B SHA-256 `681263c5…`）；`bundle create` 与 `bundle verify` 通过（90,630 条，CRC32 `3687335123`）。
- 本地补丁 APK `_local/stage4/prod_v4/patched_stage4_v4.apk`：**115,917,639 B**，SHA-256 `6be9d6df680ace01ee075c7aafc75234a7809fd3b7ed78608aef4ebf48230fef`；使用同一本机密钥（key_id `168b87d6…`）；CLI `verify` 与 `apksigner` 均确认 v1/v2/v3 签名、5 files、`valid=true`。
- Android 14 模拟器 `emulator-5554`（AVD `kosuzu_api34`）：实装前已做全量备份（`stage4_full_v3_3g.tar`，2.9G / 30,340 entries）与快照 `stage4_full_v3_3g`；`adb install -r` 覆盖安装成功，**UID 仍为 10196**，`/data/media/0/Android/data/com.dena.a12026801` **3.0G** 数据保留。启动方式使用 `am start -n com.dena.a12026801/jp.co.xeen.xeapp2.CustomPlayerActivity`（`monkey -p` 返回 -5 无效）。
- 启动日志：`pack ok: entries=90630 display=72508 template=18122 protected=1040 source_set=17615590073396698752`；`ACTIVE adapter=dankagu-android-2.1.0-2092-arm64 hooks=5 translation=enabled`；完整 logcat 无 `Curl error` / `UNITYTLS_X509` / `FATAL EXCEPTION` / `SIGSEGV` / `10017`，联网、玩家数据与活动信息加载正常。
- 界面验收：标题「版本 2.1.0」；首页/教程「幻想乡是什么？」中文；剧情列表标题「剧情／选择剧情吧」、章节「第1章／第2章」、状态「已解锁」「已读数量」、主线标题「被托付的幻想乡」、剧情对话旁白「也不着急。慢慢来吧。」「我的爱好就是收集道具。」；阅读弹窗「阅读主线故事／稍后／无语音阅读／带语音阅读」。进入第 1 章开场 `apply story: lines=11 speakers=0 bytes=2034`，画面显示简体中文「哎呀……？是从哪里迷路进来的呢？」「这种地方居然会有猫来。」→「好像没那个时间了。你看。」；随后切入另一脚本 `apply story: lines=47 speakers=25 bytes=9746`，证明说话人与文本块替换均可运行。首页/章节大图按钮等**图片内嵌字仍为日文**（不在范围）。
- 测试合计：host 82 + music-part 113 + story-script 13；translation-prod 19；story-prod 11；census 9；stage3 11 + adapter-gen 7；Rust 1；全部通过。未做逐条母语人工审校与长时 atlas 压测；v4 之后的剩余未覆盖项为图片内嵌字、服务器动态公告、WebView、少量无占位符运行时字面量。

## 13. 2026-12-28 v5/v6：拼音注音移除、剧情文案风格润色与换行整理

### 13.1 v5 去拼音 ruby

- 用户在模拟器验收发现带注音对白中拼音与正文重叠，要求完全移除拼音（m10818）。诊断：v4 译文包 90,630 条中有 1,303 条含 `<style=`，其中 1,302 条为假名 ruby 转写的小写带调拼音（1,225 display + 78 `Character_NameDispText_N` template）；另 1 条为原文 `<style=p1>・</style>` 强调点，保留语义并为字面 `·`，不是拼音。
- 新增 `tools/translation-prod/strip_pinyin_ruby.py`：按 schema 清理 `kosuzu.translations.v1`、`kosuzu.story_batch_result.v1`、`kosuzu.translation_batch_result.v1`，移除含拉丁字母的 `<style=pN>…</style>` span、保留强调点；扫描 227 文件、变更 96 文件 / 2,526 字段（payload 1,302；story results 1,147；`ruby_001` 77）。备份位于 `_local/stage4/backup_pinyin_removal/`。
- Python/Rust/C++ 三端校验器同步：`build_translation_pack.py`、`kztp.rs`、`text_validator.cpp` 均允许译文省略整个 style span、比较标签时忽略 style span、拒绝译文中的拼音注音 span，模板语法同样拒绝拼音；新增对应测试。v5 KZTP 9,891,314 B / SHA-256 `0e14a60ee1398837751707c4e6e375b6ec17b0f272f40d21945454242b755f71`，bundle v0.5.0，APK 115,893,963 B / SHA-256 `f5f45763ff990be4373c04f458a5d87b02276fe275db307e89d6c3a7d99ab1fb`；模拟器覆盖安装后网络正常、无拼音重叠，用户确认修复（m11160）。最终全包扫描：`<style=` 与拼音均为 0。

### 13.2 v6 剧情文案风格润色（style pass）

- 范围：全部 143 批 / 56,677 条剧情台词与角色名（`storyline_001..142` + `storyspeaker_001`），以 v5 去拼音后的结果为 `current`，在 `_local/stage4/story_style` 工作台独立输出结果；原文与中间结果仅存 `_local/`。生产遵守同时最多 5 个翻译子智能体、仅在旧任务完成后补位的约束（m09975/m11160）。
- 标准见 `docs/TRANSLATION_STYLE_GUIDE.md` §6/§8：信达雅、角色口吻区分、去翻译腔、中文引号 `“”`/`‘’`、省略号 `……`（禁止 `……。`）、破折号 `——`、中文标点后不加空格；同时硬性保留 TMP 标签（禁止任何 `<style=`）、占位符、`@N`/`?N`、`$` 指令、URL、受保护专名原文、字面首尾空白，单条结果不得含换行。结果由 `validate_story_result.py --forbid-style-tags` 逐批校验、`audit_story_results.py --forbid-style-tags` 全量严格审计。
- 143/143 批完成并独立校验 0 errors；最终全量审计 **56,677 条 / 0 errors / 594 warnings**（`protected_substring_changed` 559 + `unchanged_jp_source` 35），全部为短假名或共有汉字造成的良性误报，已人工复核（`/tmp/kp_style_audit_final.json` 为本地临时报告）。
- 标点规范化工具 `tools/story-prod/normalize_style_punctuation.py`（幂等）：`……。`→`……` 11 个文件 / 144 项 / 144 处；移除中文标点（含闭引号/闭括号）后紧跟的全角空格 `\u3000` 128 个文件 / 4,849 项 / 5,023 处，严格保留字面首尾空白；规范化后重新全量审计仍为 143/143、0 errors。润色后 story batch 结果中 `……。`、`「」『』`、`<style=`、`...` 与换行残留均为 0（字面首尾空白按规则保留）。
- 注：最终 90,630 条全包中仍存在少量来自 master 基线（非剧情 style pass 范围）的旧标点/直角引号/曲名省略号，例如 `……。` 28 条（display/template 成对）、标点后全角空格 456 条、直角引号 1,562 条、`...` 2 条（曲名）；本次未对非剧情 UI/法律/内容原文做全局标点改动。

### 13.3 角色语音气泡换行与剧本多行块合并（零翻译量）

- 角色语音气泡：`tools/translation-prod/reflow_bubble_newlines.py` 仅处理来源为 `CharacterVoiceMotionText-1.raw`、`CharacterVoiceMotionText-2.raw`、`CharacterParameter.raw` 的 display 条目。规则：上一行译文以句末标点 `。！？…`（忽略尾随空白、闭引号与 TMP 标签）结束时保留换行，否则视为句中硬换行并移除，由 TMP 自动折行；同时清理断行边界空白、气泡内全角空格与 `……。`。预览基准输入 4,693 条，变更 3,225 条，移除硬换行 4,030 处、保留句末换行 3,078 处，去除 `……。` 246 处，处理后仍有换行的条目 2,889 条（均保留的句末换行）；报告 schema `kosuzu.bubble_reflow_report.v1`。
- 剧本多行块：`native/kosuzu_patch/core/story_script.cpp` 对 `TALK`、`TALK_SD`、`SET_TALK_POPUP` 块（2–16 行）逐行应用同一句末标点规则：逐行拼接并保留/移除断行，按合并后的行数改写块头 count（保留换行数+1）；任一行缺失译文、译文含嵌入换行或输出超容量时回退逐行替换，不破坏原脚本。TALK 说话人仍按 display 查表翻译。`tests/host/test_story_script.cpp` 扩展为 18 checks，覆盖句中合并、句末保留、三行块、缺行回退与超容量回退。
- 文档与工具：`docs/TRANSLATION_STYLE_GUIDE.md` §2/§4/§6/§8 与 `docs/TRANSLATION_WORKFLOW.md` §8 已同步；新增 4 个工具（`strip_pinyin_ruby.py`、`reflow_bubble_newlines.py`、`prepare_style_workbench.py`、`normalize_style_punctuation.py`）与相应测试。

### 13.4 v6 最终产物、测试与模拟器验收

- 合并：`merge_story.py --work-dir _local/stage4/story_style --results-dir _local/stage4/story_style/results --base _local/stage4/prod_v6/base_master_v3.bubble_preview.json --forbid-style-tags`，143 批 / 56,677 条全部并入，无冲突；新 display 56,677 + 基线 33,953 = **90,630 条**（display 72,508 / template 18,122；protected 1,040），594 条警告与审计一致。
- 仓库 `payload/translations/zh_Hans.json`：18,226,075 B，SHA-256 `59338dcc73773a68aa504d3d4002dbd8010caf51e77348000e18dc06f8ae704c`，90,630 条；源缓存沿用 `_local/stage4/prod_v6/source_cache.json`。
- 字形审计（Noto Sans CJK SC Regular）：**90,630 条 / 1,498,930 个去重码点 / 缺字 0**（`_local/stage4/prod_v6/glyph_audit.json`）。
- KZTP v1 `_local/stage4/prod_v6/payload/kosuzu_zh_hans.bin`：**9,909,438 B**，SHA-256 `bc469644225c06609c2178b24078d1dd82aeb2fe8462b2bb38aa6b5662aa736b`，`source_set_id` `13650252762148322182`，CRC32 `2881304828`，display 72,508 / template 18,122 / protected 1,040，`skipped_protected` 为空。
- Native 模块 `_local/stage2/build_native/libkosuzu_patch.so`：**242,584 B**，SHA-256 `802fbfab71f1207f53f6884f24c77c5373335cd8417d5a6d234fc10fb18cc796`；wrapper 15,040 B / `7473eab2…` 未变；adapter 3,543 B / `11d169b6…` 未变；字体 `common.xab` 21,996,998 B / `681263c5…` 未变。
- Bundle `_local/stage4/prod_v6/bundle`：id `dankagu-zh-hans-2092`，version **`0.6.0`**，5 个角色文件，`bundle create`/`verify` 通过。本地补丁 APK `_local/stage4/prod_v6/patched_stage4_v6.apk`：**115,926,192 B**，SHA-256 `db8e6268a10a9e1552c562ccfd945c49eb3afabfea54a344c34aa17116c09a2e`；CLI `verify` 报 v1/v2/v3 均 true、5 files；`apksigner` 验证 v1/v2/v3 通过，签名证书 SHA-256 `078b07a26595817eb0b9a196167377d6a169636b5275a3f3c8dacbf992282857`。
- 模拟器 `emulator-5554`：最终 APK `adb install -r` 覆盖安装，**UID 10196** 与外部数据 **3.0G** 保留；启动日志 `pack ok: entries=90630 display=72508 template=18122 protected=1040 source_set=13650252762148322182`、`ACTIVE adapter=dankagu-android-2.1.0-2092-arm64 hooks=5 translation=enabled`，完整 logcat 无 Curl/UNITYTLS/FATAL/SIGSEGV/10017，活动信息加载正常。
- 实机排版验收：首页角色气泡（庭渡久侘歌）由原先 4 行碎断变为两行自然排版（「虽说都是鸡，但我是庭渡的神。」换行「姑且也算是相当了不起的立场呢。」，首句句号后换行保留）；主线第 1 章开场显示「哎呀……？这是从哪里迷路进来的呢？」（原标点后的全角空格已去除，无拼音、无重叠）并保留句末换行「这种地方居然会有猫来。」；后续对白「复兴起来，可以吗？用你的双手。」等中文自然；story 日志 `apply story: lines=11 speakers=0 bytes=2038`、`apply story: lines=47 speakers=25 bytes=9734`。首页/章节大图内嵌按钮文字仍为日文（不在范围）。
- 测试合计：host **89** core + **113** music-part + **18** story-script；translation-prod **27**；story-prod **16**；census **9**；stage3 **11** + adapter-gen **7**；Rust **2**，全部通过。未做逐条母语人工审校与长时 atlas 压测。

## 14. 2026-12-28 v7：补漏项目名、默认队伍名与“幻想回归”数字统一

### 14.1 缺失翻译审计

- 依据 master 快照审计（17,484 条唯一日文值，减去 1,040 条受保护值）：v6 译文包未覆盖的非保护字符串共 613 条，其中 600 条为仅作 Yomi 读音的 aux 条目、7 条为内部非显示值、6 条为可显示项目名被同一源值上的 Yomi label 误归类为 `aux_reading` 而漏翻。
- 补译 6 条项目名：`ぼんぼり`→灯笼、`ししおどし`→添水、`かまど`→灶台、`こいのぼり`→鲤鱼旗、`のれん`→暖帘、`黒球`→黑球；对应模板 label 一并绑定（如 `ClubObjectItem_Name_140100`、`SpotObjectItem_Name_60100`、`CharacterParameter_Name_800`、`Heroine_Name_137` 等）。
- 默认队伍名 `パーティ1`…`パーティ10` 为运行时字面量，不在 master 快照中；v6 无对应 display 项，模拟器文本日志确认界面直接显示 `パーティ1`。v7 新增 10 条 display 译文 `队伍1`…`队伍10`，不依赖队伍创建环境或存档中的旧名字；已有自定义队名不会被改写。
- “幻想回归”系列数字统一：源文 `幻想回帰 参`（display 源哈希 `84613fef2d438cefa38073b451fb784b9e8fa111853e6466c57223ea8144b497`，模板 label `Shop_ShopName_106`）译文由“幻想回归 其三”改为“幻想回归 叁”；`壱`/`弐` 此前已为“壹”/“贰”。

### 14.2 工具与测试

- 新增 `tools/translation-prod/apply_additions.py`（schema `kosuzu.translation_additions.v1`，报告 `kosuzu.translation_additions_report.v1`），以本地 additions 清单向既有 payload 幂等追加 display/template 条目；校验 `validate_display_pair`、额外 token、模板语法与重复冲突。
- `tools/translation-prod/prepare_inventory.py` 修正主分类逻辑：同一源值存在非 `aux_reading` 类别时不再被纯 Yomi 类别遮蔽（`test_yomi_label_does_not_hide_displayable_item_name`）。
- 本地 additions 共 16 条（6 项目名 + 10 默认队伍名），基于 v6 的 master-only 基线（33,953 条）生成 33,983 条（display 15,847 / template 18,136；新增 display 16、template 14）；再用 `replace_terms.py` 应用数字修订规则（2 条）。
- 测试：translation-prod 30 项通过（新增 `test_yomi_label_does_not_hide_displayable_item_name`、`ApplyAdditionsTests`）；其余宿主/剧情/普查/Stage 3/Rust 测试同 v6 并全部复跑通过。

### 14.3 v7 最终产物与模拟器验收

- 合并：`merge_story.py --work-dir _local/stage4/story_style --results-dir _local/stage4/story_style/results --base _local/stage4/prod_v7/base_master_v3.fixed.json --out _local/stage4/prod_v7/payload/zh_Hans.json --forbid-style-tags`，143 批 / 56,677 条剧情译文全部并入，0 冲突；总计 **90,660 条**（display **72,524** / template **18,136**；protected 1,040；594 条良性告警）。
- 仓库 `payload/translations/zh_Hans.json`：18,230,631 B，SHA-256 `ac5d5940e60d58fc691e9e064349cc9cb6d6f2c6c357de55c52e8072d8ef3351`；源缓存 `_local/stage4/prod_v7/source_cache.json` 补齐 10 条默认队伍名后共 74,171 个源哈希。
- 字形审计（Noto Sans CJK SC Regular；需普通 `python3` 以加载 fontTools）：**90,660 条 / 1,499,001 个去重码点 / 缺字 0**（`_local/stage4/prod_v7/glyph_audit.json`）。
- KZTP v1 `_local/stage4/prod_v7/payload/kosuzu_zh_hans.bin`：**9,911,444 B**，SHA-256 `5488290f86e388b0ce9a72ca29699498f4a27c5d6304015fc8d6c4be823de92d`，`source_set_id` `17345884320347879598`，CRC32 `1539188213`，display 72,524 / template 18,136 / protected 1,040。
- Bundle `_local/stage4/prod_v7/bundle`：id `dankagu-zh-hans-2092`，version **`0.7.0`**，5 个角色文件；native module、wrapper、adapter、font 与 v6 相同（`802fbfab…` / `7473eab2…` / `11d169b6…` / `681263c5…`）。APK `_local/stage4/prod_v7/patched_stage4_v7.apk`：**115,926,708 B**，SHA-256 `c19810aac931f721c2269c7152caacfb1525beb2c01c4ee110f1e88ac298bdee`；CLI `verify` 为 valid=true、5 files、v1/v2/v3 均 true。
- 模拟器 `emulator-5554`：`adb -s emulator-5554 install -r` 覆盖安装成功，UID 10196 与 3.0G 数据保留；日志 `pack ok: entries=90660 display=72524 template=18136 protected=1040 source_set=17345884320347879598`、`ACTIVE adapter=dankagu-android-2.1.0-2092-arm64 hooks=5 translation=enabled`，启动活动信息加载正常，无 Curl/UNITYTLS/FATAL/SIGSEGV/10017。实机确认：队伍选择界面显示“队伍1”；商店显示“幻想回归 叁”与“幻想回归 贰”；启动加载项目名日志出现“添水”等新译名。首页顶部与底部图片内嵌按钮仍为日文（不在范围）。

### 15.1 v8 术语替换与 UI 图标诊断

- 用户决定：全局“俱乐部”→“同好圈”；仅本地化截图指定的 3 组烘焙图标文字（首页顶部 3 标签、编辑栏 7 标签、底部 6 圆钮），保持原颜色/字号/描边；“ガチャ”按钮译为“梦见签”；取消跨平台 GUI，只保留跨平台 CLI（计划文档同步改写）。
- 术语规则 `_local/stage4/prod_v8/club_rules.json`：`{id:"club_to_tonghaoquan", replace:"俱乐部", with:"同好圈", source_contains:["クラブ"], layers:["display","template"]}`；扫描 90,660 条，变更 **368 条 / 428 处**（display 100 条、template 268 条），保留 12 条“秘封俱乐部”（源为 `秘封倶楽部` 的 6 组 display+template，规范专有名词不替换）。规则追加为 `payload/translations/term_replacements_zh_Hans.json` 第 10 条。
- 诊断：这 17 个按钮文字不走 TMP/MessageMap，而是烘焙在 Texture2D 中；不经第 1–5 个文本 hook，且 uGUI 实际渲染的是 SpriteAtlas 打包图（`c_ui/img.xab` 内 `sactx-0-2048x2048-ETC2-pack_c_ui-bcd7d845`，`hako/img.xab` 内 `sactx-1-1024x1024-ETC2-pack_hako-44a8d0bb`）。只改独立 Texture2D 的首版 APK（`5b057c80…`）在模拟器不生效，必须按 Sprite 的 `m_RenderDataKey` 在 SpriteAtlas `m_RenderDataMap` 找到 `atlasRectOffset`，把重绘像素写入打包图矩形，仅回写改动像素覆盖的 16 字节 ETC2 块，其余字节逐字节保留。
- 工具 `tools/ui-localization/localize_ui_images.py`（schema `kosuzu.ui_image_localization.v1`）：使用 `_local/stage1/NotoSansCJKsc-Regular.otf`，按原字色/视觉字高/描边/居中重绘；输入原始解密 bundle `c_ui`（2,075,744 B，SHA-256 `e3926741…`）与 `hako`（2,781,946 B，SHA-256 `b1628bbb…`），输出 `_local/stage4/prod_v8/ui_built/layout_c_ui_img.xab`（2,085,923 B，SHA-256 `6fec6d99c218802d5f6f19ee2c2701c7018edda0f0d7511cd241766e639014a1`）与 `layout_hako_img.xab`（2,791,829 B，SHA-256 `eca3332a4acd833d395279ef33d178871c76f757d2afdecfe7d259afd9828cde`），报告 `_local/stage4/prod_v8/ui_localization_report.json`（17 个目标，c_ui 10 / hako 7，全部写入 SpriteAtlas 打包图块）。
- 17 个映射：`btn_c_ui_hako_1..4` = 编辑/剧情/同好圈/剧情；`btn_c_ui_home_br_1..6` = 弹幕神乐/箱庭/外出/角色/梦见签/商店；`btn_hako_obj_1..6,8` = 装饰物/角色/主题/一键收纳/我的预设/主页设置/主页BGM。未在截图内的 `btn_hako_obj_5`（ナカヨシクラウド）、`_7`（クラブセット）及右侧小图标不改。

### 15.2 运行时覆盖实现

- 原生第 6 个 hook：`AssetBundleProvider.IsEmbeddedBundle`（RVA `0x292a504`，prologue `a9bd7bfd f9000bf5 a9024ff4 910003fd`，adapter id `is_embedded_bundle` / kind 5，RVA 由 `adapter-gen` 校验通过、6 hooks）。原版返回 true 保持；否则仅当 `layout/c_ui/img.xab` 或 `layout/hako/img.xab` 在补丁 APK 中确实存在时返回 true，使原版 `LoadRequest` 走 `Co_AsyncLodingFromStreamingAsset` → `AssetBundle.LoadFromFileAsync` 读取内嵌文件。新增 `platform::asset_exists` 检查 APK asset，日志 `ui overrides: c_ui=present hako=present`、`ui override embedded: layout/...`。
- 补丁器：`crates/patch-core/src/bundle.rs` 新增可选角色 `ui_c_ui_img`（`ui/layout/c_ui/img.xab` → `assets/layout/c_ui/img.xab`）与 `ui_hako_img`（`ui/layout/hako/img.xab` → `assets/layout/hako/img.xab`），bundle 角色 5→7（可选角色校验 `UnityFS` 魔数）；`patcher.rs` / `apk.rs` 以 ZIP STORED（method 0）替换或追加，verify 统计 7 个文件；CLI `bundle create` 新增 `--ui-c-ui-image` / `--ui-hako-image`；Stage 3 测试新增可选 UI 角色用例（12 项通过）。不触碰 `AssetBundleProvider.LoadRequest` 的路径拼接、联网下载与校验逻辑。

### 15.3 v8.1 最终产物与模拟器验收

- 合并后 90,660 条（display 72,524 / template 18,136；protected 1,040），`payload/translations/zh_Hans.json` 18,230,631 B，SHA-256 `67ac61f1fb99a8b7d3ab2266e8eb560a1b5cbac0f5a37b100dd085765a6f1f09`；字形审计 **90,660 条 / 1,499,001 去重码点 / 缺字 0**（`_local/stage4/prod_v8/glyph_audit.json`）。
- KZTP `_local/stage4/prod_v8/payload/kosuzu_zh_hans.bin`：**9,911,444 B**，SHA-256 `0aece5efbf0099465da569e90df93b9bfef65b070df33235f3204ad20a568fa2`，`source_set_id` `13985206876550151488`，CRC32 `466499326`，display 72,524 / template 18,136 / protected 1,040。
- 原生模块 `_local/stage2/build_native/libkosuzu_patch.so` **251,864 B**，SHA-256 `dbe4729b88b2d17dcc7079d00164a6617c6dbe87d32aa52592cf6dfd3150eaf8`；adapter `payload/adapters/dankagu_android_2.1.0_2092_arm64.json` 6 hooks（3,994 B，bundle 内 SHA-256 `b0ad8614…`）；wrapper `7473eab2…`；font `681263c5…`。
- Bundle `_local/stage4/prod_v8/bundle` **v0.8.1**（7 个角色文件）；APK `_local/stage4/prod_v8/patched_stage4_v8.apk` **118,732,531 B**，SHA-256 `6bd1330766d366efbe098c9bb27b4a31b1a71fef2a821392550fe95ae76c8884`；CLI verify valid=true、7 files、v1/v2/v3 true；apksigner v1/v2/v3 与证书 SHA-256 `078b07a2…` 通过。
- 模拟器 `emulator-5554`：`install -r` 覆盖安装保留 UID 10196 与约 3.0G 数据；启动日志 `pack ok: entries=90660 display=72524 template=18136 protected=1040 source_set=13985206876550151488`、`ui overrides: c_ui=present hako=present`、`ACTIVE adapter=dankagu-android-2.1.0-2092-arm64 hooks=6 translation=enabled`，随后出现 `ui override embedded: layout/c_ui/img.xab` 与 `layout/hako/img.xab`；无 Curl/UNITYTLS/FATAL/SIGSEGV/10017。实机截图确认首页顶部“编辑/同好圈/剧情”、底部“商店/梦见签/角色/外出/箱庭/弹幕神乐”以及编辑栏“主页设置/主页BGM/装饰物/角色/主题/一键收纳/我的预设”均为中文，颜色/字号/描边贴合原图标；剧情与联网正常。
- 测试：host 89 core + 113 music-part + 18 story-script；translation-prod 30；story-prod 16；census 9；stage3 12 + adapter-gen 7；Rust 2；全部通过。


## 16. 2026-12-28 v9：全局术语、剧情选择“好”、按钮字号与剧情入口横幅

### 16.1 术语与剧情选择按钮

- 全局规则（`_local/stage4/prod_v9/rules.json`，`replace_terms.py`）：`spot_to_dibiao`（景点→地标，display+template，186 条 / 198 处）、`hakoniwa_to_gensouhakoniwa`（箱庭→幻想箱庭，display+template，72 条 / 80 处）、`story_yes_to_hao`（是→好，`source_exact:["はい"]`，仅 display，1 条 / 1 处；模板 `btn_yes` 保持“是”）。共变更 **245 条**（display 118 / template 127）；规则追加至 `payload/translations/term_replacements_zh_Hans.json`。
- 最终 `payload/translations/zh_Hans.json`：90,660 条（display 72,524 / template 18,136；protected 1,040），**18,231,111 B**，SHA-256 `230bd6658ec6ef9c3b3cde3bd446d5aca229092a3146e2a9f916784032991aa2`；字形审计 90,660 / **1,499,161** / 缺字 0（`_local/stage4/prod_v9/glyph_audit.json`）。
- KZTP `_local/stage4/prod_v9/payload/kosuzu_zh_hans.bin`：**9,911,764 B**，SHA-256 `d341b53d620370f4a1942b79400859c4217779dace979db616b3f03fb2c38e35`，`source_set_id` `16834690783564021723`，CRC32 `1314940257`，display 72,524 / template 18,136 / protected 1,040。

### 16.2 图片烘焙图标与剧情入口横幅

- 工具 `tools/ui-localization/localize_ui_images.py`：
  - `btn_c_ui_home_br_1`（弹幕神乐）视觉字高 19→**21 px**；`btn_c_ui_home_br_2` 改为 **幻想箱庭**，与弹幕神乐相同 cx 96 / cy 150 / ink 21 / 字色 (85,68,51) / stroke 2 / max_w 150。
  - 新增 `--m-ep-img` 与 `BANNER_SPECS`：`btn_m_ep_top_1..4` 位于 `m_ep/img.xab` 的 `sactx-0-2048x2048-ETC2-pack_m_ep-8eb25dd0`，原主/副标题像素保持不动，在主标题上方新增一行与副标题同字号（ink 15）、同色 (115,110,104)、无描边、left_x 62 左对齐中文标题：主线故事 / 地标剧情 / 角色剧情 / 活动剧情（副标题不翻译）。`btn_m_ep_top_1/_4` 的 `atlasRectOffset.x=-1`（原静态贴图在打包图左缘被裁 1 px），工具允许偏移为负并只要求变化像素落在图集内，未改动边缘保持原字节。
- 输出（`_local/stage4/prod_v9/ui_built/`，共重写 21 个 Texture2D：c_ui 10 / hako 7 / m_ep 4；输入 `m_ep` 原件 1,388,097 B SHA-256 `b5ed18f3…`）：
  - `layout_c_ui_img.xab` 2,086,035 B `dd926ab79ab08e62eb706136824eb02ef26d03d43d53b4c8d6b434b803fb1a78`；
  - `layout_hako_img.xab` 2,791,829 B `eca3332a4acd833d395279ef33d178871c76f757d2afdecfe7d259afd9828cde`；
  - `layout_m_ep_img.xab` 1,394,929 B `5a5addad455ca897b340d605fc178128431e9b465ffc737862fe87c7ac33046b`。

### 16.3 运行时、Rust 与测试

- `patch_runtime.cpp` 在既有第 6 个 hook `IsEmbeddedBundle` 中新增 `layout/m_ep/img.xab` 条件（hook 数量仍为 6）；启动 `asset_exists` 检测第三个覆盖并记录 `ui overrides: c_ui=present hako=present m_ep=present`，按需记录 `ui override embedded: layout/m_ep/img.xab`。原生模块重建 **252,696 B**，SHA-256 `99ae6b977b8148220a7ba4498b5251025aa88050c4e116ed6a7b0934c01d6824`。
- Rust：bundle 第 3 个可选 UI 角色 `ui_m_ep_img`（`ui/layout/m_ep/img.xab` → `assets/layout/m_ep/img.xab`，ZIP STORED，校验 `UnityFS` 魔数），总角色 **8**；`bundle create --ui-m-ep-image`；`verify` 校验 8 个文件。Stage 3 测试扩展至 8 角色/8 文件，仍 12 项通过；adapter-gen 7 项通过；Rust 2 项通过；host 89 core + 113 music-part + 18 story-script 通过；translation-prod 30、story-prod 16、census 9 通过。

### 16.4 v9.0 产物与模拟器验收

- Bundle `_local/stage4/prod_v9/bundle` **v0.9.0**（id `dankagu-zh-hans-2092`，8 文件）：adapter 3,994 B `b0ad8614…`、module 252,696 B `99ae6b97…`、wrapper 15,040 B `7473eab2…`、translation 9,911,764 B `d341b53d…`、font 21,996,998 B `681263c5…`、c_ui 2,086,035 B `dd926ab7…`、hako 2,791,829 B `eca3332a…`、m_ep 1,394,929 B `5a5addad…`。
- APK `_local/stage4/prod_v9/patched_stage4_v9.apk`：**120,128,354 B**，SHA-256 `f98a6eb82d5b8f49188a0ba0212dc9d4432ec93c1c9dd2536da6b2cda932a036`；CLI `verify` valid=true、`files_verified=8`、v1/v2/v3 true；`apksigner` v1/v2/v3 通过，证书 SHA-256 `078b07a2…`。
- 模拟器 `emulator-5554` `install -r` 成功，UID 10196 / 约 3.0G 数据保留；日志 `pack ok: entries=90660 display=72524 template=18136 protected=1040 source_set=16834690783564021723`、`ui overrides: c_ui=present hako=present m_ep=present`、`ACTIVE adapter=dankagu-android-2.1.0-2092-arm64 hooks=6 translation=enabled`，并依次出现 `ui override embedded: layout/c_ui/img.xab`、`layout/hako/img.xab`、`layout/m_ep/img.xab`；无 Curl/UNITYTLS/FATAL/SIGSEGV/10017。
- 实机截图确认：首页顶部“编辑/同好圈/剧情”，底部“商店/梦见签/角色/外出/幻想箱庭/弹幕神乐”（弹幕神乐字号增大、幻想箱庭与其同字号同中心），编辑栏 7 个中文标签正常；剧情选择界面 4 张入口横幅原主/副标题未改，上方新增“主线故事/地标剧情/角色剧情/活动剧情”且与副标题同字号同色左对齐。


## 17. 2026-12-28 v10：非剧情主数据标点清理与 Stage 5 阶段载荷

### 17.1 标点清理工具与结果

- 用户 m16247 指示“只进行标点问题清理”（不继续逐界面截图/字体压测/物理真机专项）。新增 `tools/translation-prod/cleanup_master_punctuation.py`（schema `kosuzu.punctuation_cleanup_report.v1`，`--input --protected --out --report [--check]`）：
  - 仅处理非保护文本，先屏蔽受保护专名（1,040 条）、TMP `<...>` 标签与 `{...}` 占位符；
  - 连续省略号后的句号 `…+。`→`……`；
  - 直角引号 `「」`→`“”`、`『』`→`‘’`（保留嵌套配对顺序）；
  - 中文标点（`。！？…、，；：”’）】》` 等）后的全角空格 `U+3000` 去除；字面首尾空白保留；不改动受保护片段。
- 命令：`python3 -I tools/translation-prod/cleanup_master_punctuation.py --input payload/translations/zh_Hans.json --protected _local/stage4/story_style/protected_terms.json --out _local/stage4/prod_v10/payload/zh_Hans.json --report _local/stage4/prod_v10/punctuation_cleanup_report.json`。
- 报告（`_local/stage4/prod_v10/punctuation_cleanup_report.json`）：扫描 90,660 条，变更 **1,879 条**；`ellipsis_fullstops_removed` 31、`corner_quotes_converted` 3,516、`punctuation_spaces_removed` 430；保护词加载 1,040、相关命中 527 条、保留受保护片段 64 处。残留 68 处为源文首尾/受保护 U+3000，2 处为受保护曲名内的 `...`，无 `<style=` 标签；剧情 56,677 条在 v6 已按同规则清理。
- 最终 `payload/translations/zh_Hans.json`：90,660 条（display 72,524 / template 18,136；protected 1,040），**18,229,737 B**，SHA-256 `b430bc953bba0fc46c8485065da733ac5b23de5e8ac25a6ba1e83404b6567056`（indent=1 + 末尾换行）。字形审计 `_local/stage4/prod_v10/glyph_audit.json`：90,660 条 / **1,498,703** 去重码点 / 缺字 0（普通 `python3` 运行 `tools/translation-prod/audit_glyphs.py`）。
- KZTP `_local/stage4/prod_v10/payload/kosuzu_zh_hans.bin`：**9,910,848 B**，SHA-256 `03308cd108f1ff4c4fd60b18e9758fb55e6cd85364d16d83509556f613b4c6ce`，`source_set_id` `2951952190501079516`，CRC32 `2898047230`，display 72,524 / template 18,136 / protected 1,040，skipped []。

### 17.2 原生模块 GCC 警告修复与 v10 最终产物

- Stage 5 CI 首次运行时，Linux 可移植引擎测试因 GCC `-Werror=unused-but-set-variable` 在 `native/kosuzu_patch/core/story_script.cpp`（多行块合并用的 `line_starts` / `line_lens` 只赋值未读取）失败；移除该未使用局部变量与赋值后告警清零，行为不变（host 18 项 story-script 检查全过）。
- 重建原生模块 `_local/stage2/build_native/libkosuzu_patch.so`：**252,648 B**，SHA-256 `90931ac180a3d7768ab5404280b5b895bd1794f69c2b7a4742b8cb21f2f3168e`（取代此前 252,696 B 的 `99ae6b97…`）。同时修复 `tests/stage3/test_stage3.py` 7 处子进程调用未显式 UTF-8 导致 Windows cp1252 解码中文输出失败的问题（`encoding="utf-8", errors="replace"`）。
- 以新模块重新打包 `_local/stage4/prod_v10/bundle`：bundle **v0.10.0**（id `dankagu-zh-hans-2092`，8 个角色文件，manifest 2,384 B SHA-256 `f553a9666e6675f4a23b919b980240a74f57be91ef79ca3e9ff874dfa93015ce`）：
  - adapter 3,994 B `b0ad861436d0…`（6 hooks）；module 252,648 B `90931ac180a3…`；wrapper 15,040 B `7473eab2b226…`；
  - translation 9,910,848 B `03308cd108f1…`；font 21,996,998 B `681263c5b57f…`；`ui_c_ui_img` 2,086,035 B `dd926ab79ab0…`；`ui_hako_img` 2,791,829 B `eca3332a4acd…`；`ui_m_ep_img` 1,394,929 B `5a5addad455c…`。
- 重签 APK `_local/stage4/prod_v10/patched_stage4_v10.apk`：**120,128,944 B**，SHA-256 `766f5a912d046184c89006a17ff149ddd2c9a767497052e32bb1b137f9a5cae8`；CLI `verify` valid=true、`files_verified=8`、v1/v2/v3 true；`apksigner` v1/v2/v3 通过、证书 SHA-256 `078b07a26595817eb0b9a196167377d6a169636b5275a3f3c8dacbf992282857`（仅未保护 META-INF 警告）。
- 模拟器 `emulator-5554` 验证（`adb -s emulator-5554 install -r` 保留 UID 10196 / 3.0G 数据）：首页中文显示、顶部“编辑/同好圈/剧情”、底部“商店/梦见签/角色/外出/幻想箱庭/弹幕神乐”正常，剧情入口横幅与气泡正常；日志 `pack ok: entries=90660 display=72524 template=18136 protected=1040 source_set=2951952190501079516`、`ui overrides: c_ui=present hako=present m_ep=present`、`ACTIVE adapter=dankagu-android-2.1.0-2092-arm64 hooks=6 translation=enabled`，无 Curl/UNITYTLS/FATAL/SIGSEGV/10017。最终重建 APK 覆盖安装后再次启动确认相同 `pack ok`/`ui overrides`/`hooks=6` 日志且无错误（`PID 5979`）；随后按用户要求停止模拟器以节省笔记本电池（`adb -s emulator-5554 emu kill`），物理真机未做任何操作。
- 测试：Stage 3 12 项 + adapter-gen 7 项；host 89 core + 113 music-part + 18 story-script；translation-prod 34；story-prod 16；census 9；Rust workspace 2；release 6；CI 三端全部通过（详见 `docs/STAGE5_REPORT.md`）。


## 18. 2026-12-29 v11：Clear 语义、下载变体、地标角色气泡与活动页图标

### 18.1 语义修复与新增字符串

- **Clear 语义修复**：`tools/translation-prod/replace_terms.py` 新增可选字段 `label_exact`（仅对 template 层按精确 label 过滤，`rule_matches_label(rule, layer, label)`；`rewrite_text(..., label=None)`）。`_local/stage4/prod_v11/clear_rules.json` 三条 template-only 规则（来自 v10 payload 90,660 条基线 `base_v10.json`）：
  - `clear_preset_panel`：`PresetMenuPanel01` 源 `クリア` 通关→清除；
  - `clear_preset_dialog_title`：`PresetClearDialogTitle` 源 `{0}クリア` `{0}通关`→`{0}清除`；
  - `clear_cache_button`：`Cacheclear_button` 源 `クリア` 通关→清除。
  - 共变更 3 条；未改 `ClearMusicNum`（仍“通关”）及 display `クリア`（sha256 `c101ca6ff865a42c44f55fcf0eb398a2b6226de8895a3e49060643dae57c41884` → “通关”）。报告 `_local/stage4/prod_v11/clear_report.json`。
- **下载中变体**：`apply_additions.py` 追加 3 条 display（schema `kosuzu.translation_additions.v1`）：`ダウンロード中.`→`下载中.`、`ダウンロード中..`→`下载中..`、`ダウンロード中...`→`下载中...`（保留 ASCII 点数）。反汇编 `DownloadingDisp`（dump.cs:1044441，`DOWNLOAD_STRING` 4 个字面量，`UpdateCommon` RVA `0x2C14F4C` → `SetDownloadingText` RVA `0x2C15008` → `DispBase.SetUguiTextMesh` RVA `0x2C0A168` → `UIWrapperTextMeshPro.set_text` RVA `0x263C8C4` → 已 hook 的 TMP）确认走 TMP 文本路径，仅需补 display 条目；报告 `_local/stage4/prod_v11/download_additions_report.json`。应用后暂为 90,663 条（display 72,527 / template 18,136）。
- **地标（spot）角色气泡**：从 `/common/db/sd_episode_*.dat`（33 文件，`sdEpisode[].talkList` 长 36，非空索引 0,1,7,13,19,25,31）与 `/common/db/sd_random_episode_*.dat`（90 文件，`sdRandomEpisode[].talkList` 长 5，仅索引 0）解密提取 9,764 非空出现 / 9,736 唯一（24 条已在旧 payload，待译 **9,712 条**，约 21.8 万字符，9,477 条含换行）。工作台 `_local/stage4/spot_prod/`（inventory schema `kosuzu.spot_inventory.v1`，25 批 × 400 条，末批 `spot_025` 112 条）。全部 25 批由子智能体完成（并发 ≤5、仅完成后补位），结果 schema `kosuzu.translation_batch_result.v1` 位于 `_local/stage4/spot_prod/results/spot_001..025.json`；通用 `validate_result.py` + 严格换行检查（`\n` 仅允许出现在 `。！？…` 或其后闭引号 `”’` 的行尾；禁止 `……。`、直角引号、`<style=`、`...`、中文标点后空格、`U+3000`）全部 0 errors。逐批人工修正句中新行错误（如 `spot_009`、`spot_013`、`spot_016`、`spot_018`、`spot_019`，`spot_024` 的 57 处句中换行已确定性合并，`spot_025` 最终 0 处），最终全 25 批校验 issues 0。
- **合并**：`merge_translations.py --work-dir _local/stage4/prod_v11/spot_merge --results-dir _local/stage4/spot_prod/results --base _local/stage4/prod_v11/payload/zh_Hans.json --out .../merged_zh_Hans.json --report _local/stage4/prod_v11/spot_merge_report.json` → processed 9,712，new_display 9,712，总 **100,375** 条（display **82,239** / template **18,136**；protected 1,040）；告警 130 = 129 `protected_substring_changed`（短假名普通词子串误报）+ 1 `kana_remaining`（`d:746365ae156335122bd0b77a52b757c440ae9992a4d2baa7b378dfce25d2930e`，源 `アガサクリスQが\n原作の神楽…\nいや、ないな` → `アガサクリスQ为原作的神乐……\n不，没有这回事。`，保留原作作者名，人工复核 benign）。合并结果以 indent=1 + 末尾换行写回 `payload/translations/zh_Hans.json` 与 `_local/stage4/prod_v11/payload/zh_Hans.json`：**20,355,844 B**，SHA-256 `abc36fb55ff676d0c026cced20626b77c53e34b8bea2b8007c2ca6fba471292a`。
- 历史 `payload/translations/term_replacements_zh_Hans.json` 保持 14 条全局规则不变；Clear 的 label 级修订仅保存在本地工作区规则与本节记录。

### 18.2 字形审计、术语审计与 KZTP 上限

- `audit_terminology.py --translations payload/translations/zh_Hans.json --out _local/stage4/prod_v11/terminology_audit.json`：扫描 100,375 条，error 0，warning 1（`narrative_heroine` display sha `1958ee0c…`，自然叙述保留），`legacy_club`/`legacy_spot`/`bare_hakoniwa` 0，ok true。
- 字形审计（普通 `python3`）：`_local/stage4/prod_v11/glyph_audit.json`，entries 100,375 / checked_code_points **1,666,843** / missing 0。
- 首次构建 KZTP 报 `error: too many entries`（旧上限 100,000）。将条目上限 **100,000 → 500,000** 同步修改到四处：`tools/translation-pack/build_translation_pack.py:30`（`MAX_ENTRIES = 500000`）、`native/kosuzu_patch/core/translation_pack_format.h:15`（`kMaxEntries = 500000u`）、`crates/patch-core/src/kztp.rs:7`（`MAX_ENTRIES: usize = 500_000`）、`docs/TRANSLATION_PACK.md`。新增回归测试 `PackEntryLimitTests.test_pack_accepts_more_than_one_hundred_thousand_entries`（tests/translation-prod，100,005 条 display）与 Rust `entry_limit_covers_v11_payload`。
- 重新构建 KZTP `_local/stage4/prod_v11/payload/kosuzu_zh_hans.bin`：**11,003,370 B**，SHA-256 `abb42661595e3ba372ace6a674cdc2e17c459f9e05b3b3642fc19f617515e1f5`，`source_set_id` `16217986433265707005`，CRC32 `3340669850`，display 82,239 / template 18,136 / protected 1,040，skipped []。

### 18.3 活动页图标与新 UI 覆盖（m_event）

- 用户截图 #31 对应 5 个目标贴图（均在 SpriteAtlas，工具重写完整 ETC2 块并校验其余字节不变）：
  - 活动页左下 4 图标（`m_event/img.xab`，Texture2D 实际 100×100；`EVENT_ICON_SPECS` / `EVENT_ICON_STYLE`，字色 (102,85,68)、stroke 1、ink 17、cx 50 / cy 76 / max_w 74；清理区 `arr[66:86,10:90]` 采样背景 (255,249,241)）：`btn_m_event_sub_2` 报酬→**奖励**、`sub_3` 排名→**排行榜**、`sub_4` 说明→**说明**、`sub_5` 详细→**详情**；不修改未在截图的 `sub_1`（キャラ詳細）。
  - 右下圆形按钮 `c_ui/img.xab` 的 `btn_c_ui_home_br_8`（180×180，原 カグラ/メドレー 两行）：按用户 m18421 改为**单行“神乐连奏”**，与主界面“弹幕神乐”一致：ink 21、stroke 2、字色 (85,68,51)、中心 (96,150)、max_w 150、清字范围 rows (120,165) / x (58,136)（覆盖旧 `ー` 残留）、`smooth_iters=120` 的掩膜内 4 邻域调和松弛消除横向条纹；`MEDLEY_BUTTON`/`MEDLEY_STYLE`。`btn_c_ui_home_br_7`（おでかけ）不改。
- 工具最终一次运行 26 个 Texture2D（`textures_changed=26`；c_ui 11 / hako 7 / m_ep 4 / m_event 4），输出 `_local/stage4/prod_v11/ui_built/`（报告 `_local/stage4/prod_v11/ui_localization_report.json`，schema `kosuzu.ui_image_localization.v1`；预览 `/tmp/kp_v11_new5b.png`、`/tmp/kp_v11_br8_zoom2.png` 已目视确认）：
  - `layout_c_ui_img.xab` 2,086,142 B SHA-256 `ba7095950a5a30f2aa3ef85819e5eff243faa35d9ccc6e018c68247fd77b43da`；
  - `layout_hako_img.xab` 2,791,829 B `eca3332a4acd833d395279ef33d178871c76f757d2afdecfe7d259afd9828cde`；
  - `layout_m_ep_img.xab` 1,394,929 B `5a5addad455ca897b340d605fc178128431e9b465ffc737862fe87c7ac33046b`；
  - `layout_m_event_img.xab` 1,331,701 B `f74f03c1f3f5633650e862ff6e740eca7daf4611ce12121579ddce04e91802c5`。
- 原生第 4 个 UI 覆盖：`native/kosuzu_patch/platform/android/patch_runtime.cpp` 在既有 `IsEmbeddedBundle` hook（仍 6 个 hook）增加 `layout/m_event/img.xab` 条件（`g_ui_m_event_override`/`g_ui_logged_m_event`），启动检测 `asset_exists` 并记录 `ui overrides: c_ui=... hako=... m_ep=... m_event=...`，命中时 INFO `ui override embedded: layout/m_event/img.xab`，shutdown 清零。重新构建模块 `_local/stage2/build_native/libkosuzu_patch.so`：**253,488 B**，SHA-256 `0a1e76a6a49b35c21ce32a60eb2228fc31f1fdd9facd577867e177731495d8c7`。
- Rust：`bundle.rs` 新增可选第 9 角色 `ui_m_event_img`（`ui/layout/m_event/img.xab` → `assets/layout/m_event/img.xab`，ZIP STORED，校验 `UnityFS`），OPTIONAL 4 / ALL 9；`patcher.rs` 匹配分支；CLI `bundle create --ui-m-event-image`；`patcher-app` 补齐变体字段与 `#[arg(long = "ui-m-event-image")]`。Stage 3 `test_stage3.py` 的 `create_bundle` 增加 `ui_m_event_image`，`test_optional_ui_image_bundles` 断言 9 角色 / 9 文件均 ZIP_STORED 且内容一致。版本升至 **0.12.0**（`Cargo.toml`、`Cargo.lock`、`.github/workflows/cli-cross-platform.yml` `RELEASE_VERSION`）。

### 18.4 v11 产物与验证边界

- Bundle `_local/stage4/prod_v11/bundle` **v0.12.0**（id `dankagu-zh-hans-2092`，9 文件，`bundle_create.json`/`bundle_verify.json` 已刷新）：adapter 3,994 B `b0ad8614…`（6 hooks，未变）；module 253,488 B `0a1e76a6…`；wrapper 15,040 B `7473eab2…`；translation 11,003,370 B `abb42661…`；font 21,996,998 B `681263c5…`；ui_c_ui_img 2,086,142 B `ba709595…`；ui_hako_img 2,791,829 B `eca3332a…`；ui_m_ep_img 1,394,929 B `5a5addad…`；ui_m_event_img 1,331,701 B `f74f03c1…`。bundle verify：file_count 9、crc32 3340669850、source_set 16217986433265707005、entry 100375、display 82239、template 18136、protected 1040。
- 重签 APK `_local/stage4/prod_v11/patched_stage4_v11.apk`：**122,032,458 B**，SHA-256 `d7da346a973dc91e028061380986aa1ce84af50803ee4fce01cd39cd89f8056d`；CLI `verify` valid=true、`files_verified=9`、v1/v2/v3 true、app_label `东方弹幕神乐 Reborn`，包名/版本不变（`com.dena.a12026801`、2.1.0 / 2092、minSdk 23）；`apksigner` v1/v2/v3 通过，证书 SHA-256 `078b07a26595817eb0b9a196167377d6a169636b5275a3f3c8dacbf992282857`（仅未保护 META-INF 警告）。报告 `patch_result.json`、`apk_verify.json`、`apksigner_verify.txt` 位于 `_local/stage4/prod_v11/`。
- **未在模拟器或真机运行**：遵守用户 m16668 电池要求（模拟器保持关闭）及 m17901 物理真机需用户连接/授权。地标气泡在运行时预期经已 hook 的 TMP 文本路径显示（`HakoniwaSpotCharacterControl.StateTalk` Start RVA `0x2C51EBC` 读取 `SDEpisodeParam.SpotTweetParam.text`），需在真机日志中确认为 `apply display` 及气泡中文显示；5 个新图标、Clear 修订、下载中变体与联网回归同样待用户真机验收。
- 测试：translation-prod 37（含 label_exact、100k+ 条目上限回归）；Rust workspace 3（含 entry_limit_covers_v11_payload）；host 89 core + 113 music-part + 18 story-script；stage3 12 + adapter-gen 7；story-prod 16；census 9；release 9。全部通过。

---

## 19. 2026-12-29 v12：偏好设置、活动名统一、角色详情与圆钮比例

### 19.1 文本修订与补充

- 基线 `payload/translations/zh_Hans.json`（v11，100,375 条）复制为 `_local/stage4/prod_v12/payload_base.json`；合并库存 `_local/stage4/prod_v12/inventory.json`（`_local/stage4/prod_v8/inventory.json` 74,171 条 + 地标气泡 9,712 条 = 83,883 条）。
- 规则文件 `_local/stage4/prod_v12/rules.json`（schema `kosuzu.term_replacement_rules.v1`，使用已有 `source_exact` 机制，不改动其它语境译文）：
  - `expedition_setting_preference`：`こだわり` 的“讲究”→“偏好设置”（display `source_sha256` `e9dfd0ae…` 与模板 `Expedition_Setting_Button` 各 1 条）；其它“讲究/こだわり”自然语言用法保持不变。
  - `event_name_junebride_final`：`白き刃とジューンブライド・ゲーム、決戦！` 的“白刃与六月新娘游戏，决战！”→“纯白之刃与六月新娘游戏，决战！”（display `source_sha256` `cccc1e20…` 与模板 `ExpeditionMission_Name_20003204` 各 1 条）；其余“纯白之刃与六月新娘游戏”系列条目不变。
  - `replace_terms.py` 报告 `_local/stage4/prod_v12/replace_report.json`：entries_scanned 100,375，changed 4（display 2 / template 2），两条规则各 2 处；两条规则已追加到 `payload/translations/term_replacements_zh_Hans.json`（共 16 条）。
- `additions.json`（schema `kosuzu.translation_additions.v1`）追加 display 运行时字面量 `キャラ詳細`→`角色详情`（源哈希 `33b08c63…`）；该字符串来自 IL2CPP 字符串字面量（`_analysis/dump/script.json` 地址 `0x66AB430`），`btn_m_event_sub_1` 点击后弹出的角色详情对话框标题预期经已 hook 的 TMP 路径显示。`apply_additions.py` 报告 `_local/stage4/prod_v12/additions_report.json`：added_display 1，entries 100,375→100,376。
- 最终 `payload/translations/zh_Hans.json`：**100,376 条**（display 82,240 / template 18,136；protected 1,040），**20,356,046 B**，SHA-256 `65a9a90584140227616e627da0bae5f84c195c306cf79957833b9e3b4489e502`；同步复制回 `payload/translations/zh_Hans.json`。术语审计 error 0 / warning 1（`narrative_heroine`，已人工复核保留）。源缓存 `_local/stage4/prod_v12/source_cache.json` 在 v11 的 83,886 键基础上补入 `キャラ詳細`（83,887 键）。

### 19.2 烘焙图标修正（c_ui / m_event）

- 依据实机反馈，`tools/ui-localization/localize_ui_images.py` 将原 `MEDLEY_BUTTON` 泛化为 `LARGE_BUTTONS`（共享 `LARGE_BUTTON_STYLE`，字色 (85,68,51)、stroke 2、max_w 150、`smooth_iters=120`）；比例以主界面 `btn_c_ui_home_br_1` 弹幕神乐为基准：环形直径 183，文字 ink 21、中心 (96,150)（相对环心 +1,+56）；按各按钮环形直径等比缩放：
  - `btn_c_ui_home_br_8`（180×180，`カグラ / メドレー`→**神乐连奏**，单行）：环中心约 (89.5,90)、直径约 170 → ink **19**、中心 **(91,143)**；清理区 rows 120..165 / x 58..136，渲染宽高 78×19；解决 v11 直接套用 br_1 像素值导致文字偏低偏大、右端贴近弧形金边而显得歪斜的问题。
  - `btn_c_ui_home_br_7`（180×180，`おでかけ`→**外出**，单行）：环中心约 (90,91.5)、直径约 168 → ink **19**、中心 **(91,143)**；清理区 rows 128..152 / x 48..136（原字 ink 位于 rows 131..148、x 51..132），渲染宽高 37×19。
  - `EVENT_ICON_SPECS` 新增 `btn_m_event_sub_1`（100×100，`キャラ詳細`→**角色详情**）：ink 17、中心 (50,76)、max_w 74、字色 (102,85,68)、stroke 1，与原事件页左下图标同规格；渲染宽高 69×17。
- 工具一次运行改写 **28 个 Texture2D**（c_ui 12 / hako 7 / m_ep 4 / m_event 5），输出 `_local/stage4/prod_v12/ui_built/`（报告 `_local/stage4/prod_v12/ui_localization_report.json`，schema `kosuzu.ui_image_localization.v1`）：
  - `layout_c_ui_img.xab` 2,086,131 B SHA-256 `e5801059ae6b7f018071e06469f304410f52f1d5985c2303f841fd399206738f`；
  - `layout_hako_img.xab` 2,791,829 B SHA-256 `eca3332a4acd833d395279ef33d178871c76f757d2afdecfe7d259afd9828cde`（未变）；
  - `layout_m_ep_img.xab` 1,394,929 B SHA-256 `5a5addad455ca897b340d605fc178128431e9b465ffc737862fe87c7ac33046b`（未变）；
  - `layout_m_event_img.xab` 1,331,603 B SHA-256 `747b9210604efd27f58c113956db1ba02ad3f87fee772aeba3ed5bf9a94360bf`。
- 原生补丁模块、adapter（6 hooks，含 4 个 UI bundle 内嵌覆盖）与 wrapper 均未改动。

### 19.3 v12 构建产物与校验

- 字形审计（普通 `python3`，fontTools）：`_local/stage4/prod_v12/glyph_audit.json`，entries 100,376 / checked_code_points **1,666,855** / missing 0。
- 版本号升至 **0.13.0**（`Cargo.toml`、`Cargo.lock`、`.github/workflows/cli-cross-platform.yml` `RELEASE_VERSION`）；重建 `target/release/kosuzu-reborn-patch` 0.13.0。
- KZTP `_local/stage4/prod_v12/payload/kosuzu_zh_hans.bin`：**11,003,436 B**，SHA-256 `caf698f8bac63c1b4512ddde98f9dca94f04494f9d764f4ff8e9046e5496c355`，`source_set_id` `2840863476821790798`，CRC32 `3637052699`，display 82,240 / template 18,136 / protected 1,040。
- Bundle `_local/stage4/prod_v12/bundle` **v0.13.0**（id `dankagu-zh-hans-2092`，9 文件，`bundle_create.json`/`bundle_verify.json` 已刷新）：adapter 3,994 B `b0ad8614…`（6 hooks，未变）；module 253,488 B `0a1e76a6…`；wrapper 15,040 B `7473eab2…`；translation 11,003,436 B `caf698f8…`；font 21,996,998 B `681263c5…`；ui_c_ui_img 2,086,131 B `e5801059…`；ui_hako_img 2,791,829 B `eca3332a…`；ui_m_ep_img 1,394,929 B `5a5addad…`；ui_m_event_img 1,331,603 B `747b9210…`。bundle verify：file_count 9、crc32 3637052699、source_set 2840863476821790798、entry 100376、display 82240、template 18136、protected 1040。
- 重签 APK `_local/stage4/prod_v12/patched_stage4_v12.apk`：**122,032,370 B**，SHA-256 `1c682798d72ce4b0e1ab1fabdf00dc637fb9218870f6def49893629595a02c68`；CLI `verify` valid=true、`files_verified=9`、v1/v2/v3 true、app_label `东方弹幕神乐 Reborn`，包名/版本不变（`com.dena.a12026801`、2.1.0 / 2092、minSdk 23）；`apksigner` v1/v2/v3 通过，证书 SHA-256 `078b07a26595817eb0b9a196167377d6a169636b5275a3f3c8dacbf992282857`（仅未保护 META-INF 警告）。报告位于 `_local/stage4/prod_v12/`；已确认 APK 内 `c_ui` / `m_ep` / `m_event` 条目的 SHA-256 与 `ui_built` 一致（`e5801059…` / `5a5addad…` / `747b9210…`）。
- **未在模拟器或真机运行**：遵守用户电池要求（模拟器保持关闭）及物理真机需用户连接/授权；v12 APK 待用户真机验收：神乐连奏/外出圆钮比例、角色详情图标与弹窗标题、偏好设置、活动名统一、联网回归。
- 测试：Rust workspace 3；translation-prod 37；story-prod 16；census 9；release 9；stage3 12；adapter-gen 7；host 89 core + 113 music-part + 18 story-script。全部通过。

## 20. 2026-12-29 v13：可选非默认高帧率模式（high-fps）

### 20.1 实现摘要

- 用户 m19535 提出调查菜单 30 fps / 游戏内 60 fps 与渲染帧率解耦，用户 m19704 决定“先采用简单映射，开始实现，最后由我来真机验证，通过后再发布”。
- 映射规则（`native/kosuzu_patch/core/frame_rate_policy.h`）：启用时仅将 `Application.set_targetFrameRate` 的 30 映射为 60、60 映射为 120，其他值原样传递；不修改动画、音频驱动、节奏判定或时间缩放。默认不启用。
- 适配器新增可选第 7 hook `set_target_frame_rate`（RVA `0x33e86f0`，prologue `d100c3ff a9017bfd a9024ff4 910043fd`）；`patch_runtime.cpp` 仅在 APK 存在 27 B 标记 `assets/kosuzu_feature_high_fps`（`kosuzu.feature.high_fps.v1\n`）时校验其入口并安装。默认构建日志 `optional features: high_fps=disabled`、`hooks=6`；启用构建 `optional features: high_fps=enabled`、`hooks=7`，首次映射日志 `apply high-fps: targetFrameRate 30 -> 60` 或 `60 -> 120`。
- CLI：`patch --feature high-fps`（可重复；未知功能 `invalid_input`）；JSON `patch`/`verify` 新增 `features` 字段；人类输出新增“可选功能：高帧率模式（high-fps）”/“无”。`verify` 强制核对标记资源存在且内容正确。
- 版本号升至 **0.14.0**；独立完成新增测试并保持原测试全部通过。开发者侧未运行模拟器或操作真机；随后用户自行在 Android 17 真机覆盖安装并确认“没问题，可发布”。

### 20.2 构建产物与校验

- 原生模块 `_local/stage2/build_native/libkosuzu_patch.so`：**255,208 B**，SHA-256 `2bb43f7bda9905c4e72990f4c056899e1a01b7487a42ec1661af22660e2d90fc`；adapter `payload/adapters/dankagu_android_2.1.0_2092_arm64.json`：4,446 B，SHA-256 `e695cbb46f789eafd5c4f0538328bb8918e06f0b51a32a36dffeef0e1fc2fd76`（7 hooks）。
- Bundle `_local/stage4/prod_v13/bundle` **v0.14.0**（id `dankagu-zh-hans-2092`，9 文件，`bundle_create.json`/`bundle_verify.json` 已生成）：adapter `e695cbb4…`、module `2bb43f7b…`、wrapper `7473eab2…`、translation 11,003,436 B `caf698f8…`（v12 不变）、font 21,996,998 B `681263c5…`、c_ui 2,086,131 B `e5801059…`、hako 2,791,829 B `eca3332a…`、m_ep 1,394,929 B `5a5addad…`、m_event 1,331,603 B `747b9210…`。bundle verify：valid、file_count 9、entry 100376。
- 高帧率 APK `_local/stage4/prod_v13/patched_stage4_v13_highfps.apk`：**122,033,424 B**，SHA-256 `e6020cbc432e385a2e711d61adf62c3633f8f352845af1e5ddce249257f62128`；CLI verify valid=true、`files_verified=9`、`features=["high-fps"]`、`app_label` 东方弹幕神乐 Reborn、v1/v2/v3 true；`apksigner` v1/v2/v3 通过（证书 `078b07a2…`）；APK 含 27 B 标记 `assets/kosuzu_feature_high_fps`、adapter（7 hooks）、KZTP（v12）、`libkosuzu_patch.so`。默认不带 `--feature high-fps` 时仍生成 6 hook 行为且无标记（由 Stage3 测试覆盖）。
- 测试：Rust workspace **4**；host **100** core（含 frame-rate policy 11 项断言）+ 113 music-part + 18 story-script；Stage 3 **13**（新增 `test_optional_high_fps_feature`）+ adapter-gen 7；其余测试未受改动影响，保持通过。完整说明见 `docs/TECHNICAL_BASELINE.md` 的 v13 节。

### 20.3 真机验收与 v0.14.0 发布

- 用户将 `patched_stage4_v13_highfps.apk` 通过 `adb -s e4620c23 install -r` 覆盖安装到 Android 17 真机（`25091RP04C`）测试高帧率模式；确认“没问题，可发布”。未卸载、未清数据，未运行模拟器。
- 按用户要求在 `README.md` 使用教程第二节加入 `--feature high-fps` 示例，并在下方说明帧率映射、可选项与不改变动画/游戏速度；教程归档版本号更新为 `0.14.0`。
- 发布目录 `_local/stage4/prod_v13/dist/`（CI 运行 `52439309546` 于 `d4192c8` 构建的三端 CLI 归档 + 本地打包载荷 + `SHA256SUMS`）：Linux tar.gz 785,498 B `6105e3b8…`、macOS zip 1,340,836 B `9dbb118c…`、Windows zip 682,012 B `19d2f7cd…`、`patch-bundle-0.14.0.zip` 33,841,072 B `99423a72…`。归档均含 MIT `LICENSE`、不含 APK；发布合规审计 `ok=true`（仓库 130 文件、4 归档 0 问题）；macOS 归档冒烟 `--version 0.14.0` 与 `bundle verify` 通过。
- GitHub Release：https://github.com/sorahane0227/KosuzuRebornPatch/releases/tag/v0.14.0 （5 个资产，不含 APK）。

## 21. 2026-12-29 v14：对话段末句号省略（开发中）

### 21.1 需求与规则

- 用户 m20049 要求：移除所有剧情和气泡对话中一段话结尾的句号（一段话即使有多句，只移除最后那个）；若一段话最后是句号以外的其他标点则保留不动；能否脚本处理。
- 范围：剧情脚本（独立下载 `scenario` 文本块，运行时由 `story_script.cpp` 处理）；角色语音气泡（`raw:CharacterVoiceMotionText-2.raw` 3,959 条、`raw:CharacterVoiceMotionText-1.raw` 530 条、`raw:CharacterParameter.raw` 204 条）与地标角色气泡（`sd_episode_*.dat` / `sd_random_episode_*.dat`，9,736 条）由 payload display 脚本处理。模板层（`layer: "template"`）不处理。
- 判定：仅当段落（文本块最后一行/整条气泡）最后一个可见字符为 `。` 时删除这**一个**字符；从末尾跳过空格、制表、U+3000 与末尾 TMP `<...>` 标签，但不跳过闭引号/括号；`。”`、`。’`、`。」`、`！`、`？`、`…` 等结尾保持；段内句号保持；受保护专名若以 `。` 结尾则整词保护跳过（本次 skips 0）。剧情脚本中同一 display 条目若既在段中又在段末出现，运行时仅在段末那一次删除。

### 21.2 实现与数据

- 新增 `tools/translation-prod/trim_dialogue_period.py`（stdlib；报告 schema `kosuzu.dialogue_period_trim_report.v1`）：`trailing_period_index`、`trim_payload`、`load_selected_shas`、CLI `--input --prod-inventory --spot-inventory --protected --out --report [--check]`；仅修改选中的 display 条目，保留 `source_sha256`/顺序/缩进（1 空格 + 末尾 LF）。测试 `DialoguePeriodTrimTests` 3 项加入 `tests/translation-prod/test_translation_prod.py`（共 40 项）。
- 运行结果（`_local/stage4/prod_v14/period_trim_report.json`）：selected 14,429（bubble 4,693 + spot 9,736），matched 14,429，changed 6,844（bubble 2,911 + spot 3,933），periods_trimmed 6,844，without trailing period 7,585，skipped_protected 0，selected_missing 0，protected period terms loaded 7；逐条核对 6,844 处差异均为恰好删除一个 `。`，100,376 条顺序/元数据不变。
- `native/kosuzu_patch/core/story_script.cpp`：新增 `find_trailing_full_stop`、`append_dialogue_line`、`is_last_marker_text_line`；在 `kCount` 末行、`kMarker` 末个译文行、合并块最后一行调用，移除末尾 `。`；原版无译文回退时仍逐行保留原文（不删日文句号）。`tests/host/test_story_script.cpp` 扩充到 19 项（单行/多行块、`。”` 保留、标签包裹、U+3000 后缀、回退块内句号保留）。
- payload：`payload/translations/zh_Hans.json` 100,376 条（display 82,240 + template 18,136；protected 1,040），20,335,514 B，SHA-256 `d4ec6e65d90fd40eead406572cfcc14cd188a9d5ca32a61ab14ec86ac3522b3f`。字形审计 100,376 / 1,660,011 去重码点 / 缺字 0（`_local/stage4/prod_v14/glyph_audit.json`）；术语审计 error 0 / warning 1（`narrative_heroine` 已复核保留，`_local/stage4/prod_v14/term_audit.json`）。

### 21.3 构建产物与校验

- 原生模块 `_local/stage2/build_native/libkosuzu_patch.so` **258,896 B**，SHA-256 `772d879ad6f22658602f28e7733873601961948fa3785c5988d6bd9db246d57d`；adapter 不变 `e695cbb4…`（7 hooks）。
- KZTP `_local/stage4/prod_v14/payload/kosuzu_zh_hans.bin` **10,989,748 B**，SHA-256 `fdd62b5331857e81011b8d2ad3e7517e7d8a31c067bc81e898a164dfd61e61d3`，source_set_id `693236827069934507`，CRC32 `2030143298`，display 82,240 / template 18,136 / protected 1,040。
- 本地开发 bundle `_local/stage4/prod_v14/bundle`（`--bundle-version 0.15.0-dev`，9 文件，`bundle_verify.json`）：adapter `e695cbb4…`、module `772d879a…`、wrapper `7473eab2…`、translation `fdd62b53…`、font `681263c5…`、c_ui `e5801059…`、hako `eca3332a…`、m_ep `5a5addad…`、m_event `747b9210…`；manifest SHA-256 `9909b64c47dc6172504f5350f27e928bbb11707937ec7b5b286ad8a28361ade6`。
- 本地 APK `_local/stage4/prod_v14/patched_stage4_v14.apk` **122,034,559 B**，SHA-256 `8d9aff9c565866e15250ff60bc157aeadec14dd5b51d90da8d17199668baf1d1`（`patch ... --feature high-fps`）：CLI verify valid=true、files_verified 9、features `["high-fps"]`、app_label 东方弹幕神乐 Reborn、v1/v2/v3 true、entry_count 100376；`apksigner` v1/v2/v3 通过（证书 SHA-256 `078b07a26595817eb0b9a196167377d6a169636b5275a3f3c8dacbf992282857`，仅 META-INF 警告）。
- 版本说明：按 AGENTS.md“未经要求不要改动发布版本号”，仓库 `Cargo.toml`/`Cargo.lock`/workflow 保持 `0.14.0`；本地开发 bundle 标记 `0.15.0-dev`，未创建新 Release/tag。
- 测试：Rust workspace 4；host 100 core + 113 music-part + 19 story-script；translation-prod 40；story-prod 16；census 9；stage3 13；adapter-gen 7；release 9；仓库合规审计 0 问题。**未运行模拟器或操作真机**（模拟器按用户电池要求关闭，真机需用户授权），待用户真机验收剧情/角色/地标气泡段末句号省略、段内句号与闭引号结尾保留及联网回归。

## 22. 2026-12-29 v15：剧情“肥皂泡”→“泡泡”（开发中）

- 用户反馈“肥皂泡”译法生硬，确认将剧情对话中指代神秘泡泡的译文改为更口语自然的“泡泡”。原文为 `シャボン玉`；该词仅出现在剧情脚本 13 条 display 译文（无模板/界面条目）。本地规则 `_local/stage4/prod_v15/rules.json` 使用 `source_contains: ["シャボン玉"]`、`layers: ["display"]`、`replace "肥皂泡" → "泡泡"`；未追加到历史累计 `term_replacements_zh_Hans.json`（属局部剧情用词修订，非全局术语规则）。
- 命令与结果：`tools/translation-prod/replace_terms.py` 对 v14 payload 输出 `_local/stage4/prod_v15/payload/zh_Hans.json`（重新规范化为 1 空格缩进 + 末尾 LF 后复制到仓库），报告 `_local/stage4/prod_v15/replace_report.json`：entries_scanned 100,376，entries_changed 13（display 13 / template 0），occurrences 13；逐条核对仅 13 条译文各 1 处替换，元数据/顺序不变，残留 `肥皂泡` 0。
- 审计：`payload/translations/zh_Hans.json` 100,376 条（display 82,240 + template 18,136；protected 1,040），**20,335,475 B**，SHA-256 `7108161211ba7a45c3cb8127fa5199eaabae8b9fa31f06eaf3a8c1d2c17c51df`；字形审计（普通 `python3`）100,376 条 / **1,659,998** 去重码点 / 缺字 0（`_local/stage4/prod_v15/glyph_audit.json`）；术语审计 error 0 / warning 1（`narrative_heroine` 已复核保留，`_local/stage4/prod_v15/term_audit.json`）。
- 构建：KZTP `_local/stage4/prod_v15/payload/kosuzu_zh_hans.bin` **10,989,722 B**，SHA-256 `e46e98967320733b750ad0a4f2e4be913e4c3948154bda6981b28811a5121b3a`，source_set_id `11303635888373522011`，CRC32 `825399441`，display 82,240 / template 18,136 / protected 1,040。原生模块（`772d879a…`，含 v14 剧情段末句号逻辑）、adapter（`e695cbb4…`）、UI 贴图（c_ui `e5801059…`、hako `eca3332a…`、m_ep `5a5addad…`、m_event `747b9210…`）沿用未变。
- 本地开发 bundle `_local/stage4/prod_v15/bundle` 版本 `0.15.0-dev.2`（9 文件，manifest SHA-256 `316df367cc2e9e4fd02577abd817ce38f0673e4d13d040c528676f2d9b6be62a`）；APK `_local/stage4/prod_v15/patched_stage4_v15.apk` **122,034,426 B**，SHA-256 `ebac5ce26079dd721cd921858f196d9f70a4ccdf50fc97077b2e3f2b039c4d5a`（`--feature high-fps`）：CLI verify valid=true、files_verified 9、features `["high-fps"]`、app_label 东方弹幕神乐 Reborn、v1/v2/v3 true；apksigner v1/v2/v3 通过（证书 `078b07a2…`）。仓库发布版本号保持 0.14.0，未建新 Release；**未运行模拟器或操作真机**，待用户验收。

## 23. 2026-12-29 v16：术语统一、属性“射击”修正与好友云“选择角色”贴图（开发中）

- **术语修订**：本地规则 `_local/stage4/prod_v16/rules.json` 6 条，用 `tools/translation-prod/replace_terms.py` 应用（inventory `_local/stage4/prod_v8/inventory.json`），共修改 **405 条**（display 45 / template 360）、415 处：
  1. “我的空间”→“**个人空间**”（`マイスペース`，display+template，319 条/319 处）；
  2. `ユメのしずく` 的“梦之水滴”（55 条/58 处）、“梦之滴”（6 条/6 处）、“梦之露”（3 条/3 处）统一为“**梦之露水**”（合计 64 条/67 处；统一后共 65 条/68 处）；
  3. ナカヨシ 系统概念中的“好友”→“**友谊**”（`source_contains:["ナカヨシ"]`，display+template，20 条/22 处，如“友谊云”“友谊Pt”）；真实玩家好友系统 `フレンド`（2 条）及剧情叙述“好友”（5 条）保持“好友”；
  4. 角色属性 `ショット`（Shot）误译“镜头”→ “**射击**”（display + 模板 `Shot_LB` 共 2 条/2 处）；相机语境的“镜头”（7 条）为正确译法保持不动。
- 规则未追加到历史累计 `term_replacements_zh_Hans.json`（局部修订，与 v15 同类）。输出按 1 空格缩进 + 末尾 LF 规范化后复制到 `payload/translations/zh_Hans.json`：100,376 条（display 82,240 / template 18,136；protected 1,040），**20,335,502 B**，SHA-256 `e83a10a15296b0a5830b2cf4540474eae662be45980195030d39bf2a7184f5a1`。字形审计（普通 `python3`）100,376 条 / **1,660,007** 去重码点 / 缺字 0；术语审计 error 0 / warning 1（已知 `narrative_heroine` 人工复核保留）。
- **好友云贴图 + 第 5 个 UI 覆盖**：用户截图右下 `btn_m_cloud_br`（`layout/m_cloud/img.xab`，120×120，原文 `キャラ選択`→**选择角色**）经 SpriteAtlas `sactx-0-512x512-ETC2-pack_m_cloud-08292b2e` 重绘（ink 18、中心 (58,89)、字色 (85,68,51)、stroke 2、max_w 92）。`tools/ui-localization/localize_ui_images.py` 新增 `--m-cloud-img`，本次 29 个 textures_changed（25 图标 + 4 横幅）；m_cloud 输出 50,631 B，SHA-256 `1dfafac2e05155de7fe5393d5e4f7b622a68a84568368a7fa921e30f7871cce1`，其余 c_ui/hako/m_ep/m_event 沿用 v12 输出。原生 `patch_runtime.cpp` 新增 `layout/m_cloud/img.xab` 内嵌覆盖（第 5 个 UI 覆盖，仍 6 默认 hook / `--feature high-fps` 时 7）；Rust bundle 增可选角色 `ui_m_cloud_img`、CLI 增 `--ui-m-cloud-image`；Stage3 optional UI 用例扩为 10 角色/10 文件。模块重建 259,736 B，SHA-256 `dbaff4322e9cc34e132cbb3c482f65b2937d210dc07169cdceb224462026b2d1`。
- 构建：KZTP `_local/stage4/prod_v16/payload/kosuzu_zh_hans.bin` **10,989,740 B**，SHA-256 `1e564366d280fe2a2da17203d6febd3ab2ad75e6cd22abd0008f0fb5c36763a2`，source_set_id `12256390534543235218`，CRC32 `1386033010`，display 82,240 / template 18,136 / protected 1,040。本地开发 bundle `_local/stage4/prod_v16/bundle` 版本 `0.16.0-dev`（**10 文件**，manifest SHA-256 `db2f8cd4099a2fd6a796b93f4c95d19caea14e921ca3a6d3d3703d7ba26dab1b`）；APK `_local/stage4/prod_v16/patched_stage4_v16.apk` **122,085,604 B**，SHA-256 `b7e01bf46c9aadc127fdce4a7a806095855284f15deb28028d92e67eb8c1a5f2`（`--feature high-fps`，verify valid、files_verified 10、features `["high-fps"]`、app_label 东方弹幕神乐 Reborn、v1/v2/v3 true；apksigner v1/v2/v3 通过）。仓库发布版本号保持 0.14.0，未建新 Release；**未运行模拟器或操作真机**，待用户验收。
- 测试：Rust workspace 4；host 100 core + 113 music-part + 19 story-script；translation-prod 40；story-prod 16；census 9；stage3 13；adapter-gen 7；release 9。

## 24. 2026-12-29 v17：「加成值」统一与 v0.15.0 发布

- **术语修订**：按用户决定，仅将 `補正値` 的“补正值/修正值/加成值”统一为“**加成值**”；其余候选暂不改。局部规则 `_local/stage4/prod_v17/rules.json` 2 条（`source_contains: ["補正値"]`，display + template），`tools/translation-prod/replace_terms.py` 报告 `_local/stage4/prod_v17/replace_report.json`：entries_scanned 100,376，entries_changed **70**（display 33 / template 37），occurrences 88；规则明细：补正值→加成值 58 条/74 处，修正值→加成值 12 条/14 处。统一后“加成值”76 条/94 处；残留“补正值”“修正值”0；`高さ補正値の計算`→“高度补正计算”（display+template 2 条）不含三种完整词形，未改。规则未写入历史累计 `term_replacements_zh_Hans.json`（局部修订）。
- **payload**：`payload/translations/zh_Hans.json` 100,376 条（display 82,240 / template 18,136；protected 1,040），**20,335,502 B**，SHA-256 `2fb7dbc455b4cb9b1a56f37f5478a62528657dda956458ffab1f4195f1af3e05`（1 空格缩进 + 末尾 LF）。字形审计 100,376 条 / **1,660,007** 去重码点 / 缺字 0（`_local/stage4/prod_v17/glyph_audit.json`）；术语审计 error 0 / warning 1（已知 `narrative_heroine` 人工复核保留）。
- **v0.15.0 构建**：仓库版本号升至 **0.15.0**（`Cargo.toml`、`Cargo.lock`、`.github/workflows/cli-cross-platform.yml` 的 `RELEASE_VERSION` 同步）；README 使用教程示例版本由 0.14.0 更新为 0.15.0。KZTP `_local/stage4/prod_v17/payload/kosuzu_zh_hans.bin` **10,989,740 B**，SHA-256 `d2f10f8a540ec20fb506aa64c4be6a7d2de1f3d7596eea01beb6fbb86efff524`，source_set_id `14596272165884831640`，CRC32 `4050036304`，display 82,240 / template 18,136 / protected 1,040。原生模块 `dbaff432…`（259,736 B，5 个 UI 覆盖）、adapter `e695cbb4…`（7 hook 声明）、wrapper `7473eab2…`、font `681263c5…`、UI 贴图 c_ui `e5801059…` / hako `eca3332a…` / m_ep `5a5addad…` / m_event `747b9210…` / m_cloud `1dfafac2…` 沿用 v16。
- **bundle 与 APK**：`_local/stage4/prod_v17/bundle` 版本 **0.15.0**，10 文件（含 5 个 UI 包），manifest SHA-256 `9cb28b6267464776354569bebaf05a59704ae195e74cd24dc5b00ebe27f7c83d`；APK `_local/stage4/prod_v17/patched_stage4_v17.apk` **122,085,546 B**，SHA-256 `8ffcb82ab7fccd3bbfd7d1827c1f2c6d0b0c421f08867b9e3318ba3036ea8a3b`（`--feature high-fps`）：CLI verify valid=true / files_verified 10 / features `["high-fps"]` / app_label 东方弹幕神乐 Reborn / v1/v2/v3 true；apksigner v1/v2/v3 通过（证书 `078b07a2…`，仅 META-INF 未保护警告）。
- **真机安装**：按用户 2026-12-29 明确授权（“release 并将新版 apk 安装到实机”），在唯一已连接的 Android 17 真机上执行 `adb -s <目标> install -r` 覆盖安装，返回 `Success`；未卸载、未清数据、未启动或操作界面，待用户验收。
- **审计与测试**：release 合规审计（仓库源码）通过；Rust workspace 4；host 100 core + 113 music-part + 19 story-script；translation-prod 40；story-prod 16；census 9；stage3 13；adapter-gen 7；release 9。
- **GitHub Release v0.15.0 与发布资产**：https://github.com/sorahane0227/KosuzuRebornPatch/releases/tag/v0.15.0 （tag `v0.15.0` → 提交 `f018a9b`，target main，正式版非草稿；5 资产 GitHub 计算的 digest 与本地一致，不含 APK/原版字体/密钥）。发布目录 `_local/stage4/prod_v17/dist/`：
  - `KosuzuRebornPatch-0.15.0-windows-x64.zip` **683,068 B**，SHA-256 `c7a742226c43ea709041b28ffd327b42db1d571c0cdcc4d09efafd26fd4e8ad1`；
  - `KosuzuRebornPatch-0.15.0-macos-universal.zip` **1,342,303 B**，SHA-256 `76c21c30e96e64b21c75a342303a89fb334a397eebd338d1641eb1518f80f49c`；
  - `KosuzuRebornPatch-0.15.0-linux-x64.tar.gz` **785,220 B**，SHA-256 `223fc15bff96c6703b0f2db796cee6cdba685b726c1a7b55ef25c7d3a70e86c8`；
  - `patch-bundle-0.15.0.zip` **33,879,094 B**，SHA-256 `4116464ee4f5eac3f70fddf3898ce2463cfbd3f5b59c52f16c5df5c7f5846956`（bundle 0.15.0 10 文件 + `PAYLOAD_MANIFEST.json` `apk_included=false` + 文档/许可，共 16 条目）；
  - `SHA256SUMS` **416 B**，SHA-256 `2db41d40dc2034518eb5a36a6f243b7c1550773b40712999f279e16692c93f1b`（LF 换行，4 个归档全部匹配）。
  - CI：push `f018a9b` 触发 run `52464779288`，linux-x64 / macos-universal / windows-x64 与 Portable engine tests 四个 job 全部 success；三端 CLI 归档取自该 run 工件。macOS 归档解包冒烟 `--version` = `kosuzu-reborn-patch 0.15.0`；载荷归档解包 `bundle verify` 返回 valid=true、file_count 10、entry_count 100,376、display 82,240、template 18,136、protected 1,040、CRC32 4050036304、source_set_id 14596272165884831640。发布合规审计 `_local/stage4/prod_v17/release_audit_dist.json`：仓库 131 个跟踪文件 0 问题、4 个归档 0 问题，`ok=true`。

## 25. 2026-12-29 v18：两套下载 TMP 字体替换为上图东观体（开发中，未发布）

- **需求与范围**：游戏内仍有两处使用日文字体——运行时下载的 `font/matissevpro.xab`（`FOT-MatisseVPro-DB SDF`）与 `font/tsukuminpr6nb.xab`（`FOT-TsukuMinPr6N-B SDF`）；按用户提供字体 `上图东观体-粗体.ttf`（11,530,160 B，SHA-256 `868ce8d748eef37837a0ed0b547de2c6c33c655459e69d4957d74fae8cd1c6be`，family `STDongGuanTi`）替换。原版字体 bundle 仅保存在本地 `_local/ui_localization/decrypted/` 与 `_local/stage4/prod_v18/source_fonts/`，不入库；公共仓库仅包含烘焙工具与字体 profile。
- **缺字回退**：东观体字形集为 9,981 glyphs，当前 payload 100,376 条译文用到 3,923 个不同码点，其中 159 个（全部假名、部分符号如 `♪`/`※`/`々`/`～`/`・`/`ー` 及部分日文汉字专名）缺失。为补齐游戏实际文本与符号/假名显示，`tools/font-baker/bake_localized_font_xab.py` 用 fontTools 将缺失码点从 OFL 的 Noto Sans CJK SC OTF（`_local/stage1/NotoSansCJKsc-Regular.otf`，SHA-256 `2c76254f…`）以 Cu2Qu 转为 TrueType 轮廓后并入东观体：覆盖字符保持纯东观体，缺失字符使用 Noto。合并规则覆盖 payload 全部码点，并额外补入 U+2000–206F 标点、U+2190–21FF 箭头、U+2460–24FF 带圈字母数字、U+2776–2793 带圈数字、U+3000–30FF CJK 符号与假名；共并入 **448** 个 fallback glyph。合并后 TTF **11,449,976 B**，SHA-256 `ada0d43f4b42ef1096ecf494b1d584d09740adb21f11424b1654ecf86ad7ab1b`（本地 `_local/stage4/prod_v18/fonts/STDongGuanTi-Bld-merged.ttf`）；字形审计 100,376 条 / **1,660,007** 去重码点 / 缺字 0（`_local/stage4/prod_v18/fonts/glyph_audit_dongguan.json`）。PIL 抽样渲染确认中文、假名与符号均正常（仅本地检查图）。
- **烘焙实现**：对每个 bundle 把 TMP_FontAsset 改为动态模式（`m_AtlasPopulationMode=1`、`m_SourceFontFile` 指向内嵌 legacy Font、清空 `m_GlyphTable`/`m_CharacterTable`/`m_UsedGlyphRects`、`m_FreeGlyphRects=[(0,0,4096,4096)]`、`m_FaceInfo.m_FamilyName="STDongGuanTi"`）；legacy Font 的 `m_FontData` 替换为合并 TTF、`m_FontNames=["STDongGuanTi"]`；4096×4096 Alpha8 图集改为可读（`m_IsReadable=True`）并清空为全零内联 `image data`（16,777,216 B）、清空 `m_StreamData`，同时保留原 resS 中 3 个 64×64 小贴图数据不动（matisse 的 resS 仍为 16,785,448 B）。输出经 UnityPy 重载自检：图集可读且全零、stream 为空、legacy 数据逐字节等于合并 TTF、TMP 动态模式并引用正确 legacy 对象。profile 位于 `payload/fonts/localized_font_profiles.json`（schema `kosuzu.localized_font_profiles.v1`），报告 `_local/stage4/prod_v18/fonts/bake_report.json`（schema `kosuzu.localized_font_bake.v1`）。
- **字体产物**：`_local/stage4/prod_v18/fonts/matissevpro.xab` **16,715,516 B**，SHA-256 `8e670e96389ac27bb9da83e8ff842c337520732f8889f5ba91c21a7e34f9213d`；`_local/stage4/prod_v18/fonts/tsukuminpr6nb.xab` **5,219,138 B**，SHA-256 `a95c8176968244478a24d337ae3aa717c17098b09f60602acd7e0620edf4b0e2`。原版解密输入 `source_fonts/matissevpro.xab` 15,827,630 B SHA-256 `2dfeae076db3d6170e06756c8690de4ce5fc6abe8025a936fa551b634d1576a1`；`source_fonts/tsukuminpr6nb.xab` 14,505,293 B SHA-256 `f2eccbea4f407962dbc89d2356f9cd14de92a530498490ff1a984c8a9012690a`。
- **原生覆盖与补丁器**：沿用 `AssetBundleProvider.IsEmbeddedBundle` hook（默认 6 个 hook 不变），`native/kosuzu_patch/platform/android/patch_runtime.cpp` 新增 `font/matissevpro.xab`、`font/tsukuminpr6nb.xab` 两个覆盖标记；loader 用 `asset_exists` 检查 APK 是否包含 `assets/font/...` 后启用，命中日志 `font override embedded: ...`，启动日志 `font overrides: matissevpro=present tsukuminpr6nb=present`。模块重建 `_local/stage2/build_native/libkosuzu_patch.so` **261,816 B**，SHA-256 `0494183a7fbcab8e5e3821b1dc507c6db84eae4e24ce098ddd1c5fc8389e9dbf`。Rust `BundleRole` 新增第 11/12 个角色 `font_matissevpro`、`font_tsukuminpr6nb`（可选；路径 `font/matissevpro.xab`、`font/tsukuminpr6nb.xab`；APK 路径 `assets/font/...`；校验 `UnityFS` 魔数），`patcher` 继续以 ZIP_STORED 原样写入/追加；CLI `bundle create` 新增 `--font-matissevpro`、`--font-tsukuminpr6nb`。`tests/stage3/test_stage3.py` 新增 `test_optional_localized_font_bundles`（7 角色/7 文件、ZIP_STORED 内容逐字节校验），stage3 共 **14** 项。
- **许可与声明**：上图东观体官方说明免费下载、版权归上海图书馆（上海科学技术情报研究所）、不对使用权作特殊规定并希望广泛用于非盈利场景；非 OFL。`scripts/release/generate_notices.py` 已在 `THIRD_PARTY_NOTICES.md` 增加东观体来源/版权说明，并注明 Noto 作为后备字符合并进两个本地化字体 bundle；`scripts/release/README-INSTALL.md` 同步说明。
- **本地开发 bundle 与 APK**（版本 `0.16.0-dev.1`，**12 文件**，不创建 Release、不改发布版本号）：`_local/stage4/prod_v18/bundle` manifest SHA-256 `b1da350f55ec865b2e56d80a440ef4c2ba7d6b25012dc739a57e146672036aa4`（adapter `e695cbb4…`、module `0494183a…`、wrapper `7473eab2…`、translation `d2f10f8a…`、font common `681263c5…`、c_ui `e5801059…`、hako `eca3332a…`、m_ep `5a5addad…`、m_event `747b9210…`、m_cloud `1dfafac2…`、font_matissevpro `8e670e96…`、font_tsukuminpr6nb `a95c8176…`）。发往用户安装的 APK `_local/stage4/prod_v18/patched_stage4_v18.apk` **144,021,553 B**，SHA-256 `1bf5b13c1b506e8d246966f5f1a0766e8436011b19bfa518f403c112e63ad693`（含 `--feature high-fps`，与已安装的 v0.15.0 一致）：CLI verify valid=true、files_verified 12、features `["high-fps"]`、app_label 东方弹幕神乐 Reborn、v1/v2/v3 true；`apksigner` v1/v2/v3 通过（证书 SHA-256 `078b07a26595817eb0b9a196167377d6a169636b5275a3f3c8dacbf992282857`，仅 META-INF 未保护警告）；APK 内 `assets/font/matissevpro.xab`、`assets/font/tsukuminpr6nb.xab` 均为 ZIP_STORED 且哈希等于上述输出。KZTP 沿用 v17：10,989,740 B `d2f10f8a…`，source_set_id `14596272165884831640`，CRC32 `4050036304`，entry_count 100,376（display 82,240 / template 18,136 / protected 1,040）；`payload/translations/zh_Hans.json` 未改（20,335,502 B `2fb7dbc4…`）。
- **未实机验证**：用户要求「做好后我来安装」；遵守不启动模拟器（电池）与不操作物理真机的约束，本轮仅完成主机侧构建与静态/单元验证，等待用户真机安装验收两套字体所覆盖的界面/剧情文字、字形回退与联网回归。测试：Rust workspace 4；host 100 core + 113 music-part + 19 story-script 通过；stage3 14、adapter-gen 7 通过；translation-prod 40、story-prod 16、census 9、release 9 通过。

## 26. 2026-12-29 v19：两套下载 TMP 字体替换为极影毁片辉宋与 v0.16.0 发布

- **需求与范围**：按用户指示把 v18 的 `上图东观体-粗体.ttf` 换成用户提供的 `极影毁片辉宋.ttf`（用户说明其覆盖 GB/T 2312、Big5 与 JIS X 0208）；继续仅替换运行时下载的 `font/matissevpro.xab`、`font/tsukuminpr6nb.xab`，原版字体 bundle 仅保存在本地 `_local/ui_localization/decrypted/` 与 `_local/stage4/prod_v19/source_fonts/`，不入库。
- **输入字体**：`/Users/hakujinsorahane/Downloads/极影毁片辉宋/极影毁片辉宋.ttf`，**27,898,044 B**，SHA-256 `0cdd47224490fc0be4240cd5839437f9ab4230354dcc9c68181edce0cc993e40`；TrueType `glyf`，30,542 glyphs / 30,996 cmap 码点，unitsPerEm 1024，weight 700，fsType 0；name ID 16 family 为 `极影毁片辉宋`（name ID 6 PostScript `KTXP Kaguya Serif Bold`）；内嵌版权 `Copyright © 2017 Adobe Systems Incorporated (http://www.adobe.com/).`、`Noto is a trademark of Google Inc.`，OFL 1.1（同目录 `LICENSE.txt` 与 name ID 13/14；另附 `IPA.txt`）。本地副本 `_local/stage1/JiyingHuisong-Bold.ttf`。
- **覆盖检查**：当前 payload 100,376 条译文共 3,923 个不同码点，该字体缺字 **0**；GB2312 可解码双字节 7,445 对缺 0，Shift_JIS 14,880 对缺 0，Big5 13,710 对中仅 2 个非译文符号映射（0xA1C5→U+02CD、0xA1E3→U+223C）不在 cmap。因 payload 全覆盖，不再合并任何 Noto 后备字形，TTF 原样嵌入（27,898,044 B SHA-256 `0cdd4722…`）；PIL 抽样渲染确认中文、假名、常用符号与日文汉字/异体字（燐 袿 椛 鵺 猯 侘 狛 廃 霊 処 辻 菫 俵 潟 毘、♪ ※ ‐ ‼ ― 〜 ♡ 々 ❶-❺、≒ ≈）正常。
- **工具改动**：`tools/font-baker/bake_localized_font_xab.py` 将 `--fallback-otf` 与 profile `fallback_font` 改为可选：payload 缺失码点与 `fallback_ranges` 均为空时直接嵌入原 TTF（`fallback_used=false`、`fallback_glyphs_added=0`、保留原 SHA-256），仅在需要时才加载后备字体合并并校验 unitsPerEm；报告新增 `fallback_used`。`payload/fonts/localized_font_profiles.json` 更新 `source_font` 为极影毁片辉宋（sha256/size/许可/OFL 说明），`fallback_font: null`、`fallback_ranges: []`，两套 profile `family_name` 改为 `极影毁片辉宋`。
- **字体烘焙结果**：`_local/stage4/prod_v19/fonts/matissevpro.xab` **26,776,658 B**，SHA-256 `76365a54065f53644c36ebe02eb3d1adde578404affb6c0434835463aa6bab4d`；`tsukuminpr6nb.xab` **12,324,853 B**，SHA-256 `268089ab2911a7e8dd4d6f49159f9396215299c11e83e7437caf26e4cbfa3467`；TMP 自动态（`m_AtlasPopulationMode=1`、4096² Alpha8 可读清零内联且 stream 清空），legacy Font `m_FontData` 逐字节等于输入 TTF、`m_FontNames=["极影毁片辉宋"]`、`m_FaceInfo.m_FamilyName="极影毁片辉宋"`，UnityPy 重载自检通过；报告 `_local/stage4/prod_v19/fonts/bake_report.json`。字形审计（同一 TTF）：100,376 条 / **1,660,007** 去重码点 / 缺字 0（`_local/stage4/prod_v19/glyph_audit.json`）。
- **开发 bundle 与 APK**（版本 `0.16.0-dev.2`，**12 文件**）：`_local/stage4/prod_v19/bundle` manifest SHA-256 `8c58c40bbf110ee9b4fff65da4b62ddfaaec0a15fb69f8b0527f086fd7c5312a`（adapter `e695cbb4…`、module `0494183a…`、wrapper `7473eab2…`、translation `d2f10f8a…`、font common `681263c5…`、c_ui `e5801059…`、hako `eca3332a…`、m_ep `5a5addad…`、m_event `747b9210…`、m_cloud `1dfafac2…`、font_matissevpro `76365a54…`、font_tsukuminpr6nb `268089ab…`）。APK `_local/stage4/prod_v19/patched_stage4_v19.apk` **161,188,403 B**，SHA-256 `d58323aae8a7175bb95bbf67e777c41b84f1a6207d61123b409ae6038fd66631`（含 `--feature high-fps`，与已安装的 v0.15.0 一致）：CLI verify valid=true、files_verified 12、features `["high-fps"]`、app_label 东方弹幕神乐 Reborn、v1/v2/v3 true；`apksigner` v1/v2/v3 通过（证书 SHA-256 `078b07a26595817eb0b9a196167377d6a169636b5275a3f3c8dacbf992282857`，仅 META-INF 未保护警告）；APK 内 `assets/font/matissevpro.xab`、`assets/font/tsukuminpr6nb.xab` 均为 ZIP_STORED 且哈希等于上述输出。KZTP 沿用 v17：10,989,740 B `d2f10f8a…`，source_set_id `14596272165884831640`，CRC32 `4050036304`，entry_count 100,376（display 82,240 / template 18,136 / protected 1,040）；payload/译文未改。
- **许可与声明**：`scripts/release/generate_notices.py` 的 Fonts 段改为极影毁片辉宋声明（OFL 1.1、Adobe 版权、30,542 glyphs / 30,996 cmap、无需后备合并），Noto 段注明仅 `common.xab` 及工具保留可选后备能力；`THIRD_PARTY_NOTICES.md` 已重新生成，`scripts/release/README-INSTALL.md`、`README.md` 字体许可说明同步为 Noto Sans CJK SC 与极影毁片辉宋（均 OFL 1.1）。
- **真机安装与验收**：按用户明确授权，将预发布 APK `_local/stage4/prod_v19/patched_stage4_v19.apk`（161,188,403 B `d58323aa…`）在唯一已连接的 Android 17 真机上执行 `adb -s <目标> install -r` 覆盖安装成功，`base.apk` 大小与安装包一致、`firstInstallTime` 保留（未卸载/清数据）；已启动游戏，但设备随后从 ADB 断开，未取得启动后截图/实时日志。用户随后确认「可以 release 了」。
- **v0.16.0 发布构建**：仓库版本号升至 **0.16.0**（`Cargo.toml`、`Cargo.lock`、workflow `RELEASE_VERSION` 同步，提交 `46fc679`；README 教程示例由 0.15.0 更新为 0.16.0）。release bundle `_local/stage4/prod_v19/bundle_release` 版本 **0.16.0**，12 文件，manifest SHA-256 `378f1b7da3d875ac1752e593dbc89b89dddd9ff0690ab9f87d227988d38d8c9e`（与开发版仅 manifest `version` 不同，其余 11 个文件哈希一致）；本地 release APK `_local/stage4/prod_v19/patched_stage4_v19_release.apk` **161,188,402 B**，SHA-256 `9c8803fe84aade79c8aa000e523d620f9641f6eaeec308dbe674c624b8865c61`（含 `--feature high-fps`；CLI verify valid=true / files_verified 12 / v1/v2/v3 true / app_label 东方弹幕神乐 Reborn；apksigner v1/v2/v3 通过，证书 `078b07a2…`）。
- **GitHub Release v0.16.0 与发布资产**：https://github.com/sorahane0227/KosuzuRebornPatch/releases/tag/v0.16.0 （tag `v0.16.0` → 提交 `46fc679`，正式版非草稿；5 资产 GitHub 计算的 digest 与本地一致，不含 APK/原版字体/密钥、归档均含 MIT `LICENSE`）。发布目录 `_local/stage4/prod_v19/dist/`：
  - `KosuzuRebornPatch-0.16.0-linux-x64.tar.gz` **787,297 B**，SHA-256 `07e20897d8eeb0fd74b1fcdd24b7510972dab45c3699880ee9f4350ba94c6aa1`；
  - `KosuzuRebornPatch-0.16.0-macos-universal.zip` **1,344,362 B**，SHA-256 `e75bf56bf14a869f9dad9420a289f6d7d13334438b3de7076d09313d88cbb24b`；
  - `KosuzuRebornPatch-0.16.0-windows-x64.zip` **684,502 B**，SHA-256 `aab4069b247214c72cfe464da7e00085539c00200e5a544f3219629d9ae463ec`；
  - `patch-bundle-0.16.0.zip` **70,382,491 B**，SHA-256 `c1cdce3a86857a6a0614ebcc71415e5f5eef9239c4ff57f7f09521897e74418b`（bundle 0.16.0 12 文件 + `PAYLOAD_MANIFEST.json` `apk_included=false` + 文档/许可/`licenses/OFL-NotoSansCJKsc.txt`，共 19 条目含目录）；
  - `SHA256SUMS` **416 B**，SHA-256 `009ffb7e019bccdaec1d02538376d661741273cbf9de9c3e9500f7e16bcb6f5f`（LF 换行，4 个归档全部匹配）。
  - CI：push `46fc679` 触发 run `52498559434`，linux-x64 / macos-universal / windows-x64 与 Portable engine tests（含 Python 三套测试与 host 原生测试）四个 job 全部 success；三端 CLI 归档取自该 run 工件。macOS 归档解包冒烟 `--version` = `kosuzu-reborn-patch 0.16.0`；载荷归档解包 `bundle verify` 返回 valid=true、file_count 12、entry_count 100,376、display 82,240、template 18,136、protected 1,040、CRC32 4050036304、source_set_id 14596272165884831640；`scripts/release/audit_release.py` 结果 `ok=true`（仓库 133 文件 0 问题、4 个归档 0 问题，`_local/stage4/prod_v19/release_audit_dist.json`）。
- **测试**：Rust workspace 4（CI）；host 100 core + 113 music-part + 19 story-script（CI Portable）；stage3 14（本地，含 release CLI 0.16.0）；adapter-gen 7；translation-prod 40；story-prod 16；census 9；release 9。


## 27. 2026-12-29 v20：高帧率严格模式（全局锁定 120 fps，开发版）

- **需求**：用户反馈选歌进入游戏、歌曲信息 splash 消失后，帧率有时要延迟很久才从 60 切换到 120，此时游戏已开始；要求把高帧率实现改为严格模式，实现 App 全局锁定 120 fps。
- **原生策略**：`native/kosuzu_patch/core/frame_rate_policy.h` 移除旧的 30→60 / 60→120 映射；启用时 `map_target_frame_rate(requested, true)` 对任何请求值（30、60、120、90、100、0、-1 等）一律返回 `kStrictTargetFrameRate = 120`，禁用时原样透传。`patch_runtime.cpp` 的 `kosuzu_hook_set_target_frame_rate` 仍仅在 APK 含 27 B 标记 `assets/kosuzu_feature_high_fps`（内容沿用 `kosuzu.feature.high_fps.v1\n`）时安装为第 7 个 hook；首次拦截输出一条 `apply high-fps strict: targetFrameRate %d -> %d`，loader 日志 `optional features: high_fps=enabled(strict 120)`。时间缩放、音频驱动、节奏判定与联网逻辑未改动；实际能否达到 120 fps 仍受设备显示刷新率、温控与系统策略限制。
- **CLI 文案**：`--feature` 帮助改为“可选高帧率严格模式：全局锁定 120 fps”；人类可读 `verify`/`patch` 可选功能显示改为 `高帧率严格模式（high-fps，全局 120 fps）`（JSON `features` 名称仍为 `high-fps`）。README、`scripts/release/README-INSTALL.md`、`AGENTS.md`、`CLAUDE.md` 同步严格模式说明；历史 v13 映射说明仅作为版本记录保留。
- **测试**：`tests/host/test_core.cpp::test_frame_rate_policy` 更新为严格断言（启用时 30/60/120/90/100/0/-1 全部 →120，禁用时不变）；`tests/stage3/test_stage3.py` 人类输出断言更新。已运行并通过：host 100 core + 113 music-part + 19 story-script；Rust workspace 4；stage3 14；adapter-gen 7。
- **构建产物（开发版，未发布、未改发布版本号）**：原生模块 `_local/stage2/build_native/libkosuzu_patch.so` **261,056 B**，SHA-256 `f0b91c100cf8d297dc90194ad00167064baea9f750e923af5d885c69ef54ab13`；bundle `_local/stage4/prod_v20/bundle` 版本 `0.17.0-dev.1`（12 文件，manifest SHA-256 `40b4f9df69aea67d04a3a2d6aad4250a0e5281216f5eb667b8e6d972e4451eaf`；其余 11 文件沿用 v0.16.0，仅 module 替换）；本地 APK `_local/stage4/prod_v20/patched_stage4_v20_highfps.apk` **161,188,110 B**，SHA-256 `12068435ea8dc4c215ed8c61ed98d30fbcd717f47f7ea0b3d60d79338dbf620a`（`--feature high-fps`）：CLI verify valid=true、files_verified 12、features `["high-fps"]`、app_label 东方弹幕神乐 Reborn、translation entry_count 100,376（display 82,240 / template 18,136 / protected 1,040，CRC32 4050036304、source_set_id 14596272165884831640，均沿用 v17）、v1/v2/v3 true；`apksigner` v1/v2/v3 通过（证书 SHA-256 `078b07a2…`）；APK 内 `lib/arm64-v8a/libkosuzu_patch.so` 哈希等于上述严格模式模块，标记资源内容 27 B 正确。
- **未实机验证**：遵守不运行模拟器、不擅自操作物理真机；等待用户安装 `patched_stage4_v20_highfps.apk` 验证全局 120 fps、切换时机与联网。


## 28. 2026-12-29 v20：高帧率严格模式发布为 v0.17.0

- **真机验收**：按用户授权，将 `_local/stage4/prod_v20/patched_stage4_v20_highfps.apk`（161,188,110 B `12068435…`）覆盖安装到已连接真机（`adb -s <目标> install -r` Success；firstInstallTime 2026-12-29 01:19:30 保留，lastUpdateTime 20:47:46，未卸载/未清数据）并启动；日志确认 `optional features: high_fps=enabled(strict 120)`、`pack ok: entries=100376 display=82240 template=18136 protected=1040 source_set=14596272165884831640`、`ui overrides` 5 项 present、`font overrides` 2 项 present、`ACTIVE adapter=dankagu-android-2.1.0-2092-arm64 hooks=7 translation=enabled`、`apply high-fps strict: targetFrameRate 100 -> 120`、`ui override embedded: layout/c_ui/img.xab`；用户随后确认「可以 release 了」。
- **发布版本与构建**：仓库版本号升至 **0.17.0**（`Cargo.toml`/`Cargo.lock`/workflow `RELEASE_VERSION`/README 示例同步，提交 `3a1a3e2`）。release bundle `_local/stage4/prod_v20/bundle_release` 版本 **0.17.0**、12 文件，manifest SHA-256 `65e56a10f3d7ee143741ec2da44351c3a3fec2804cc6b6764738eccac297fa62`（除 module 严格模式 `f0b91c10…` 外其余 11 文件沿用 v0.16.0）。用 release bundle 重签并验证的本地 release APK `_local/stage4/prod_v20/patched_stage4_v20_release.apk` **161,188,109 B**，SHA-256 `64f467809ca42dd1ce43b2518073ae79cf85751fd54cf37744e17ab8f96e91e3`（含 `--feature high-fps`）：CLI verify valid=true、files_verified 12、features `["high-fps"]`、app_label 东方弹幕神乐 Reborn、translation entry_count 100,376（display 82,240 / template 18,136 / protected 1,040，CRC32 `4050036304`、source_set_id `14596272165884831640`，沿用 v17）、v1/v2/v3 true；`apksigner` v1/v2/v3 通过（证书 SHA-256 `078b07a2…`）；APK 内 `lib/arm64-v8a/libkosuzu_patch.so` 哈希 `f0b91c10…`，标记 `assets/kosuzu_feature_high_fps` 27 B。该 APK 不随 Release 分发，仅记录哈希。
- **GitHub Release v0.17.0**：https://github.com/sorahane0227/KosuzuRebornPatch/releases/tag/v0.17.0 （tag `v0.17.0` → 提交 `3a1a3e2`，正式版非草稿/非预发布，5 资产 GitHub 计算 digest 与本地一致，不含 APK/原版字体/密钥）。发布目录 `_local/stage4/prod_v20/dist/`：
  - `KosuzuRebornPatch-0.17.0-linux-x64.tar.gz` **787,357 B**，SHA-256 `32fc325c30cf2a10ebb9ce2d21840aff68c9dd2a3ca3685c6a5e60a9437fc0bd`；
  - `KosuzuRebornPatch-0.17.0-macos-universal.zip` **1,344,440 B**，SHA-256 `51f3d7cd6981d0ee7e9436f837da505c411a0c09e3bb0ac1021875dc47d29cde`；
  - `KosuzuRebornPatch-0.17.0-windows-x64.zip` **684,593 B**，SHA-256 `229926ab532c13011d1d7ae3e218655454a2686518a42ce0be4bc9ffa3fa6a2c`；
  - `patch-bundle-0.17.0.zip` **70,382,273 B**，SHA-256 `351ae786d8cf2a58c7c437d2760528259f64015455ea19cf454b7635826bde94`（bundle 0.17.0 12 文件 + `PAYLOAD_MANIFEST.json` `apk_included=false` + 文档/许可/OFL，共 18 文件条目、不含 APK）；
  - `SHA256SUMS` **416 B**，SHA-256 `e4c7261f8e27e6dbb8e85378456091978d444198ac8b680b6b9e203b3505e1cd`（LF 换行，4 归档全部匹配）。
  - CI：提交 `3a1a3e2` 触发 run `52524626983`，linux-x64 / macos-universal / windows-x64 与 Portable engine tests 四个 job 全部 success；三端 CLI 归档取自该 run 工件。macOS 归档解包冒烟 `--version` = `kosuzu-reborn-patch 0.17.0`，`inspect` JSON 与本地一致；载荷归档解包 `bundle verify` valid=true、12 文件、entry_count 100,376、display 82,240、template 18,136、protected 1,040、CRC32 4050036304、source_set_id 14596272165884831640；`scripts/release/audit_release.py` 结果 `ok=true`（仓库 133 文件 0 问题、4 归档 0 问题，`_local/stage4/prod_v20/release_audit_dist.json`）。
- **测试**：Rust workspace 4；host 100 core + 113 music-part + 19 story-script；stage3 14；adapter-gen 7；release 9 全部通过。
