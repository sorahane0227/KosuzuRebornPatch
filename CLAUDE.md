# CLAUDE.md

`KosuzuRebornPatch` 开发工作约定（Claude Code / AI 助手快速入口）。**详细规范以 [AGENTS.md](AGENTS.md) 为准**；翻译贡献见 [CONTRIBUTING.md](CONTRIBUTING.md)、[docs/TRANSLATION_STYLE_GUIDE.md](docs/TRANSLATION_STYLE_GUIDE.md)；用户教程与版权见 [README.md](README.md)。

## 项目现状（截至 2026-12-29）

- 面向 Android《弹幕神乐 Reborn》2.1.0（2092）arm64-v8a 的离线简体中文本地化，**当前仅支持 Android**；CLI 补丁器可在 Windows / macOS / Linux 运行。
- 最新已发布数据（**v0.17.0 / v20**）：100,376 条译文（82,240 display + 18,136 template；含剧情 56,677 行、地标角色气泡 9,712 条、段末句号省略 6,844 条），1,040 条受保护专名原文；payload 20,335,502 B，SHA-256 `2fb7dbc4…`；字形审计 1,660,007 去重码点 / 缺字 0。v17 将 `補正値` 译文“补正值/修正值/加成值”统一为“**加成值**”（70 条改动、88 处；统一后 76 条/94 处，其余术语候选未改）；v16 应用 6 条术语规则、改动 405 条（display 45 / template 360）：マイスペース→个人空间（319 条）；ユメのしずく 的“梦之水滴/梦之滴/梦之露”统一为“梦之露水”（64 条）；ナカヨシ 系统概念“好友”→“友谊”（20 条，含友谊云/友谊Pt）；剧情属性 `ショット` 与模板 `Shot_LB`“镜头”→“射击”（2 条）；真实玩家好友系统 `フレンド` 与叙述性“好友”保留；并新增第 5 个 UI 贴图覆盖 `layout/m_cloud/img.xab`（好友云右下 `btn_m_cloud_br` キャラ選択→选择角色）。v15 将剧情对话中指神秘泡泡的 13 条 display 译文由“肥皂泡”改为“泡泡”；v14 对剧情脚本（运行时）与角色语音/地标气泡（payload display）省略段落末尾可见 `。`，段内句号、`！？…` 与闭引号/括号结尾保留，模板层不动。KZTP 10,989,740 B `d2f10f8a…`；v19 已将两套运行时下载 TMP 字体替换为「极影毁片辉宋」Bold（TTF 27,898,044 B `0cdd4722…`，30,542 glyphs / 30,996 cmap，3,923 个译文码点缺字 0，无 Noto 后备合并，OFL 1.1）；release bundle 0.17.0（12 文件，manifest `65e56a10…`）、本地 release APK `64f46780…` 与真机已覆盖安装的预发布 APK `12068435…`（均含 `--feature high-fps`）通过 CLI/apksigner 校验，真机 `adb install -r` 覆盖安装成功（未卸载/清数据、保留首次安装时间），用户验收确认后于 2026-12-29 发布 GitHub Release v0.17.0。适配器 7 个 hook（6 个默认安装；`set_target_frame_rate` 仅在 `--feature high-fps` 高帧率模式下安装）；KZTP 条目上限 500,000；UI 贴图覆盖 `c_ui` / `hako` / `m_ep` / `m_event` / `m_cloud` 五个 bundle（25 个图标 + 4 张剧情横幅）。
- v19（2026-12-29，随 v0.16.0 发布）：将两套运行时下载的 TMP 字体 bundle（`font/matissevpro.xab`、`font/tsukuminpr6nb.xab`）的内嵌字体由上图东观体替换为「极影毁片辉宋」Bold（TTF 27,898,044 B，SHA-256 `0cdd4722…`，30,542 glyphs / 30,996 cmap；覆盖全部 3,923 个译文码点、1,660,007 码点审计缺字 0，无 Noto 后备合并）；`bake_localized_font_xab.py` 改为 fallback 可选，profile 更新为极影毁片辉宋（family `极影毁片辉宋`，OFL 1.1）；`IsEmbeddedBundle` 两处字体覆盖（默认 6 hook 不变，模块 261,816 B `0494183a…`）与 Rust 字体角色/CLI 参数沿用；开发 bundle `0.16.0-dev.2`（12 文件）、`matissevpro.xab` 26,776,658 B `76365a54…`、`tsukuminpr6nb.xab` 12,324,853 B `268089ab…`、APK `_local/stage4/prod_v19/patched_stage4_v19.apk` 161,188,403 B `d58323aa…`（含 `--feature high-fps`），CLI verify/apksigner v1/v2/v3 通过；未运行模拟器；已按授权覆盖安装到 Android 17 真机。
- v20（2026-12-29，随 v0.17.0 发布）：按用户要求把 `--feature high-fps` 改为严格模式，任何 `Application.set_targetFrameRate` 请求均强制锁定 120 fps（此前 30→60、60→120 映射），首次调用日志 `apply high-fps strict`，禁用时仍透传；模块 261,056 B `f0b91c10…`；开发 bundle `_local/stage4/prod_v20/bundle` `0.17.0-dev.1`（12 文件，manifest `40b4f9df…`）；预发布 APK `_local/stage4/prod_v20/patched_stage4_v20_highfps.apk` 161,188,110 B `12068435…`（`--feature high-fps`，verify valid、12 文件、v1–v3 true、apksigner 通过）；按用户授权在真机覆盖安装并启动，日志 `optional features: high_fps=enabled(strict 120)`、`apply high-fps strict: targetFrameRate 100 -> 120`、`ACTIVE ... hooks=7`，用户确认可以 release。release bundle `0.17.0`（manifest `65e56a10…`，12 文件）与 release APK `64f46780…`（161,188,109 B）校验通过；KZTP/译文/UI/字体沿用 v19。
- 最新 GitHub Release **v0.17.0（v20）**：https://github.com/sorahane0227/KosuzuRebornPatch/releases/tag/v0.17.0 （tag `v0.17.0` → 提交 `3a1a3e2`）；5 个资产（三端 CLI、补丁载荷 `patch-bundle-0.17.0.zip`、`SHA256SUMS`；不含 APK，归档均含 MIT `LICENSE`）：linux 787,357 B `32fc325c…`、macOS 1,344,440 B `51f3d7cd…`、Windows 684,593 B `229926ab…`、patch-bundle 70,382,273 B `351ae786…`、`SHA256SUMS` 416 B `e4c7261f…`；CI run `52524626983` 四 job 全部成功；发布合规审计仓库 133 文件 0 问题、4 个归档 0 问题。应用名「东方弹幕神乐 Reborn」。
- 历史版本：**v0.14.0（v13）** 引入非默认可选 `--feature high-fps` 高帧率模式（菜单 30→60 fps、游戏内 60→120 fps，其余请求不变；APK 内嵌 27 B 标记 `assets/kosuzu_feature_high_fps`，默认不安装第 7 个 hook）；v0.13.0（v12）为公开准备后首个含 MIT `LICENSE` 的发布。
- 仓库已完成公开准备：**MIT License**（`LICENSE`）、README 四部分重写（仅 Android、不再分发游戏文件与引继 ID 提醒）、CONTRIBUTING/AGENTS/CLAUDE 贡献者文档完善；自 v0.13.0 起的全部发布归档均包含 `LICENSE`。
- 未完成/待授权：Stage 6 设备侧验收（真机/模拟器，未经用户明确同意不得操作）；原生 W^X 加固、反射符号定位；范围外图片文字/服务器公告/WebView。**不启动 Stage 7 / iOS。**

