# KZTP v1 翻译包格式

- 状态：Stage 2 实现并用于 `libkosuzu_patch.so`（Android arm64-v8a）。
- 对应源码：`native/kosuzu_patch/core/translation_pack_format.h`、`translation_pack.cpp`、`text_validator.cpp`、`tools/translation-pack/build_translation_pack.py`。
- 载荷文件名：APK 内 `assets/kosuzu_zh_hans.bin`。

KZTP 是只读、零拷贝查询的翻译包：构建期完成校验与哈希预计算，运行时一次加载到内存、建立开放寻址哈希表；每次查询不分配内存。原始日文只存在于构建机的 gitignored 源缓存中，提交的 `payload/translations/*.json` 对显示层只保存原文字形串的 SHA-256，对模板层保存 message label。

## 1. 文件布局

所有多字节整数均为小端序。文件由 64 字节头、Entry 表、Protected 表、UTF-16LE 字符串 blob 依次组成，无填充。

### 1.1 Header（64 字节）

| 偏移 | 类型 | 字段 | 值 / 说明 |
|---:|---|---|---|
| 0 | `u8[4]` | magic | `KZTP` |
| 4 | `u16` | version | `1` |
| 6 | `u16` | header_size | `64` |
| 8 | `u32` | total_size | 必须等于文件大小 |
| 12 | `u32` | flags | 必须为 `0` |
| 16 | `u32` | entry_count | 翻译条目数，≤ 100000 |
| 20 | `u32` | protected_count | 受保护原文条目数，≤ 100000 |
| 24 | `u32` | entries_offset | 必须为 `64` |
| 28 | `u32` | protected_offset | 必须为 `entries_offset + entry_count * 32` |
| 32 | `u32` | blob_offset | 必须为 `protected_offset + protected_count * 16`，且为偶数 |
| 36 | `u32` | blob_size | ≤ 16 MiB；`blob_offset + blob_size == total_size` |
| 40 | `u32` | crc32 | Entry 表、Protected 表与 blob 数据区（从偏移 64 到文件尾）的 IEEE CRC-32 |
| 44 | `u32` | reserved | `0` |
| 48 | `u64` | source_set_id | 构建来源集合标识；必须由构建器生成，运行时不解释 |
| 56 | `u32` | reserved | `0` |
| 60 | `u32` | reserved | `0` |

整个包上限 32 MiB。

### 1.2 Entry（每条 32 字节）

| 偏移 | 类型 | 字段 |
|---:|---|---|
| 0 | `u64` | key 的 FNV-1a 哈希（含层 kind） |
| 8 | `u32` | key 在 blob 中的字节偏移 |
| 12 | `u32` | key 字节长度（必须非 0、偶数） |
| 16 | `u32` | value 在 blob 中的字节偏移 |
| 20 | `u32` | value 字节长度（必须非 0、偶数） |
| 24 | `u32` | flags：`1` = display 层，`2` = template 层 |
| 28 | `u32` | reserved，必须为 `0` |

- **display 层**：key 是运行时最终字符串的完整原文；value 是完整中文译文。只做整串精确匹配，不做子串/正则/机器翻译替换。
- **template 层**：key 是 message label（例如 `title_version`）的 UTF-16LE；value 是中文模板（例如 `版本 {0}`）。`GetMessageByLabel` hook 先用游戏原函数取得原消息，验证模板与原消息的标签/占位符兼容后才返回替换。
- 同一层内 key 不得重复；(层, key) 由运行时校验。
- key/value 均为无 NUL、无孤立代理项的合法 UTF-16 码元序列；长度字段按字节计，码元数为 `bytes / 2`。

### 1.3 Protected 表（每条 16 字节）

| 偏移 | 类型 | 字段 |
|---:|---|---|
| 0 | `u64` | key 的 FNV-1a 哈希（kind = 0） |
| 8 | `u32` | key 在 blob 中的字节偏移 |
| 12 | `u32` | key 字节长度（非 0、偶数） |

受保护原文（歌曲名、曲师/社团、作词、歌手、原曲名、谱面作者、插画作者等，见开发计划 §5.2）在两层查询前先做完整 UTF-16 精确检查；命中则两层都不替换。Protected 表仅存 hash + 原文用于精确比较，不存额外元数据。构建器还会在打包 display 条目时跳过与受保护列表冲突的源串，并在报告中列出 `skipped_protected`。

### 1.4 Blob

`blob` 是 Entry/Protected 的 key/value 码元的顺序拼接，无分隔符；偏移相对 `blob_offset`（即整个 blob 区起点）计算。当前构建器允许不同条目共享内容但实际按条目顺序追加，运行时不做去重假设。

