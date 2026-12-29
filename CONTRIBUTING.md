# 贡献指南（CONTRIBUTING）

感谢你愿意改进《弹幕神乐 Reborn》简体中文本地化！本项目欢迎**翻译改进**与**代码/工具改进**。

开始前请先了解项目边界：

- 本项目**仅支持 Android 平台**，且当前只适配《弹幕神乐 Reborn》2.1.0（2092）arm64-v8a 原版 APK。
- **应作者要求，本项目不再分发任何游戏文件**。请勿在 Issue、PR、讨论或提交中上传原版 APK、patched APK、原版字体、解包资源、解密后的 master tar 或游戏原始文本大段摘录。
- 禁止提交签名私钥、账号凭据、`_local/` 目录内容或任何设备的个人标识信息。
- 提交贡献即表示你同意你的贡献按项目 [MIT License](LICENSE) 授权；游戏原作及素材版权归其权利人所有（详见 README 第四部分）。

---

## 一、翻译贡献

### 1. 翻译数据在哪里

所有已入库译文位于：

- [`payload/translations/zh_Hans.json`](payload/translations/zh_Hans.json)：当前 100,376 条译文（`kosuzu.translations.v1`）。
  - `layer: "display"`：按原文 UTF-16LE 的 SHA-256（`source_sha256`）索引的显示文本，共 82,240 条；**不存原始日文**。
  - `layer: "template"`：按消息标签（`label`，例如 `MessageMap_...`、`Character_NameDispText_1`）索引的模板文本，共 18,136 条；`{0}`、`{name}` 等占位符在运行时由游戏绑定。
  - 每条还包含 `status`（当前为 `approved`）及 `translation`；**只能修改 `translation` 字段**，不要改动 `layer`、`source_sha256`、`label`、`status` 或条目顺序/数量。
- [`payload/translations/term_replacements_zh_Hans.json`](payload/translations/term_replacements_zh_Hans.json)：历史全局术语替换规则记录，仅用于审计与维护者重放。**它不是幂等脚本，请勿修改或在本地重放**；新增全局术语调整由维护者按流程处理。

公开仓库不包含原始日文文本与源缓存（只保存在维护者本地 `_local/`）。因此：

- 如果你想直接改译文，可以在 `zh_Hans.json` 中按**现有中文译文**或标签搜索到条目后修改 `translation`。
- 如果无法定位条目（例如某个界面仍显示日文、译文截断、或你不确定对应条目），欢迎提交 Issue，附上**截图、出现位置、当前显示文字、建议译文**；维护者会映射到对应 `source_sha256`/`label` 并合入。
- 请不要在 Issue/PR 中粘贴大段原始日文文本或完整游戏资源；少量必要的界面原文片段用于定位即可。

### 2. 修改译文时必须遵守的规则

详细规范见 [docs/TRANSLATION_STYLE_GUIDE.md](docs/TRANSLATION_STYLE_GUIDE.md)，核心要点：

