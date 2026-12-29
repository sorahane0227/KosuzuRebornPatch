# AGENTS.md — 面向 AI 助手与自动化贡献者的仓库规则

本文件是 AI 编程助手、自动化代理及维护者在本仓库工作时的**规范入口**。开始任何任务前请先阅读：

1. 本文件；
2. [README.md](README.md)（项目范围、用户教程、版权与再分发边界）；
3. [CONTRIBUTING.md](CONTRIBUTING.md)（翻译/代码贡献流程与测试）；
4. 与任务相关的文档：[docs/TRANSLATION_STYLE_GUIDE.md](docs/TRANSLATION_STYLE_GUIDE.md)、[docs/TRANSLATION_WORKFLOW.md](docs/TRANSLATION_WORKFLOW.md)、[docs/DEV_WORKFLOW.md](docs/DEV_WORKFLOW.md)、[docs/DEVELOPMENT_PLAN.md](docs/DEVELOPMENT_PLAN.md)。

## 0. 项目一句话

Android 游戏《弹幕神乐 Reborn》（`com.dena.a12026801`，2.1.0 / 2092，arm64-v8a）的离线简体中文本地化：Rust 跨平台 CLI 补丁器 + C++17 原生运行时 hook + 翻译载荷/字体/UI 贴图。**不破坏联网、登录、master tar、`CheckSchemaHash`**。当前仅支持 Android。

## 1. 硬性边界（必须遵守）

- **不提交、不上传、不在公开文档/Issue/PR 中粘贴**：原版 APK、patched APK、原版字体、原版解包/解密资源、完整 `global-metadata.dat`、master tar/原始日文大段文本、签名私钥、账号凭据、个人绝对路径、真机序列号或用户私密信息。
  - 原始日文、真实载荷、密钥、模拟器备份只允许存在于被 `.gitignore` 忽略的 `_local/`。
  - 翻译数据入库仅保存译文及原文哈希（`source_sha256`）或模板 `label`。
- **不再分发游戏文件**：发布包只包含补丁器、补丁载荷、译文、OFL 字体、说明与清单；绝不附带 APK。不要新建会打包 APK 的发布流程。
- **仅 CLI**：项目已决定取消跨平台 GUI，不新增 GUI、窗口程序或独立 TUI；功能只进入跨平台 Rust CLI（`crates/patcher-app`）。
- **不破坏联网/完整性**：禁止修改或绕过 TLS 证书验证、登录流程、master tar、缓存加密、`CheckSchemaHash` 或服务器协议。文本替换只通过已审计的客户端 hook 与离线载荷实现。
- **不操作设备（除非用户明确授权）**：
  - 未获明确同意，不得启动 Android 模拟器、安装/卸载/清数据、修改任何模拟器或物理真机。
  - 用户曾因电池原因要求不运行模拟器；物理真机在未获明确授权前完全不得触碰。
  - 若任务明确要求设备操作，所有 `adb` 命令必须显式指定 `-s <目标序列号>` 或 `ANDROID_SERIAL`，并在操作前确认目标；卸载/清数据会删除账号与本地进度，必须事先获得确认。
- **受保护专有名词保持原文**：曲名/原曲名、作曲/编曲/作词/演唱/谱面/绘制者、玩家输入名等不翻译；不得通过模糊匹配、substring 或机器翻译改它们。历史受保护词表见 `payload` 保护文件及本地 `_local/`。
- **许可证**：项目代码、脚本、文档、翻译数据为 MIT（根目录 `LICENSE`）。第三方组件按其自身许可（Rust crates 见 `THIRD_PARTY_NOTICES.md`，Noto Sans CJK SC 为 OFL-1.1，见 `licenses/OFL-NotoSansCJKsc.txt`）。新增第三方内容必须兼容并更新声明。
- **Git 规则**：
  - 不在本仓库创建或使用 `git worktree`；单仓库，当前工作目录就是仓库根。
  - 本地维护开发直接在当前 `main` 工作树修改（外部贡献者按 CONTRIBUTING 使用 fork + PR）。
  - 未经明确要求不要推送额外分支、不要改写已推送历史、不要新建 GitHub Release 或上传二进制资产。
  - 提交信息遵循 Conventional Commits（如 `fix(stage4): ...`、`docs: ...`、`test: ...`）。
  - 提交/推送前运行相关测试与 `git status`，确认没有密钥/本地素材进入暂存区。推送遇到 HTTP/2 错误时可用 `git -c http.version=HTTP/1.1 push origin main`。

