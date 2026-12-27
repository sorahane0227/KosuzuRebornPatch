# 模拟器开发调试：保留游戏数据

本文记录开发期在这台 Android 模拟器上反复重装补丁 APK 时，如何保留访客账号、联网下载的 master 数据与本地设置，避免每次重新走注册、同意条款和 185 MB 下载。仅用于**开发/测试**，不是正式补丁器的用户数据迁移功能；正式发行版仍按 `DEVELOPMENT_PLAN.md` 的安装/回退语义处理。

## 环境前提

- AVD：`kosuzu_api34`（Pixel 6，Android 14 arm64-v8a，Google APIs userdebug），支持 `adb root`。
- 模拟器串口：`emulator-5554`。**机器上还连着物理手机，所有 adb 命令必须带 `ANDROID_SERIAL=emulator-5554`（脚本已默认设置）；绝不要裸用 `adb`。**
- 开发测试期间关闭宿主机 VPN/代理：游戏服务面向中国大陆网络，VPN 开着时模拟器会 DNS 超时或 TLS 失败；需要向 GitHub 推送时再由用户开启 VPN。
- 游戏服务端地址、账号与抓取到的数据均属于用户个人数据。`_local/dev_backups/` 下的备份（tar、`.keystore.sqlite`、`.uid`）在 `.gitignore` 中，**禁止提交、上传或发给他人**。

## 三种方式与适用场景

| 场景 | 方式 | 说明 |
|---|---|---|
| 只是切回之前的完整运行现场 | AVD 快照 `snapshot-save` / `adb emu avd snapshot load` | 最快，包含内存/RAM、UID、账号数据、下载数据、Keystore。仅同一 AVD/同一宿主机模拟器进程配置可用。 |
| 签名变化/需要 `adb uninstall` 后安装新 APK | `game_data.sh backup <name>` → uninstall → install → `game_data.sh restore <name>` | 完整保留账号、下载数据与 Android Keystore 密钥；已验证跨 UID（如 10195 → 10196）恢复。 |
| APK 签名不变（正式开发后的常规迭代） | 直接 `adb install -r <apk>` | 同签名覆盖安装不改变 UID、不清数据、不需要 restore。当前 spike 的 `build_spike_apk.py` 固定使用 `_local/stage1/debug.keystore`，同一 debug 密钥构建的包可直接覆盖。 |

## Keystore 关键发现（为什么只复制数据目录会失败）

最初只 tar 了 `/data/data/com.dena.a12026801` 和 `/data/media/0/Android/data/com.dena.a12026801`。卸载重装后，旧 UID 恢复的数据虽然文件完整，但启动约 2–3 秒就弹出：

```
エラーコード (10017-SDK_CORE_UNDEFINED_ERROR)
```

日志在报错前约 0.3 秒出现 `keystore2`：`KeystoreOperation::finish` → `Error::Km(r#UNKNOWN_ERROR)`。根因：

- 游戏 LCX SDK 在 Android Keystore 中创建了两个密钥 alias：`lcxsdk_alias` 和 `key2`（位于 `/data/misc/keystore/persistent.sqlite`，属主 `keystore:keystore`，0600）。
- 卸载 APK 会删除这些密钥；重装后 UID 变化（如 10195 → 10196）并生成一把新密钥。
- 旧账号的本地加密存档是用旧密钥加密的，新密钥解密失败，游戏报 10017。
- 从 AVD 快照恢复可以正常启动，因为快照同时恢复了旧 UID 的 Keystore 数据库。

`persistent.sqlite` 相关表：`keyentry`、`blobentry`、`blobmetadata`、`keyparameter`、`keymetadata`、`grant`。密钥的命名空间由 `keyentry.namespace` 标识（旧 UID 10195 有 `key2`、`lcxsdk_alias`、3 条 `blobentry`、2 条 `keymetadata`、27 条 `keyparameter`）。

## 备份/恢复脚本