1. **信达雅、自然简体中文**：准确传达原意，符合角色语气（例如灵梦直率、魔理沙活泼、紫优雅揶揄、琪露诺稚气、妖梦认真、幽幽子慵懒）；去除翻译腔与日式表达残留，不随意增删原意。
2. **受保护专有名词保持原文**：曲名/原曲名、作曲/编曲/作词/歌手、谱面作者、绘制者、玩家输入名等不得翻译；不要修改现有保护词对应条目。专有名词如「秘封俱乐部」按规范保留。
3. **当前核心术语**（详见风格指南术语表）：

   | 日文/概念 | 统一译名 |
   | --- | --- |
   | ヒロイン / 女主角相关 | 少女（不要用「女主角」） |
   | クラブ（社团/公会含义） | 同好圈（不要用「俱乐部」；专名「秘封倶楽部」除外） |
   | サークル | 社团 |
   | スポット | 地标（不要用「景点」） |
   | ハコニワ | 幻想箱庭（通用文本中不要只写「箱庭」） |
   | ミタマ | 御灵 |
   | カグラメドレー | 神乐连奏 |
   | 開花 / 深化 / 昇華 | 开花 / 深化 / 升华 |
   | ゲーム内ガチャ一般表述 | 扭蛋（仅主界面底部按钮贴图文字按作者要求为「梦见签」） |
   | キャラ | 角色 |
   | エピソード | 剧情 |
   | ショップ | 商店 |
   | マイスペース | 个人空间（不要用「我的空间」） |
   | ナカヨシクラウド / ナカヨシPt 等 | 友谊云 / 友谊Pt 等（不要用「好友」；真实玩家好友系统「フレンド」与叙述性「好友」保留） |
   | ユメのしずく | 梦之露水（不要用「梦之水滴」「梦之滴」「梦之露」） |
   | 角色属性ショット / Shot_LB | 射击（相机语境的“镜头”等保持原译） |
   | 補正値 | 加成值（不要用「补正值」「修正值」） |

4. **保留所有格式与占位符**：
   - `{0}`、`{1}`、`{name}`、`{yyyy}` 等花括号占位符必须原样保留（名称与顺序不变）；
   - `%s`、`%d` 等 printf 占位符、`@0`、`?1`、`$event` 等指令行、URL 不得改坏；
   - 非 `<style>` 的 TMP 标签（如 `<size=...>`、`<color=...>`、`<line-height=...>`、`<sprite=...>`）必须与原文保持相同的标签集合/顺序；**自 v5 起译文禁止任何 `<style=pN>` 注音（包括拼音），原文 ruby 应省略不译；强调点可用字面 `·`**；
   - 原文首尾空格/全角空格 `\u3000` 等边缘空白按规范保留；译文不得新增换行（剧情单行条目）；
   - 不要增删命令、选项、数字含义；标点使用简体中文规范（“”、‘’、……、——）；省略号后不要紧跟句号（不要写 `……。`）。剧情脚本、角色语音气泡与地标气泡的段落末尾 `。` 已由运行时/工具（`tools/translation-prod/trim_dialogue_period.py`）统一省略；段内句号、`！？…` 结尾与 `。”` 等闭引号/括号结尾保留。贡献者不要手工改相关条目。
5. **不要手动修改 `term_replacements_zh_Hans.json`**，也不要把全局替换直接批量脚本化到所有条目；全局术语变更只由维护者通过 `tools/translation-prod/replace_terms.py` 按规则处理并保留报告。
6. 历史术语表/旧规则中若与本指南冲突，以当前 v10 payload 与 [docs/TRANSLATION_STYLE_GUIDE.md](docs/TRANSLATION_STYLE_GUIDE.md) 最新章节为准；涉及不确定的专名请先提 Issue 讨论。

### 3. 翻译改动自检与测试

编辑 `payload/translations/zh_Hans.json` 后请保持合法 JSON（UTF-8、无 BOM，建议保留 1 空格缩进与末尾换行），然后至少运行：

```bash
# 术语一致性审计（应保持 error 0；允许人工复核过的 warning）
python3 -I tools/translation-prod/audit_terminology.py \
  --translations payload/translations/zh_Hans.json \
  --out /tmp/term_audit.json

# 翻译相关单元测试（当前 35 项）
python3 -I tests/translation-prod/test_translation_prod.py
```

- 请将 `/tmp/term_audit.json` 的摘要（`errors`、`warnings` 数量及说明）写进 PR 描述；**不要新增 error**，新增 warning 需要给出理由。
- 由于公开仓库缺少原始日文源缓存，完整的“译文 ↔ 原文”标签/占位符/保护词双射校验、KZTP 重打包与字形审计只能在维护者持有 `_local/` 数据的环境中运行（见 [docs/TRANSLATION_WORKFLOW.md](docs/TRANSLATION_WORKFLOW.md)）。维护者合并前会运行完整审计与打包校验，并反馈不兼容之处。
- 如果修改了剧情或角色台词并希望自行测试更多脚本，可运行 `python3 -I tests/story-prod/test_story_prod.py`（当前 16 项）。
- 仅改 JSON 的翻译 PR **不要**重新生成字体、贴图、二进制载荷或 APK；维护者会统一重建并发布。

