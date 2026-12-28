# Stage 4 本地翻译生产工作流

本工作流把本地 master 文本快照变成可发布的简体中文翻译表与 KZTP v1 翻译包。**完整日文原文、本地 master 快照、工作台和密钥只存在于 gitignored 的 `_local/`；仓库只接收译文、原文哈希、模板 label 和脱敏报告。**

> 当前状态（2026-12-28）：master 文本 83 批 / 15,823 条完成后经 v2/v3 修订，共 33,953 条（15,831 display + 18,122 template）；v4 已完成独立下载剧情脚本 143 批 / 56,677 条并入 `payload/translations/zh_Hans.json`，总计 90,630 条；v5 完全移除拼音 ruby；v6 完成全量剧情风格润色、标点规范化、角色语音气泡换行整理与剧本多行块智能合并（143/143 批，严格审计 0 errors，594 条良性告警）；**v7 最终**补译 6 个漏翻项目名、新增默认队伍名“队伍1”…“队伍10”并统一“幻想回归 壹/贰/叁”，总计 **90,660 条**（display 72,524 / template 18,136；1,040 条受保护原文）。字形审计 90,660 条 / 1,499,001 去重码点 / 缺字 0；最终 KZTP 9,911,444 B（`5488290f…`，source_set_id `17345884320347879598`）、bundle v0.7.0 与重签 APK（115,926,708 B，`c19810aa…`）已生成并在 Android 14 模拟器覆盖安装（原 UID 10196 / 约 3.0G 数据保留，5 hooks ACTIVE，中文显示、气泡/对白排版、“队伍1”“幻想回归 叁/贰”与联网正常）。结果与哈希见 `docs/STAGE4_PRODUCTION_REPORT.md` §10–§14，v5/v6 操作见 §8，v7 补漏见 §9。

前置：

- 已按 `docs/DEV_WORKFLOW.md` 配置 `python3 -I` 可用的标准库环境；字体字形审计需要普通 `python3`（fontTools）。
- 本地已有经 `tools/census/master_census.py` 产生的快照，例如 `_local/stage4/census/snapshot_20261227.json`（schema `kosuzu.master_text_snapshot.v1`）。
- 范围口径见 `docs/STAGE4_CENSUS_REPORT.md` §8 与 `docs/DEVELOPMENT_PLAN.md` §5.2；风格与术语见 `docs/TRANSLATION_STYLE_GUIDE.md`。
- 大规模生产时不要同时操作模拟器下载/安装；本工作流全部在主机完成。

## 1. 生成工作台与批次

```bash
python3 -I tools/translation-prod/prepare_inventory.py \
  --snapshot _local/stage4/census/snapshot_20261227.json \
  --work-dir _local/stage4/prod \
  --existing-translations payload/translations/zh_Hans.json
```

输出（全部在 `_local/stage4/prod/`）：

- `inventory.json`：全部 17,484 个唯一日文源串的分类（`protected`、`aux_reading`、`internal_non_display` 不进入批次；`ui_system_help`/`content_metadata`/`pending_voice_actor_names`/`pending_raid_bot_names`/`tweets_narrative`/`story_dialogue`/`ruby_name` 进入可译范围）。已存在的 display 源串不进批次。
- `source_cache.json`：`sha256(UTF-16LE 原文)` → 原文。KZTP 构建需要它复原源串哈希，但文件只在 `_local/`。
- `protected_terms.json`：来自受保护 master 字段的 1,040 个唯一原值（`kosuzu.protected_terms.v1`）。
- `template_labels.json`：所有可译且非受保护日文源串对应的 `GetMessageByLabel` label 列表（v2 起包含无占位符的静态 label，用于在参数拼接/格式化前翻译）。
- `batches/<bucket>_<NNN>.json`：待译批次，每批最多 200 条；批次只包含原文和 label，不包含既有译文。
- `stats.json`：脱敏统计。

## 2. 翻译与单批校验

译者或批处理代理只写 `_local/stage4/prod/results/<batch>.json`：

```json
{"schema":"kosuzu.translation_batch_result.v1","batch":"ui_001","translations":{"d:<source_sha256>":"译文"}}
```

每批完成后运行（`ui_001` 替换为实际批次名）：

```bash
python3 -I tools/translation-prod/validate_result.py \
  --batch _local/stage4/prod/batches/ui_001.json \
  --result _local/stage4/prod/results/ui_001.json \
  --protected _local/stage4/prod/protected_terms.json
```