## 2. 翻译任务规则

- **唯一可直接编辑的译文文件**：`payload/translations/zh_Hans.json`（schema `kosuzu.translations.v1`，当前 100,376 条）。
  - `layer: "display"`：保留 `source_sha256`、`status` 原样，**只改 `translation`**；绝不能改哈希、增删条目或重排顺序（除非任务明确要求且经工具生成）。
  - `layer: "template"`：保留 `label`、`status`，只改 `translation`。
  - 保持合法 UTF-8 JSON（当前格式为 1 空格缩进、末尾换行）。
- **`payload/translations/term_replacements_zh_Hans.json` 是历史累计规则**：非幂等，禁止直接重放或随意编辑；新的全局术语替换由 `tools/translation-prod/replace_terms.py --rules <规则文件> --inventory <本地 inventory> --translations <旧 payload> --out <新 payload> --report <报告>` 生成，并重新走完整校验与打包。贡献者 PR 不应手工改它。
- **原始日文不存在于公开仓库**：不要试图从公开文件“猜”原文；若需语义对照，使用用户提供的截图、本地 `_local/` 源缓存（仅维护者环境）或任务给的材料，并遵守隐私边界。
- **文风与标点**（详见 [docs/TRANSLATION_STYLE_GUIDE.md](docs/TRANSLATION_STYLE_GUIDE.md)）：
  - 信达雅、自然简体中文、贴合角色语气；不增删原意；保留所有占位符（`{0}`、`{name}`、`%s`、`@0`、`?1`、`$` 指令行、URL）、非 `<style>` TMP 标签（顺序/数量一致）、首尾空白/边缘全角空格；译文不新增换行。
  - **禁止任何 `<style=pN>` 注音/拼音**（v5 起全部移除）；emphasis 点可用字面 `·`。
  - 标点：用中文弯引号 `“”`/`‘’`（不要 `「」『』`）；省略号 `……` 后不要紧跟 `。`（不写 `……。`）；破折号 `——`；中文标点后不跟全角空格（边缘空白按原样保留）。
  - 气泡/剧情多行合并规则已由代码实现：上一行以 `。！？…` 等句末标点结尾才保留换行，否则移除换行（规则见 `tools/translation-prod/reflow_bubble_newlines.py`、`native/kosuzu_patch/core/story_script.cpp`）。
  - 对话段末句号省略（v14）：剧情脚本、角色语音气泡与地标气泡的**段落最后一个可见字符**若为 `。`，由运行时或 `tools/translation-prod/trim_dialogue_period.py` 省略；段内句号、换行后的中间句号、`！？…` 结尾及 `。”` 等闭引号/括号结尾保留，模板层不动。贡献者不要手工改相关 payload 条目。
- **当前术语**（冲突时以最新 `payload` 与风格指南为准）：
  - ヒロイン → 少女；クラブ（社团含义）→ 同好圈；サークル → 社团；スポット → 地标；ハコニワ → 幻想箱庭；ミタマ → 御灵；ダイミタマ → 大御灵；ユメミタマ → 梦御灵；ピース → 碎片；おでかけ → 外出；修繕 → 修缮；復興 → 复兴；やる気 → 干劲；カグラメドレー → 神乐连奏；バーストリンク → 爆发链接；ミタマバースト → 御灵爆发；開花/深化/昇華 → 开花/深化/升华；御霊石 → 御灵石；カグラパス → 神乐通行证；ティア → 层级；クラス → 级别；夢見くじ → 梦见签；ガチャ一般文本 → 扭蛋（主界面底部按钮贴图为「梦见签」）；クエスト → 探索任务；ミッション → 任务；マイスペース → 个人空间；ナカヨシ系统概念（ナカヨシクラウド/ナカヨシPt 等）→ 友谊云/友谊Pt 等（“好友”→“友谊”），真实玩家好友系统 `フレンド` 与叙述性“好友”（親友/友人）保留「好友」；ユメのしずく → 梦之露水；角色属性ショット → 射击；補正値 → 加成值（不要用“补正值”“修正值”）；引継ぎ → 继承；ノーツ → 音符；スコア → 得分；フルコンボ → 全连击；オールブリリアント → 全完美；スタンプ → 印章；エンブレム → 徽章；キャンペーン → 宣传活动；掲示板 → 留言板；キャラ → 角色；エピソード → 剧情；ショップ → 商店；オブジェ → 装饰物；テーマ → 主题。
  - 「秘封倶楽部」是东方 canonical 专名，保留「秘封俱乐部」（不替换为同好圈）。
