# KosuzuRebornPatch 完整开发计划

- 状态：Stage 1 技术 Spike、Stage 2 运行时 MVP、**Stage 3 正式补丁器 CLI/适配工具**、Stage 4 远程文本普查（只读）、**Stage 4 正式翻译生产（v1–v12）**与 **Stage 5 跨平台 CLI 发布与三端验证**均已完成（Stage 1–5；见 `docs/SPIKE_REPORT.md`、`docs/STAGE2_REPORT.md`、`docs/STAGE3_REPORT.md`、`docs/STAGE4_CENSUS_REPORT.md`、`docs/STAGE4_PRODUCTION_REPORT.md`、`docs/STAGE5_REPORT.md`、`docs/STAGE6_REPORT.md`）；普查分类与范围已确认（报告 §8）。最新 **v10（bundle v0.10.0）**共 **90,660 条**译文（display 72,524 + template 18,136；含剧情脚本 143 批 / 56,677 条），已完全移除拼音 ruby，并完成全量剧情风格润色、气泡换行整理与剧本多行块智能合并；v7 补译漏翻项目名/默认队伍名并统一“幻想回归 壹/贰/叁”；v8 全局“俱乐部”→“同好圈”（保留专名“秘封俱乐部”）与 3 组 17 个烘焙图标本地化（`ガチャ`→“梦见签”）；v9 全局“景点”→“地标”、“箱庭”→“幻想箱庭”，剧情选择“はい”显示“好”（仅 display，`btn_yes` 模板保持“是”），底部“弹幕神乐”字号增大一号、“幻想箱庭”同字号同位置，并为 4 张剧情入口横幅新增中文标题（原主/副标题保留；新增 `m_ep/img.xab` 覆盖）；v10 清理非剧情主数据标点（角括号→中文引号、`……。`→`……`、中文标点后全角空格，保护专名/标签/占位符/首尾空白保留）。字形审计 1,498,703 个去重码点 / 缺字 0，payload 18,229,737 B SHA-256 `b430bc95…`，KZTP 9,910,848 B (`03308cd1…`，`source_set_id` `2951952190501079516`)、bundle v0.10.0（8 文件）与重签 APK（120,128,944 B，`766f5a91…`）通过校验；Android 14 模拟器已验证 v10 覆盖安装（保留 UID 10196 / 约 3.0G 数据）、`hooks=6`、三处 UI 覆盖 `c_ui/hako/m_ep`、中文显示与联网正常（报告 §12–§17）；按用户电池要求已停止模拟器，物理真机未操作。图片烘焙文字仅做用户指定范围，其它图片字、服务器动态公告、WebView 不在范围。**跨平台 GUI 已按用户 2026-12-28 决定取消，只保留跨平台 CLI**；Stage 5 已完成 CLI 0.10.0 中文交互、三端构建/打包/CI 与发布归档；**Stage 6 主机侧已完成并发布首个公开版本 v0.11.0**（https://github.com/sorahane0227/KosuzuRebornPatch/releases/tag/v0.11.0 ）：CLI 0.11.0 输出 APK 应用名称改为“东方弹幕神乐 Reborn”（`inspect`/`verify` 报告 `app_label` 并强制校验，保留包名/版本/组件/签名与联网逻辑）；合规审计 0 问题、术语审计 error 0 / warning 1（人工复核）、16 KB ELF 对齐静态检查通过、CI run `52331870069` 四 job 成功、最终 `SHA256SUMS` 与五资产 Release 完成；设备实测项因用户电池要求停模拟器且物理真机未授权而暂缓（待用户验收）。**公开准备（2026-12-29）**：许可证定为 **MIT**（`LICENSE`）、README 重写（四部分 + 目前仅支持 Android 平台 + 不再分发游戏文件与引继 ID 提醒）、CONTRIBUTING/AGENTS/CLAUDE 贡献者文档、发布打包与审计接入 `LICENSE`、个人路径/真机序列号脱敏；**v13 可选高帧率模式（2026-12-29）**：按用户“先采用简单映射”决定，新增非默认 `patch --feature high-fps`（APK 内嵌 `assets/kosuzu_feature_high_fps` 标记时安装第 7 个 hook `Application.set_targetFrameRate`，映射 30→60、60→120，其他值不变；默认仍只安装 6 个 hook），payload/KZTP/UI 沿用 v12；CLI/bundle 0.14.0、模块 `2bb43f7b…`、host APK `e6020cbc…` 通过主机侧校验，等待用户真机验收后发布；**v14 对话段末句号省略（2026-12-29，开发中，未改发布版本号）**：新增 `tools/translation-prod/trim_dialogue_period.py` 处理角色语音/地标气泡 payload（6,844 条，仅删除段末可见 `。`），`native/kosuzu_patch/core/story_script.cpp` 在运行时对剧情每个文本块最后一行译文省略末尾 `。`（段内句号、`！？…`、`。”` 等闭引号/括号结尾保留），payload 100,376 条（20,335,514 B，`d4ec6e65…`）、KZTP 10,989,748 B（`fdd62b53…`）、本地开发 bundle `0.15.0-dev`（9 文件）与 APK（`8d9aff9c…`，含 `--feature high-fps`）通过校验，尚未真机实测；**v15 剧情“泡泡”（2026-12-29，开发中）**：13 条剧情 display 译文“肥皂泡”→“泡泡”（13 处），payload 100,376 条（20,335,475 B，`71081612…`），KZTP 10,989,722 B（`e46e9896…`），本地开发 bundle `0.15.0-dev.2` 与 APK（`ebac5ce2…`，含 `--feature high-fps`）通过校验，尚未真机实测；**v16 术语统一与 m_cloud 贴图（2026-12-29，开发中）**：我的空间→个人空间、`ユメのしずく` 各变体统一“梦之露水”、ナカヨシ系统“好友”→“友谊”（真实好友系统与叙述保留“好友”）、属性“ショット”镜头→射击，共改 405 条（display 45/template 360）；新增第 5 个 UI 覆盖 `layout/m_cloud/img.xab`（キャラ選択→选择角色），payload 100,376 条（20,335,502 B，`e83a10a1…`），KZTP 10,989,740 B（`1e564366…`），模块 `dbaff432…`，本地开发 bundle `0.16.0-dev`（10 文件）与 APK（`b7e01bf4…`）通过校验，尚未真机实测；**v17「加成值」统一（2026-12-29，随 v0.15.0 发布）**：按用户决定仅将 `補正値` 的“补正值/修正值/加成值”统一为“加成值”（70 条改动、88 处；统一后 76 条/94 处），其余候选未改；payload 100,376 条（20,335,502 B，`2fb7dbc4…`），KZTP 10,989,740 B（`d2f10f8a…`），版本号升至 0.15.0，release bundle 0.15.0（10 文件）与 APK（`8ffcb82a…`，含 `--feature high-fps`）通过校验并已按授权覆盖安装到 Android 17 真机；GitHub Release v0.15.0 已发布（https://github.com/sorahane0227/KosuzuRebornPatch/releases/tag/v0.15.0 ，五资产/校验和见 `docs/STAGE4_PRODUCTION_REPORT.md` §24，tag `f018a9b`，CI run `52464779288` 四 job 成功）
- 版本：0.28（2026-12-29；最新发布 **v0.17.0**（v20 高帧率严格模式全局锁定 120 fps + v19 极影毁片辉宋字体 + v17 译文/KZTP/UI，bundle 0.17.0，12 文件，含 2 套字体包与 5 个 UI 覆盖），此前 v0.16.0（v19 极影毁片辉宋字体），v0.15.0（v17），v0.14.0（v13 可选高帧率 `--feature high-fps`），v12 发布 v0.13.0；仅 CLI、无 GUI）
- 最新发布数据 v19（2026-12-29，已随 v0.16.0 发布）：按用户要求将 v18 的上图东观体替换为 `极影毁片辉宋.ttf`（27,898,044 B `0cdd4722…`，30,542 glyphs / 30,996 cmap，覆盖全部 3,923 个译文码点，无 Noto 后备合并；OFL 1.1），两套字体 bundle 重建为 `matissevpro.xab` 26,776,658 B `76365a54…` / `tsukuminpr6nb.xab` 12,324,853 B `268089ab…`；`bake_localized_font_xab.py` 改为 fallback 可选，profile family `极影毁片辉宋`；release bundle 0.16.0（12 文件，manifest `378f1b7d…`，沿用 `IsEmbeddedBundle` 字体覆盖、模块 `0494183a…`）；本地 release APK `_local/stage4/prod_v19/patched_stage4_v19_release.apk` 161,188,402 B `9c8803fe…`（含 `--feature high-fps`，CLI/apksigner v1/v2/v3 通过），真机已覆盖安装预发布 APK `d58323aa…`；GitHub Release v0.16.0 已发布（三端 CLI + patch-bundle 70,382,491 B + SHA256SUMS，不含 APK）；`THIRD_PARTY_NOTICES.md` / README / 许可说明同步为极影毁片辉宋。
- 最新发布数据 v20（2026-12-29，已随 v0.17.0 发布）：高帧率实现由 30→60/60→120 映射改为严格模式，启用 `--feature high-fps` 后任何 `Application.set_targetFrameRate` 请求均锁定为 120 fps（禁用时透传），首次日志 `apply high-fps strict`；模块 `_local/stage2/build_native/libkosuzu_patch.so` 261,056 B `f0b91c10…`；开发 bundle `0.17.0-dev.1`（manifest `40b4f9df…`）与预发布 APK `12068435…`；release bundle `_local/stage4/prod_v20/bundle_release` 0.17.0（12 文件，manifest `65e56a10…`，12 文件中仅 module 与 v0.16.0 不同）；本地 release APK `_local/stage4/prod_v20/patched_stage4_v20_release.apk` 161,188,109 B `64f46780…`（含 `--feature high-fps`，CLI verify valid/files_verified 12/v1–v3 true，apksigner v1–v3 通过）。GitHub Release v0.17.0 已发布（三端 CLI 787,357 / 1,344,440 / 684,593 B，patch-bundle 70,382,273 B，SHA256SUMS 416 B，不含 APK；CI run `52524626983` 四 job 成功，审计 `ok=true`）。真机已覆盖安装预发布 APK 并启动，日志确认 `optional features: high_fps=enabled(strict 120)` 与 `apply high-fps strict: targetFrameRate 100 -> 120`，用户验收后确认可以 release。
- 最新开发数据 v20（2026-12-29，未发布、未改发布版本号）：高帧率实现由 30→60/60→120 映射改为严格模式，启用 `--feature high-fps` 后任何 `Application.set_targetFrameRate` 请求均锁定为 120 fps（禁用时透传），首次日志 `apply high-fps strict`；模块 `_local/stage2/build_native/libkosuzu_patch.so` 261,056 B `f0b91c10…`；bundle `_local/stage4/prod_v20/bundle` `0.17.0-dev.1`（12 文件，manifest `40b4f9df…`）；APK `_local/stage4/prod_v20/patched_stage4_v20_highfps.apk` 161,188,110 B `12068435…`（含 `--feature high-fps`，verify/apksigner v1–v3 通过，KZTP/译文/UI/字体沿用 v19）；未运行模拟器或真机，等待用户安装验收。
- 最新数据 v11（2026-12-29，开发版本 0.12.0，未建新 Release）：在 v10 基础上修复 Clear 语义（仅 `PresetMenuPanel01` / `PresetClearDialogTitle` / `Cacheclear_button` 三个模板改为“清除”，保留其他“通关”）、补入 3 条“下载中.”“..”“...”显示变体、新增地标角色气泡翻译 9,712 条（25 批）、新增活动页左下 4 图标（奖励/排行榜/说明/详情）与右下“神乐连奏”单行圆钮（字号/描边/位置对齐主界面“弹幕神乐”），并新增第 4 个 UI 覆盖 `m_event/img.xab`；KZTP 条目上限由 100,000 提高到 500,000。最终 payload **100,375 条**（display 82,239 + template 18,136；protected 1,040），20,355,844 B，SHA-256 `abc36fb5…`；字形审计 1,666,843 去重码点 / 缺字 0；KZTP 11,003,370 B（`abb42661…`）；bundle v0.12.0（9 文件）；APK 122,032,458 B（`d7da346a…`），CLI/apksigner v1/v2/v3 通过；**未在模拟器或真机实测**（遵守用户电池要求且物理真机未授权），待用户真机验收。
- 最新数据 v12（2026-12-29，开发版本 0.13.0，未建新 Release）：在 v11 基础上将源文 `こだわり`（display 与 `Expedition_Setting_Button` 模板）由“讲究”改为“偏好设置”；统一活动名 `白き刃とジューンブライド・ゲーム、決戦！`（display 与 `ExpeditionMission_Name_20003204`）为“纯白之刃与六月新娘游戏，决战！”；新增 display 运行时字面量 `キャラ詳細`→角色详情；`btn_c_ui_home_br_8` 神乐连奏按主界面 `btn_1` 环形直径等比缩放（ink 19、中心 (91,143)），`btn_c_ui_home_br_7` おでかけ→外出同规格重绘，`btn_m_event_sub_1` キャラ詳細→角色详情并入活动页图标本地化。最终 payload **100,376 条**（display 82,240 + template 18,136；protected 1,040），20,356,046 B，SHA-256 `65a9a905…`；字形审计 1,666,855 去重码点 / 缺字 0；KZTP 11,003,436 B（`caf698f8…`）；bundle v0.13.0（9 文件）；APK 122,032,370 B（`1c682798…`），CLI/apksigner v1/v2/v3 通过；**未在模拟器或真机实测**，待用户真机验收。
- 历史数据 v14（2026-12-29，开发中，未改发布版本号，未发布）：在 v12 文案/UI 基础上，对剧情脚本（运行时 `story_script.cpp`）与角色语音/地标气泡（payload display，via `trim_dialogue_period.py`）省略段落末尾可见 `。`，段内句号与 `！？…`/闭引号/括号结尾保留；payload **100,376 条**（display 82,240 + template 18,136；protected 1,040），20,335,514 B，SHA-256 `d4ec6e65…`；修改 6,844 条（角色语音 2,911 + 地标气泡 3,933）；字形审计 1,660,011 去重码点 / 缺字 0；KZTP 10,989,748 B（`fdd62b53…`，source_set_id `693236827069934507`，CRC32 `2030143298`）；本地开发 bundle `0.15.0-dev`（9 文件）与 APK `8d9aff9c…`（含 `--feature high-fps`）通过 CLI/apksigner 校验；**未在真机实测**，待用户验收。
- 最新数据 v15（2026-12-29，开发中，未改发布版本号，未发布）：在 v14 基础上将剧情对话中指代神秘泡泡的 13 条 display 译文由“肥皂泡”改为“泡泡”（13 处，模板层与其它语境不动）；payload **100,376 条**（display 82,240 + template 18,136；protected 1,040），20,335,475 B，SHA-256 `71081612…`；字形审计 1,659,998 去重码点 / 缺字 0；KZTP 10,989,722 B（`e46e9896…`，source_set_id `11303635888373522011`，CRC32 `825399441`）；本地开发 bundle `0.15.0-dev.2`（9 文件）与 APK `ebac5ce2…`（含 `--feature high-fps`）通过 CLI/apksigner 校验；**未在真机实测**，待用户验收。
- 目标平台：Windows x86_64 / macOS universal / Linux x86_64（补丁器）；Android arm64-v8a（游戏，v1；**项目目前仅支持 Android 平台**）
- 远期扩展：iOS IPA 后端（不属于 v1，见 §12）