校验项：批次/ID 一致、无空译文、TMP `<...>` 标签序列一致、花括号/printf 占位符多重集一致、`@N`/`?N` 顺序一致、以 `$` 开头的指令行与 URL 一致、整条受保护原文不得翻译。警告（`kana_remaining`、`unchanged_jp_source`、`protected_substring_changed`）应人工复核；残留假名和受保护子串警告多数来自专有名词/共享汉字/短词巧合，需确认不是实际漏译或误改受保护内容。合并脚本与单批校验器使用同一套警告抑制规则（保留在译文中的受保护词内的假名不再报 kana）；若两者计数不一致，应先统一再合并。

专项规则：

- `Music_PartN_N` 不进入普通批次；运行时仅翻译经审核的角色前缀（`native/kosuzu_patch/core/music_part.cpp` 的 39 条规则），分隔符与姓名后缀原样保留。用 `audit_music_parts.py` 审计前缀覆盖与无分隔符漂移（输出仅保存于 `_local/`）。
- `Character_NameDispText_N` 的 Ruby 批次保留 `<style=pN>...</style>` 标签结构，只替换标注文本。
- 受保护专有名词整条原样；出现在句子中时原样嵌入中文句子。

## 3. 进度与质量审计

```bash
# 生产过程中可加 --allow-incomplete 查看进度；最终审计去掉该参数要求 83/83 全部完成
python3 -I tools/translation-prod/audit_results.py \
  --work-dir _local/stage4/prod \
  --report _local/stage4/prod/audit_report.json

python3 -I tools/translation-prod/audit_music_parts.py \
  --inventory _local/stage4/prod/inventory.json \
  --drift-out _local/stage4/prod/music_part_drift.json \
  --summary-out _local/stage4/prod/music_part_audit.json
```

- `audit_results.py` 输出脱敏统计（完成批次数、错误/警告计数与 ID 列表，不含原文）。
- `audit_music_parts.py` 从 C++ 规则源解析前缀表，保证离线审计与原生模块行为一致；无法识别或无分隔符的 `Music_Part` 值保持原文并写入本地漂移报告。

## 4. 合并成仓库翻译表

全部批次完成后（`--base` 保留已有试点译文；当前基线为 8 display + 2 template）：

```bash
python3 -I tools/translation-prod/merge_translations.py \
  --work-dir _local/stage4/prod \
  --base payload/translations/zh_Hans.json \
  --out payload/translations/zh_Hans.json \
  --report _local/stage4/prod/merge_report.json
```

- 每条新 display 译文生成 `{layer:"display",source_sha256,translation,status:"approved"}`；每个带占位符/动态值的模板 label 额外生成 `{layer:"template",label,translation,status:"approved"}`，同一 label 在多个源变体时只取首个，运行时 `validate_template_binding` 会拒绝不兼容标签/占位符。
- 合并时再次执行 display 校验与额外替换符校验；与既有译文冲突会拒绝。
- 报告只列 ID 与警告类型（kana 残留、未改原文、受保护子串变化等），不含原文。

## 5. 字形审计与 KZTP 构建

先用普通 `python3`（非 `-I`，需要 fontTools）检查全部译文用字是否被 Noto Sans CJK SC 字体覆盖：

```bash
python3 tools/translation-prod/audit_glyphs.py \
  --translations payload/translations/zh_Hans.json \
  --font _local/stage1/NotoSansCJKsc-Regular.otf \
  --report _local/stage4/prod/glyph_audit.json
```

缺字会以退出码 2 失败并列出码点；改译文改用字体已有字符（例如 `≒` 不在当前 Noto Regular 中时改用 `≈`），重新校验后再次审计。

构建正式 KZTP（必须传入全部受保护词表）：

```bash
python3 -I tools/translation-pack/build_translation_pack.py \
  --translations payload/translations/zh_Hans.json \
  --source-cache _local/stage4/prod/source_cache.json \
  --protected _local/stage4/prod/protected_terms.json \
  --out _local/stage4/prod/payload/kosuzu_zh_hans.bin
```

产物与统计记录到本地；正式发布时由 `kosuzu-reborn-patch bundle create` 把该 `.bin` 与字体、适配器、原生模块打包成载荷包。

> 校验器同步：KZTP 的占位符/标签校验在 Python 构建器（`tools/translation-pack/build_translation_pack.py`）、C++ 运行时/测试（`native/kosuzu_patch/core/text_validator.cpp`）和 Rust 补丁器（`crates/patch-core/src/kztp.rs`）三端实现，修改任一端后必须同步并运行三端测试。当前三端都支持数字 `{0}`/命名 `{Name}` 花括号、printf 与额外替换符；Rust 端曾修复非 ASCII 字符被 `as u8` 截断误判为 printf 格式符、以及缺少命名花括号的问题（见 `docs/STAGE4_PRODUCTION_REPORT.md` §6）。`bundle create` 必须实际跑通，不能只依赖 Python/C++ 校验。