- **批量翻译生产调度约束**：历史上曾要求同时最多 5 个翻译子智能体、仅在收到完成通知后补位（coding plan 速率/额度限制）；除非用户在当前任务中明确调整，否则遵守该上限。子智能体只写本地结果文件，不改仓库、不调用 adb、不派生其他子智能体。
- **验证**：
  - 改完 `zh_Hans.json` 至少运行：
    ```bash
    python3 -I tools/translation-prod/audit_terminology.py --translations payload/translations/zh_Hans.json --out /tmp/term_audit.json
    python3 -I tests/translation-prod/test_translation_prod.py
    ```
    期望 terminology `errors` 为 0（现有 1 条人工复核 warning 保留）；测试 40 项通过。
  - 完整标签/占位符/保护词/源哈希校验、KZTP 打包、字形审计与贴图重建需要本地 `_local/` 数据，公开仓库无法独立执行；不要声称已运行未实际运行的审计。
  - 当前公开测试项数：Rust workspace 4；host 100 core + 113 music-part + 19 story-script；translation-prod 40；story-prod 16；census 9；stage3 13；adapter-gen 7；release 9。若新增用例请同步文档。
- **禁止伪造数据或验证结果**：不要编造原文、哈希、报告或截图；修改后必须如实报告跑了哪些测试、哪些没跑。

## 3. 代码与工具规则

- **结构**：`crates/patch-core`（库）、`crates/patcher-app`（CLI）、`native/kosuzu_patch`（Android arm64 C++17 无 STL/异常/RTTI）、`tools/*`（Python 标准库工具）、`scripts/*`、`tests/*`。
- **三端文本校验器同步**：`tools/translation-pack/build_translation_pack.py`、`tools/story-prod/story_result_lib.py`（Python）、`crates/patch-core/src/kztp.rs`（Rust）、`native/kosuzu_patch/core/text_validator.cpp`（C++）的规则必须一致（标签、占位符、拼音 `<style>` 禁止、受保护词、省略号等）。修改规则要同时改三端并补测试；不得只放宽一端绕过校验。
- **原生 hook**：
  - 适配器 `payload/adapters/dankagu_android_2.1.0_2092_arm64.json` 当前 7 个 hook：6 个默认安装的 TMP `PopulateTextBackingArray` 3 个重载、`MessageMapAccessor.GetMessageByLabel`、`GameEventScriptCommandList.SetCommandList`、`AssetBundleProvider.IsEmbeddedBundle`，外加可选 `UnityEngine.Application.set_targetFrameRate`（id `set_target_frame_rate`，仅当 APK 存在 `assets/kosuzu_feature_high_fps` 标记时校验入口并安装；默认补丁日志 `hooks=6`，启用 `--feature high-fps` 后为 `hooks=7`）。
  - 定位依赖精确 RVA + 入口 prologue 机器码 + 构建 ID/锚点校验；**不要引入模糊扫描或跳过验证**。
  - 新增/调整 hook 需同步 `tools/adapter-gen/adapter_gen.py` 的 `KNOWN_HOOKS`、`crates/patch-core/src/adapter.rs` 的允许 hook 列表、重新生成 native 配置、更新 `patch_runtime.cpp`，以及 `tests/stage3/fixtures.py` 与 host 测试；未知 hook 不得被静默接受。
  - 任何失败必须回滚到原版行为并记录受控日志；不要引入可能导致半初始化的改动。
