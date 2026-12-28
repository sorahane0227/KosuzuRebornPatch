# KosuzuRebornPatch 开发工作约定

本文件约束后续所有开发会话和协作者。

## 强制规则

- **不要创建或使用 `git worktree`。**
- **所有开发直接写入当前仓库工作目录的 `main` 分支**，不要另建 worktree 目录，也不要在 worktree 里开发。
- 如需实验性改动，也直接在当前 `main` 工作树修改并提交；保持提交可构建、可回退。
- 不要改用其他仓库结构：本项目是单仓库 `KosuzuRebornPatch`。
- 补丁器形态已定：Rust `egui/eframe` GUI + 同二进制 CLI；不新增独立 TUI 实现。
- 当前阶段：**Stage 1 技术 Spike、Stage 2 运行时 MVP、Stage 4 远程文本普查（范围已确认）、Stage 3 正式补丁器 CLI、Stage 4 正式简体中文翻译生产（v1–v7）均已完成**。最终 v7 共 90,660 条译文（72,524 display + 18,136 template），含独立下载剧情脚本 143 批 / 56,677 条台词与角色名；第 5 个原生 hook 为 `GameEventScriptCommandList.SetCommandList`。v5 完全移除拼音 ruby 注音；v6 完成全量剧情风格润色、角色语音气泡换行整理与剧本多行块智能合并；v7 补译 6 个漏翻项目名、新增默认队伍名“队伍1”…“队伍10”并统一“幻想回归 壹/贰/叁”，全量审计 0 errors。最终 KZTP（9,911,444 B，`5488290f…`）、bundle v0.7.0 与重签 APK（115,926,708 B，SHA-256 `c19810aa…`）已通过校验，并在 Android 14 模拟器覆盖安装（原 UID 10196 / 约 3.0G 数据保留）验证 5 hooks ACTIVE、中文显示、气泡/对白排版、“队伍1”“幻想回归 叁/贰”与联网正常（见 `docs/STAGE4_PRODUCTION_REPORT.md` §12–§14）。**未完成项**：图片内嵌字、服务器动态公告与 WebView 不在范围；设备侧逐界面全量截图复核、长时字体 atlas/业务回归仍待补；Stage 5 GUI、跨平台发布/加固未开始。Stage 1 Spike 保留在 `native/kosuzu_patch/src`、`scripts/spike/`；Stage 3 成果见 `docs/STAGE3_REPORT.md`；普查及范围确认见 `docs/STAGE4_CENSUS_REPORT.md` §8；工作流与风格见 `docs/TRANSLATION_WORKFLOW.md`、`docs/TRANSLATION_STYLE_GUIDE.md`。未经用户明确同意，不开始 Stage 5 GUI、跨平台发布/加固；修改/重装用户设备前须确认。Stage 2 成果见 `docs/STAGE2_REPORT.md`，翻译包格式见 `docs/TRANSLATION_PACK.md`。

## 内容边界

- 禁止提交原版 APK、原版解包资源、原版专有字体、完整 `global-metadata.dat`、解密后的 master tar、密钥/账号凭据。
- 翻译仓库只存译文与原文哈希/label，原日本地缓存放 gitignored 的 `_local/`。
- 发布物只包含补丁器、补丁载荷、译文、OFL 字体及清单，不包含完整游戏 APK。

## 文档入口

- 产品与范围：`README.md`
- 完整计划：`docs/DEVELOPMENT_PLAN.md`
- 已确认技术基线：`docs/TECHNICAL_BASELINE.md`

## 构建/提交

- 默认分支：`main`。
- 提交信息遵循 Conventional Commits。
- 未经用户要求不要推送额外分支；不要在未确认时改写已推送历史。