### 4. PR 描述建议

- 修改的条目数量、涉及术语/角色/章节；
- 修改理由与截图（如有）；
- 自检命令结果；
- 确认未改动 `source_sha256`/`label`/`status`，未加入原始日文大段内容、密钥或游戏资源。

---

## 二、代码与工具贡献

### 1. 环境要求

- **Rust stable**（workspace 位于 `Cargo.toml`，`Cargo.lock` 已锁定依赖）；
- **Python 3**（工具脚本与发布脚本仅依赖标准库；`audit_glyphs.py` 额外需要 `fontTools`，仅维护者本地使用）；
- **C++17 编译器**（运行可移植引擎 host 测试，`c++`/GCC/Clang 均可，测试使用 `-Wall -Wextra -Werror`）；
- 可选：**CMake + Ninja + Android NDK 27.3.13750724**（构建 Android arm64-v8a 原生模块）；
- 可选：**Android SDK build-tools**（提供 `apksigner` 与 JDK 17）用于 Stage3 端到端签名测试；没有 `apksigner` 时相关用例会自动跳过。

### 2. 仓库结构

| 路径 | 说明 |
| --- | --- |
| `crates/patch-core/` | 核心库：APK/ZIP 读写与对齐、AXML 应用名编辑、补丁包（bundle）清单、KZTP 载荷校验、ECDSA P-256 密钥与 v1/v2/v3 签名、补丁/校验流程 |
| `crates/patcher-app/` | 跨平台 Rust CLI（`clap`），中文人类输出 + `--json` 信封 |
| `native/kosuzu_patch/` | Android arm64 C++17 原生模块（无 STL/异常/RTTI）：文本校验、Music_Part 前缀、剧情脚本合并、Android JNI/AssetManager/运行时 hook 与包装器 |
| `payload/` | 版本适配器、翻译数据、术语替换规则、界面贴图占位与字体配置（**不含原始游戏文件**） |
| `tools/` | `adapter-gen`（hook 适配器校验/代码生成/勘界）、`translation-pack`（KZTP 打包）、`translation-prod`（翻译生产/术语替换/标点与气泡整理/字形审计）、`story-prod`（剧情抽取/校验/合并）、`census`（master 文本普查）、`ui-localization`（贴图本地化）、`font-baker`（字体烘焙） |
| `scripts/` | `release/`（发布打包、合规审计、第三方声明）、`dev/`、`stage2/`、`spike/` |
| `tests/` | Rust/Python/C++ 测试与 fixtures（不包含真实游戏数据） |
| `docs/` | 工作流、风格指南、各阶段报告与技术基线 |
| `_local/` | 本地未跟踪工作区：原版 APK、解包/解密素材、源缓存、真实载荷、签名密钥、设备备份——**绝不提交** |

### 3. 本地构建与测试命令

```bash
# 1) Rust workspace 测试（当前 4 项）与 CLI 构建
cargo test --workspace --locked
cargo build --release --locked -p patcher-app
# 产物：target/release/kosuzu-reborn-patch（Windows 为 .exe）

# 2) 可移植引擎 host 测试（需要 C++17 编译器；当前 100 + 113 + 19 项）
bash tests/host/run_host_tests.sh

# 3) Stage3 端到端测试（当前 13 项）与 adapter-gen 测试（当前 7 项）
bash tests/stage3/run_stage3_tests.sh
# 或显式指定二进制与 apksigner：
# KOSUZU_PATCH_BIN="$PWD/target/release/kosuzu-reborn-patch" \
# KOSUZU_APKSIGNER="$HOME/Library/Android/sdk/build-tools/35.0.0/apksigner" \
# python3 -I tests/stage3/test_stage3.py
python3 -I tests/adapter-gen/test_adapter_gen.py

# 4) Python 工具测试
python3 -I tests/translation-prod/test_translation_prod.py   # 40 项
python3 -I tests/story-prod/test_story_prod.py               # 16 项
python3 -I tests/census/test_master_census.py                # 9 项
python3 -I tests/release/test_package_release.py             # 9 项

# 5) 仓库合规审计（公开仓库不得含 APK/密钥/原版资源；0 问题）
python3 -I scripts/release/audit_release.py
```