- **UI 贴图覆盖**：`AssetBundleProvider.IsEmbeddedBundle` 仅对 `layout/c_ui/img.xab`、`layout/hako/img.xab`、`layout/m_ep/img.xab`、`layout/m_event/img.xab`、`layout/m_cloud/img.xab` 生效；Rust bundle 角色 `ui_c_ui_img`、`ui_hako_img`、`ui_m_ep_img`、`ui_m_event_img`、`ui_m_cloud_img` 为可选角色（`UiCUiImg` / `UiHakoImg` / `UiMEpImg` / `UiMEventImg` / `UiMCloudImg`），打包为 ZIP_STORED。修改这些必须同时更新 native asset 检测、bundle 角色、patcher、CLI 参数（`--ui-c-ui-image`、`--ui-hako-image`、`--ui-m-ep-image`、`--ui-m-event-image`、`--ui-m-cloud-image`）与 Stage3 测试。
- **可选功能框架**：`patch --feature <NAME>` 可重复指定，白名单在 `crates/patch-core/src/patcher.rs`（`FEATURE_HIGH_FPS = "high-fps"`，未知功能报 `invalid_input`）；`high-fps` 通过向 APK 追加 27 B 标记资源 `assets/kosuzu_feature_high_fps`（内容 `kosuzu.feature.high_fps.v1\n`）启用，只有该标记存在时原生层才安装第 7 个 hook。严格模式映射逻辑集中在 `native/kosuzu_patch/core/frame_rate_policy.h`（启用时任何请求值均映射为 120，禁用时原样透传；`apply high-fps strict` 日志仅首次输出）；新增可选功能请沿用“显式标记 + 默认关闭 + verify 报告 features + 测试覆盖”的模式。
- **应用名称**：patched APK 必须把 manifest `application` label 设为「东方弹幕神乐 Reborn」（`PATCHED_APP_LABEL` / `axml::set_application_label`），`verify` 强制校验；不要改包名与 versionCode。
- **兼容性/安全**：保持离线、确定性（固定时间戳/排序）、最小权限；不引入遥测/联网上传；不读取或输出用户账号信息。
- **构建/测试**（详见 CONTRIBUTING）：
  ```bash
  cargo test --workspace --locked
  cargo build --release --locked -p patcher-app
  bash tests/host/run_host_tests.sh
  bash tests/stage3/run_stage3_tests.sh
  python3 -I tests/translation-prod/test_translation_prod.py
  python3 -I tests/story-prod/test_story_prod.py
  python3 -I tests/census/test_master_census.py
  python3 -I tests/release/test_package_release.py
  python3 -I scripts/release/audit_release.py
  ```
- **文档/发布**：
  - 修改发布脚本、许可证或打包成员时同步 `THIRD_PARTY_NOTICES.md`（`python3 -I scripts/release/generate_notices.py`）、相关测试与文档。
  - 发布归档必须含 `LICENSE`、`README-INSTALL.md`、`THIRD_PARTY_NOTICES.md`、`licenses/OFL-NotoSansCJKsc.txt`；不得含 APK/密钥。
  - 公开文档中不要出现个人绝对路径、真机序列号、账号 UID、密钥路径或私钥内容。
  - 未经要求不要改动发布版本号、不要创建 GitHub Release/tag；版本号位置：根 `Cargo.toml`（workspace.package.version）、`Cargo.lock` 与 `.github/workflows/cli-cross-platform.yml` 的 `RELEASE_VERSION` 需一致。
  - 历史阶段报告（`docs/STAGE*_REPORT.md`）中的旧数字/旧哈希是历史记录，不要为“看起来一致”而重写；新改动以追加章节或更新顶部状态的方式记录。

## 4. 完成任务的交付检查

1. `git status` / `git diff --stat` 核对改动范围，确认无 `_local/`、APK、字体、私钥、个人路径/序列号被加入。
2. 运行所有受影响测试；如因缺少本地素材/apksigner/设备无法运行某测试，明确说明原因与替代验证。
3. 若有翻译数据改动，运行术语审计与 translation-prod 测试，并报告摘要。
4. 若涉及发布打包/许可证，运行 `generate_notices.py`、`test_package_release.py`、`audit_release.py`。
5. 如有文档计数/状态变化，更新 README/CONTRIBUTING/CLAUDE/AGENTS 及阶段计划中的对应描述（保持简洁准确）。
6. 回复用户时列出：做了什么、关键产物/哈希（如有）、实际运行的测试结果、未做/待用户授权项。