---

## 1. 项目定位与范围

KosuzuRebornPatch 是一个 PC 端跨平台本地补丁工具，面向**没有 root 的普通 Android 用户**。

用户提供自己合法持有的原版 APK；补丁器在本地校验版本、注入补丁载荷、重新签名，输出可安装的 patched APK。补丁本体负责在游戏运行时替换简体中文显示文本并注入中文 TMP 字体，**不触碰联网逻辑、下载流程、登录鉴权、master tar 和完整性校验流程**。

### 1.1 必须达成的目标

1. Windows、macOS、Linux 三端补丁器输出一致的补丁结果。
2. 免 root；输出为普通 APK，可安装到 Android arm64-v8a 设备。
3. 主界面、菜单、公告、错误提示、动态文本有完整简体中文显示。
4. 保持原版网络功能：登录、公告、master 下载、`CheckSchemaHash`、账号/引继/退款等流程行为不变。
5. 不改变服务端数据；不代理、不解密/重写下载的 master tar。
6. 不浪费用户设备性能：hook 只在文本更新时执行，不能逐帧挂载开销；字体图集方案可接受。
7. 仅分发补丁器与补丁载荷，不分发完整游戏 APK、原版资源或专有字体。
8. 可回退：原版 APK 不被修改；用户保留原版即可重新安装回原版。
9. 可更新：本机保存签名密钥，后续 patched 版本沿用同一密钥和更高 versionCode，支持覆盖安装保留数据。
10. 版本不匹配时明确拒绝改动，不猜测偏移、不输出可能损坏的 APK。
11. 版本更新可维护：以最小 hook 面、元数据符号定位与适配器生成器降低新版本适配成本，详见 §4.6。

### 1.2 非目标

- root 运行时补丁（Zygisk/LSPosed）；作为未来独立方案，不纳入 v1。
- Android 手机端 App 离线改包。
- 修改 master tar / 缓存 / 服务器返回。
- 翻译图片内烘焙文字、视频字幕、Live2D 内嵌文字（若有，另立需求）。
- 绕过游戏完整性、反作弊或付费限制。
- 提供原版 APK 下载、分发或解密工具。
- v1 不实现 iOS IPA 修改：只保留共享层与平台边界，待 Android v1 稳定后单独立项评估（见 §12）；不提供 FairPlay 解密或 DRM 绕过。

### 1.3 已知约束

- 游戏 APK 目前只有 `lib/arm64-v8a`，Unity 版本为 `2020.3.33f1`。
- 目标版本 `libil2cpp.so` 约 112 MB，RVA 与版本强相关。
- 补丁器要处理约 100 MB 的 APK，峰值内存与临时磁盘需受控。
- 仅静态分析过原版；**签名改变对线上服务的实际影响必须真机回归验证**。
- 已确认 `libsigner.so` 是 Adjust SDK 的归因签名库，不是 APK 完整性校验；未发现明显 Play Integrity 代码，但不能据此保证服务端不校验。

---

## 2. 产品决策

### 2.1 仓库：单 monorepo

采用**一个仓库** `KosuzuRebornPatch`，包含：

- PC 补丁器（Rust，跨平台 CLI；无 GUI）
- Android 原生 hook 模块（C++）
- 翻译/字体数据与构建工具
- 版本适配清单
- 测试夹具生成器与 CI/发布配置

理由：

- 补丁模块、字体资产、翻译包、适配清单和补丁器必须严格版本匹配；单仓库便于在同一个 release 中原子发布。
- 只有一个 issue tracker、一套 CI、一套版本号。
- 不引入跨仓库 submodule 或 token 同步问题。
- 初始团队和代码量不足以抵消多仓库的维护成本。

### 2.2 补丁器形态：跨平台 CLI，无 GUI / TUI

- 用户于 2026-12-28 明确决定：**取消跨平台 GUI 开发，只保留跨平台 CLI**。因此不引入 `egui/eframe` 或其它 GUI 框架，不规划图形界面页面、拖拽窗口与 GUI 发布包。
- 同一可执行文件 `kosuzu-reborn-patch` 即全部产品形态，用于版本识别、离线打补丁、校验、密钥管理与排障；不做独立 TUI，避免额外维护成本。
- CLI 是 Stage 3 已实现并经模拟器验证的既有路径；后续只做三端构建、文档与可用性完善。

规划/现有命令：

```text
kosuzu-reborn-patch inspect <apk>      # 显示 APK 版本、支持状态、补丁兼容性
kosuzu-reborn-patch doctor             # 检查自身环境、密钥、补丁载荷
kosuzu-reborn-patch patch <apk> --bundle <dir> --output <out.apk> --key <key>
kosuzu-reborn-patch verify <apk> --bundle <dir>
kosuzu-reborn-patch key show|generate|export|import|rotate
kosuzu-reborn-patch bundle create|verify
kosuzu-reborn-patch export-logs        # 导出日志用于排障
```

所有逻辑集中在 `patch-core` 库，CLI 仅做参数解析与输出包装；不使用两条实现路径。打补丁默认离线、无遥测，输出明确的错误码与可读提示。

### 2.3 技术栈

| 层 | 选择 | 说明 |
|---|---|---|
| CLI | Rust（`clap`） | 唯一交互形态（用户已取消跨平台 GUI），三端单文件，无 GUI/TUI 运行时依赖 |
| APK/ZIP/ELF 处理 | Rust 自研/成熟 crate，必要时自定义 | 必须控制重写 ZIP 的对齐与签名块布局 |
| APK 签名 | Rust 实现 APK Signature Scheme v2/v3，必要时加 v1（依 minSdk） | 开发期以 Android `apksigner`/`apksig` 生成测试向量交叉验证 |
| 游戏内 hook | C++17 + Android NDK（固定版本） | arm64-v8a；AArch64 inline hook；尽量少依赖，许可证需审查 |
| 翻译/hash 表 | Rust 生成、原生 C++ 读取的自定义二进制格式 | 版本化、校验和、O(1) 哈希查找、缓存译文 |
| 字体 | 开源 OFL 中文字体 + Unity 2020.3.33f1 / 对应 TMP 版本离线烘焙 | 静态 SDF 图集为主，动态补充生僻字为可选 |
| 构建/发布 | GitHub Actions 三平台矩阵 | 发布产物仅补丁器、载荷、清单、校验和、第三方声明 |

补丁器保持**离线优先**：打补丁全程不需要网络；v1 不内建自动更新服务。

---

## 3. 系统架构