v2 修订最终产物：`payload/translations/zh_Hans.json` 33,953 条（15,831 display + 18,122 template）；字形审计 33,953 条 / 597,870 去重码点 / 缺字 0；KZTP `kosuzu_zh_hans.bin` 3,982,822 B（SHA-256 `5543c39685e36c3f46f64299d004e0c5237abdf075edf9283f9f80ef6771ab2d`，source_set_id `13363674107514495733`），display 15,831 / template 18,122 / protected 1,040。原始 v1 生产（16,666 条）产物哈希保留在 `docs/STAGE4_PRODUCTION_REPORT.md` 历史章节。

### 5.1 术语修订与全局替换

用户反馈术语/连接词问题后，使用 `tools/translation-prod/replace_terms.py` 与规则文件 `payload/translations/term_replacements_zh_Hans.json`（`kosuzu.term_replacement_rules.v1`，按规则顺序 `replace`，可限定层与源串包含/精确匹配）批量修订译文。每次改动都经 `validate_display_pair` + `validate_extra_tokens` 复核，并重新合并、审计字形、重建 KZTP。v2 修订内容：Club（片假名原文）→“俱乐部”、Circle（片假名原文）→“社团”、`女主角培养`→`女主角养成`，以及 6 条道具名统一加“的”。旧工作台结果同步改写后重新合并，`merge_translations.py` 会为既有 display 条目也展开 label 模板。

> 规则按修订顺序叠加在既有 payload 上，可能非幂等（例如 Circle→“社团”与 Club→“俱乐部”不能对已改写后的 payload 重放）。每次只对上一版 payload 应用**本次新增规则**（可生成仅含新增规则的临时 rules 文件，例如 v3 的 `heroine_term_to_shaonu`）；若需全量重建，则从对应基线 payload 依次运行各版规则，并在 `_local/` 留存替换报告。

## 6. 热更新增量

下次热更新后：

1. 在主机本地重新提取 master 并用 `tools/census/master_census.py` 生成新快照（保持 raw 只在 `_local/`）。
2. 将新快照交给 `prepare_inventory.py`，以当前 `payload/translations/zh_Hans.json` 为 existing：已有 display 源哈希自动复用，不再出现在批次中；新增/变更的源串与模板 label 进入新批次；受保护字段和碰撞重新生成 `protected_terms.json`。
3. 按相同流程翻译增量批次、校验、合并、字形审计、重建 KZTP。
4. 若新版本同时更新了 APK/库指纹，另用 `tools/adapter-gen/adapter_gen.py bootstrap` 生成新适配器并重跑 Stage 3 验证。

## 7. 剧情脚本对话生产（v4）

独立下载的剧情脚本（`/common/scenario/**`，`DownloadOption` bit `0x10` 选 XorShift 注册表 1003/2002）与 master 文本分开处理，原始/解密脚本仅保存在 gitignored `_local/stage4/story/` 与 `_local/stage4/story_prod/`。

```bash
# 1) 从解密后的 .bytes 语料生成 143 个工作台批次（storyline_001..142 + storyspeaker_001）
python3 -I tools/story-prod/extract_story.py --scripts _local/stage4/story/plain \
  --work-dir _local/stage4/story_prod --base-translations payload/translations/zh_Hans.json \
  --base-source-cache _local/stage4/prod/source_cache.json \
  --protected _local/stage4/prod/protected_terms.json

# 2) 每批结果写入 _local/stage4/story_prod/results/<batch>.json（kosuzu.story_batch_result.v1，对齐数组）
python3 -I tools/story-prod/validate_story_result.py \
  --batch _local/stage4/story_prod/batches/<batch>.json \
  --result _local/stage4/story_prod/results/<batch>.json \
  --protected _local/stage4/story_prod/protected_terms.json

# 3) 全量严格审计
python3 -I tools/story-prod/audit_story_results.py \
  --work-dir _local/stage4/story_prod --report /tmp/kp_story_audit_final.json

# 4) 合并进可发布 payload（再做字形审计、KZTP、bundle、APK）
python3 -I tools/story-prod/merge_story.py \
  --work-dir _local/stage4/story_prod --base payload/translations/zh_Hans.json \
  --out _local/stage4/prod_v4/payload/zh_Hans.json --report _local/stage4/prod_v4/story_merge_report.json
```

约束与实现要点：

