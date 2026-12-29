# KosuzuRebornPatch

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Platform: Windows | macOS | Linux](https://img.shields.io/badge/patcher-Windows%20%7C%20macOS%20%7C%20Linux-blue.svg)](#二使用教程)
[![Game platform: Android](https://img.shields.io/badge/game-Android%20only-3ddc84.svg)](#一项目简介)

> **当前仅支持 Android 平台。** 本项目的补丁器可在 Windows、macOS、Linux 电脑上运行，但被补丁的游戏只有 Android（arm64-v8a）版本；暂不支持 iOS 或其他平台。

## 目录

- [一、项目简介](#一项目简介)
- [二、使用教程](#二使用教程)
- [三、技术实现方案](#三技术实现方案)
- [四、版权与许可](#四版权与许可)
- [参与贡献](#参与贡献)
- [文档索引](#文档索引)

---

## 一、项目简介

这是《弹幕神乐 Reborn》的简体中文本地化补丁，同时提供高刷新率开启作为可选功能。

- 它由两部分组成：**离线补丁器 CLI**（`kosuzu-reborn-patch`），以及单独的**补丁载荷包**（版本适配器、原生补丁模块、翻译数据、中文字体、界面贴图）。
- 补丁器读取**原版 APK**，在本地重新打包并签名，输出简体中文版 APK；**不会修改联网协议、账号登录、master 数据包或完整性校验逻辑**，因此不会破坏游戏联网功能。
- 本项目**只提供补丁器与补丁载荷，不提供、也不再分发任何游戏文件**（见[版权与许可](#四版权与许可)）。

### 已完成的本地化内容

- **全部可定位的游戏字符串**：共 **100,376 条**翻译条目，包括界面与系统提示、公告与活动文本、角色与剧情相关文本、物品/商店/任务/关卡说明、角色语音气泡、地标角色气泡，以及**全部剧情脚本**（143 个批次、56,677 行台词与选项）的逐行翻译、风格润色与中文标点规范化。
  - 其中 **82,240** 条为按原文哈希索引的显示文本，**18,136** 条为带占位符的模板文本（`{0}`、`{name}` 等），运行时会还原占位符。
  - **1,040** 个受保护专有名词（曲名、原曲名、作曲/作词/演唱/谱面/绘制者等）保持原文。
  - 统一核心术语（如「少女」「同好圈」「地标」「幻想箱庭」「梦见签」「御灵」等），清理了注音 ruby、直角引号、`……。` 与中文标点后的多余空格；角色气泡、地标角色气泡与多行剧情块会按句子自然重排。
- **部分预烘焙贴图文字**：使用与原文一致的颜色、字号与位置，重绘了 25 张界面图标贴图的烘焙文字（首页顶部标签、首页底部 6 个圆形入口、箱庭编辑栏 7 个标签、活动页左下 5 个图标、好友云右下“选择角色”圆钮、“外出”圆钮与“神乐连奏”圆钮），并为 4 张剧情入口横幅新增一行中文标题；
- **中文字体**：主界面使用内置 Noto Sans CJK SC 动态字体图集；两套运行时下载的日文 TMP 字体（`matissevpro` / `tsukuminpr6nb`）替换为「极影毁片辉宋」动态字体图集，运行时按需生成字形，覆盖全部译文用字（含假名、符号与异体字）。

### 已知不足与边界

- **翻译仍有不足之处**：机器辅助初译加人工规则与风格整理，难免存在不够自然、语气不完全贴合角色、个别术语不统一或错译漏译的情况；**欢迎通过 Issue 或 Pull Request 指正与完善**（见[参与贡献](#参与贡献)）。
- 本项目**目前只支持 Android 平台**，且仅适配《弹幕神乐 Reborn》2.1.0（2092）arm64-v8a 原版 APK；其他版本需要重新适配。
- 仍有部分图片烘焙文字与游戏内图片素材未本地化；仅实现了上面列出的图标与横幅贴图。
- patched APK 必须使用本项目补丁器生成的签名密钥；更换密钥会导致无法覆盖安装。请按教程备份密钥并在升级时使用同一密钥。
- 详见 [docs/DEVELOPMENT_PLAN.md](docs/DEVELOPMENT_PLAN.md) 与 [docs/STAGE6_REPORT.md](docs/STAGE6_REPORT.md) 中记录的已知限制。

---

## 二、使用教程

> - **应ダンカグ Reborn作者要求，本项目不会二次分发任何游戏文件**
> - **原版 → 汉化包：必须先卸载原版**；卸载前先在游戏内创建并记录引继 ID（继承 ID），确认账号已绑定。卸载会清空本地数据，未记录可能找不回账号与进度。
> - **旧版补丁 → 新版补丁：无须卸载**；使用同一份签名密钥直接覆盖安装即可。

以下示例使用 Windows 10/11 与 PowerShell，版本号以 `0.17.0` 为例；新版本把 `0.17.0` 换成实际版本号。

### 0. 准备文件

1. Windows x64 补丁器：`KosuzuRebornPatch-0.17.0-windows-x64.zip`（从 [GitHub Releases](https://github.com/sorahane0227/KosuzuRebornPatch/releases) 下载）
2. 补丁载荷：`patch-bundle-0.17.0.zip`（同一 Release）
3. 你持有的原版 APK，改名为 `原版.apk`

### 1. 解压

在任意位置创建文件夹，在其中解压下载的两个压缩包和原版 APK

解压后的结构：

```text
C:\KosuzuPatch\
  原版.apk
  KosuzuRebornPatch-0.17.0-windows-x64\
    kosuzu-reborn-patch.exe
    ...
  patch-bundle-0.17.0\
    PAYLOAD_MANIFEST.json
    README-INSTALL.md
    THIRD_PARTY_NOTICES.md
    bundle\
      manifest.json
      adapters\ modules\ payload\ font\ ui\ ...
```

在 PowerShell 执行，进入你创建的文件夹，例如：

```powershell
cd C:\KosuzuPatch
```

若 SmartScreen 拦截：点“更多信息”→“仍要运行”。

> 历史说明：已发布的 v0.11.0 归档形成于许可证确定之前，不含 `LICENSE`；自 v0.13.0 起的归档已包含 MIT `LICENSE`。

### 2. 生成汉化 APK 并备份密钥

```powershell
.\kosuzu-reborn-patch.exe patch ..\原版.apk --bundle ..\patch-bundle-0.17.0\bundle --output ..\patched.apk --feature high-fps
```

`--feature high-fps` 是可选参数，用于启用**高帧率严格模式**：游戏每次调用 `Application.set_targetFrameRate`（菜单 30、加载 30/60、游戏内 60、默认 -1 或任意其他值）都会统一锁定为 **120 fps**，从首次调用起全局生效，不会在选歌、歌曲信息 splash 或进入游戏后才延迟切换刷新率；实际帧率仍受设备屏幕刷新率、温控与系统调度限制。不启用时去掉该参数即可，默认保持原版帧率。该功能不修改时间缩放、音频驱动或节奏判定，不会改变动画与游戏速度。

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

### 3. 校验汉化 APK

```powershell
.\kosuzu-reborn-patch.exe verify ..\patched.apk --bundle ..\patch-bundle-0.17.0\bundle
```

看到 `valid=true` 和应用名「东方弹幕神乐 Reborn」即成功。

### 4. 安装到手机

- **手机当前是官方原版**：先在游戏内创建并记录引继 ID → 卸载 → 安装汉化版

- **手机当前是旧版汉化包，且使用同一密钥**：直接更新即可，不要卸载：

首次启动按游戏正常流程登录/引继，等待数据检查。联网、公告、master 下载与校验保持原样。

> 回退到官方原版同样需要先卸载；操作前确认引继 ID 可用。

### 5. 出问题看这里

- **提示输出文件已存在（`invalid_input`）**：加 `--force`，或换一个 `--output` 路径。
- **覆盖安装提示签名不一致**：本次密钥与旧版不同。用旧密钥备份 `key import` 后重新打补丁；没有备份只能卸载重装（先确认引继 ID）。
- **对官方原版直接 `adb install -r ..\patched.apk` 失败**：预期行为，请按第 5 步“官方原版”处理。
- **游戏联网失败**：先在同一网络用官方原版验证；本项目不改网络逻辑。仅汉化包异常时，运行 `adb logcat -s KosuzuPatch` 和 `.\kosuzu-reborn-patch.exe export-logs --out ..\diagnostics.json --bundle ..\patch-bundle-0.17.0\bundle`，检查后反馈。
- **反馈问题**：附截图、出现位置、当前中文和建议译文；不要贴大段原始文本、APK 或密钥。详见 [CONTRIBUTING.md](CONTRIBUTING.md)。

更多安装、回退与开发者说明见 [scripts/release/README-INSTALL.md](scripts/release/README-INSTALL.md)。

---

## 三、技术实现方案

**思路：** 不改服务器交互与校验逻辑，只在客户端拦截文本渲染入口，把日文替换为简体中文；所有处理在离线电脑上完成。

- **加载方式**：`libmain.so` 替换为薄包装器，先转发原版 `JNI_OnLoad`，再加载 `libkosuzu_patch.so`。
- **启动校验**：原生模块不依赖 STL/异常/RTTI；启动时校验 `libil2cpp.so`/`libunity.so` build-id、锚点符号、hook 入口机器码与 KZTP 载荷 CRC，任一项失败即回滚，不改变游戏行为。
- **6 个默认运行时 hook + 1 个可选高帧率 hook**：版本适配器按精确地址与入口指纹定位——
  1. `TMP_Text.PopulateTextBackingArray` 三个重载：按原文哈希替换界面与内容文本（显示层）。
  2. `MessageMapAccessor.GetMessageByLabel`：返回模板译文并还原运行时占位符（模板层）。
  3. `GameEventScriptCommandList.SetCommandList`：替换已解密剧情脚本中的文本，并合并被日文排版拆开的多行块。
  4. `AssetBundleProvider.IsEmbeddedBundle`：让五处本地化贴图 `layout/c_ui/img.xab`、`layout/hako/img.xab`、`layout/m_ep/img.xab`、`layout/m_event/img.xab`、`layout/m_cloud/img.xab` 直接从 APK 加载，不改游戏缓存与服务器数据。
  5. `UnityEngine.Application.set_targetFrameRate`（可选，默认不安装）：仅当 `patch` 命令追加 `--feature high-fps` 时安装，严格模式把任何帧率请求统一锁定为 120 fps（全局生效，避免进入游戏后延迟切换）；不改时间缩放、音频驱动或判定逻辑，实际帧率仍取决于设备显示刷新率、温控与系统策略。
- **安全与日志**：译文校验占位符、TMP 标签、受保护专有名词与换行边界，并禁止拼音 `<style=pN>` 注音；本地日志由 `debug.kosuzu_patch.log` 控制（0 关闭，默认 3），不记录账号敏感信息。

---

## 四、版权与许可

### 游戏与素材版权

- ダンカグ及其相关游戏内容、角色、文本、图像、音频、字体与商标等知识产权，归**上海アリス幻樂団、Unknown X/AQUASTYLE、DeNA、xeen** 及其他合法权利人所有。
- 本项目是**非官方、爱好者自制的本地化补丁项目**，与上述公司/权利人以及第三方项目《ダンカグ Reborn》**没有任何关联**。

### 项目许可

- 本项目自行编写的源代码、脚本、文档与翻译数据采用 **MIT License**，全文见 [LICENSE](LICENSE)。
- 第三方 Rust crates 的许可声明汇总于 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 中文字体使用 **Noto Sans CJK SC** 与 **极影毁片辉宋**，均依 **SIL Open Font License 1.1（OFL-1.1）** 分发，全文见 [licenses/OFL-NotoSansCJKsc.txt](licenses/OFL-NotoSansCJKsc.txt)。OFL 仅适用于上述字体，不适用于游戏原作素材。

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