```text
用户原版 APK + 补丁包（由 KosuzuRebornPatch 携带）
        │
        ▼
┌──────────────────────────────────────────────┐
│              PC 补丁器（Rust）               │
│  inspect/version adapter → APK 重写         │
│  ELF 启动链注入 → 载荷写入 → 对齐 → 签名     │
│             CLI (clap) 调用 patch-core       │
└──────────────────────────────────────────────┘
        │ 输出 patched APK（使用用户本机签名密钥）
        ▼
Android arm64 设备（免 root）
┌──────────────────────────────────────────────┐
│ 原版游戏逻辑 + libil2cpp.so（不下载 tar 改动）│
│  libkosuzu_patch.so（启动时加载）             │
│   ├─ 版本守卫：匹配 build 指纹才启用         │
│   ├─ 翻译引擎：label 模板 + 最终字符串双层   │
│   ├─ TMP 显示 hook：PopulateTextBackingArray │
│   └─ 中文 TMP 主字体替换 + 原日文字体 fallback│
└──────────────────────────────────────────────┘
```

### 3.1 模块划分（当前实现，单仓库目录）

```text
KosuzuRebornPatch/
├─ README.md / CLAUDE.md
├─ docs/                  # 开发计划、基线、各阶段报告、KZTP 格式、Dev 流程
├─ Cargo.toml / Cargo.lock
├─ crates/
│  ├─ patch-core/         # 平台无关核心：清单/指纹/APK/ELF/KZTP/bundle/keystore/签名/补丁重写
│  └─ patcher-app/        # CLI 二进制（唯一交互形态；无 GUI）
├─ native/kosuzu_patch/   # C++17 Android NDK 原生模块（core/ + platform/android/ + wrapper/）
├─ payload/
│  ├─ adapters/           # 按游戏版本组织的适配清单（指纹/build-id/anchor/RVA+prologue）
│  ├─ translations/       # 简体中文译文（label / 源哈希 -> 译文；不含原版全文）
│  └─ fonts/              # 字体烘焙 profile（common 与两套下载 bundle）；不提交字体/源 bundle
├─ tools/
│  ├─ adapter-gen/        # validate / generate-native / bootstrap / 漂移报告
│  ├─ census/             # 远程 master 脱敏普查（master_census.py）
│  ├─ font-baker/         # stock common.xab 与两套下载 TMP 字体 bundle -> 动态中文 TMP 字体
│  └─ translation-pack/   # 译文 JSON -> KZTP v1 二进制包
├─ tests/                 # host C++、census、stage3 CLI、adapter-gen 合成夹具测试
├─ scripts/               # spike / stage2 / dev 数据保留与调试脚本
└─ _local/（gitignored）   # 原版快照/解密缓存/密钥/真实构建产物/证据，不入库
```

> `patch-format` 未单独建 crate：KZTP 编解码当前位于 `crates/patch-core/src/kztp.rs` 与 `native/kosuzu_patch/core/translation_pack.*`。未来 iOS 后端只预留边界（§12），不在 v1 创建空实现目录或代码。

### 3.2 补丁包（Patch Bundle）设计

补丁包是补丁器注入 APK 的来源，版本与补丁器解耦但严格校验。当前已实现格式 `kosuzu.bundle.v1`（详见 `docs/STAGE3_REPORT.md`）：

```text
patch-bundle/
├─ manifest.json                       # schema kosuzu.bundle.v1, format_version, bundle_id/version,
│                                      # adapter_id, platform, abi, game, apk 指纹与 5 个文件 SHA-256/size/apk_path
├─ adapters/<adapter_id>.json          # kosuzu.adapter.v1 -> APK assets/kosuzu_adapter.json
├─ lib/arm64-v8a/libkosuzu_patch.so    # -> 同路径
├─ lib/arm64-v8a/libmain.so            # wrapper -> 同路径（替换原 libmain.so）
├─ assets/kosuzu_zh_hans.bin           # KZTP v1 翻译包 -> 同路径
└─ assets/font/common.xab              # 离线烘焙动态中文字体 -> 同路径（替换原资产）
```

补丁时由补丁器将原 `libmain.so` 等长改名生成 `lib/arm64-v8a/liborig.so`，并把 manifest 副本嵌入 `assets/kosuzu_bundle_manifest.json`（均不新增 bundle 角色）。

约束：

- 补丁器校验 `manifest.json` 中所有 5 个文件的 SHA-256/size、adapter 与 manifest 一致性、KZTP CRC/内容、字体 profile 后才应用；输出后立即自检，`verify` 可独立复核嵌入 manifest 与签名。
- `manifest.json` 与 adapter 锁定 APK SHA-256/size、包名/版本/minSdk、arm64 `libil2cpp.so`/`libunity.so` SHA-256/build-id、anchor 地址、各 hook prologue 与（当前缓存的）目标 RVA；任一不匹配拒绝输出。
- 适配器顶层包含 `schema: kosuzu.adapter.v1`、`platform`、`abi`、`module_abi`、`translation_abi`、`font_profile`、游戏/APK 身份、库指纹、anchors 与 hooks；未知平台/协议/ABI 直接拒绝。
- hook 目标同时记录元数据 `assembly/namespace/type/method/params` 与 AArch64 prologue/RVA，为将来符号解析保留描述；当前运行时只校验精确构建指纹、anchor 与 prologue（§4.6）。
- 未知版本直接判定“不支持”；`adapter-gen bootstrap` 只生成待真机验证的候选，不自动视为支持。

---

## 4. 补丁器关键实现设计

### 4.1 补丁流程

```text
inspect 原版 APK
  → 解析 AndroidManifest（versionCode/versionName/minSdk/package）
  → 计算目标 ELF/APK 指纹
  → 匹配版本适配器
  → 校验补丁包完整性
      ↓ 通过
复制原版 APK 到临时文件（原文件绝不原地修改）
  → 删除旧签名块（v1 META-INF、v2/v3 APK Signing Block）
  → 注入 lib/arm64-v8a/libkosuzu_patch.so
  → 修改启动加载链使补丁库随游戏进程加载
  → 写入 assets/kosuzu/** 载荷
  → 重新整理 ZIP（保持 STORED 条目对齐规则）
  → 生成/读取本机签名密钥，签名 v2/v3（必要时 v1）
  → 自检：ZIP 完整性、APK 签名块、载荷哈希、目标 ABI
  → 原子移动为输出文件，报告 SHA-256
```

失败时清理临时文件，不留下半成品输出。

### 4.2 原生库加载链（关键验证项）

必须让 `libkosuzu_patch.so` 在游戏 C# 代码开始渲染/设置文本之前加载并完成 hook；不能在帧循环里轮询。

计划路线：

1. **首选：向启动链中的 ELF（`libmain.so`/`libunity.so`）添加 `DT_NEEDED` 依赖**，让 linker 在合适时机加载 `libkosuzu_patch.so`；补丁库构造函数完成安装 hook。
2. 根据依赖顺序决定 hook 安装时机，确保 `libil2cpp.so` 已经映射到内存、且尚无 TMP 文本调用发生。
3. **备用：** 使用自写极小 preload/stub 库替换启动链路中的非关键库，保持原有 `JNI_OnLoad` 转发，然后加载原库并安装 hook。
4. 任何情况下不修改 `libil2cpp.so` 文件本体（保持原版代码签名无关）；所有 hook 仅运行时写入内存页（mprotect + 指令缓存刷新）。

可行性在 Stage 1 用真机 spike 验证，覆盖 Android 10–15 及游戏完整启动流程；不通过则进入决策门，不允许带病进入后续阶段开发。

### 4.3 Runtime Hook 设计

已确认的文本路径（基线见 `docs/TECHNICAL_BASELINE.md`；实现时必须来自版本适配器）：

- 目标定位优先按适配器中的 IL2CPP 元数据符号（程序集/类/方法名 + 参数签名）解析，并用 AArch64 prologue 摘要校验 native 入口；RVA 仅作当前版本缓存/交叉校验。解析不唯一或校验失败则禁用对应 hook，见 §4.6。
- 不在 `libil2cpp.so` 文件内做静态代码修改；仅运行时安装 inline hook，所有逻辑仍走原版游戏方法。

#### 第一层：模板层（可选且需回归）

- 目标：`MessageMapAccessor.GetMessageByLabel`（以及必要时其上层入口）。
- 作用：按 `Label` 将日文模板替换为中文模板，保留 `{0}` 等格式占位符与 TMP 富文本标签；后续游戏代码自行格式化，动态数值天然正确。
- 风险：若代码将消息字符串用于比较/逻辑判断，替换返回值可能改变行为。
- 控制：
  - 作为特性开关；先做显示层，模板层经回归确认无副作用再默认开启；
  - 若发现逻辑依赖，改为只对显示调用点生效或仅由显示层模板匹配处理。

#### 第二层：显示层（必须）

- 目标：`TMP_Text.PopulateTextBackingArray(string, int, int)`、`StringBuilder`、`char[]` 三个重载。
- 作用：在文本进入 TMP 解析前按最终字符串哈希查中文译文，覆盖代码拼接、公告、动态服务端文本。
- 保留原始 `m_text`（若可行），只改变用于显示的 backing buffer；不改变网络请求内容。
- 保护规则：
  - 译文必须通过富文本标签校验（`<color>`、`<size>`、`<align>`、`<indent>`、`<sprite>` 等成对/位置匹配），不合法译文拒绝应用并记录；
  - 不翻译玩家输入、系统数字/版本号白名单；
  - 译文长度超限时按译文本身换行（与直接改源文本一致），不裁剪内容；
  - 已包含中文/无匹配直接原样返回。
- 性能：
  - 仅文本更新时查询，无逐帧 hook；
  - 预加载翻译表到 native 内存，O(1) hash lookup；
  - 常见译文缓存为 UTF-16 / 托管字符串，重复界面不反复分配；
  - 失败/未命中零拷贝返回。

#### 中文 TMP 字体注入

目标：显示与直接替换原字体资产一致，而不仅是缺失字形 fallback。

1. 使用 OFL 中文字体（候选 Noto Sans SC / 思源黑体），按游戏原字体字重制作对应 TMP SDF 字体资产。
2. 常用字、标点、数字、拉丁字母预烘焙为静态图集；生僻字/玩家昵称走动态 fallback 或明确不支持提示。
3. 运行时将 TMP 文本组件的主字体切到中文主字体资产，原日文字体保留为 fallback，避免：
   - 日文主字体已有汉字继续用日式字形；
   - 同一句混用两套字体造成字重/行高/描边不一致；
   - 额外材质/子网格导致 draw call 增加。
4. 字体材质、描边/阴影/稀释参数与原样式对齐；实现方式在 Stage 1 做 IL2CPP/TMP 注入 spike，通过原生调用加载我们构建的 AssetBundle 并取得 `TMP_FontAsset`。
5. **备选路径：** 若运行时注入 TMP 字体资产无法在目标 Unity/TMP 版本稳定工作，则在 PC 端离线重建/替换 `font/common.xab` 主字体（需要严格保持 bundle 内部对象布局与材质引用），并把此步骤纳入补丁器。
6. 若中文主字体加载失败，补丁库禁用翻译替换、保留原版日文显示，避免乱码或崩溃。

#### 版本守卫与 fail-safe