- 译文保留全部 TMP 标签、换行与边缘空白，`<style=pN>` ruby 注音转小写带调号拼音；受保护专有名词保持精确原文；规则复用 `pack.validate_display_pair` 与额外替换符检查。
- 运行时第 5 个原生 hook 为 `GameEventScriptCommandList.SetCommandList`（RVA `0x2efbaa0`，kind 4 / `kHandlerSetCommandList`），修改 `StringDownloadFile.mStringData`；`native/kosuzu_patch/core/story_script.{h,cpp}` 按行只替换 TALK 说话人与文本块。`adapter hook id` 为 `set_command_list`。旧 4 个 hook 不可放宽，`REQUIRED_HOOKS` 仍为原 4 项。
- v4 最终产物：90,630 条（display 72,508 / template 18,122；1,040 protected），KZTP 9,973,866 B / SHA-256 `b6fa5e10…` / source_set_id `17615590073396698752`，bundle v0.4.0，APK 115,917,639 B / SHA-256 `6be9d6df…`；完整哈希见 `docs/STAGE4_PRODUCTION_REPORT.md` §12。
- 已知非目标/残留：图片内嵌字、服务器动态公告、WebView、少量无占位符运行时字面量。

## 8. 注音清理与剧情文案润色（v5/v6）

**注音清理（v5）**：日文 ruby 注音 `<style=pN>假名</style>` 在简体中文版中不再保留，避免拼音与正文排版重叠。`tools/translation-prod/strip_pinyin_ruby.py` 可对 payload、`kosuzu.story_batch_result.v1`、`kosuzu.translation_batch_result.v1` 做 schema 感知清理（移除含拉丁字母的 `<style=pN>…</style>` span，保留强调点语义）；pack 校验器（Python `build_translation_pack.py`、Rust `kztp.rs`、C++ `text_validator.cpp`）允许译文省略整个 style span，但拒绝译文中的拼音注音 span。`Character_NameDispText_N` 模板同步去掉拼音并继续匹配标签。

**剧情文案风格润色（style pass）**：在 v5 已校验译文基础上执行独立润色，标准见 `docs/TRANSLATION_STYLE_GUIDE.md` §6/§8。

```bash
# 1) 首次注音清理（先备份；或只对已含拼音的旧结果运行）
python3 -I tools/translation-prod/strip_pinyin_ruby.py \
  payload/translations/zh_Hans.json _local/stage4/story_prod/results \
  _local/stage4/prod/results/ruby_001.json

# 2) 从已验证剧情结果建立本地 style workbench（每项增加 current 当前译文）
python3 -I tools/story-prod/prepare_style_workbench.py \
  --story-work-dir _local/stage4/story_prod \
  --out _local/stage4/story_style --force

# 3) 子智能体只写 _local/stage4/story_style/results/<batch>.json（与批次 items 等长对齐数组）
python3 -I tools/story-prod/validate_story_result.py \
  --batch _local/stage4/story_style/batches/<batch>.json \
  --result _local/stage4/story_style/results/<batch>.json \
  --protected _local/stage4/story_style/protected_terms.json --forbid-style-tags

# 4) 全量严格审计（必须 0 errors；--forbid-style-tags 禁止任何 <style= 残留）
python3 -I tools/story-prod/audit_story_results.py \
  --work-dir _local/stage4/story_style --forbid-style-tags \
  --report /tmp/kp_story_style_audit.json
```

- style 结果逐批严格限制并发数（本项目约束：同时最多 5 个子智能体，仅在旧任务完成后补位；子智能体不修改仓库、不调用 adb、不派生子智能体）。
- 子智能体只输出结果 JSON；日文原文与中间结果始终只存 `_local/`，不进入 git 或 docs。
- 润色完毕且审计 0 errors 后，运行 `tools/story-prod/normalize_style_punctuation.py` 将残留 `……。` 规范为 `……`（幂等，附 JSON 报告）并重新全量严格审计。
- 气泡换行：`tools/translation-prod/reflow_bubble_newlines.py` 只处理 `CharacterVoiceMotionText-1/2.raw`、`CharacterParameter.raw` 来源的 display 条目，去掉句子中间的硬换行，保留上一行以句末标点（`。！？…`，允许其后有闭引号/TMP 标签）结束的换行，并清理边界空白与 `……。`；报告 schema `kosuzu.bubble_reflow_report.v1` 含 `line_breaks_removed`、`line_breaks_kept`、`remaining_translation_newlines`。
- 剧本多行块：原生 `story_script.cpp` 对 TALK/TALK_SD/SET_TALK_POPUP 块逐行合并：上一行译文以句末标点结束时保留原换行，否则移除断行；块行数改写为合并后的行数，任一行缺失/含嵌入换行时回退逐行替换。规则与气泡一致。
- 润色完毕且审计 0 errors 后，用 master-only 基准（`_local/stage4/prod_v3/zh_Hans.replaced.json`，33,953 条；去拼音并跑气泡处理后为 `_local/stage4/prod_v6/base_master_v3.bubble_preview.json`）重建全量 payload：
  `merge_story.py --work-dir _local/stage4/story_style --results-dir _local/stage4/story_style/results --base _local/stage4/prod_v6/base_master_v3.bubble_preview.json --forbid-style-tags --out ...`；随后合并 source cache、字形审计、KZTP、bundle、APK 并模拟器覆盖安装验证。
