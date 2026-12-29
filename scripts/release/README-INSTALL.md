# KosuzuRebornPatch 命令行补丁器使用说明

本工具用于为 Android 游戏《弹幕神乐 Reborn》（包名 `com.dena.a12026801`，版本 2.1.0 / versionCode 2092，arm64-v8a）的**原版 APK**离线生成简体中文版 patched APK。补丁器只做本地重打包与重新签名，不修改联网协议、登录流程、master tar、缓存或完整性校验逻辑；**发布包不包含游戏 APK**。

> **平台说明：本项目目前仅支持 Android 平台**（游戏仅提供 arm64-v8a APK；补丁器可在 Windows / macOS / Linux 电脑上运行）。不支持 iOS 或其他游戏版本。

## 应作者要求与再分发边界

- **本项目的开发者和发布者不会二次分发任何游戏文件**（包括原版 APK、patched APK、原版字体、解包资源或解密数据）。请自行从官方渠道合法取得原版 APK，并在自己的电脑上离线打补丁。
- 请勿上传、分享或公开传播 patched APK；如需帮助他人，请只分享本项目的补丁器、补丁载荷与校验和，由对方自行处理其合法持有的原版 APK。
- 本项目与游戏原作公司、发行方及《ダンカグ Reborn》项目无任何关联；游戏及相关素材版权归其权利人所有（详见仓库 `README.md` 的版权说明）。

## 发布包内容

- `kosuzu-reborn-patch`（Windows 为 `kosuzu-reborn-patch.exe`）：单文件 CLI 补丁器
- `README-INSTALL.md`：本说明
- `LICENSE`：本项目 MIT License
- `THIRD_PARTY_NOTICES.md`、`licenses/OFL-NotoSansCJKsc.txt`：第三方与字体声明（含极影毁片辉宋与 Noto Sans CJK SC 的来源、版权与许可说明，OFL 1.1 全文）
- 补丁载荷另见 `patch-bundle-<版本>.zip`（包含版本适配器、原生补丁模块、翻译载荷、本地化字体与界面图标 bundle；不含 APK）

> 历史说明：已发布的 v0.11.0 归档形成于许可证确定之前，不含 `LICENSE`；自 v0.13.0 起的归档均包含 `LICENSE`。

## 使用步骤

以下命令在终端 / PowerShell 中执行。将 `<原版APK>`、`<补丁包目录>` 替换为实际路径。

1. 校验补丁包（可选但推荐）：

   ```bash
   kosuzu-reborn-patch bundle verify <补丁包目录>
   ```

2. 检查原版 APK 与适配器兼容性：

   ```bash
   kosuzu-reborn-patch inspect <原版APK> --adapter <补丁包目录>/adapters/dankagu-android-2.1.0-2092-arm64.json
   ```

   兼容输出应显示包名、版本 2.1.0/2092、arm64-v8a 与 `compatible: true`。

3. 生成 patched APK：

   ```bash
   kosuzu-reborn-patch patch <原版APK> --bundle <补丁包目录> --output patched.apk
   ```

   - 输出文件已存在时必须显式追加 `--force`；输入与输出路径不得相同。
   - 首次运行会在本机默认位置生成 ECDSA P-256 签名密钥（Unix 权限 `0600`）。
   - 输出 patched APK 的桌面应用名称会改写为“东方弹幕神乐 Reborn”；包名 `com.dena.a12026801`、版本 2.1.0 / 2092、权限、组件与联网行为不变。`inspect`/`verify` 会显示 `app_label`，`verify` 也会校验该名称。

### 可选功能：高帧率严格模式（非默认）

默认 `patch` 不启用任何可选功能（不安装高帧率 hook，保持游戏原始帧率设置）。若设备屏幕与系统支持高刷新率，可在 `patch` 命令追加 `--feature high-fps`：

```bash
kosuzu-reborn-patch patch <原版APK> --bundle <补丁包目录> --output patched.apk --feature high-fps
```