> 若测试数量因你新增用例而变化，请同步更新 `README.md`/`CONTRIBUTING.md`/相关报告中的计数说明。

### 4. 修改代码时的关键约束

- **不破坏联网功能**：不得修改或绕过 TLS 校验、登录流程、master tar 下载、`CheckSchemaHash`、缓存加密或游戏服务器协议；本项目只从客户端文本渲染/本地贴图层面替换。网络问题先确认是否原版环境同样存在。
- **仅 CLI**：不新增 GUI、桌面窗口或独立 TUI；所有用户功能通过 `kosuzu-reborn-patch` CLI 提供（人类可读中文输出 + `--json` 稳定信封）。
- **语言与依赖**：原生模块保持 C++17、无 STL/异常/RTTI、自包含日志与哈希；Rust workspace 不随意增加依赖（目前依赖 `clap`、`serde`/`serde_json`、`sha2`、`crc32fast`、`p256`/签名相关等，改动需说明理由并同步 `THIRD_PARTY_NOTICES.md`）。
- **文本规则三端同步**：文本合法性规则（标签、占位符、禁止拼音 `<style>`、受保护词等）在 Python（`tools/translation-pack/build_translation_pack.py`、`tools/story-prod/story_result_lib.py`）、Rust（`crates/patch-core/src/kztp.rs`）与 C++（`native/kosuzu_patch/core/text_validator.cpp`）各有一份实现。修改规则必须同步三端并补充各方测试，**不得只改一端绕过校验**。
- **适配器与 hook**：hook 使用精确 RVA + 入口机器码指纹 + 锚点校验，禁止模糊扫描或运行时猜测；新增/调整 hook 需同步：
  - `payload/adapters/dankagu_android_2.1.0_2092_arm64.json`（RVA、prologue、metadata）；
  - `tools/adapter-gen/adapter_gen.py` 的 `KNOWN_HOOKS` 与 `crates/patch-core/src/adapter.rs` 的 hook 白名单（必需 hook 集合保持兼容）；
  - 运行 `python3 -I tools/adapter-gen/adapter_gen.py generate-native --adapter payload/adapters/dankagu_android_2.1.0_2092_arm64.json --out-dir _local/stage2/generated` 重新生成 trampoline/配置，并在 `native/kosuzu_patch/platform/android/patch_runtime.cpp` 实现 handler 与失败回滚；
  - 补充 host fixture 与 Stage3 fixture（`tests/stage3/fixtures.py`）测试；真实设备验证由维护者在获得授权后执行。
- **正向失败/回滚**：任何原生初始化、校验、hook 安装失败都必须回滚并保持原版行为，不允许半初始化导致崩溃；新增日志遵守 `debug.kosuzu_patch.log` 等级且不泄露账号敏感信息。
- **补丁器校验**：`patch` 输出的 `AndroidManifest.xml` 应用名称固定为「东方弹幕神乐 Reborn」（`PATCHED_APP_LABEL` / `set_application_label`），`verify` 应继续强制校验；补丁包新增角色必须是可选或同步更新 `REQUIRED_ROLES` 与测试。
- **不改写历史与范围**：不要修改既有翻译历史规则来“重放”；不要批量重排 `zh_Hans.json` 条目顺序（哈希顺序/稳定格式用于审计）。涉及数据的新增或批量改动优先做成工具 + 测试 + 报告。