- v6 实际结果（2026-12-28）：143/143 批、56,677 条全部并入，0 errors、594 条良性告警；`normalize_style_punctuation.py` 处理 `……。` 144 处、中文标点后 U+3000 5,023 处（保留字面首尾空白）；气泡处理 4,693 条中变更 3,225 条（移除 4,030 处硬换行、保留 3,078 处句末换行、去除 `……。` 246 处）；合并后 90,630 条，`payload/translations/zh_Hans.json` SHA-256 `59338dcc73773a68aa504d3d4002dbd8010caf51e77348000e18dc06f8ae704c`，KZTP 9,909,438 B / `bc469644…` / source_set_id `13650252762148322182`，bundle v0.6.0，APK 115,926,192 B / `db8e6268…`；字形审计 1,498,930 去重码点 / 缺字 0；Android 14 模拟器最终实装验证见 `docs/STAGE4_PRODUCTION_REPORT.md` §13.4。注意：最终全包中仍余少量 master 基线非剧情条目的旧标点/直角引号/曲名 `...`，未做全局改动。

## 9. v7 补漏：项目名、默认队伍名与数字统一（2026-12-28）

- 漏翻审计：master 快照未覆盖的非保护值中，600 条为纯 Yomi、7 条为内部非显示值、6 条为可显示项目名（因同源也有 Yomi label 被误归类）。`prepare_inventory.py` 已修正：同一源值存在任何非 `aux_reading` 类别时丢弃 `aux_reading` 主分类。
- 本地新增 `tools/translation-prod/apply_additions.py`（输入 schema `kosuzu.translation_additions.v1`，输出报告 `kosuzu.translation_additions_report.v1`）：向既有 payload 幂等追加 `{source, translation, template_labels}`；逐条校验显示对、额外占位符/标签与模板语法，遇到与现有译文冲突则报错。示例：
  `python3 -I tools/translation-prod/apply_additions.py --translations <base.json> --additions _local/stage4/prod_v7/additions.json --out <out.json> --report <report.json>`
- `_local/stage4/prod_v7/additions.json` 共 16 条：`ぼんぼり`→灯笼、`ししおどし`→添水、`かまど`→灶台、`こいのぼり`→鲤鱼旗、`のれん`→暖帘、`黒球`→黑球（附带对应模板 label），以及运行时默认队伍名 `パーティ1`…`パーティ10`→`队伍1`…`队伍10`（无模板 label，源缓存需补充这 10 个哈希）。
- 数字统一：`_local/stage4/prod_v7/numeral_rules.json` 对源文 `幻想回帰 参`（display 源哈希 `84613fef2d438cefa38073b451fb784b9e8fa111853e6466c57223ea8144b497`，模板 `Shop_ShopName_106`）应用 `其三`→`叁`，经 `replace_terms.py` 修改 display/template 各 1 条；其余 `壱`/`弐` 已为“壹/贰”。
- v7 流程：v6 master-only 基线（`_local/stage4/prod_v6/base_master_v3.bubble_preview.json`，33,953 条）→ `apply_additions.py` 得 33,983 条（+16 display / +14 template）→ `replace_terms.py` 得 33,983 条（2 条数字替换）→ 用 `_local/stage4/prod_v7/source_cache.json`（74,171 个源哈希）与 `story_style` 结果重建全量 90,660 条 → 普通 `python3 tools/translation-prod/audit_glyphs.py` 审计（90,660 条 / 1,499,001 码点 / 缺字 0）→ KZTP 9,911,444 B（`5488290f…`，source_set_id `17345884320347879598`，CRC32 `1539188213`）→ bundle v0.7.0 → APK 115,926,708 B（`c19810aa…`）→ 模拟器覆盖安装验证“队伍1”“幻想回归 叁/贰”与联网正常。
- 注意：glyph 审计脚本依赖 fontTools，须用普通 `python3`（不要加 `-I`）；其余校验工具使用 `python3 -I`。

