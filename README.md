# KosuzuRebornPatch

> 当前状态：**Stage 1–5 已完成；v10.0 为最新最终载荷，跨平台 CLI 0.11.0 三端发布打包与 CI 已通过；Stage 6 加固/发布进行中**。v9 已完成“景点”→“地标”、“箱庭”→“幻想箱庭”、剧情选择 `はい` 显示“好”、底部“弹幕神乐”字号增大一号与“幻想箱庭”同字号同位置、3 组 17 个烘焙图标中文化（`ガチャ`→“梦见签”）以及 4 张剧情入口横幅新增中文标题行（`m_ep/img.xab` 覆盖；仍为 6 个 hook）。**v10** 完成非剧情主数据标点清理（角括号 `「」『』`→`“”‘’`、`……。`→`……`、中文标点后全角空格清理，受保护专名/标签/占位符与首尾空白保留）：最终译文包 **90,660 条**（display 72,524 / template 18,136；1,040 条受保护专有名词保持原文），`payload/translations/zh_Hans.json` **18,229,737 B** SHA-256 `b430bc953bba0fc46c8485065da733ac5b23de5e8ac25a6ba1e83404b6567056`，字形审计 1,498,703 去重码点 / 缺字 0；KZTP **9,910,848 B** SHA-256 `03308cd108f1ff4c4fd60b18e9758fb55e6cd85364d16d83509556f613b4c6ce`（`source_set_id` `2951952190501079516`，CRC32 `2898047230`）；原生模块 252,648 B（`90931ac1…`，GCC 警告清零）；bundle **v0.10.0**（8 文件）与重签 APK **120,128,944 B**（`766f5a91…`，v1/v2/v3 验证通过）。**Stage 5** 仅保留跨平台 CLI（GUI 已取消）：CLI 帮助/错误提示/退出码提示中文化（版本 `0.10.0`），确定性发布打包脚本（Linux x86_64 musl 静态、Windows x86_64 静态 CRT、macOS universal lipo；补丁载荷 zip 不含 APK），`THIRD_PARTY_NOTICES.md`、OFL 声明与 `README-INSTALL.md`，GitHub Actions 三端构建 + Linux 可移植引擎测试全部通过；最终本地发布归档与 `SHA256SUMS` 位于 `_local/stage5/dist/`（仅本地）。**CLI 0.11.0**（2026-12-28）新增输出 APK 应用名称改写：`patch` 会把 `AndroidManifest.xml` 的 `application` 标签设为 `东方弹幕神乐 Reborn`（保留包名 `com.dena.a12026801`、versionCode 2092、versionName 2.1.0 及所有组件/权限，不改变签名校验与联网逻辑），`inspect`/`verify` 报告 `app_label` 且 `verify` 强制校验该名称；发布包仍不含 APK。详见 `docs/STAGE4_PRODUCTION_REPORT.md` §15–§17、`docs/STAGE5_REPORT.md`。

> 当前仓库为私有仓库。

## 核心目标

- 支持 Windows、macOS、Linux 三端 PC。
- 运行在**免 root** 的普通 Android 设备上（通过 PC 端本地改包，用户自行安装）。
- 只补丁显示层与本地化资源：**不修改联网协议、登录流程、master tar、缓存数据或 `CheckSchemaHash` 逻辑**。
- 不随工具或发行包分发完整游戏 APK、原版解密资源、专有字体或原版 `libil2cpp.so`。
- 工具离线优先：打补丁不依赖联网服务，不内置遥测。
- 用户可保留原版 APK，并可随时回到原版；后续重新打补丁可沿用本机签名密钥，保留 patch 版本之间的数据。
- 原版更新易适配：最小 hook 面 + 元数据符号解析 + 适配器生成器/翻译漂移报告；未知版本严格拒绝。
- v1 只做 Android APK；共享格式、翻译与可移植核心保持平台中立，为未来 iOS IPA 后端保留边界（不属 v1）。

## 关键决策