- 补丁库加载时计算自身所在进程 `libil2cpp.so` 的 build-id / 代码段哈希，与适配器期望值比对。
- 不匹配：不安装任何 hook、不替换显示，游戏按原版运行。
- hook 安装前保存调试日志到应用可写目录（可关闭）；崩溃保护由 Stage 1 验证。
- 每个适配器记录对应游戏版本和最小补丁模块版本，不允许旧模块套新版本偏移。

### 4.4 APK 重写与签名

- 从原版 APK 读取所有条目，不重新压缩不需要改动的条目以降低风险。
- 移除原签名相关 `META-INF/*.SF/*.RSA/*.EC` 与 APK Signing Block（任何修改后原签名必然失效）。
- 新增/修改条目遵循 Android 安装器要求；`resources.arsc`、native libs、已压缩/未压缩条目及 4/16KB 对齐规则按构建目标处理。
- ABI 仅保留/注入 arm64-v8a；拒绝其他 ABI 版本的原版。
- 签名：
  - 首次打补丁时在本机应用数据目录生成密钥（默认 ECDSA P-256 或 RSA 3072，最终按兼容性测试选定），后续复用；
  - 实现 APK Signature Scheme v2 + v3；若游戏 minSdk < 24 则加 v1 JAR 签名；
  - 私有密钥文件权限 0600，绝不写入仓库、日志或补丁包；支持导出/导入备份，丢失后只能卸载重装新签名的 patched APK；
  - 输出前自检，开发/测试期与 Android 官方 `apksigner` 交叉验证。
- 不修改 `AndroidManifest.xml` 的包名、versionCode/versionName（除非后续发现安装器必需且已回归证明安全）；保持原版身份信息以减少服务端差异。
- 补丁器可选将用户原版 APK 复制到自己的备份目录（显式勾选，显示占用空间），便于一键恢复来源；PC 工具不直接操作手机。

### 4.5 安装、更新与回退语义（写入 UI 与文档）

- **首次：** 因签名与原版不同，必须卸载原版 → 安装 patched APK；卸载可能清空本地数据，必须先确认账号绑定/引继完成。工具会要求用户显式确认风险。
- **patched → patched 更新：** 只要仍使用同一本机密钥且新 APK versionCode ≥ 旧 patched，可覆盖安装并保留应用数据。
- **patched → 官方：** 卸载 patched 后安装官方 APK，签名恢复原版；本地数据同样可能清空。
- 工具内提供清晰的“三步确认”界面与保存原版备份选项；不可静默执行卸载（PC 工具也不操作手机）。
- 不提供绕过 Android 签名机制的方案。

### 4.6 版本适配与可维护性设计（应对原版更新）

原版 APK 更新后，维护者应能低成本产出新适配器，同时保持“未知版本绝不乱打”的安全边界。核心原则：**通用引擎与版本数据分离；hook 面尽量小；优先按元数据符号定位，RVA 只作缓存/校验；候选适配器自动化生成并必经真机回归。**

1. **最小 hook 面**
   - 只 hook 稳定的抽象：TMP `PopulateTextBackingArray` 三重重载与 `MessageMapAccessor.GetMessageByLabel`；不为每个界面写专用补丁。翻译与字体都走数据配置，游戏更新不重写功能逻辑。
   - 后续新增 hook（如旧 `UnityEngine.UI.Text` 页面）也按独立可选 hook 描述，不扩大基础 hook 面。

2. **符号优先的目标解析**
   - 当前 `libil2cpp.so` 动态导出 `il2cpp_class_from_name`、`il2cpp_class_get_method_from_name`、`il2cpp_class_get_methods`、`il2cpp_method_get_name` 等反射 API（仅符号名，不依赖固定 RVA）。Stage 1 验证由程序集/命名空间/类名 + 方法名/参数匹配取得 `MethodInfo` 并读出 native 入口的方法；当前导出未见直接取函数指针的 API，需验证 `MethodInfo` 字段/注册表读取，失败则用离线元数据+模式签名回退。
   - 适配器记录 hook 目标的“符号描述 + 参数签名 + AArch64 prologue 摘要”；运行时优先符号解析并校验 prologue，RVA 仅作快速缓存或交叉校验。
   - 若未来更新混淆/裁剪名称导致符号解析失败：回退到离线生成的模式签名；仍不能唯一匹配则禁用相关 hook，绝不猜测偏移。

3. **版本守卫保持严格**
   - 适配器仍要求 APK 版本号与 `libil2cpp.so`、启动链关键库（如 `libmain.so`）的 SHA-256/build-id 精确匹配；旧适配器不认识新 APK 时拒绝，不输出半可用补丁。
   - 运行时版本守卫再次校验进程内实际映射映像，并核对 hook 位置 prologue；失败则不安装 hook，游戏按原版运行。

4. **适配器生成器与漂移报告**
   - 实现 `tools/adapter-gen`：
     - `bootstrap --apk <新版.apk> --previous <旧适配器> --out <候选适配器>`：在本地识别版本与指纹、解析目标符号与 prologue 模式、静态验证 hook 长度/分支安全、对比旧适配器；同时生成 label/模板漂移报告（仅写 gitignored `_local/`，不把原版全文或新版库写入仓库）。
     - `validate`：校验 schema、指纹、hook 签名、字体 profile 与翻译包 ABI；静态通过不代表可发布，仍需真机回归。
   - 常规适配流程：用户合法持有的新版 APK → `bootstrap` → 审阅适配器 diff 与漂移报告 → 真机启动/文本/网络/性能回归 → 必要时补译新增/变更文本 → 提交适配器、发布新 patch bundle。
   - **常规小版本目标**：无 Unity/TMP/ABI/启动链结构大改时，候选适配器与漂移报告在 30 分钟内产出（不含真机回归与翻译审校）。Unity、TMP、ABI 或启动链大改按重大升级另立任务（重新烘焙字体、升级模块/适配器协议），不能直接套旧模板。

5. **翻译与字体资产不被版本绑死**
   - 翻译以 label 键和规范化模板为主；`src:<hash>` 仅作显示层补充。漂移报告区分新增/变更/移除 label；未变 label 直接复用译文，减少重译。
   - 翻译包、适配器、native 模块分别记录版本/ABI（`translation_abi`、`adapter_schema`、`module_abi`），补丁器拒绝不兼容组合。
   - v1 不内置联网更新；新版补丁载荷（新适配器、更新译文/字体）通过用户下载新补丁器/补丁包后**重新打补丁**应用，patched → patched 沿用同一本机签名密钥覆盖安装保留数据。字体大版本重建也走同一流程。

6. **自动化保护**
   - 合成夹具覆盖：“方法名不变但 RVA 偏移”“符号改名/缺失”“prologue 改变”“旧适配器遇到新版本指纹”“翻译漂移分类”等用例，验证符号解析、候选生成与 fail-safe。
   - 每个受支持版本保留适配器与基线指纹；CI 校验 manifest/哈希/构建，真机按 §8.2 逐版本回归。

---

## 5. 翻译与字体管线

### 5.1 文本来源与索引

1. 本地 `MessageMap-Rom`、`ErrorMessage`（约 196 条账号/引导/错误/公告类文本）。
2. 联网下载的 master/menu MessageMap（来自运行时解密后的 tar；通过用户本地游戏提取，不进入仓库）。
3. 运行时不会走 MessageMap 的代码拼写文本、公告维护文本：通过开发期采集 hook/logcat 收集。
4. 输入框、玩家名、系统动态数值不翻译；仅保留模板。

索引策略：

- `label:<MessageMapLabel>` → 中文模板（模板层）；
- `src:<sha256(dayemoji/原文最终串)>` → 中文译文（显示层兜底）；
- `template:<sha256(带占位符模板)>` → 中文模板（动态格式化兜底）。

#### 5.1.1 热更新/服务器文本（不在 APK 内）的未验证项与处理

**数量现状（2026-12-27 普查完成，只读统计）：** 已通过 `tools/census/master_census.py` 解析模拟器本地合法缓存的远程 master tar（深层解密与本地快照只保存在 gitignored `_local/`，仓库不存原文/密钥/原始表），完整脱敏报告见 `docs/STAGE4_CENSUS_REPORT.md`。摘要：共 589 个 `.raw` 表；5 张消息/错误表共 30,329 条、23,374 个非空文本字段、13,522 个唯一非空值；全量 589 表扫描得到 17,484 条唯一日文值 / 400,061 全字符 / 316,138 日文字符。按字段/表来源分类后，约 **15,617 条 / 379,827 全字符 / 301,435 日文字符** 进入可翻译候选：UI/系统/帮助 2,432 条、剧情/角色台词 6,271 条、内容元数据 4,954 条、社交推文/叙事 1,960 条；严格受保护专有名词 1,040 条 / 13,560 全字符（歌曲名、原曲名、社团、作词/编曲/歌手 Part、插画作者、谱面作者等）。用户已确认范围（报告 §8/§9）：声优/演员名 89 条与活动 bot 展示名 125 条可翻译；社交推文/叙事 1,960 条可翻译但降低优先级；Yomi 读音 606 条保留原文；内部/非展示 7 条排除；`Character_NameDispText_N` Ruby 注音 95 条单独批次（保留 `<style=pN>` 结构；2026-12-28 用户决定最终简体版完全移除 ruby/拼音，见 `docs/STAGE4_PRODUCTION_REPORT.md` §13）；`Music_PartN_N` 仅允许按分隔符拆出受审核角色前缀并翻译，姓名/分隔符/顺序保持原样，无法识别则保留原文并进入漂移报告；顺序为先 UI/系统/内容元数据，后剧情/配音台词；WebView、服务器动态公告与图片内嵌文字不纳入。调整后正式候选为 15,831 条 / 380,667 全字符 / 302,265 日文字符（Music_Part 前缀结构化处理不计新整串 entry）。碰撞审计发现 21 个受保护值与非受保护字段精确重值、309 条可翻译值包含受保护子串、338 条内容/推文跨分类重值，正式翻译流水线必须按字段上下文与保护规则审计。

**处理方式（不改网络/tar/校验）：**

1. **运行时最终显示 hook 与来源无关**：无论字符串来自 APK、远程 MessageMap、master 字段、服务器公告还是代码拼接，最终进入 TMP 的字符串都会经过 `PopulateTextBackingArray` 三 hook；只要翻译包有对应条目即可替换，无需把翻译写回服务器响应或缓存。
2. **远程 MessageMap 优先用模板层 label 键**：`GetMessageByLabel` 用 label 查译文模板，再对游戏原消息做标签/占位符绑定校验；label 跨热更新稳定时译文可复用，不依赖原日文串进入仓库。远程新增/改名 label 未命中时保留原文并可通过漂移报告发现。
3. **无法走 label 的动态/拼接文本用显示层精确匹配**：以最终字符串哈希查表；新出现的服务器文本在翻译包更新前保持原文，不会误替换或崩溃。禁止子串替换、正则替换或运行时机器翻译。
4. **采集与发布闭环**：Stage 4 开发期通过本地 master 解析/运行时 debug 采集（`debug.kosuzu_patch.log=4` 的未命中日志与 label 日志）把原文写入 gitignored 缓存，译者审校后生成新版 KZTP 包，随新补丁载荷发布；用户用同一本机签名密钥重新打补丁并覆盖安装以保留数据。v1 不在补丁模块内联网抓取译文，也不提供自动翻译更新服务。
5. **受保护专有名词**：远程 master 字段同样参与 §5.2 的保护规则与碰撞审计；歌曲/曲师/作词/歌手/谱面/插画等字段值永不进入翻译。

