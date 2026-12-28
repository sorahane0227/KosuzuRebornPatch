# KosuzuRebornPatch

> 当前状态：**Stage 1–4 主机侧均已完成，v9.0 为最新最终载荷**。在 v8.1（“俱乐部”→“同好圈”、3 组 17 个烘焙图标中文化、第 6 个 hook `IsEmbeddedBundle` 内嵌覆盖 `c_ui/hako img.xab`）基础上，v9 将 **“景点”全局改为“地标”**（186 条 / 198 处）与 **“箱庭”全局改为“幻想箱庭”**（72 条 / 80 处，含剧情与界面），把**剧情选择按钮“はい”显示改为“好”**（仅 display 层；`btn_yes` 模板仍为“是”），将底部**“弹幕神乐”按钮字号增大一号**（21 px 视觉字高），并把**“箱庭”按钮改为“幻想箱庭”并采用与“弹幕神乐”完全一致的字号与居中位置**；UI 覆盖新增第 3 个可选 bundle `layout/m_ep/img.xab`，4 张剧情入口横幅 `btn_m_ep_top_1..4` **保留原主/副标题，在主标题上方新增副标题同字号同颜色左对齐中文行**“主线故事/地标剧情/角色剧情/活动剧情”（副标题不翻译）。最终译文包仍为 **90,660 条**（72,524 display + 18,136 template；1,040 条受保护专有名词保持原文），payload SHA-256 `230bd665…`，字形审计 1,499,161 去重码点缺字 0；KZTP（9,911,764 B，`source_set_id` `16834690783564021723`）/bundle **v0.9.0**（8 个角色文件）与真实原版 APK 重签验证（APK 120,128,354 B，`f98a6eb8…`）。Android 14 模拟器覆盖安装（保留 UID 10196 / 约 3.0G 数据）验证 `hooks=6`、三处 UI 覆盖 `c_ui=present hako=present m_ep=present`、底部/编辑栏中文图标与 4 张剧情横幅、顶部“同好圈”、联网与剧情正常，完整 logcat 无 Curl/UNITYTLS/FATAL/SIGSEGV/10017。图片烘焙文字仅做用户指定范围；**开发计划已按用户决定取消跨平台 GUI，只保留跨平台 CLI**；Stage 5 为跨平台 CLI 发布验证，Stage 6 加固未开始。详见 `docs/STAGE4_PRODUCTION_REPORT.md` §15–§16。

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