| 项目 | 决策 |
|---|---|
| 仓库结构 | **单一 monorepo**，仓库名 `KosuzuRebornPatch`。补丁本体、PC 补丁器、翻译数据、字体构建脚本、版本适配与发布配置同仓库管理；原因是补丁载荷与补丁器必须保持版本严格匹配，单仓库发布最简单。 |
| 补丁器形态 | **跨平台 CLI 优先**（用户 2026-12-28 决定取消跨平台 GUI，只保留 CLI）；不提供 GUI、不单独做 TUI。提供 `inspect`、`patch`、`verify`、`doctor`、`key`、`bundle`、`export-logs` 等子命令供自动化与排障。 |
| 技术栈 | 补丁器：**Rust（CLI，clap）**，不引入 `egui/eframe` GUI；Android 原生 hook 模块：**C++ / Android NDK**（arm64-v8a）；字体资产与翻译数据由独立脚本构建并锁定版本。 |
| 发行内容 | 仅发布补丁器二进制、补丁载荷（hook `.so`、翻译包、中文字体资产、版本适配清单）、校验和与第三方声明。**不发布 APK。** |
| 平台 | Windows x86_64、macOS universal（arm64 + x86_64）、Linux x86_64；游戏目前只有 `arm64-v8a`。 |
| 开发工作流 | **全部开发直接写入 `main` 分支所在工作树，不使用 `git worktree`，不创建分离的 worktree 开发目录。** 详见 `CLAUDE.md`。 |
| 版本适配 | 只 hook 少量稳定入口；优先按 IL2CPP 元数据符号+prologue 定位，RVA 仅缓存/校验；`tools/adapter-gen` 生成候选适配器与翻译漂移报告，精确指纹 fail-safe。详见计划 §4.6。 |
| 平台扩展 | v1 仅 Android arm64-v8a；未来可另立 iOS IPA 后端，复用译文/格式/可移植核心，但需独立的 Mach-O/IPA、Apple 签名与 FairPlay 前置评估。详见计划 §12。 |

## 非目标（v1）

- 不做 root / Zygisk / LSPosed 运行时注入版本。
- 不做跨平台 GUI（用户 2026-12-28 决定取消，仅保留跨平台 CLI）。
- 不做 Android 端本地改包 App。
- 不改服务器、不做私服、不绕过登录/鉴权/付费或完整性校验。
- 不分发原版游戏 APK 或任何从原版 APK 解出的完整资源。
- 不做 iOS IPA 修改（v1）；不提供 FairPlay 解密或 DRM 绕过。

## 文档

- [完整开发计划](docs/DEVELOPMENT_PLAN.md)
- [Stage 5 跨平台 CLI 发布报告](docs/STAGE5_REPORT.md)
- [Stage 3 补丁器 CLI 报告](docs/STAGE3_REPORT.md)
- [Stage 2 运行时 MVP 报告](docs/STAGE2_REPORT.md)
- [Stage 4 远程文本普查报告](docs/STAGE4_CENSUS_REPORT.md)
- [Stage 4 正式翻译生产报告](docs/STAGE4_PRODUCTION_REPORT.md)
- [翻译生产工作流](docs/TRANSLATION_WORKFLOW.md)
- [翻译风格指南](docs/TRANSLATION_STYLE_GUIDE.md)
- [KZTP 翻译包格式](docs/TRANSLATION_PACK.md)
- [Stage 1 Spike 报告](docs/SPIKE_REPORT.md)
- [研究基线（已确认的游戏结构）](docs/TECHNICAL_BASELINE.md)
- [模拟器开发调试与数据保留](docs/DEV_WORKFLOW.md)
- [开发工作约定](CLAUDE.md)

## 用户使用流程（规划）

1. 用户自行准备与受支持版本一致的原版 APK，并在首次替换前确认账号已绑定、按需备份本地数据。
2. 运行 KosuzuRebornPatch CLI（如 `inspect` / `patch`），选择原版 APK。
3. 补丁器校验版本与哈希、注入补丁载荷、重新对齐并签名，生成 `*-patched.apk`。
4. 首次需要卸载原版后安装 patched APK；之后用同一份本机密钥生成的 patched APK 可以在旧 patched 版本上覆盖升级。
5. 需要回退时重新安装原版 APK；卸载重装可能清空本地数据，工具会给出明确警告。

## 仓库内容边界

**允许提交：** 自写代码、文档、翻译记忆与译文、版本适配清单、测试用合成夹具、开源许可的中文字体或其下载/构建脚本、CI 配置。

**禁止提交：** 原版 APK、解包出的原版资源/字体、完整 `global-metadata.dat`、解密后的 master tar、真实游戏文本原文缓存、签名密钥、账号凭据。

## 许可

代码许可证待项目作者决定；使用/再分发前请确认原游戏条款与第三方组件许可证。中文字体仅使用 OFL 等允许再分发的字体，并在发行包附带声明。