**明确限制：** 发布后才新出现的未知公告/活动/维护长文，在用户更新翻译包前只能显示原文；若服务器本身提供 `zh-Hans` 语言块（公告/维护走 `MultiLanguageParser`），是否可直接选用需在 Stage 4 实测并记录。WebView 页面（如 TOS）与图片/视频内嵌文字不属于 TMP hook 覆盖范围，当前 TOS WebView 由服务端页面自行提供中文，其他 WebView 页面若只有日文需另行评估，不纳入 v1 的 TMP 翻译承诺。

### 5.2 翻译数据格式与质量约束

- 仓库内使用 UTF-8 JSON/JSONL 或有 schema 的版本化格式，字段包含：key、译文、状态（draft/reviewed/approved）、备注、术语标记。
- 仓库**不存放完整日文原文**：本地工具将原文抓取到 gitignored 的 `_local/` 缓存；提交只存译文和原文哈希/label。译者在本地工作台审校。
- 自动校验：
  - TMP 富文本标签、换行、占位符（`{0}`、`%s` 等）、全角/半角一致性；
  - 禁止空译文/只含空白/误带调试标记；
  - 关键术语表一致（角色名、技能、系统名词）；
  - 与游戏代码长度限制的字段（名字、按钮）有专门约束。
- 发布前生成翻译包 `kosuzu_zh_hans.bin`，写入 manifest 和源数据版本。

#### 保留原文不译（受保护专有名词）

以下内容**必须保留原文**（不翻译、不音译、不转写、不改写），即使显示层翻译表意外命中也要跳过：

- 具体歌曲名（含游戏内曲名、原曲名）；
- 编曲者名称及其社团/创作者名义；
- 作词者名称；
- 歌手名；
- 谱面作者名称（Score / 谱面设计者）；
- 插画作者名称（illust / Illustrator）。

区分与保障方式：

1. **数据结构上可区分**：歌曲相关元数据位于 master 的独立字段（`D4L.TakashoFes.Master.MusicEntry` / `MusicRawEntry` 的 `Title`、`TitleYomi`、`OriginalName`、`Circle`、`CreaterNo`、`IllustratorName`、`Vocal`、`Part1`..`Part11` 等，`MusicModel` 镜像这些字段），歌曲详情界面（`MusicDetailDisp`）也按独立槽位设置曲名、插画与各 Part，不属于 UI 标签文本。
2. **尚未定位到字段的项目默认保护**：`MusicScoreModel` 静态字段仅有 `ID`/`MusicLevel`，目前没有找到明确的谱面作者字段；作词者等 credit 对应的具体字段也需在 Stage 4 采集本地 master 时确认。未确认前，无法确定归属的字符串一律按“保留原文”处理，不得猜测翻译。
3. **模板层只译固定标签**：翻译 `MessageMap` 中的固定 UI 标签/模板；由 `String.Format`/占位符或界面槽位带入的数据字段值永不翻译。若游戏把标签和值预拼成一整串且无法拆分（如 `作詞: ...`），默认整串保留原文并记录，等找到可拆分的模板后再只译标签。**已确认例外（2026-12-27）**：`MessageMap` 的 `Music_PartN_N` 允许结构化拆分——只译经审核的角色前缀，姓名后缀与分隔符原样保留；无法识别前缀/无分隔符时整串保持原文并记录漂移。
4. **显示层仅整串精确替换**：只允许显式白名单中的原文串→译文串整串替换；禁止对受保护名称做子串替换、正则替换或机器翻译。最终字符串命中受保护值列表时直接保持原文。
5. **构建期碰撞审计**：在用户本机的 master 数据上收集受保护字段值（仅写入 gitignored 的 `_local/`，不入库），与翻译键、译文候选做全等/子串碰撞检查；命中时以原文优先，从翻译表排除并在报告中列出，类似脚本名/角色名等非受保护项需人工确认后才可豁免。
6. 玩家名、账号 ID、用户输入与系统动态数值继续不翻译（见 §5.1）。翻译数据可通过 `keep_original` / 类别标记参与校验，但受保护原文值本身不提交仓库。

**2026-12-27 用户确认的普查范围（详见 `docs/STAGE4_CENSUS_REPORT.md` §8）：** 声优/演员名 `Character_ActorName_N`（89 条）与活动 bot 展示名 `EventRaidBot-1.raw`（125 条）纳入可翻译；社交推文/叙事（1,960 条）翻译但降低优先级；读音/Yomi 辅助字段（606 条）保留原样不翻译；内部/非展示测试名（7 条）排除；`Character_NameDispText_N`（95 条，含 Ruby 注音标签）单独批次；`Music_PartN_N` 按第 3 条例外只译角色前缀；先 UI/系统/帮助与内容元数据，后剧情/语音字幕；WebView/服务器动态公告/图片字不考虑。口径调整后可翻译候选为 **15,831 条 / 380,667 全字符 / 302,265 日文字符**（普查基线 15,617 条 + 声优/演员与 bot 214 条）。

### 5.3 字体

- 候选：Noto Sans SC / 思源黑体（OFL），按 Regular / Medium / Bold 等实际用到的字重制作，不包含原版日文字体文件。
- 需要先固定目标 Unity `2020.3.33f1` 对应的 TextMeshPro 版本与 SDF shader 设置。
- 字库覆盖目标：
  - 简体中文常用字（GB2312 + 常用扩展字集，至少覆盖全部译文用字）；
  - 拉丁字母、数字、常用标点、日文假名（供未翻译/混合文本回退）；
  - 生僻字/玩家昵称：优先动态字形补充，或记录为已知限制。
- 自动化检查：用最终译文全量字符集检查 glyph 覆盖，CI 缺字即失败；视觉检查覆盖不同字号、描边、粗体、对齐和裁切。
- 图集尺寸/显存记录在性能报告中；提供多个权重组资产，避免运行时混合日文字形。

---

## 6. 仓库、版本与发布流程

### 6.1 分支与提交约定

- 默认且唯一开发分支：`main`。
- **不使用 `git worktree`。** 所有开发在当前仓库工作目录直接进行，提交直接落到 `main`。
- 提交前运行本地格式/测试/检查；保持每次提交可构建。
- 不提交真实 APK/原版资源/密钥；`.gitignore` 拦截缓存与构建产物。
- 提交信息使用 Conventional Commits 风格（`feat:`、`fix:`、`docs:`、`chore:`），发布标签 `vX.Y.Z`。

### 6.2 版本号

- 补丁器版本：`KosuzuRebornPatch vX.Y.Z`。
- 补丁载荷格式版本独立递增；适配器按游戏版本命名（例如 `<versionCode>-<apk/elf 指纹前 8 位>`）。
- manifest 记录 `min_patcher_version`、`min_module_version`、支持的游戏指纹，补丁器拒绝不兼容组合。

### 6.3 发布产物（GitHub Releases）

- Windows：`KosuzuRebornPatch-<ver>-windows-x64.zip`（当前未做 Authenticode 签名，以 `SHA256SUMS` 校验）。
- macOS：`KosuzuRebornPatch-<ver>-macos-universal.zip`（universal lipo；未做 Developer ID 签名/公证，首次运行按 `README-INSTALL.md` 处理 Gatekeeper）。
- Linux：`KosuzuRebornPatch-<ver>-linux-x64.tar.gz`（x86_64 musl 静态）。
- `patch-bundle-<ver>.zip`（含 `PAYLOAD_MANIFEST.json` 标注 `apk_included:false`）；`SHA256SUMS`、`README-INSTALL.md`、`THIRD_PARTY_NOTICES.md`、`licenses/OFL-NotoSansCJKsc.txt`。
- 实际发布：v0.11.0 五资产（三端 CLI、`patch-bundle-0.11.0.zip`、`SHA256SUMS`）见 GitHub Release；归档清单与哈希见 `docs/STAGE6_REPORT.md` §4。
- **绝不包含：** 原版 APK、原版解包资源、原版字体、密钥。
- 补丁包内不包含原游戏字节码/资源全文；只含自写补丁模块、译文、OFL 字体资产和版本适配元数据。

---

## 7. 分阶段开发计划

阶段可以并行推进翻译，但实现按依赖顺序推进。工期为单人粗略估算，含真机验证，不含大规模翻译审校耗时。

### Stage 0：研究与规划

**产出：** 本计划、技术基线、仓库初始化、开发约定。
**Exit criteria：** 目标/非目标/架构/仓库决策确定；项目仓库推送完成。
**状态：** 完成（本文件提交）。

### Stage 1：技术 Spike 与可行性决策门（约 1–2 周）

不做 GUI；仅在真机上用开发脚本打通最关键的技术风险（正式产品为 CLI）。

任务：

1. 建立 Android arm64 C++ NDK 最小库，验证在目标 APK 中通过 `DT_NEEDED` 或备用启动链被加载的时序。
2. 实现 `PopulateTextBackingArray` 三个重载的 inline hook（固定 RVA 原型），验证能替换静态文本和动态文本显示，且不崩溃。
3. 验证可维护的 hook 定位：用 IL2CPP 导出反射 API/元数据按程序集/类/方法名+参数定位 3 个 `PopulateTextBackingArray` 与 `GetMessageByLabel`，读取 native 入口并与基线 RVA 对照；验证 AArch64 prologue 摘要校验、失败禁用，以及离线模式签名回退的可行性。
4. 验证 `MessageMapAccessor.GetMessageByLabel` 模板层 hook 的返回值替换与格式化链路，确认是否影响逻辑。
5. 验证中文 TMP 字体的两种加载方式：
   - 首选：运行时装载中文 TMP 字体资产并切换主字体 + 原字体 fallback；
   - 备选：离线修改 `font/common.xab` 或等价资源方案。
6. 验证 APK 重签名工具链路：手动用 Rust 原型或 `apksigner` 重签一份最小测试 APK，在真机上安装、启动；确认原版 → patched 的安装与登录/下载路径。
7. 评估原版 `libil2cpp.so` 指纹、目标 RVA 与启动时序；记录 Android 10/12/14 或可得设备上的结果。
8. 产出 `docs/SPIKE_REPORT.md` 和明确的继续/放弃/改道结论。

**Exit criteria：** 真机可启动、可看到中文替换文本与中文字体；网络登录与 master 下载不受影响；字体方案有可落地路线；签名 APK 可安装。否则暂停正式开发，不带风险进入后续阶段。

**状态：** 核心 Spike 已在 Android 14 arm64 模拟器通过（TOS WebView 联网、访客注册、185 MB master 下载、重启留存）；详见 `docs/SPIKE_REPORT.md`。模拟器开发调试的数据保留/跨重装恢复流程见 `docs/DEV_WORKFLOW.md`（已验证账号、下载数据与 Android Keystore 密钥可跨 UID 恢复）。物理真机、符号化定位验证、W^X 加固与 16 KB 页设备验证列为 Stage 2 前置项。