### 5. 原生模块构建（需要 Android NDK）

```bash
# 生成 hook trampoline 与配置（输出目录放在 _local/，不提交）
python3 -I tools/adapter-gen/adapter_gen.py generate-native \
  --adapter payload/adapters/dankagu_android_2.1.0_2092_arm64.json \
  --out-dir _local/stage2/generated

# 配置并构建 arm64-v8a / API 23
cmake -S native/kosuzu_patch -B _local/stage2/build_native -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$ANDROID_HOME/ndk/27.3.13750724/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-23 \
  -DKOSUZU_GENERATED_DIR="$PWD/_local/stage2/generated"
cmake --build _local/stage2/build_native -j 8
```

得到的 `libkosuzu_patch.so` 与包装器 `libmain.so` 是本地构建产物，不提交。完整字体/补丁包/APK 重建还需要你合法持有的原版 APK、原版 `common.xab`、解密后的 UI 原始 bundle 与 Noto Sans CJK SC OTF；这些素材不在公开仓库中，维护者按 [docs/TRANSLATION_WORKFLOW.md](docs/TRANSLATION_WORKFLOW.md) 与 [docs/DEV_WORKFLOW.md](docs/DEV_WORKFLOW.md) 在本地执行。

### 6. 发布与合规

- 许可证：项目代码与翻译数据采用 **MIT License**（根目录 `LICENSE`），第三方声明见 `THIRD_PARTY_NOTICES.md`，字体为 OFL-1.1（`licenses/OFL-NotoSansCJKsc.txt`）。新增第三方代码/字体/素材必须兼容 MIT 并更新声明；不得引入版权不明的游戏素材。
- 发布包**禁止包含** APK、原版字体、密钥、账号凭据、解密资源或 `_local/` 内容；`scripts/release/package_release.py` 生成的归档与 `PAYLOAD_MANIFEST.json`（`apk_included: false`）必须附带 `LICENSE`、`README-INSTALL.md`、`THIRD_PARTY_NOTICES.md` 与 OFL 文件。
- 发布前运行：
  ```bash
  python3 -I scripts/release/generate_notices.py
  python3 -I tests/release/test_package_release.py
  python3 -I scripts/release/audit_release.py
  ```
  CI（`.github/workflows/cli-cross-platform.yml`）会在 Linux / macOS / Windows 三端构建并运行测试。
- 未经维护者要求不要在 PR 中修改发布版本号、生成新的 GitHub Release 或上传任何二进制/游戏相关文件。

### 7. 提交与 PR

- 提交信息遵循 Conventional Commits（如 `fix(translations): ...`、`feat(stage5): ...`、`docs: ...`、`test: ...`）。
- 一个 PR 聚焦一件事：翻译改动与代码改动尽量分开；每个 PR 说明测试结果与未覆盖项。
- 外部贡献者请使用 fork + 特性分支提交 PR；维护者在本地仓库按项目约定直接管理 `main`，不使用 `git worktree`。
- 请勿在 PR 描述、代码注释、测试 fixtures 或文档中写入个人绝对路径、真机序列号、账号 UID/token、签名私钥或其他敏感信息。

---

## 三、Issue 反馈模板要点

- **翻译问题**：截图、界面/章节/角色位置、当前中文（或日文原文的简短片段）、建议译文、是否涉及专名/术语。
- **缺字/排版/截断**：截图、设备分辨率/系统版本（可选）、发生场景；说明是否为剧情、气泡、商店/任务等。
- **联网/崩溃问题**：先说明官方原版是否正常、Android 版本/机型、复现步骤、`kosuzu-reborn-patch export-logs` 导出的脱敏日志（请自行检查并移除账号/UID 等敏感信息后上传）；**不要贴签名密钥或完整 APK**。
- **安全/合规问题**：请勿公开粘贴私钥或账号；如涉及游戏文件版权，请直接提醒维护者移除相关内容。

再次感谢你的贡献！