## 强制规则

- **不要使用 `git worktree`**；单仓库，本地开发直接在当前 `main` 工作树修改，保持可构建、可回退。
- **仅跨平台 CLI**：不提供 GUI/TUI；不新增 GUI 功能。
- **可选功能默认关闭**：`patch --feature` 仅接受白名单（当前 `high-fps`）；高帧率必须通过 APK 标记 `assets/kosuzu_feature_high_fps` 显式启用，严格模式策略在 `core/frame_rate_policy.h`（v20 起启用时任何请求帧率统一锁定为 120 fps，禁用时原样透传），不改时间/判定/音频逻辑；不得改为默认开启或在未标记的 APK 上安装该 hook。
- **不破坏联网**：禁止修改 TLS、登录、master tar、`CheckSchemaHash`、缓存加密或服务器协议；仅客户端文本/本地贴图替换。
- **内容边界**：绝不提交原版 APK、patched APK、原版解包/解密资源、原版字体、完整 `global-metadata.dat`、原始日文文本、签名私钥/账号凭据/`_local/`；公开文档不写个人绝对路径、真机序列号、UID。翻译只存译文 + 原文哈希/label。
- **受保护专名保持原文**；不通过 substring/正则/模糊匹配修改。当前关键术语：少女、同好圈、社团、地标、幻想箱庭、梦见签（仅按钮贴图；ガチャ一般文本为扭蛋）、个人空间（マイスペース）、友谊（ナカヨシ系统概念：友谊云/友谊Pt）、梦之露水（ユメのしずく）、射击（角色属性ショット）、加成值（補正値）；真实玩家好友系统 `フレンド` 与叙述性“好友”（親友/友人）保留「好友」；「秘封俱乐部」保留。
- **设备**：未获用户明确同意，不运行模拟器、不操作任何物理真机、不安装/卸载/清数据；如获授权，所有 `adb` 命令必须带 `-s <目标>` / `ANDROID_SERIAL`。
- **翻译文件**：只改 `payload/translations/zh_Hans.json` 的 `translation`；不改 `source_sha256`/`label`/`status`/顺序；不要重放或手改 `term_replacements_zh_Hans.json`。禁止 `<style=pN>` 注音；保留占位符、标签、边缘空白；标点按风格指南（“”、……、——，不写 `……。`）。剧情/角色语音/地标气泡的段末 `。` 由运行时与 `tools/translation-prod/trim_dialogue_period.py` 统一省略，段内句号与 `。”` 等闭引号/括号结尾保留。
- **文本校验三端同步**：Python（`tools/translation-pack/build_translation_pack.py`、`tools/story-prod/story_result_lib.py`）、Rust（`crates/patch-core/src/kztp.rs`）、C++（`native/kosuzu_patch/core/text_validator.cpp`）规则必须一致并各自有测试。
- **子智能体并发**：翻译批量任务默认最多 5 个并发，仅在收到完成通知后补位（用户 coding plan 速率/额度限制），除非用户当前明确调整。子智能体只写指定本地结果文件，不改仓库、不调用 adb、不派生。
- **提交**：Conventional Commits；未经要求不推送额外分支、不改写已推送历史、不创建 GitHub Release、不上传二进制。推送失败可试 `git -c http.version=HTTP/1.1 push origin main`。