- 开启后为**高帧率严格模式**：游戏任何对 `Application.targetFrameRate` 的请求（菜单 30、加载 30/60、游戏内 60、默认 -1 或其他数值）均被强制锁定为 **120 fps**，从首次调用起全局生效，不会在选歌或进入游戏后延迟切换。旧版 30→60 / 60→120 映射已由严格模式取代。
- 不修改时间缩放、音频驱动或节奏判定逻辑；实际能否达到 120 fps 取决于设备的显示刷新率、温控与系统省电策略。
- `patch --feature high-fps` 会在补丁 APK 内嵌 27 字节启用标记 `assets/kosuzu_feature_high_fps`；`verify` 会显示 `可选功能：高帧率严格模式（high-fps，全局 120 fps）`。未追加该参数生成的 APK 不包含此标记，运行时不会安装高帧率 hook。

4. 校验生成结果：

   ```bash
   kosuzu-reborn-patch verify patched.apk --bundle <补丁包目录>
   ```

   应显示 `valid: true` 与 `v1=true v2=true v3=true`。

5. 安装到 Android 设备：

   ```bash
   adb install -r patched.apk
   ```

   - **旧版补丁 → 新版补丁**：使用**同一签名密钥**生成新的 patched APK 后直接执行 `adb install -r patched.apk` 覆盖安装即可，**无须卸载**，应用数据与登录状态会保留。
   - **原版 → 汉化包（首次切换）**：官方原版与 patched 版签名不同，**必须卸载原版后再安装 patched APK**。**卸载前请务必先创建/确认游戏账号的引继 ID 并妥善记录**（同时确认已绑定账号、按需备份本地数据）；卸载会清除应用数据，且部分登录密钥存于 Android Keystore，卸载后可能无法自动恢复登录，需要重新登录或使用引继 ID 引继账号。未创建引继 ID 就卸载可能导致账号与本地进度无法找回。
   - 模拟器调试可用 `adb -s <设备序列号>`；不要误操作其他设备。

## 密钥备份（重要）

- 立即离线备份密钥：

  ```bash
  kosuzu-reborn-patch key export --out /安全路径/kosuzu-key-backup.json
  ```

  也可用 `key show` 查看当前密钥 ID 与路径，用 `key import --input <备份>` 在另一台电脑恢复。
- 备份文件包含私钥，请勿上传、提交到仓库或发给他人；丢失密钥后无法再为已安装的 patched APK 生成可覆盖升级的新包（只能卸载重装并承担数据丢失风险）。
- `key rotate` 会生成新密钥并把旧密钥备份到指定文件；轮换后旧 patched APK 与新密钥生成的 patched APK 不能直接覆盖升级。

## 退出码与错误提示

| 退出码 | 错误码 | 含义 |
| --- | --- | --- |
| 0 | — | 成功 |
| 1 | `io_error` / `internal_error` | 文件读写失败或内部错误 |
| 3 | `unsupported_target` | 不支持的 APK/版本/架构（本工具仅支持上述 2.1.0/2092 arm64-v8a 原版） |
| 4 | `integrity_failure` | 补丁包、签名、哈希或完整性校验失败 |
| 5 | `invalid_input` | 参数、格式或输入文件无效（如输出已存在但未加 `--force`） |
| 6 | `key_error` | 密钥缺失、格式错误、权限/导入导出/轮换失败 |

人类可读模式会在错误后输出中文“提示”。自动化调用可在命令任意位置加全局 `--json`，得到统一信封 `{"ok": ..., "command": ..., "result" | "error": ...}`；JSON 错误包含 `code`、`message`、`exit_code`。

## 平台说明

- **Windows x64**：在 Windows 10/11 上直接运行 `kosuzu-reborn-patch.exe`；若 SmartScreen 提示未知发布者，可核对 `SHA256SUMS` 后选择“更多信息 → 仍要运行”。暂未做 Authenticode 代码签名。
- **macOS universal**：同时支持 Apple Silicon 与 Intel。首次运行若被 Gatekeeper 拦截，可执行 `xattr -d com.apple.quarantine ./kosuzu-reborn-patch`，或核对校验和后右键打开。暂未做 Apple 公证。
- **Linux x64**：`chmod +x kosuzu-reborn-patch` 后运行；发布二进制面向 x86_64 Linux（musl 静态构建），不依赖系统 OpenSSL。
- 三端使用同一 CLI 参数、同一补丁载荷与同一原版 APK 时，生成的 patched APK 应具有一致的 SHA-256（签名算法为确定性 ECDSA RFC 6979）。

