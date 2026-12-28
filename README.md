# KosuzuRebornPatch

《弹幕神乐 Reborn》（ダンカグ Reborn）Android 版简体中文本地化补丁工具与翻译数据。

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Platform: Windows | macOS | Linux](https://img.shields.io/badge/patcher-Windows%20%7C%20macOS%20%7C%20Linux-blue.svg)](#三使用教程)
[![Game platform: Android](https://img.shields.io/badge/game-Android%20only-3ddc84.svg)](#一项目简介)

> **当前仅支持 Android 平台。** 本项目的补丁器可在 Windows、macOS、Linux 电脑上运行，但被补丁的游戏只有 Android（arm64-v8a）版本；暂不支持 iOS 或其他平台。

## 目录

- [一、项目简介](#一项目简介)
- [二、技术实现方案](#二技术实现方案)
- [三、使用教程](#三使用教程)
- [四、版权与许可](#四版权与许可)
- [参与贡献](#参与贡献)
- [文档索引](#文档索引)

---

## 一、项目简介

**KosuzuRebornPatch** 是一个面向 Android 游戏《弹幕神乐 Reborn》（包名 `com.dena.a12026801`，版本 2.1.0 / versionCode 2092，arm64-v8a）的**离线简体中文本地化方案**：

- 它由两部分组成：运行在电脑上的**离线补丁器 CLI**（`kosuzu-reborn-patch`），以及单独的**补丁载荷包**（版本适配器、原生补丁模块、翻译数据、中文字体、界面贴图）。
- 补丁器读取你自己合法持有的**原版 APK**，在本地重新打包并签名，输出简体中文版 APK；**不会修改联网协议、账号登录、master 数据包或完整性校验逻辑**，因此不会破坏游戏联网功能。
- 本项目**只提供补丁器与补丁载荷，不提供、也不再分发任何游戏文件**（见[版权与许可](#四版权与许可)）。

### 已完成的本地化内容

- **全部可定位的游戏字符串**：共 **90,660 条**翻译条目，包括界面与系统提示、公告与活动文本、角色与剧情相关文本、物品/商店/任务/关卡说明、角色语音气泡，以及**全部剧情脚本**（143 个批次、56,677 行台词与选项）的逐行翻译、风格润色与中文标点规范化。
  - 其中 **72,524** 条为按原文哈希索引的显示文本，**18,136** 条为带占位符的模板文本（`{0}`、`{name}` 等），运行时会还原占位符。
  - **1,040** 个受保护专有名词（曲名、原曲名、作曲/作词/演唱/谱面/绘制者等）按作者要求保持原文。
  - 已统一核心术语（如「少女」「同好圈」「地标」「幻想箱庭」「梦见签」「御灵」等），清理了注音 ruby、直角引号、`……。` 与中文标点后的多余空格；角色气泡与多行剧情块会按句子自然重排。
- **部分预烘焙贴图文字**：使用与原文一致的颜色、字号与位置，重绘了 17 个界面图标按钮的烘焙文字（主界面底部 6 个圆形入口、主界面顶部 3 个标签、箱庭编辑栏 7 个标签），并为 4 张剧情入口横幅新增一行中文标题；其中扭蛋入口按作者要求译为「梦见签」。
- **中文字体**：内置 Noto Sans CJK SC 动态字体图集，运行时按需生成字形，覆盖全部译文用字。
- **应用名称**：patched APK 的桌面应用名显示为「东方弹幕神乐 Reborn」，包名与版本号保持不变。

### 已知不足与边界

- **翻译仍有不足之处**：机器辅助初译加人工规则与风格整理，难免存在不够自然、语气不完全贴合角色、个别术语不统一或错译漏译的情况；**欢迎通过 Issue 或 Pull Request 指正与完善**（见[参与贡献](#参与贡献)）。
- 本项目**目前只支持 Android 平台**，且仅适配《弹幕神乐 Reborn》2.1.0（2092）arm64-v8a 原版 APK；其他版本需要重新适配。
- 仍有部分图片烘焙文字、服务器动态公告、WebView 页面（如用户协议）与游戏内图片素材未本地化；仅实现了上面列出的图标与横幅贴图。
- patched APK 必须使用本项目补丁器生成的签名密钥；更换密钥会导致无法覆盖安装。请按教程备份密钥并在升级时使用同一密钥。
- 详见 [docs/DEVELOPMENT_PLAN.md](docs/DEVELOPMENT_PLAN.md) 与 [docs/STAGE6_REPORT.md](docs/STAGE6_REPORT.md) 中记录的已知限制。

---

## 二、技术实现方案

整体思路是：**不修改游戏服务器交互与校验逻辑，只在客户端侧拦截文本渲染入口，把日文字符串替换为简体中文**。所有处理在离线电脑上完成。

### 1. 离线补丁器（Rust CLI）

- 单仓库 Rust workspace：`crates/patch-core`（APK 解析与重打包、AXML 编辑、KZTP 翻译载荷打包与校验、ECDSA P-256 签名、密钥管理、补丁包清单校验）+ `crates/patcher-app`（跨平台 CLI，中文人类可读输出与 `--json` 机器输出）。
- **补丁流程**：校验原版 APK（包名、versionCode、签名、原生库 build-id 等）→ 校验补丁包清单与哈希 → 替换 `lib/arm64-v8a/libmain.so` 为加载包装器并把原库改名 `liborig.so` → 注入 `libkosuzu_patch.so`、中文字体 `assets/font/common.xab`、翻译载荷、界面贴图 bundle（`c_ui`、`hako`、`m_ep`）→ 修改 `AndroidManifest.xml` 应用名 → 对齐 ZIP 条目（16 KB 页对齐）→ 使用本机 ECDSA P-256 密钥生成 v1 JAR 签名与 APK Signing Block v2/v3 签名。
- **补丁包**：`kosuzu.bundle.v1` 清单锁定各组件哈希；包含版本适配器（hook 地址与机器码指纹）、原生模块、包装器、KZTP 翻译载荷、字体与 UI 贴图 bundle。`bundle verify` 可离线校验完整性。
- **CLI 功能**：`inspect`（检查原版 APK）、`doctor`（环境与密钥诊断）、`patch`（生成 patched APK）、`verify`（校验 patched APK）、`bundle create/verify`、`key show/generate/export/import/rotate`、`export-logs`。
- **可重复**：同一原版 APK、同一补丁包与同一密钥在 Linux/macOS 上产生确定输出；Windows 可执行文件本身不保证逐字节可复现。

### 2. 运行时原生补丁（C++17，arm64-v8a）

- `libmain.so` 被替换为极薄的包装器：先转发原版 `JNI_OnLoad`，再加载 `libkosuzu_patch.so` 并调用初始化入口。
- 原生模块**不依赖 STL/异常/RTTI**，启动时校验自身 `libil2cpp.so`/`libunity.so` build-id、锚点符号地址、hook 函数入口机器码与 KZTP 载荷 CRC；任何校验失败即回滚，不改变游戏行为。
- 当前共 **6 个 hook**（版本适配器按精确地址 + 入口指纹定位，不使用模糊特征扫描）：
  1. `TMP_Text.PopulateTextBackingArray` 的 `string`、`StringBuilder`、`char[]` 三个重载：拦截 TextMeshPro 文本设置，按原文哈希查表替换为译文（显示层）。
  2. `MessageMapAccessor.GetMessageByLabel`：按标签获取消息时返回绑定后的模板译文，并还原运行时占位符（模板层）。
  3. `GameEventScriptCommandList.SetCommandList`：读取已下载解密的剧情脚本，逐行替换 `TALK`/`TALK_SD`/`SET_TALK_POPUP` 等命令中的文本，并按中文标点规则合并被日文排版拆开的多行块。
  4. `AssetBundleProvider.IsEmbeddedBundle`：对本地化过的 `layout/c_ui/img.xab`、`layout/hako/img.xab`、`layout/m_ep/img.xab` 返回“内嵌存在”，使 `AssetBundle.LoadFromFileAsync` 直接加载 APK 内替换后的 UnityFS 资源包，覆盖线上下载的原始贴图（不改动游戏缓存与服务器数据）。
- 文本安全：翻译数据只替换文本；validator 强制校验占位符、TMP 标签、受保护专有名词与换行边界；含拼音的 `<style=pN>` 注音在译文与模板中被禁止。
- 本地日志通过 `debug.kosuzu_patch.log` 属性控制（0 关闭，默认 3），不记录账号敏感信息。

### 3. 翻译数据与字体管线（Python 工具）

- 翻译条目保存在 [payload/translations/zh_Hans.json](payload/translations/zh_Hans.json)，构建为紧凑二进制 **KZTP v1** 载荷后随补丁包分发；原始日文文本、master 解包与缓存**不入库**，仅保存在维护者本地 `_local/`。
- 离线字体管线把 Noto Sans CJK SC 嵌入 `common.xab` 为动态 TMP 字体（4096×4096 可读 Alpha8 图集，初始图集清零），避免缺字与动态字形缺失。
- 贴图本地化管线解析 Unity `SpriteAtlas` 图集，用与原文一致的字重、颜色、描边与锚点位置渲染中文并只重写受影响的 ETC2 纹理块，其余字节保持不变；输出资源报告供审计。
- 翻译流程包含：全量文本普查 → 分批翻译 → 占位符/标签/术语/保护词校验 → 剧情风格润色 → 标点规范化 → 字形覆盖审计 → 术语一致性审计 → 打包校验。

### 4. 测试与发布

- 测试覆盖：Rust 核心（载荷校验、签名、AXML）、原生 C++ 核心（文本校验、Music_Part 前缀、剧情块合并）、Python 工具链（翻译生产、剧情生产、普查、UI 贴图、发布打包）、Stage3 端到端补丁/验签测试，以及发布合规与术语审计。
- GitHub Actions 在 Linux、macOS（universal）、Windows 构建 CLI 并运行测试，产出三端 CLI 归档与不含 APK 的补丁载荷归档；`SHA256SUMS` 随 Release 发布。
- 详细技术记录见 [docs/TECHNICAL_BASELINE.md](docs/TECHNICAL_BASELINE.md)、[docs/STAGE4_PRODUCTION_REPORT.md](docs/STAGE4_PRODUCTION_REPORT.md)、[docs/STAGE5_REPORT.md](docs/STAGE5_REPORT.md)、[docs/STAGE6_REPORT.md](docs/STAGE6_REPORT.md)。

---

## 三、使用教程

> **重要提醒**
>
> - **本项目不会二次分发任何游戏文件**（原版 APK、patched APK、字体或解包资源）。请自行从官方渠道获取并合法持有《弹幕神乐 Reborn》2.1.0（2092）arm64-v8a 原版 APK。
> - **从原版切换到汉化包必须先卸载原版**：官方原版与汉化包签名不同，无法直接覆盖安装。**卸载前请务必先在游戏内创建并记录引继 ID（继承 ID）**，并确认账号绑定状态；卸载会清除本地数据，未创建引继 ID 可能导致账号与进度无法找回。
> - **旧版补丁升级到新版补丁无须卸载游戏**：只要继续使用同一份签名密钥，直接 `adb install -r` 覆盖安装即可保留数据。
> - 请勿分享打好的 patched APK；如需帮助他人，请让对方下载本项目的补丁器与载荷自行处理。
> - 以下命令以 macOS/Linux 为主，Windows 仅路径与可执行文件名略有差异。

### 0. 准备条件

- 一台 Windows / macOS / Linux 电脑；
- 从 [GitHub Releases](https://github.com/sorahane0227/KosuzuRebornPatch/releases) 下载对应平台的 CLI 归档与 `patch-bundle-<版本>.zip`、`SHA256SUMS`：
  - Windows x64：`KosuzuRebornPatch-<版本>-windows-x64.zip`
  - macOS（Apple Silicon 与 Intel 通用）：`KosuzuRebornPatch-<版本>-macos-universal.zip`
  - Linux x64：`KosuzuRebornPatch-<版本>-linux-x64.tar.gz`
  - 补丁载荷：`patch-bundle-<版本>.zip`
- 自行合法持有的原版 APK（示例中记为 `原版.apk`，文件名不限）；
- 可选：Android SDK Platform Tools（`adb`），用于把 patched APK 安装到手机或模拟器。

### 1. 下载并校验文件

先对照 Release 页面提供的 `SHA256SUMS` 校验完整性。

**macOS：**

```bash
shasum -a 256 KosuzuRebornPatch-<版本>-macos-universal.zip patch-bundle-<版本>.zip
# 输出应与 SHA256SUMS 中对应行一致
```

**Linux：**

```bash
sha256sum KosuzuRebornPatch-<版本>-linux-x64.tar.gz patch-bundle-<版本>.zip
```

**Windows（PowerShell）：**

```powershell
Get-FileHash .\KosuzuRebornPatch-<版本>-windows-x64.zip -Algorithm SHA256
Get-FileHash .\patch-bundle-<版本>.zip -Algorithm SHA256
# 与 SHA256SUMS 中对应值逐字比较（忽略大小写）
```

### 2. 解压 CLI 与补丁载荷

**macOS / Linux：**

```bash
unzip KosuzuRebornPatch-<版本>-macos-universal.zip    # Linux 用 tar -xzf KosuzuRebornPatch-<版本>-linux-x64.tar.gz
unzip patch-bundle-<版本>.zip
```

**Windows：** 右键“全部解压缩”，分别解压两个 zip（也可用 `Expand-Archive`）。

解压后应得到含以下文件/目录（名称以实际版本为准）：

```text
KosuzuRebornPatch-<版本>-<平台>/
  kosuzu-reborn-patch（Windows 为 kosuzu-reborn-patch.exe）
  README-INSTALL.md
  LICENSE
  THIRD_PARTY_NOTICES.md
  licenses/OFL-NotoSansCJKsc.txt

patch-bundle-<版本>/
  manifest.json
  adapters/ modules/ payload/ font/ ui/ ...
```

> 历史说明：已发布的 **v0.11.0** 归档形成于许可证确定之前，暂不含 `LICENSE`；源码仓库自 2026-12-29 起已包含 MIT `LICENSE`，下一次发布起的归档也会包含该文件。

给 CLI 加上可执行权限（macOS/Linux）：

```bash
cd KosuzuRebornPatch-<版本>-<平台>
chmod +x ./kosuzu-reborn-patch
```

macOS 若提示“无法验证开发者/已损坏”，可移除隔离属性后重试：

```bash
xattr -d com.apple.quarantine ./kosuzu-reborn-patch
```

Windows 如出现 SmartScreen 提示，确认文件来自本项目 Release 并校验哈希后选择“更多信息 → 仍要运行”。

### 3. 校验补丁载荷与兼容性

```bash
# 校验补丁包清单、组件哈希与翻译载荷
./kosuzu-reborn-patch bundle verify ../patch-bundle-<版本>

# 检查原版 APK 是否兼容（包名、版本、架构等）
./kosuzu-reborn-patch inspect ../原版.apk \
  --adapter ../patch-bundle-<版本>/adapters/dankagu-android-2.1.0-2092-arm64.json
```

预期输出包含 `valid=true` / 校验通过，以及原版 APK 版本为 `2.1.0 (2092)`、`arm64-v8a`。若不匹配，请停止并确认原版 APK 来源。

### 4. 生成 patched APK 并备份签名密钥

```bash
# 首次运行会自动生成一把本机签名密钥并签名输出
./kosuzu-reborn-patch patch ../原版.apk \
  --bundle ../patch-bundle-<版本> \
  --output ../patched.apk
```

默认密钥存放位置：

- macOS：`~/Library/Application Support/KosuzuRebornPatch/keystore.json`
- Linux：`~/.config/kosuzu-reborn-patch/keystore.json`（或 `$XDG_CONFIG_HOME/kosuzu-reborn-patch/keystore.json`）
- Windows：`%APPDATA%\KosuzuRebornPatch\keystore.json`

**生成后请立即备份密钥**（备份文件含私钥，请离线妥善保管，不要上传或发给他人）：

```bash
./kosuzu-reborn-patch key export --out ../kosuzu-signing-key.backup.json
./kosuzu-reborn-patch key show        # 记下 key ID / 证书指纹
```

如果之后要换电脑或重装系统，在新环境先导入同一备份，再生成新版本 patched APK：

```bash
./kosuzu-reborn-patch key import --input ../kosuzu-signing-key.backup.json
```

否则新密钥签出的 APK 无法覆盖安装旧版 patched APK。

### 5. 校验 patched APK

```bash
./kosuzu-reborn-patch verify ../patched.apk --bundle ../patch-bundle-<版本>
```

预期输出 `valid=true`、签名方案 v1/v2/v3 全部通过、内嵌补丁组件数与补丁包一致、应用名称为「东方弹幕神乐 Reborn」。也可用 Android SDK 的 `apksigner verify --verbose ../patched.apk` 复核。

### 6. 安装到 Android 设备

开启手机“开发者选项 → USB 调试”，用数据线连接电脑并授权调试，然后：

```bash
adb devices
# 确认只列出你的设备；多设备时后续命令加 -s <序列号>

# 情况 A：设备当前安装的是官方原版 → 必须先卸载（签名不同）
#   ！！卸载前请先在游戏内创建并记录引继 ID，确认账号已绑定！！
adb uninstall com.dena.a12026801
adb install patched.apk

# 情况 B：设备当前安装的是本项目旧版 patched APK，且本次使用同一签名密钥 → 无须卸载
adb install -r patched.apk
```

首次启动 patched 版时，按游戏正常流程登录/引继账号并等待数据检查即可；联网、公告、master 下载与校验均保持原样。

> **再次提醒**：卸载原版会清空应用数据与 Android Keystore 中的 SDK 登录密钥，**务必先创建并记录引继 ID**。从 patched 版回退到官方原版同样需要先卸载，回退前也请确认引继 ID 可用。

### 7. 常见问题排查

- **补丁时报错 `invalid_input` 且提示输出文件已存在**：加 `--force` 覆盖输出，或换一个 `--output` 路径。
- **覆盖安装报签名不一致**：说明本次使用的签名密钥与旧版 patched APK 不同。请导入旧密钥（`key import`）后重新生成；若无旧密钥备份，只能卸载重装（请先确认引继 ID）。
- **从原版直接 `adb install -r patched.apk` 失败**：这是预期行为，原版与汉化包签名不同，请按“情况 A”先创建引继 ID 再卸载原版。
- **游戏联网失败**：请先确认官方原版在同一网络下能否正常登录；本项目不修改网络逻辑。若仅 patched 版异常，请保留日志并用 `export-logs` 导出反馈。
- **如何反馈问题**：见 [参与贡献](#参与贡献)。反馈翻译问题请附界面截图、位置与建议译文，不要附上大量原始文本文件。
- 更完整的安装、卸载、回退、密钥迁移与开发者说明见 [scripts/release/README-INSTALL.md](scripts/release/README-INSTALL.md)。

---

## 四、版权与许可

### 游戏与素材版权

- 《弹幕神乐 Reborn》（ダンカグ Reborn）及其相关游戏内容、角色、文本、图像、音频、字体与商标等知识产权，归**上海アリス幻樂団、Unknown X/AQUASTYLE、DeNA、xeen** 及其他合法权利人所有。
- 本项目是**非官方、爱好者自制的本地化补丁项目**，与上述公司/权利人以及《ダンカグ Reborn》官方项目**没有任何关联、合作、赞助或认可关系**。
- 本项目**不包含、不再分发任何游戏文件**；从原版 APK 提取、修改并重新打包产生的 patched APK 仅供你在合法持有原版的前提下个人使用，请勿传播。因使用本项目产生的任何后果由使用者自行承担，并请遵守所在地法律与游戏用户协议。

### 项目许可

- 本项目自行编写的源代码、脚本、文档与翻译数据采用 **MIT License**，全文见 [LICENSE](LICENSE)。
- 第三方 Rust crates 的许可声明汇总于 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 中文字体使用 **Noto Sans CJK SC**，依 **SIL Open Font License 1.1（OFL-1.1）** 分发，全文见 [licenses/OFL-NotoSansCJKsc.txt](licenses/OFL-NotoSansCJKsc.txt)。OFL 仅适用于该字体，不适用于游戏原作素材。
- 游戏角色名、专有名词与受保护原文仅用于本地化识别与替换，其权利仍归原权利人所有。

---

## 参与贡献

我们欢迎两类贡献：**翻译改进**与**代码/工具改进**。

- 完整的贡献指南（翻译规范、提交流程、测试命令、开发环境）见 [CONTRIBUTING.md](CONTRIBUTING.md)。
- 翻译风格与术语表见 [docs/TRANSLATION_STYLE_GUIDE.md](docs/TRANSLATION_STYLE_GUIDE.md)；翻译生产/校验流程见 [docs/TRANSLATION_WORKFLOW.md](docs/TRANSLATION_WORKFLOW.md)。
- 提 Issue 时请勿粘贴大段原始日文文本、原版 APK、密钥或 `_local/` 下的未公开素材；翻译问题请附**截图 + 出现位置 + 当前中文 + 建议译文**即可。
- 使用本项目或贡献内容即表示你同意遵守 [LICENSE](LICENSE) 及上述版权与再分发边界。

---

## 文档索引

- [docs/DEV_WORKFLOW.md](docs/DEV_WORKFLOW.md)：开发者工作流与本地测试/模拟器注意事项（不涉及真机默认操作）
- [docs/DEVELOPMENT_PLAN.md](docs/DEVELOPMENT_PLAN.md)：开发计划、阶段状态、未完成事项与已知风险
- [docs/TECHNICAL_BASELINE.md](docs/TECHNICAL_BASELINE.md)：游戏客户端版本、APK/原生库指纹、hook 地址与适配器基线
- [docs/TRANSLATION_STYLE_GUIDE.md](docs/TRANSLATION_STYLE_GUIDE.md)：文风、术语表、标点、换行与贴图文本规范
- [docs/TRANSLATION_WORKFLOW.md](docs/TRANSLATION_WORKFLOW.md)：翻译生产、占位符校验、术语审计与打包流程
- [docs/STAGE4_PRODUCTION_REPORT.md](docs/STAGE4_PRODUCTION_REPORT.md)：文本普查、翻译生产、贴图与版本迭代记录
- [docs/STAGE5_REPORT.md](docs/STAGE5_REPORT.md)：跨平台 CLI 发布与三端构建验证
- [docs/STAGE6_REPORT.md](docs/STAGE6_REPORT.md)：安全加固、合规审计、v0.11.0 发布与待完成的设备验收项
- [scripts/release/README-INSTALL.md](scripts/release/README-INSTALL.md)：随发布包附带的用户安装说明
- [CLAUDE.md](CLAUDE.md) / [AGENTS.md](AGENTS.md)：面向代码与翻译贡献者的规则速查（AI 助手与自动化贡献者请先阅读）
