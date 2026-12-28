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

这是《弹幕神乐 Reborn》的简体中文本地化补丁

- 它由两部分组成：**离线补丁器 CLI**（`kosuzu-reborn-patch`），以及单独的**补丁载荷包**（版本适配器、原生补丁模块、翻译数据、中文字体、界面贴图）。
- 补丁器读取**原版 APK**，在本地重新打包并签名，输出简体中文版 APK；**不会修改联网协议、账号登录、master 数据包或完整性校验逻辑**，因此不会破坏游戏联网功能。
- 本项目**只提供补丁器与补丁载荷，不提供、也不再分发任何游戏文件**（见[版权与许可](#四版权与许可)）。

### 已完成的本地化内容

- **全部可定位的游戏字符串**：共 **90,660 条**翻译条目，包括界面与系统提示、公告与活动文本、角色与剧情相关文本、物品/商店/任务/关卡说明、角色语音气泡，以及**全部剧情脚本**（143 个批次、56,677 行台词与选项）的逐行翻译、风格润色与中文标点规范化。
  - 其中 **72,524** 条为按原文哈希索引的显示文本，**18,136** 条为带占位符的模板文本（`{0}`、`{name}` 等），运行时会还原占位符。
  - **1,040** 个受保护专有名词（曲名、原曲名、作曲/作词/演唱/谱面/绘制者等）保持原文。
  - 统一核心术语（如「少女」「同好圈」「地标」「幻想箱庭」「梦见签」「御灵」等），清理了注音 ruby、直角引号、`……。` 与中文标点后的多余空格；角色气泡与多行剧情块会按句子自然重排。
- **部分预烘焙贴图文字**：使用与原文一致的颜色、字号与位置，重绘了 17 个界面图标按钮的烘焙文字（主界面底部 6 个圆形入口、主界面顶部 3 个标签、箱庭编辑栏 7 个标签），并为 4 张剧情入口横幅新增一行中文标题；
- **中文字体**：内置 Noto Sans CJK SC 动态字体图集，运行时按需生成字形，覆盖全部译文用字。

### 已知不足与边界

- **翻译仍有不足之处**：机器辅助初译加人工规则与风格整理，难免存在不够自然、语气不完全贴合角色、个别术语不统一或错译漏译的情况；**欢迎通过 Issue 或 Pull Request 指正与完善**（见[参与贡献](#参与贡献)）。
- 本项目**目前只支持 Android 平台**，且仅适配《弹幕神乐 Reborn》2.1.0（2092）arm64-v8a 原版 APK；其他版本需要重新适配。
- 仍有部分图片烘焙文字与游戏内图片素材未本地化；仅实现了上面列出的图标与横幅贴图。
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

**先做这一步：** 打开 PowerShell，创建一个文件夹，把两个压缩包和原版 APK 放进去。全程约 5–10 分钟。

> **开始前记住 3 件事**
>
> - **应ダンカグ Reborn作者要求，本项目不会二次分发任何游戏文件**
> - **原版 → 汉化包：必须先卸载原版**；卸载前先在游戏内创建并记录引继 ID（继承 ID），确认账号已绑定。卸载会清空本地数据，未记录可能找不回账号与进度。
> - **旧版补丁 → 新版补丁：无须卸载**；使用同一份签名密钥直接覆盖安装即可。

以下示例使用 Windows 10/11 与 PowerShell，版本号以 `0.11.0` 为例；新版本把 `0.11.0` 换成实际版本号。

### 0. 准备文件

需要 4 样东西：

1. Windows x64 补丁器：`KosuzuRebornPatch-0.11.0-windows-x64.zip`（从 [GitHub Releases](https://github.com/sorahane0227/KosuzuRebornPatch/releases) 下载）
2. 补丁载荷：`patch-bundle-0.11.0.zip`（同一 Release）
3. 你合法持有的原版 APK，改名为 `原版.apk`
4. 可选：Android SDK Platform Tools 的 `adb`（装到手机时用）

### 1. 解压

在 PowerShell 执行，创建并进入 `C:\KosuzuPatch`：

```powershell
mkdir C:\KosuzuPatch -Force | Out-Null
cd C:\KosuzuPatch
```

把两个 zip 和 `原版.apk` 放进 `C:\KosuzuPatch`，然后解压：

```powershell
Expand-Archive .\KosuzuRebornPatch-0.11.0-windows-x64.zip -DestinationPath .
Expand-Archive .\patch-bundle-0.11.0.zip -DestinationPath .
cd .\KosuzuRebornPatch-0.11.0-windows-x64
```

看到当前目录有 `kosuzu-reborn-patch.exe` 即成功。**后续命令都在这个目录执行。**

若 SmartScreen 拦截：点“更多信息”→“仍要运行”。

解压后的结构：

```text
C:\KosuzuPatch\
  原版.apk
  KosuzuRebornPatch-0.11.0-windows-x64\
    kosuzu-reborn-patch.exe
    README-INSTALL.md
    LICENSE（v0.11.0 归档暂不含；见下方说明）
    THIRD_PARTY_NOTICES.md
    licenses\OFL-NotoSansCJKsc.txt
  patch-bundle-0.11.0\
    PAYLOAD_MANIFEST.json
    README-INSTALL.md
    THIRD_PARTY_NOTICES.md
    bundle\
      manifest.json
      adapters\ modules\ payload\ font\ ui\ ...
```

> 历史说明：已发布的 v0.11.0 归档形成于许可证确定之前，不含 `LICENSE`；源码仓库自 2026-12-29 起已包含 MIT `LICENSE`，下一次发布起的归档也会包含该文件。

### 2. 校验文件（先确认再打补丁）

```powershell
.\kosuzu-reborn-patch.exe bundle verify ..\patch-bundle-0.11.0\bundle
.\kosuzu-reborn-patch.exe inspect ..\原版.apk --adapter ..\patch-bundle-0.11.0\bundle\adapters\dankagu-android-2.1.0-2092-arm64.json
```

看到 `valid=true`，且版本为 `2.1.0 (2092)`、架构为 `arm64-v8a`，再继续。不匹配就停止。

### 3. 生成汉化 APK 并备份密钥

```powershell
.\kosuzu-reborn-patch.exe patch ..\原版.apk --bundle ..\patch-bundle-0.11.0\bundle --output ..\patched.apk
```

首次运行会自动生成密钥，输出为 `C:\KosuzuPatch\patched.apk`。

**马上备份密钥**（备份含私钥，勿上传或发给他人）：

```powershell
.\kosuzu-reborn-patch.exe key export --out ..\kosuzu-signing-key.backup.json
.\kosuzu-reborn-patch.exe key show
```

Windows 默认密钥位置：`%APPDATA%\KosuzuRebornPatch\keystore.json`。

换电脑或重装后，先恢复备份，再生成新版：

```powershell
.\kosuzu-reborn-patch.exe key import --input ..\kosuzu-signing-key.backup.json
```

没有同一把密钥，新版 APK 无法覆盖旧版，只能卸载重装（请先确认引继 ID）。

### 4. 校验汉化 APK

```powershell
.\kosuzu-reborn-patch.exe verify ..\patched.apk --bundle ..\patch-bundle-0.11.0\bundle
```

看到 `valid=true` 和应用名「东方弹幕神乐 Reborn」即成功。

### 5. 安装到手机

手机开启“开发者选项 → USB 调试”，连接电脑并允许调试授权，然后检查连接：

```powershell
adb devices
```

只应看到你的手机；有多台设备时，后续 `adb` 命令加 `-s <序列号>`。

- **手机当前是官方原版**：先在游戏内创建并记录引继 ID → 卸载 → 安装：

  ```powershell
  adb uninstall com.dena.a12026801
  adb install ..\patched.apk
  ```

- **手机当前是旧版汉化包，且使用同一密钥**：直接覆盖，不要卸载：

  ```powershell
  adb install -r ..\patched.apk
  ```

首次启动按游戏正常流程登录/引继，等待数据检查。联网、公告、master 下载与校验保持原样。

> 回退到官方原版同样需要先卸载；操作前确认引继 ID 可用。

### 6. 出问题看这里

- **提示输出文件已存在（`invalid_input`）**：加 `--force`，或换一个 `--output` 路径。
- **覆盖安装提示签名不一致**：本次密钥与旧版不同。用旧密钥备份 `key import` 后重新打补丁；没有备份只能卸载重装（先确认引继 ID）。
- **对官方原版直接 `adb install -r ..\patched.apk` 失败**：预期行为，请按第 5 步“官方原版”处理。
- **游戏联网失败**：先在同一网络用官方原版验证；本项目不改网络逻辑。仅汉化包异常时，运行 `adb logcat -s KosuzuPatch` 和 `.\kosuzu-reborn-patch.exe export-logs --out ..\diagnostics.json --bundle ..\patch-bundle-0.11.0\bundle`，检查后反馈。
- **反馈问题**：附截图、出现位置、当前中文和建议译文；不要贴大段原始文本、APK 或密钥。详见 [CONTRIBUTING.md](CONTRIBUTING.md)。

更多安装、回退与开发者说明见 [scripts/release/README-INSTALL.md](scripts/release/README-INSTALL.md)。

---

## 四、版权与许可

### 游戏与素材版权

- 《弹幕神乐 Reborn》（ダンカグ Reborn）及其相关游戏内容、角色、文本、图像、音频、字体与商标等知识产权，归**上海アリス幻樂団、Unknown X/AQUASTYLE、DeNA、xeen** 及其他合法权利人所有。
- 本项目是**非官方、爱好者自制的本地化补丁项目**，与上述公司/权利人以及《ダンカグ Reborn》项目**没有任何关联、合作、赞助或认可关系**。

### 项目许可

- 本项目自行编写的源代码、脚本、文档与翻译数据采用 **MIT License**，全文见 [LICENSE](LICENSE)。
- 第三方 Rust crates 的许可声明汇总于 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 中文字体使用 **Noto Sans CJK SC**，依 **SIL Open Font License 1.1（OFL-1.1）** 分发，全文见 [licenses/OFL-NotoSansCJKsc.txt](licenses/OFL-NotoSansCJKsc.txt)。OFL 仅适用于该字体，不适用于游戏原作素材。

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