## 诊断

```bash
kosuzu-reborn-patch export-logs --out diagnostics.json --input <原版APK> --bundle <补丁包目录>
```

诊断 JSON 不包含私钥；仍请自行检查后再分享。设备侧原生日志可通过 `adb logcat -s KosuzuPatch` 获取（调试属性 `debug.kosuzu_patch.log`，默认 3）。

## 安装、升级与回退

- **旧版补丁 → 新版补丁（覆盖升级）**：使用同一份本机签名密钥（可用 `key show` 查看 key ID）生成新的 patched APK，然后执行 `adb install -r patched.apk`。**无须卸载**（卸载会丢失数据）；本补丁器对同一游戏版本输出的 versionCode 均为 2092，Android 允许同 versionCode 覆盖安装；请勿在覆盖安装前卸载，否则会删除应用数据与 Android Keystore 中的 SDK 登录密钥。
- **原版 → 汉化包（首次切换，必须卸载原版）**：官方原版与 patched 版签名不同，不能直接覆盖安装，**必须先卸载原版，再安装 patched APK**。**卸载前请先在游戏内创建并记录引继 ID**（`引继 ID` / 继承 ID；请同时确认账号绑定状态并按需备份本地数据）。卸载原版会清空 `/data/data/<包名>`、外部数据目录及与 UID 绑定的 Keystore 别名；若未提前创建引继 ID，卸载后可能无法找回原账号与本地进度，只能重新游客注册或引继已记录的账号。
- **patched → 原版（回退）**：同样因为签名不同，需先卸载 patched 版再安装原版 APK，会清空本地数据并可能要求重新登录；原版 APK 需由你自行合法持有。回退前同样请先确认已记录引继 ID；回退后请重新验证登录、公告与下载。
- **备份提醒**：本工具不备份账号或应用数据。普通用户请务必在卸载前完成官方账号绑定并创建/记录引继 ID；模拟器/调试设备可自行在稳定界面备份数据与 Keystore。

## 常见问题（FAQ）

- **为什么桌面应用名称变成了“东方弹幕神乐 Reborn”？** 这是 `patch` 对 `AndroidManifest.xml` 的应用显示名改写；包名 `com.dena.a12026801`、versionCode/versionName、权限、组件、签名校验对象及联网逻辑均未改变。`inspect` / `verify` 会显示 `app_label`，`verify` 会检查该名称。
- **安装报 `INSTALL_FAILED_UPDATE_INCOMPATIBLE` 或签名不一致？** 已安装的 APK 与当前 patched APK 不是同一签名密钥。确认是否用了另一把密钥（`key show`）；若无备份的旧密钥，只能卸载重装（会清数据）。不要用 `adb install -r` 强行覆盖。
- **安装报版本降级（`INSTALL_FAILED_VERSION_DOWNGRADE`）？** 当前工具只针对 versionCode 2092；若设备已有更高版本，需先确认是否匹配本工具支持的原版 APK。
- **补丁器提示“不支持的目标”或完整性失败？** 请核对原版 APK 的 SHA-256 是否为受支持的 2.1.0/2092 arm64-v8a 版本；不要修改补丁包内任何文件。校验失败时工具会拒绝输出，不会生成半成品。
- **如何使用私有输出目录 / 防止覆盖？** 用 `--output` 指定输出路径；已存在时须显式加 `--force`，输入与输出不能是同一文件。
- **游戏无法联网或登录失败？** 本工具不修改联网协议、TLS 校验、登录鉴权、master tar、缓存或 `CheckSchemaHash`。请先确认原版/网络环境正常（网络可达、系统时间/证书正确、无代理或 VPN 干扰），再查看 `adb logcat -s KosuzuPatch` 与 `export-logs` 输出定位；不要通过关闭 TLS 校验排查。
- **补丁器生成的 APK 可以分享吗？** 不可以。**应作者要求，本项目不会二次分发任何游戏文件**；请只分发补丁器、补丁载荷与校验和，由每位用户对自行合法持有的原版 APK 在本地打补丁。分发 patched APK 可能违反游戏条款。
- **为什么补丁包不含原版 APK/字体？** 为遵守版权与再分发边界，载荷只包含自写代码、译文、OFL 字体及修改后的界面图标 bundle；原版 APK 与原版字体不入库、不随发布包分发。