### Stage 2：补丁运行时 MVP（约 2–4 周）

任务：

1. 定稿 native 模块架构与版本适配器 schema。
2. 将 Spike 原型整理为 `native/kosuzu_patch/`：版本守卫、hook 安装/卸载、失败安全、日志（可选关闭）。
3. 实现翻译引擎：
   - 自定义翻译包格式与加载器；
   - 模板层 + 显示层双层查找；
   - 富文本标签/占位符校验、未命中回退；
   - 译文字符串缓存、哈希查找性能测试。
4. 固化中文主字体替换 + fallback 流程；制作可复现的字体资产构建管线。
5. 完成当前基线游戏版本的第一个正式适配器和补丁载荷构建脚本。
6. 真机验证：主界面/标题/菜单/公告/错误/动态文本替换；确认登录、master 下载、账号绑定流程正常。
7. 建立性能基线：启动时间、帧时间、内存/显存、首次显示文本时延。

**Exit criteria：** 补丁载荷可独立注入测试 APK 并稳定运行；翻译层和字体层功能完整；无崩溃；记录的性能/网络回归通过；适配清单可版本化扩展。

**状态：** 运行时 MVP 完成，详见 `docs/STAGE2_REPORT.md`（KZTP v1 实现于 `docs/TRANSLATION_PACK.md`）。已交付：可版本化适配器 `payload/adapters/dankagu_android_2.1.0_2092_arm64.json`、CMake/NDK 原生模块（build-id/anchor/prologue/包完整性守卫、4 个 inline hook、fail-safe 回滚、可关日志）、KZTP 显示层+模板层翻译引擎与校验器、离线字体烘焙配置与脚本、测试 APK 组装脚本、host 74 项合成夹具检查与查询微基准。实测：Android 14 arm64 模拟器与 Android 16 物理真机（4 KB 页）启动加载成功，标题中文 `版本 2.1.0`、联网加载玩家数据正常；负向 build-id 指纹被拒绝安装 hook。**未完成/遗留：** 翻译包仅 10 条验证译文（全量采集与覆盖属 Stage 4）；全类别界面（菜单/公告/错误/剧情）未在 Stage 2 二进制下逐项回归，全新 185 MB 下载未在 Stage 2 重跑（Stage 1 已通过同一路线）；符号化反射定位尚未实现（当前为精确构建指纹 + RVA + 锚点导出 + prologue 校验）；`mprotect(RWX)` 保持 RWX 的 W^X 加固、16 KB 页设备实测、完整性能对照基线留待 Stage 3/6。Stage 3 已完成，见 `docs/STAGE3_REPORT.md`。

### Stage 3：补丁器核心 CLI（约 1–2 周）

任务：

1. 实现 `crates/patch-core`：平台无关的 manifest/指纹/载荷/翻译包核心与 Android APK/ELF 后端边界；完成 APK 解析、版本识别、指纹校验。
2. 实现 APK 重写：删除旧签名、注入库/载荷、保持对齐、输出临时文件与失败清理。
3. 实现 ELF 注入与载荷装载逻辑的自动应用。
4. 实现 APK 签名：本机密钥生成/保存/导入导出，v2/v3（必要时 v1）；用 apksigner 测试向量交叉校验。
5. 实现翻译包/字体/适配器打包进 payload。
6. 实现 `tools/adapter-gen` 初版：新版 APK 指纹与符号解析、候选适配器生成、静态 `validate`、label/模板漂移报告（原版内容仅写 `_local/`）。
7. 实现 CLI：`inspect`、`doctor`、`patch`、`verify`、`key`、`export-logs`；退出码与机器可读输出。
8. 引入合成夹具测试与端到端测试脚本；在不提交真实 APK 的前提下测试改包流程。

**Exit criteria：** CLI 能从用户原版 APK 一键生成可安装 patched APK；版本不匹配时安全拒绝；输出可被 `verify` 与真机验证；Windows/macOS/Linux 上核心逻辑一致。

**状态：** 核心 CLI、离线重签、bundle 与 `tools/adapter-gen` 初版已完成，见 `docs/STAGE3_REPORT.md`：Stage 3 集成测试 11 项 + adapter-gen 7 项通过；真实原版 APK 产物通过 `verify` 与 `apksigner` v1/v2/v3 交叉验证；Android 14 模拟器以新签名安装、迁移旧数据/Keystore 后正常启动并获取服务器下载确认信息。**遗留：** 运行时反射/元数据符号解析未实现（当前精确 build-id + RVA + anchor + prologue）；W^X 加固、Windows/Linux 构建、物理真机与 16 KB 页实测、完整业务/下载回归留待 Stage 4/6。

### Stage 4：翻译内容管线与全量内容覆盖（可并行，约 3–6 周，取决于文本量）

任务：

1. **先做远程文本普查（决策门）**：**只读普查已完成（2026-12-27）**——`tools/census/master_census.py` + `docs/STAGE4_CENSUS_REPORT.md` 已产出 589 个 raw 表、17,484 条唯一日文值、15,617 条可翻译候选、受保护字段与碰撞统计；原始文本/快照仅存 gitignored `_local/`。用户已确认报告 §8/§9 的分类与范围；已有普查工具可作为后续热更新快照/差异基线。**正式翻译生产（v1 首轮、v2/v3 修订、v4 全量剧情、v5 去拼音、v6 风格润色与换行整理）已完成**：master 侧 83 批 / 15,823 条 + v2/v3 模板与术语修订共 33,953 条；v4 新增独立下载剧情脚本 143 批 / 56,677 条并新增第 5 个原生 hook；v5 移除拼音 ruby，v6 完成全量剧情风格润色、气泡换行整理与剧本多行块合并；最终 90,630 条（display 72,508 / template 18,122），1,040 条受保护值保留原文，`Music_Part` 审核前缀规则仅运行时按 label 生效，Noto 字形审计缺字 0，最终 KZTP 9,909,438 B、bundle v0.6.0 与本地重签 APK 已生成并安装模拟器验证（原 UID 10196 / 约 3.0G 数据保留，5 hooks ACTIVE，中文显示、排版与联网正常），见 `docs/STAGE4_PRODUCTION_REPORT.md` §10–§13。剩余未覆盖：图片内嵌字、服务器动态公告、WebView、少量无占位符运行时字面量。**v7 补漏（2026-12-28）**：补译 6 个被 Yomi 标签遮蔽的项目名，新增运行时默认队伍名“队伍1”…“队伍10”，统一“幻想回归 壹/贰/叁”，新增 `apply_additions.py`；**v8（2026-12-28）**：全局“俱乐部”→“同好圈”，3 组烘焙图标文字（17 个 Texture2D）中文化并新增 UI 图片 bundle 覆盖 hook；**v9（2026-12-28）**：全局“景点”→“地标”、“箱庭”→“幻想箱庭”，剧情选择 `はい` display 改“好”，底部“弹幕神乐”字号增大一号、“幻想箱庭”同字号同位置，4 张剧情入口横幅新增中文标题行（新增 `m_ep/img.xab` 覆盖）；v9 后最终 90,660 条（display 72,524 / template 18,136），bundle v0.9.0；**v10（2026-12-28）** 清理非剧情主数据标点（1,879 条：省略号句号 31、中文引号 3,516、标点后空格 430；保护片段保留 64），payload 18,229,737 B `b430bc95…`，KZTP 9,910,848 B `03308cd1…`，bundle v0.10.0（8 文件），见 `docs/STAGE4_PRODUCTION_REPORT.md` §14–§17。
2. 建立翻译工作流：**已完成**——`tools/translation-prod/*`（清单/校验/合并/审计/Music_Part/字形）、`docs/TRANSLATION_STYLE_GUIDE.md`、`docs/TRANSLATION_WORKFLOW.md`；工作台、原文缓存与批次结果仅存 `_local/stage4/prod/`。
3. 覆盖主界面、菜单、抽卡/角色/装备/任务/商店等主要界面、公告、错误提示、账号/引继/退款：**主机侧全量清单与译文及 v6 风格润色已完成**（UI/系统/帮助 2,424、内容元数据 4,859、剧情 6,271、推文 1,960、声优/演员名 89、活动 bot 125、Ruby 95）；模拟器已抽样核验标题/首页/剧情导航与对白排版，逐界面全量截图复核待补。
4. 处理富文本标签、动态占位符和长度敏感字段；建立禁翻/术语白名单：**已实现**——TMP 标签/数字与命名 `{}`/printf/`@N`/`?N`/`$` 指令/URL 结构校验、1,040 条受保护原文保护、`Music_Part` 39 条审核前缀白名单、三端校验器同步（含 Rust 命名占位符与 `as u8` 截断修复）。
5. 字体字符集覆盖验证与截图回归；补足生僻字策略：**主机侧字形审计已通过**（v8 90,660 条 / 1,499,001 去重码点 / 缺字 0）；Android 14 模拟器已完成 v6 覆盖安装、启动、标题/首页气泡/主线剧情开场与对白换行截图及联网回归，并完成 v7 覆盖安装、启动目录名“队伍1”与商店“幻想回归 叁/贰”验收；逐界面全量截图与物理 Android 16 复测待补。
6. 建立覆盖率报告（按 label、按界面、按文本来源）：**脱敏分类统计已产出**（`docs/STAGE4_PRODUCTION_REPORT.md`、`docs/TRANSLATION_WORKFLOW.md`）；运行时界面级未覆盖项/长时 atlas 行为需设备回归后补齐。

**Exit criteria：** 主线界面无未翻译日文；公告/错误提示可读；自动化标签/占位符/glyph 检查全绿；已知未覆盖项列入发行说明。**当前状态：主机侧自动化校验全绿（v12：100,376 条，143/143 剧情批次 + 25/25 地标气泡批次 + 3 条下载变体 + 3 条 Clear 模板修订 + v12 偏好设置/活动名/角色详情修订，0 errors，0 拼音/角括号/`……。` 残留，字形缺字 0）；Android 14 模拟器已验证到 v10（启动、联网、`hooks=6`、三处 UI 覆盖、图标/横幅本地化、中文显示与排版）；v11 新增地标气泡、Clear 修订、下载变体与第 4 个 UI 覆盖 `m_event`，v12 修正圆钮比例并补齐外出/角色详情，均仅完成 CLI/签名/静态校验，尚未在模拟器或真机实测（模拟器按用户电池要求保持停止，物理真机未授权）；完整逐界面截图、公告/错误提示专项回归与物理真机仍待用户确认后补测。**v14（开发中，未改发布版本号）**：payload 100,376 条（20,335,514 B `d4ec6e65…`），剧情运行时 + 气泡 display 省略段末可见 `。`，字形缺字 0，KZTP 10,989,748 B `fdd62b53…`，本地开发 bundle `0.15.0-dev` 与 APK `8d9aff9c…` 通过 CLI/apksigner 校验，测试 Rust 4 / host 100+113+19 / translation-prod 40 / story-prod 16 / census 9 / stage3 13 / adapter-gen 7 / release 9 全通过；**未运行模拟器或真机**，待用户验收。**v15（开发中）**：13 条剧情“肥皂泡”→“泡泡”，payload 100,376 条（20,335,475 B `71081612…`），KZTP 10,989,722 B `e46e9896…`，本地开发 bundle `0.15.0-dev.2` 与 APK `ebac5ce2…` 通过 CLI/apksigner 校验，字形缺字 0；未运行模拟器或真机，待用户验收。