- `scripts/dev/game_data.sh`：
  - `backup [name]`：先 force-stop 游戏，root 下打包
    - `/data/data/com.dena.a12026801`
    - `/data/user_de/0/com.dena.a12026801`（设备保护存储；存在才打包）
    - `/data/media/0/Android/data/com.dena.a12026801`
    到 `_local/dev_backups/<name>.tar`，并 pull `/data/misc/keystore/persistent.sqlite` 到 `<name>.keystore.sqlite`、记录旧 UID 到 `<name>.uid`（全部 chmod 600）。
  - `restore [name]`：要求包已安装；先取新安装的 `uid`、`cache_gid`、`ext_gid`（必须在解包前取），解包后：
    - `chown -R uid:uid` 到 `/data/data` 与 `/data/user_de/0`，`cache`/`code_cache` 归属 `uid:cache_gid`；
    - `/data/media/0/Android/data` 归属 `uid:ext_gid`，`restorecon`，目录 `chmod g+s`；
    - 停 `keystore2` → pull 当前 Keystore DB → 调 `scripts/dev/keystore_migrate.py` 迁移旧 UID 密钥 → push 回 `/data/misc/keystore/persistent.sqlite`（`keystore:keystore` 0600，`restorecon`）→ 重启 `keystore2`。
  - `list`、`snapshot-save [name]`、`snapshot-list`。
- `scripts/dev/keystore_migrate.py OLD_DB NEW_DB OUT_DB OLD_UID NEW_UID`：
  - 读取当前设备 DB，复制属于旧 UID 的全部密钥条目到新 UID 命名空间（ID 冲突则分配新 ID），删除目标 UID 的旧条目，不修改输入文件，输出后做 `PRAGMA integrity_check`。

### 推荐流程

```bash
cd /Users/hakujinsorahane/DevelopmentStuff/KosuzuRebornPatch
export PATH="$HOME/Library/Android/sdk/platform-tools:$PATH"
export ANDROID_SERIAL=emulator-5554

# 1) 在稳定标题画面（不要在其他加载/下载中途）备份
./scripts/dev/game_data.sh backup engtest

# 2) 签名变化时卸载、装新包
adb uninstall com.dena.a12026801
adb install _local/stage1/patched_sample_dynfont.apk

# 3) 新包首次启动前恢复数据 + 迁移 Keystore 密钥
./scripts/dev/game_data.sh restore engtest
adb shell am start -n com.dena.a12026801/jp.co.xeen.xeapp2.CustomPlayerActivity
```

- **备份时机**：只在稳定标题画面、下载完成且没有进行中的登录/加载时执行 `backup`。曾有一次在点击标题后的「プレイヤーデータ取得中」加载过程中备份（`fulltest`），恢复后启动正常但游戏一直黑屏（进程存活、约 30fps），重新加载干净快照后恢复；此后从干净标题状态备份的 `engtest` 恢复正常。脚本虽会 force-stop，但无法保证中断中的状态落盘一致。
- 旧备份若没有配套 `<name>.keystore.sqlite`/`<name>.uid`（如早期 `pre-restore-test`），`restore` 会恢复文件但打印警告；启动会报 10017，不能用于跨 UID 恢复。
- **只能在同一 AVD（或同一设备实例）恢复**：Keystore 数据库里的密钥 blob 与设备/密钥库实例绑定；不要把备份恢复到另一台模拟器、物理机或不同 AVD。
- 快照命令：
  ```bash
  ./scripts/dev/game_data.sh snapshot-save dev_ready
  ./scripts/dev/game_data.sh snapshot-list
  adb emu avd snapshot load dev_ready
  # 等待 sys.boot_completed=1 后 adb root；必要时 adb shell svc wifi enable
  ```
  快照保存/加载期间不要同时操作该 AVD。

## 已验证结果（2026-12-27）

- 手动迁移：快照 `patched_guest_ready`（UID 10195）→ 迁移密钥到新 UID 10196，启动标题正常（右上角「版本 2.1.0」），点击标题进入「プレイヤーデータ取得中」，没有 10017，账号与网络加载正常。
- 脚本端到端：在稳定标题画面 `backup engtest`（UID 10195，224 MB tar）→ 卸载 → 安装 `patched_sample_dynfont.apk`（新 UID 10196）→ `restore engtest`，日志 `keystore: migrated 2 key(s) from UID 10195 to UID 10196 (namespace now has 2 key(s))`；启动显示标题，日志出现 `KosuzuPatch: APPLY_LABEL (title_version)`；再次点击标题正常进入「プレイヤーデータ取得中」并继续加载（出现服务端文本「幻想郷って何?」等），无 10017/TLS 错误。这证明账号、下载数据、本地设置、Keystore 密钥与网络功能在跨 UID 重装后都保留。
- 截图证据（本机临时文件，不入库）：`/tmp/kp_engtest_restore.png`（标题）、`/tmp/kp_engtest_tap_after_restore.png`（恢复后进入玩家数据加载）。
- 与快照 `patched_guest_ready` 对比：tar 条目 4385 vs 4377，差异仅 Crashlytics 会话文件与 `shared_prefs/com.dena.a12026801.v2.playerprefs.xml`（游戏运行后修改），全部游戏数据文件一致。