## 常用命令

```bash
# 构建/测试
cargo test --workspace --locked
cargo build --release --locked -p patcher-app
bash tests/host/run_host_tests.sh                 # 100 core + 113 music-part + 19 story-script
bash tests/stage3/run_stage3_tests.sh             # stage3 13 + adapter-gen 7
python3 -I tests/translation-prod/test_translation_prod.py   # 40
python3 -I tests/story-prod/test_story_prod.py               # 16
python3 -I tests/census/test_master_census.py                # 9
python3 -I tests/release/test_package_release.py             # 9
python3 -I scripts/release/audit_release.py
python3 -I scripts/release/generate_notices.py

# 翻译改动最低自检
python3 -I tools/translation-prod/audit_terminology.py \
  --translations payload/translations/zh_Hans.json --out /tmp/term_audit.json

# 原生模块（需 NDK 27.3.13750724，输出置于 _local/ 不提交）
python3 -I tools/adapter-gen/adapter_gen.py generate-native \
  --adapter payload/adapters/dankagu_android_2.1.0_2092_arm64.json \
  --out-dir _local/stage2/generated
cmake -S native/kosuzu_patch -B _local/stage2/build_native -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$ANDROID_HOME/ndk/27.3.13750724/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-23 \
  -DKOSUZU_GENERATED_DIR="$PWD/_local/stage2/generated"
cmake --build _local/stage2/build_native -j 8
```

## 文档入口

- 用户说明与版权：[README.md](README.md)、[scripts/release/README-INSTALL.md](scripts/release/README-INSTALL.md)
- 贡献指南：[CONTRIBUTING.md](CONTRIBUTING.md)、[AGENTS.md](AGENTS.md)
- 计划与状态：[docs/DEVELOPMENT_PLAN.md](docs/DEVELOPMENT_PLAN.md)
- 技术基线：[docs/TECHNICAL_BASELINE.md](docs/TECHNICAL_BASELINE.md)
- 翻译规范与流程：[docs/TRANSLATION_STYLE_GUIDE.md](docs/TRANSLATION_STYLE_GUIDE.md)、[docs/TRANSLATION_WORKFLOW.md](docs/TRANSLATION_WORKFLOW.md)
- 阶段报告：[docs/STAGE4_PRODUCTION_REPORT.md](docs/STAGE4_PRODUCTION_REPORT.md)、[docs/STAGE5_REPORT.md](docs/STAGE5_REPORT.md)、[docs/STAGE6_REPORT.md](docs/STAGE6_REPORT.md)