### Stage 5：跨平台 CLI 发布与三端验证（约 3–5 天）

> 用户 2026-12-28 决定取消跨平台 GUI，只保留跨平台 CLI；本阶段不含任何 GUI 开发。

任务：

1. ~~在 macOS、Windows x86_64、Linux x86_64 构建同一 Rust CLI，确认输出一致、单文件可运行。~~（已完成：CI `CLI Cross-Platform` 三端构建测试通过；macOS 为 universal lipo，Linux 为 x86_64 musl 静态，Windows 为 x86_64 静态 CRT）
2. ~~完善 CLI 帮助与错误提示（中文优先、错误码、密钥备份/覆盖安装风险提示）及发布文档/安装说明。~~（已完成：CLI 0.10.0 中文 about/help/结果输出与 `错误 [code]（退出码 N）` / `提示：…`，`scripts/release/README-INSTALL.md`）
3. ~~校验三端 `inspect` / `doctor` / `bundle create|verify` / `patch` / `verify` / `key` 基本流程与产出 APK 哈希一致性。~~（已完成：三端 CI 运行 Rust 测试、Stage 3 CLI 端到端测试与 adapter-gen 测试；Stage 3 合成夹具与真实原版 APK 本地校验通过；跨平台打包结果由 CI 归档）
4. ~~提供发布用二进制、载荷清单、校验和与第三方声明（仅发布补丁器、载荷与数据，不发布 APK）。~~（已完成：`scripts/release/package_release.py` 确定性生成三端 CLI 归档与 `patch-bundle-0.10.0.zip`，包内 `PAYLOAD_MANIFEST.json` 标注 `apk_included:false`，拒绝任何 `.apk`；含 `THIRD_PARTY_NOTICES.md`、`licenses/OFL-NotoSansCJKsc.txt` 与 `README-INSTALL.md`；本地发布归档与 `SHA256SUMS` 在 `_local/stage5/dist/`）
5. ~~冒烟测试与自动化脚本覆盖正常路径和主要失败路径。~~（已完成：`tests/release/test_package_release.py` 6 项 + Stage 3 12 项 + Rust 2 项；Linux 可移植引擎测试 job 运行全部 Python 工具测试与原生 host 测试）

**Exit criteria：** 三端 CLI 均可完成“选择原版 APK → 校验 → 打补丁 → 输出 APK 与安装说明”；所有失败路径有明确错误码与原因；不需要图形界面。**状态：已达成（主机侧与 CI；物理真机复测归入 Stage 6 由用户另行确认）。** 详见 `docs/STAGE5_REPORT.md`。

### Stage 6：加固、测试与首次发布（约 1–2 周）

任务：

1. 完整测试矩阵：三端补丁器 × 真机 Android 版本 × 原版/patched 安装升级/回退。**（主机侧部分已完成：三端 CI 构建/测试、CLI 0.11.0 输出 APK `app_label` 与 v1/v2/v3 签名验证、bundle/APK 交叉校验；设备矩阵待用户验收：模拟器按用户要求保持关闭、物理真机未授权）**
2. 网络回归：登录、公告、master 下载/更新、`CheckSchemaHash`、账号/引继、商店/退款入口（不执行真实付费）。**（主机侧未改联网/签名逻辑；v10 在 Android 14 模拟器已通过联网与覆盖安装保留 UID 10196/约 3.0G 数据；v0.11.0 仅改应用名，实机联网复测待用户验收）**
3. 性能回归：帧率、启动、内存/显存、首字显示；确认无逐帧开销。**（待用户验收；运行时模块与 v10 相同，未改 per-frame 逻辑）**
4. ~~安全与合规检查：仓库/发布包中无原版 APK、原版字体、密钥、敏感日志；OFL 声明齐全；载荷完整性校验。~~（已完成：`scripts/release/audit_release.py` 报告 `ok=true`，仓库 125 文件 / 4 归档 0 问题、`apk_included=false`、`SHA256SUMS` 匹配；16 KB ELF 对齐 `Align 0x4000`；术语审计 error 0 / warning 1 人工复核）
5. ~~CI：三端构建、测试、release 工作流；产出校验和。~~（已完成：run `52331870069` 四个 job 全部 `success`；最终 `SHA256SUMS` 已生成并写入 Release）
6. ~~文档：用户安装/升级/回退说明、FAQ、故障排查、开发者构建指南、代码签名说明。~~（已完成：`scripts/release/README-INSTALL.md` 随归档发布；`docs/STAGE6_REPORT.md` 记录完整结果）
7. ~~创建首个 GitHub Release（仅补丁器 + 补丁载荷 + 清单，不含 APK）。~~（已完成：v0.11.0 发布于 https://github.com/sorahane0227/KosuzuRebornPatch/releases/tag/v0.11.0 ，5 个资产均与本地 SHA-256 一致）

**Exit criteria：** 所有 Stage 1–5 验收项通过；干净机器可构建；发布包不含禁止内容；版本清单能拒绝不匹配原版 APK；发布说明与许可证齐全。**当前状态：主机侧 exit criteria 已满足并发布 v0.11.0；许可证已于 2026-12-29 采用 MIT 并接入发布归档与合规审计（公开准备），设备实测项（任务 1–3 的实机部分）待用户确认后验收，不以模拟器替代。**

### Stage 7（未来，不属于 v1）：iOS IPA 后端评估

- 在 Android v1 稳定发布后另行立项；先做 Stage 7A 可行性决策门（已解密 IPA、Apple 签名/安装、Mach-O hook、字体替换、网络回归），通过后再决定是否进入 Stage 7B 实现。
- 范围与前置条件见 §12；v1 不安排工期、不写实现代码。

---

## 8. 测试计划

### 8.1 自动化测试

- `patch-core` 单元测试：ZIP 对齐、APK 签名块、ELF 注入、哈希校验、manifest、路径安全（Zip Slip）。
- 版本适配测试：合成夹具模拟 RVA 偏移但符号不变、符号改名/缺失、prologue 改变、旧适配器遇新指纹；验证符号解析、适配器生成、漂移分类与 fail-safe。
- 合成夹具：由脚本生成的无版权小型 APK/ELF 夹具，用于 CI 验证改包与签名逻辑；不提交真实 APK。
- 翻译校验：标签成对、占位符一致、无空译文、glyph 覆盖。
- 补丁器 CLI 端到端测试（合成夹具）；真机回归在本地手工/脚本执行并记录结果。
- 签名交叉验证：与 Android 官方 `apksigner verify` / 真机安装比对。

### 8.2 真机功能回归（每个支持版本）

1. 干净安装 patched APK → 启动 → 标题/菜单中文显示。
2. 登录/已有账号进入 → master 下载 → `CheckSchemaHash` 通过 → 无额外网络错误。
3. 公告/维护页/错误弹窗中文显示与动态参数正确。
4. 主要界面文本覆盖率；长文本不被裁切；TMP 富文本颜色/对齐正常。
5. 字体：无 tofu、无日文汉字混用、粗体/描边样式一致；昵称/生僻字行为符合说明。
6. 首次从官方卸载 → patched 安装；patched 旧版覆盖安装 patched 新版保留数据。
7. 回退：卸载 patched → 重装原版可启动，网络正常。
8. 性能：启动时间、平均帧时间、内存/显存与基线对比。

### 8.3 通过标准

- 无崩溃、无 ANR、无新增网络错误或校验错误。
- 主界面/菜单/公告/错误提示翻译覆盖率达标，富文本/占位符零错误。
- 帧率回归目标：稳态平均帧时间变差 ≤ 3%，1% low 变差 ≤ 5%（真机记录为准）；启动时间增加 ≤ 1 秒；额外内存有记录且可解释。
- 三端补丁器生成结果均能安装启动。

---

## 9. 风险与应对

| 风险 | 影响 | 应对 |
|---|---|---|
| 运行时注入 TMP 中文字体资产失败/不稳定 | 显示方案受阻 | Stage 1 首先 spike；准备离线重建/替换 `common.xab` 主字体的备选方案；失败则暂停进入 Stage 2 |
| ELF 启动链注入在某些 Android 版本被 linker 拒绝 | patched APK 无法加载补丁 | 测试多版本 Android；准备备用 preload/stub；把兼容范围写入支持矩阵 |
| 重新签名导致服务端/第三方检测或网络异常 | 破坏核心目标 | 原版签名不变不可能；真机回归全部网络路径；若发现强制签名校验，项目应改道（仅 root 运行时方案）并在报告中明确说明 |
| 游戏更新改变 RVA/ELF 布局 | 补丁失效或崩溃 | 最小 hook 面 + 元数据符号/参数解析 + prologue 校验 + 适配器生成器与漂移报告（§4.6）；精确指纹拒绝未知版本，匹配失败直接停用补丁；每次游戏更新产出新适配器 |
| 游戏更新混淆/裁剪符号或升级 Unity/TMP | 符号定位失败或字体资产不兼容 | 离线模式签名回退；仍不唯一则禁用 hook；Unity/TMP 大版本按重大适配任务重建字体与模块协议，不强行套用 |
| hook MessageMap 返回值改变逻辑 | 行为异常 | 模板层默认后置/可关闭；优先显示层；逐界面回归 |
| TMP 富文本/占位符损坏 | 排版错乱/崩溃 | 译文格式校验器，失败不替换；模板与原文占位符比对 |
| 中文字体体积/显存过大 | 内存与包体增加 | 字符集裁剪到译文+常用字；静态 SDF 多图集；生僻字动态；测量并记录 |
| 用户卸载原版丢本地数据 | 用户数据损失 | CLI 首次操作强提示绑定账号/备份；覆盖安装/签名变更风险确认；文档与回退说明；可选原版备份 |
| 签名密钥丢失 | 无法覆盖更新 patched APK | 首次生成后提示备份/导出；本地密钥持久化，不随 patcher 更新丢失 |
| 分发合规/版权 | 仓库/发布风险 | 不入库原版 APK/资源/原字体；译文不含完整原文；MIT + OFL 声明；公开仓库发布前运行 `audit_release.py`/术语审计/脱敏检查；不再分发任何游戏文件 |
| 杀毒/SmartScreen 误报 | 分发受阻 | 可复现构建、提供源码与哈希；后续评估代码签名/notarization |
| 翻译量大、动态文本遗漏 | 汉化不完整 | 提取+运行时采集双管线；覆盖率报告；分批界面验收；支持翻译包独立更新 |

---

## 10. 开放问题与决策门