## 故障排查

1. 先运行 `kosuzu-reborn-patch inspect <原版APK> --adapter <补丁包目录>/adapters/dankagu-android-2.1.0-2092-arm64.json` 与 `kosuzu-reborn-patch doctor --bundle <补丁包目录>` 确认输入、载荷和权限。
2. 核对 `SHA256SUMS`（发布目录）与 `bundle verify` 输出；下载损坏或解压不全时重新下载完整归档。
3. 查看退出码与中文“提示”：退出码 3 通常是原版版本/架构不匹配；4 是补丁包/签名/完整性校验失败；5 是参数或输出覆盖问题；6 是密钥问题。
4. 设备侧运行时日志：`adb -s <设备序列号> logcat -s KosuzuPatch`（不指定 `-s` 时勿误连其他设备）；可调 `adb shell setprop debug.kosuzu_patch.log 3` 获取默认级日志，排障结束可设回 0。
5. 提交问题时附上 `export-logs --json` 输出（不含私钥）与设备型号/Android 版本；仍请自行检查是否含敏感信息。

## 代码签名与发布说明

- **patched APK 签名**：CLI 在本机生成/保存 ECDSA P-256 密钥，对所有注入后的 APK 做 v1（JAR）/v2/v3 签名；同一密钥与同一输入生成结果确定。密钥文件权限在 Unix 为 `0600`，请离线备份并勿提交或上传；丢失密钥后无法为已安装 patched APK 生成可覆盖升级的新包。
- **发布归档本身**：当前发布的三端 CLI 二进制与载荷归档未做 Windows Authenticode 或 Apple 公证/开发者签名；请以随附 `SHA256SUMS` 校验完整性，SmartScreen/Gatekeeper 提示处理见“平台说明”。
- **许可**：本项目源代码（含 CLI、原生模块、脚本与翻译数据）采用 MIT License，全文见归档内 `LICENSE`；中文字体为 Noto Sans CJK SC 与极影毁片辉宋（均为 OFL 1.1），第三方组件声明见 `THIRD_PARTY_NOTICES.md` 与 `licenses/OFL-NotoSansCJKsc.txt`。游戏原作及相关素材不适用本项目许可证，版权归各自权利人所有。

## 开发者构建（摘要）

- 源码与完整文档见项目仓库；构建 CLI：安装稳定版 Rust 工具链后执行 `cargo build --release --workspace --locked`（产物 `target/release/kosuzu-reborn-patch`）。
- 运行测试：`cargo test --workspace --locked`；`python3 -I tests/release/test_package_release.py`、`python3 -I tests/stage3/test_stage3.py`（需要 `KOSUZU_PATCH_BIN` 与可选 `KOSUZU_APKSIGNER`）等。
- 打补丁载荷（原生模块/字体/界面 bundle）需 Android NDK 与仓库工具链构建，详情见开发计划与各 Stage 报告；发布打包使用 `scripts/release/package_release.py`，合规检查使用 `scripts/release/audit_release.py`。

## 已知边界

- **本项目目前仅支持 Android 平台**，且仅支持 `com.dena.a12026801` 2.1.0/2092 arm64-v8a 原版 APK；其他版本或其他平台需要另行适配。
- 文本翻译经运行时 hook 生效；少量未纳入范围的图片烘焙文字、服务器动态公告、WebView 页面可能仍为原文。
- 使用本工具即表示你已合法持有游戏 APK，并自行承担修改、重签与安装风险；请遵守当地法律与游戏服务条款。
