# KosuzuRebornPatch 命令行补丁器使用说明

本工具用于为 Android 游戏《弹幕神乐 Reborn》（包名 `com.dena.a12026801`，版本 2.1.0 / versionCode 2092，arm64-v8a）的**原版 APK**离线生成简体中文版 patched APK。补丁器只做本地重打包与重新签名，不修改联网协议、登录流程、master tar、缓存或完整性校验逻辑；**发布包不包含游戏 APK**。

## 发布包内容

- `kosuzu-reborn-patch`（Windows 为 `kosuzu-reborn-patch.exe`）：单文件 CLI 补丁器
- `README-INSTALL.md`：本说明
- `THIRD_PARTY_NOTICES.md`、`licenses/OFL-NotoSansCJKsc.txt`：第三方与字体声明
- 补丁载荷另见 `patch-bundle-<版本>.zip`（包含版本适配器、原生补丁模块、翻译载荷、本地化字体与界面图标 bundle；不含 APK）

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

4. 校验生成结果：

   ```bash
   kosuzu-reborn-patch verify patched.apk --bundle <补丁包目录>
   ```

   应显示 `valid: true` 与 `v1=true v2=true v3=true`。

5. 安装到 Android 设备：

   ```bash
   adb install -r patched.apk
   ```

   - 后续升级 patched 版本时，请使用**同一签名密钥**生成新的 patched APK 再 `install -r`，以保留应用数据。
   - 从官方原版切换到 patched 版时签名不同，通常需要先卸载原版（可能清除本地数据）；部分账号登录依赖 Android Keystore，卸载后可能需要重新登录或引继账号。请先自行确认账号与备份。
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

## 已知边界

- 仅支持 `com.dena.a12026801` 2.1.0/2092 arm64-v8a 原版 APK；其他版本需要重新生成适配器并验证。
- 文本翻译经运行时 hook 生效；少量未纳入范围的图片烘焙文字、服务器动态公告、WebView 页面可能仍为原文。
- 使用本工具即表示你已合法持有游戏 APK，并自行承担修改、重签与安装风险；请遵守当地法律与游戏服务条款。