1. **文本覆盖范围（范围已确认，主机侧生产完成）：** 2026-12-27 只读普查已完成（见 `docs/STAGE4_CENSUS_REPORT.md`）：589 个 raw 表、17,484 条唯一日文值；用户确认范围后正式候选 **15,831 条 / 380,667 全字符 / 302,265 日文字符**（含声优/演员名 89 与活动 bot 展示名 125；社交推文 1,960 翻译但降优先级）；保留原文 Yomi 606、排除内部/非展示 7；Ruby 注音 95 单独批次；Music_Part 仅翻译审核前缀；WebView/服务器动态公告/图片字不纳入。顺序：先 UI/系统/内容元数据，后剧情/配音台词。**结果：** master 侧在 v2 修订后为 33,953 条译文（display 15,831 / template 18,122），v7 补漏后为 33,983 条（display 15,847 / template 18,136）；v4 已将独立下载剧情脚本 143 批 / 56,677 条并入，v7 最终 90,660 条（display 72,524 / template 18,136）；见 `docs/STAGE4_PRODUCTION_REPORT.md` §10–§14。剧情运行时通过第 5 个 hook `GameEventScriptCommandList.SetCommandList` 替换脚本文本；热更新后的增量覆盖仍需按 `docs/TRANSLATION_WORKFLOW.md` §6–§7 运行快照/语料差异。
2. **字体方案（已定）：** 离线烘焙 `common.xab`（主 TMP 字体动态 Noto Sans CJK SC、atlas 清零可读内联）并由补丁器替换；运行时字体注入草稿未采用。
3. **服务端是否校验签名：** Stage 3 新签名 APK 在模拟器已成功获取服务器内容/下载确认，未见签名拒绝；登录/引继/退款/完整下载流程仍须继续真机回归。若发现强制校验，免 root 改包路线不可行，应转向 root 运行时方案。
4. **macOS 签名/notarization：** 是否有 Apple Developer ID；没有时提供未签名构建与明确安装说明。
5. **代码许可证：** 已确定（2026-12-29）采用 **MIT License**（根目录 `LICENSE`；`Cargo.toml`、`THIRD_PARTY_NOTICES.md`、发布打包与合规审计均已接入）；字体为 OFL-1.1，第三方 Rust crates 声明见 `THIRD_PARTY_NOTICES.md`。
6. **仓库公开时机：** 已完成公开准备（MIT、README 重写为使用教程/技术方案/版权声明、CONTRIBUTING/AGENTS/CLAUDE 贡献者文档、移除个人路径与设备序列号）；历史 v0.11.0 归档不含 `LICENSE`，从下一版本发布起归档包含 `LICENSE`。
7. **更新模型：** v1 采用“用户下载新 Release 手动更新”还是内置检查更新；默认离线优先，不引入遥测。
8. **未来 iOS 后端：** 是否值得在 Android v1 后立项，取决于能否合法取得已解密 IPA、Apple 开发签名/真机安装条件及服务端验证结果；见 §12，不影响 v1 范围。

---

## 11. 当前下一步

规划完成后，按以下顺序启动：

1. ~~完成 Stage 1 的 native 加载、hook、字体、重签名四项 spike，并验证符号化 hook 定位（§4.6）~~（已通过模拟器验证；符号化定位仅部分完成，见 `docs/SPIKE_REPORT.md`）；
2. ~~产出 spike 报告后，再决定是否冻结字体/注入路线~~（已记录：离线 `common.xab` 动态字体路线可用；详见报告）；
3. ~~若通过，进入 Stage 2 原生模块与翻译引擎实现~~（Stage 2 运行时 MVP 已完成，见 `docs/STAGE2_REPORT.md`）。
4. ~~完成 Stage 4 远程文本只读普查并确认范围~~（`docs/STAGE4_CENSUS_REPORT.md`，范围已由用户确认）。
5. ~~实现 Stage 3 正式补丁器 CLI、bundle 与 adapter-gen~~（已完成，见 `docs/STAGE3_REPORT.md`）。
6. ~~完成 Stage 4 正式翻译生产（主机侧）与全量剧情对话实装~~（v1–v3 共 33,953 条；v4 并入剧情脚本 143 批 / 56,677 条后总计 90,630 条；v5 移除拼音 ruby；v6 完成全量剧情风格润色、气泡换行整理与剧本多行块合并，v7 补译漏翻项目名/默认队伍名并统一“幻想回归”数字；字形审计 1,499,001 去重码点 / 缺字 0，KZTP、bundle v0.7.0 与本地重签 APK 通过校验，并在 Android 14 模拟器覆盖安装验证 5 hooks ACTIVE、中文显示、排版、“队伍1”“幻想回归 叁/贰”与联网正常；见 `docs/STAGE4_PRODUCTION_REPORT.md` §10–§14）。

7. ~~公开仓库准备~~（2026-12-29 完成：MIT License、README 四部分重写并注明**目前仅支持 Android 平台**、CONTRIBUTING.md/AGENTS.md/CLAUDE.md、发布打包含 LICENSE 与合规审计测试、文档脱敏；见 `docs/STAGE6_REPORT.md` §9）。

当前下一步：**v0.17.0 已发布**（GitHub Release v0.17.0：https://github.com/sorahane0227/KosuzuRebornPatch/releases/tag/v0.17.0 ，tag `v0.17.0` → `3a1a3e2`，CI run `52524626983` 四 job 成功；三端 CLI 787,357 / 1,344,440 / 684,593 B，patch-bundle 70,382,273 B，SHA256SUMS 416 B，不含 APK，均含 MIT `LICENSE`）；用户已授权将 v20 预发布 APK 覆盖安装到真机并验收，随后确认可以 release。新版将 `--feature high-fps` 改为严格模式，App 全局锁定 120 fps（模块 `f0b91c10…`，release bundle 0.17.0 12 文件 manifest `65e56a10…`，本地 release APK `64f46780…`；payload 100,376 条 / 20,335,502 B `2fb7dbc4…`、KZTP 10,989,740 B `d2f10f8a…` 与 v19 极影毁片辉宋字体、UI 贴图沿用；发布资产与校验和见 Release v0.17.0 与 `docs/STAGE4_PRODUCTION_REPORT.md` §28）；后续译文修改需用户另行明确要求，新建 Release 需用户另行明确授权。剩余待用户验收的设备实测项：三端补丁器 × 真机 Android 版本安装/覆盖升级/回退矩阵、实机联网回归、性能回归、16 KB 页真机运行、Android 16 物理真机复测（需先备份/迁移签名密钥并明确同意）；逐界面全量截图复核与长时字体 atlas 压力测试也需另行确认。反射符号定位、W^X 收紧仍为后续可加固项；未经用户同意不操作物理设备，模拟器按用户电池要求保持关闭；Stage 7（iOS）未启动，当前仅支持 Android 平台，等待用户指令。

---

## 12. 未来扩展：iOS IPA 后端（不属于 v1）

结论：**本地化内容与部分架构可以复用，但 iOS 不是把 Android 补丁器换个打包格式：它是独立的 Mach-O/IPA 注入、Apple 签名与真机安装后端，须在 Android v1 稳定后单独立项。** v1 不实现 iOS 功能，只做低成本边界准备。

### 12.1 可复用部分

- 翻译内容与流程：label 键、译文格式、术语表、富文本/占位符校验、模板层+显示层策略、漂移报告与审校流程。
- `patch-format` 的翻译包与 manifest 结构（含 `platform` 字段）、哈希/完整性校验和载荷清单。
- 补丁器平台无关部分：版本识别流程、文件完整性检查、CLI 交互、日志与诊断框架。
- 可移植 native 核心：UTF-16 处理、哈希查找、模板校验、译文缓存。
- 字体管线的前半段：字符集统计、glyph 覆盖检查、OFL 字体选择与声明；**TMP 字体资产/AssetBundle 需按 iOS 构建目标的 Unity/TMP 版本重新烘焙**，不能假定 Android 的 `.xab` 可直接复用。

### 12.2 必须重做及主要前置条件

1. **FairPlay DRM：** App Store 分发的 IPA 可执行文件通常受 FairPlay 加密（`cryptid=1`），不能直接修改或重签后可运行。项目不提供 FairPlay 解密或 DRM 绕过；只有用户合法持有的未加密/已解密 IPA（例如自建开发构建，或依当地法律与 Apple 条款取得的样本）才可处理。拿不到可处理的 IPA，iOS 后端无实际意义。
2. **Mach-O/IL2CPP 运行时：** iOS 没有 `libil2cpp.so`，IL2CPP 代码经 AOT 编入 `Payload/<App>.app/Frameworks/UnityFramework.framework/UnityFramework` 等 Mach-O（以实际 IPA 为准）。需要独立的 Mach-O 解析与修改、动态库加载链（如 `LC_LOAD_DYLIB`）或等价注入、ARM64（按样本处理 PAC/BTI 等）inline hook、IL2CPP 元数据/模式符号定位与运行时指纹守卫。
3. **Apple 签名与安装：** 不能像 Android 一样由工具生成本机密钥自签名。需要 Apple 开发者签名证书与描述文件（免费 Apple ID 也可签名，但描述文件通常 7 天过期、设备数量/能力受限；付费 Developer Program 另计，规则以 Apple 当前政策为准），并依赖 AltStore/Sideloadly/TrollStore/越狱等相应安装条件。所有改动的 Mach-O、内嵌 framework/dylib 都需重签，且需匹配 bundle ID、entitlements 与描述文件；不存在 Android 式“一次密钥永久覆盖升级”的模型。
4. **服务端与平台能力：** 重签或侧载可能影响 Sign in with Apple、Game Center、App 内购买收据校验、推送、App Attest/DeviceCheck 等；必须用真实 Apple ID 和设备验证登录、公告/master 下载、商店入口与回退。不能保证与 Android 同等网络可用性，也不能假定游戏有对应 iOS 版本或相同数据布局。
5. **分发边界：** 仍只分发 PC 补丁器与补丁载荷；不随附或分发原版/修改后的 IPA，不提供 FairPlay 解密工具。

### 12.3 v1 中预留的低成本边界

- manifest/adapter 从第一版就带 `schema` 与 `platform: "android"`；未知平台/协议明确拒绝。
- 翻译包、校验器、漂移报告与平台解耦；`patch-core` 区分平台无关核心与 Android APK/ELF 后端边界，后续增加 `IosIpaBackend` 不重写 CLI。
- native 代码区分 `core/`（可移植 C++17）与 `platform/android/`（JNI/hook/加载/TMP 桥接），未来可新增 `platform/ios/`。
- 不为 iOS 预写空实现或过度抽象，不改变 Android v1 的存储、签名与更新模型。

### 12.4 未来阶段与决策门

Android v1 稳定发布后启动 **Stage 7A 可行性 spike**：取得可合法处理的已解密 IPA 与 Apple 签名真机安装能力 → 解析 `UnityFramework` 与 IL2CPP 元数据、确认文本/消息 hook 目标可稳定定位 → 验证运行时中文 TMP 字体替换 → 重签 IPA 安装并回归登录/网络/商店入口。任何一项（尤其 FairPlay、entitlements/签名或服务端校验）不成立即停止评估，不进入完整实现。

7A 通过后进入 **Stage 7B**：实现 `IosIpaBackend`（Mach-O 解析/注入/重签）、`native/platform/ios`、iOS 字体资产烘焙与真机测试矩阵。工作量预计与 Android 后端同量级，且受 Apple 签名政策和设备条件制约，不属于 v1 承诺。
