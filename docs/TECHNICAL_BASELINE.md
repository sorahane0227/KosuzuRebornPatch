# 技术基线（来自前期静态研究）

> 记录当前已分析的原版 APK 的关键事实，作为开发起点。
> **所有 RVA 仅对本次分析的版本有效**，正式实现必须通过版本适配器校验原版指纹后才能使用；不得直接硬编码作为唯一保护。

## 原版基本信息

- 单 APK，仅 `arm64-v8a`。
- Unity 版本：`2020.3.33f1`。
- 关键 native 库：
  - `libil2cpp.so`（约 112 MB）
  - `libunity.so`
  - `libmain.so`（约 10.5 KB）
- `libsigner.so` 导出：
  - `Java_com_adjust_sdk_sig_NativeLibHelper_nSign`
  - `Java_com_adjust_sdk_sig_NativeLibHelper_nOnResume`
  属于 Adjust SDK 归因签名库，不是 APK 完整性校验。
- 元数据中未发现明显的 Play Integrity 校验逻辑；仍需真机网络回归。

## 文本显示路径

- 布局 prefab 的 `TextMeshProUGUI.m_text` 为空或零宽字符，运行时由代码设置文本。
- 核心显示底层入口（当前版本 RVA）：

| 函数 | RVA |
|---|---:|
| `TMP_Text.PopulateTextBackingArray(string, int, int)` | `0x2975BF0` |
| `TMP_Text.PopulateTextBackingArray(StringBuilder, int, int)` | `0x2975D10` |
| `TMP_Text.PopulateTextBackingArray(char[], int, int)` | `0x2975E54` |
| `TMP_Text.set_text` | `0x29715DC` |
| `TMP_Text.SetText(string, bool)` | `0x29772B4` |

`SetText` 不一定经过 `set_text`，因此需要覆盖 `PopulateTextBackingArray` 族，而不是只 hook 属性 setter。

### 可维护定位线索（Stage 1 验证）

- 当前 `libil2cpp.so` 通过动态符号表导出 `il2cpp_class_from_name`、`il2cpp_class_get_method_from_name`、`il2cpp_class_get_methods`、`il2cpp_domain_get`、`il2cpp_domain_get_assemblies`、`il2cpp_method_get_name`、`il2cpp_resolve_icall` 等反射 API（以符号名导入，不依赖固定地址）。
- 导出表中未见 `il2cpp_method_get_pointer`；从 `MethodInfo`/代码注册表取得 native 入口的方法须在 Stage 1 验证，作为符号化定位目标；不可行时以离线元数据+prologue 模式生成版本适配器。
- 因此上表 RVA 只作为当前版本快速路径与交叉校验，不应成为唯一版本兼容机制；详见开发计划 §4.6。

## 静态消息与文本解析

- `XeApp.Game.Net.MessageMapAccessor`
  - `GetRomMessage`：`0x251E618`（约 515 个调用点）
  - `GetMasterMessage`：`0x251E5AC`
  - `GetMenuMessage`：`0x251DB98`
  - `GetMessageByLabel`：`0x251E3A4`
- `MessageMap` 为 FlatBuffers，identifier `D4AO`，字段为 `ID / Label / Value`。
- 本地嵌入资源 `Master/MessageMap-Rom` 约 196 条 label，覆盖引导/账号/退款/错误/公告等；不包含游戏主体文本。
- 数据传输与校验：
  - `MasterDataProvider.LoadFromTar`：`0x24BA64C`
  - `MasterDataProvider.CheckSchemaHash`：`0x24B7880`
  - 远程 master tar 经解密与 gzip 处理，承载 Master/Menu message map 等主体数据。
- **补丁方案不修改远程 tar/cache，也不触碰 `CheckSchemaHash` 或网络请求。**

## 字体现状

- `assets/font/common.xab` 含 4 个 TMP_FontAsset，均为日文字体：
  - `FOT-RodinNTLGPro-M SDF`：主字体，7126 字符/6356 CJK，Static，带 fallback；
  - `FOT-UDKakugo_LargePro-M SDF`：20 字符，Dynamic；
  - `FOT-UDKakugo_LargePr6-H SDF`：23 字符；
  - `FOT-RodinProN-M SDF`：1 字符。
- 主字体缺大量常见简体字（前期抽样 72 个常用字缺 27 个）。
- 需要 OFL 中文 TMP SDF 主字体替换 + 原日文字体 fallback；仅 fallback 会有日式汉字/字重混用问题。

## 网络/完整性相关边界

- 不修改 `lcx.json`、服务器域名、登录/鉴权、下载 URL。
- 不修改 master tar、本地缓存、`CheckSchemaHash`。
- 补丁模块只改显示字符缓冲/字体呈现；原始 `m_text` 与网络 payload 尽可能保持不变。
- 修改后 APK 重签名是 PC 离线改包方案不可避免的差异，须在真机验证后确认无强制签名校验。

## iOS 基线状态

- 尚未分析任何 iOS IPA：无样本、无二进制/元数据/签名基线，不能假定其 IL2CPP 布局、TMP 字体资产或网络行为与 Android 相同。
- 未来 iOS 后端的前置条件、复用边界与 Stage 7 决策门见 `docs/DEVELOPMENT_PLAN.md` §12；v1 不实现。