## 2. 哈希

FNV-1a 64 位，按 **u16 码元** 迭代：

```
h = 14695981039346656037
h ^= kind          // display=1, template=2, protected=0
h *= 1099511628211  (mod 2^64)
for unit in utf16_units(key):
    h ^= unit
    h *= 1099511628211  (mod 2^64)
if h == 0: h = 1      // 0 保留给哈希表空桶
```

哈希冲突时按完整 UTF-16 字节比较确认，不会错误命中。哈希只用于加速，包加载时验证每条 hash 与 key 一致。

## 3. 构建期校验

`build_translation_pack.py` 与 C++ `TextValidator` 是逐条规则对应的实现：

- **UTF-16**：拒绝 NUL、孤立高/低代理项；转义字符不特殊处理。
- **display 配对**（原文 + 译文）：
  - 译文非空；
  - 两者 TMP 富文本标签 `<...>` 的 token 序列完全一致（顺序、内容一致）；
  - `.NET` 复合占位符（`{0}`、`{0:N2}`、`{{` 转义等）的多重集合一致；
  - printf 占位符（`%s`、`%d` 等）的有序序列一致；
  - 限制 token 数量，拒绝畸形占位符。
- **template 语法**：非空且复合/printf 占位符语法合法。
- **template 绑定**（运行时对游戏原消息做）：原消息与模板的 TMP 标签序列、复合占位符多重集合、printf 占位符有序序列必须一致；不一致则记录 warn 并保留原文。
- **受保护项**：原文命中即不替换（构建期跳过 display 条目；运行时在两层 lookup 前拦截）。
- 运行时 `TranslationEngine::init` 重新检查 magic/version/header/layout/CRC、每个 entry 的 hash、UTF-16、配对/语法校验、重复项，任何失败都会让整个包 fail-safe 停用，不安装 hook。

## 4. 构建与测试

```bash
# 实际译文包（源缓存仅在本机 _local/，不入库）
python3 -I tools/translation-pack/build_translation_pack.py \
  --translations payload/translations/zh_Hans.json \
  --source-cache _local/stage2/source_cache.json \
  --out _local/stage2/payload/kosuzu_zh_hans.bin \
  [--protected _local/stage2/protected.json]

# 合成夹具测试包
python3 -I tools/translation-pack/build_translation_pack.py \
  --translations tests/host/fixtures/translations.json \
  --source-cache tests/host/fixtures/source_cache.json \
  --out _local/tests_host/good.bin
```

运行时由 `asset_loader.cpp` 通过 `AAssetManager` 只读加载 APK 内 `assets/kosuzu_zh_hans.bin`（上限 32 MiB），交给 `TranslationEngine::init`。查询接口：

```cpp
bool lookup(bool template_layer, const uint16_t* key, uint32_t key_len,
            const uint16_t** out_value, uint32_t* out_value_len) const;
bool is_protected(const uint16_t* key, uint32_t key_len) const;
```

`lookup` 返回指向已加载包内存的指针（不复制、不分配），调用者用 `il2cpp_string_new_utf16` 包装成托管字符串。显示层命中时先通过 trampoline 调用原 `PopulateTextBackingArray`，再读取 TMP backing 数组并替换显示内容；原始 `m_text` 不变。查询路径不访问网络、磁盘或游戏 master 数据。

## 5. 性能

`tests/host/bench_lookup.cpp` 对固定合成夹具（5 条 entry：3 display + 2 template）测量 1,000,000 次查询（Apple arm64 主机，`-O2`，非设备实测；仅用于确认 O(1) 路径）：
- display hit ≈ 11 ns/lookup，miss ≈ 4 ns/lookup；
- template hit ≈ 6 ns/lookup，miss ≈ 4 ns/lookup；
- 查询本身零分配；`lookup` 在构建期建立的开放寻址表上线性探测，桶数 ≥ 2×条目数。

真实设备上的开销只发生在文本更新时（非逐帧）：显示层首次/再次命中都需要一次 `il2cpp_string_new_utf16` 与重跑原 Populate（为了保持 TMP 内部状态一致），未命中只多一次哈希与比较。设备端帧率/内存数据见 `docs/STAGE2_REPORT.md`。

## 6. 版本与兼容

- `KZTP` version = 1、module ABI = 1、translation ABI = 1；任何不匹配由 adapter/guard 或 `TranslationEngine` 拒绝。
- 增删字段必须升 version，并在 `translation_pack_format.h`、构建器与测试中同步；不要静默改变布局。
- 发布载荷不包含原始日文缓存、完整 master 数据或账号信息；显示层原文只以 SHA-256 记录在版本库中。
