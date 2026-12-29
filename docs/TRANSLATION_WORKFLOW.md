# Stage 4 本地翻译生产工作流

本工作流把本地 master 文本快照变成可发布的简体中文翻译表与 KZTP v1 翻译包。**完整日文原文、本地 master 快照、工作台和密钥只存在于 gitignored 的 `_local/`；仓库只接收译文、原文哈希、模板 label 和脱敏报告。**

> 当前状态（2026-12-29，**v15 开发中，未发布新版本**）：`payload/translations/zh_Hans.json` 共 **100,376 条**（display 82,240 + template 18,136；1,040 条受保护原文），20,335,475 B，SHA-256 `71081612…`；v15 将剧情对话中指代神秘泡泡的 13 条 display 译文由“肥皂泡”统一改为“泡泡”（13 处）；v14 对剧情脚本（运行时 `story_script.cpp`）与角色语音/地标气泡（payload display，via `trim_dialogue_period.py`）省略段落末尾可见 `。`，段内句号、`！？…` 与 `”` 等闭引号/括号结尾保留，修改 6,844 条，模板层不变。字形审计 1,659,998 去重码点 / 缺字 0；KZTP 10,989,722 B（`e46e9896…`，source_set_id `11303635888373522011`，CRC32 `825399441`）；本地开发 bundle `0.15.0-dev.2`（9 文件）与 APK（`ebac5ce2…`，含 `--feature high-fps`）通过 CLI/apksigner 校验；**未在真机实测**，待用户验收；仓库版本号保持 0.14.0，未发布新版。v14 操作见 §16，v15 见 §17，产物见 `docs/STAGE4_PRODUCTION_REPORT.md` §21–§22。

> 历史状态（2026-12-29，v12）：`payload/translations/zh_Hans.json` 共 **100,376 条**（display 82,240 + template 18,136；1,040 条受保护原文），20,356,046 B，SHA-256 `65a9a905…`；v12 将 `こだわり`（display + `Expedition_Setting_Button`）由“讲究”改为“偏好设置”、统一活动名“纯白之刃与六月新娘游戏，决战！”（display + `ExpeditionMission_Name_20003204`）、新增 display 字面量 `キャラ詳細`→角色详情；烘焙贴图按 br_1 环径等比重绘 `btn_c_ui_home_br_8` 神乐连奏（ink 19、中心 (91,143)）与 `btn_c_ui_home_br_7` 外出（同规格），新增活动页 `btn_m_event_sub_1` 角色详情，共 28 个 Texture2D；字形审计 1,666,855 去重码点 / 缺字 0；KZTP 11,003,436 B（`caf698f8…`）、bundle v0.13.0（9 文件）与重签 APK（`1c682798…`）通过 CLI/apksigner 校验；**未在模拟器或真机实测**，待用户真机验收。操作见 §15，产物见 `docs/STAGE4_PRODUCTION_REPORT.md` §19。
>
> 历史状态（2026-12-28，v10）：**v10** 已完成全部翻译与标点清理，`payload/translations/zh_Hans.json` 共 **90,660 条**（display 72,524 + template 18,136；1,040 条受保护原文），18,229,737 B，SHA-256 `b430bc95…`；v10 清理非剧情主数据标点 1,879 条（`……。`→`……` 31、角括号→中文引号 3,516、中文标点后全角空格 430；保护片段保留 64）；字形审计 1,498,703 去重码点 / 缺字 0；KZTP 9,910,848 B（`03308cd1…`）、bundle v0.10.0 与重签 APK 通过校验。历史：v4 完成独立下载剧情脚本 143 批 / 56,677 条；v5 移除全部拼音 ruby；v6 全量剧情风格润色、标点规范化、角色气泡换行整理与剧本多行块合并（143/143 批，严格审计 0 errors，594 条良性告警）；v7 补译 6 个漏翻项目名、默认队伍名“队伍1”…“队伍10”、统一“幻想回归 壹/贰/叁”；v8 全局“俱乐部”→“同好圈”（保留专名“秘封俱乐部”12 条）并完成 3 组 17 个烘焙图标本地化（`ガチャ`→“梦见签”）；v9 全局“景点”→“地标”、“箱庭”→“幻想箱庭”，剧情选择 `はい` display 改“好”（`btn_yes` 模板保持“是”），底部“弹幕神乐”字号增大一号、“幻想箱庭”同字号同位置，为 4 张剧情入口横幅新增中文标题行并新增 `m_ep/img.xab` 覆盖。结果与哈希见 `docs/STAGE4_PRODUCTION_REPORT.md` §10–§17，v5/v6 操作见 §8，v7 见 §9，v8 见 §10，v9 见 §11，v10 见 §12。**公开仓库只包含译文与哈希/label，不含原始日文与源缓存**；翻译/代码贡献流程见 `CONTRIBUTING.md`，完整源对齐校验需维护者本地 `_local/` 数据。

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
- 自 v5 起**完全移除注音 ruby**：译文与模板均禁止 `<style=pN>...</style>`（包括拼音）；`Character_NameDispText_N` 等名字模板只保留纯中文译文，`build_translation_pack.py`、Rust 与 C++ 校验器都会拒绝含拼音 style 的译文/模板（emphasis 点可使用字面 `·`）。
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


## 10. v8：术语“同好圈”、指定烘焙图标中文化与 UI 图片覆盖（2026-12-28）

### 10.1 全局术语“俱乐部”→“同好圈”

- 输入为 v7 payload（`_local/stage4/prod_v7/`）与合并的 74,171 条源清单 `_local/stage4/prod_v8/inventory.json`（`prod_v2` 的 label 映射 + v7 source cache 中缺失源 + additions label）。
- 规则 `_local/stage4/prod_v8/club_rules.json`：`{id:"club_to_tonghaoquan", replace:"俱乐部", with:"同好圈", source_contains:["クラブ"], layers:["display","template"]}`，使用 `tools/translation-prod/replace_terms.py` 仅替换源文含 `クラブ` 的条目，避免误改“秘封倶楽部”等不含片假名 Club 的专有名词。
- 结果：扫描 90,660 条，变更 368 条 / 428 处（display 100 条、template 268 条）；保留 12 条“秘封俱乐部”（6 组 display+template，源为 `秘封倶楽部`，规范专名不替换）。规则已追加为 `payload/translations/term_replacements_zh_Hans.json` 第 10 条。payload 重排为 1 空格缩进，90,660 条、18,230,631 B、SHA-256 `67ac61f1fb99a8b7d3ab2266e8eb560a1b5cbac0f5a37b100dd085765a6f1f09`。

### 10.2 图片烘焙图标文字（仅 3 组 17 个 Texture2D）

- 诊断：首页顶部 3 标签、编辑栏 7 标签、底部 6 圆钮的文字不走 TMP/MessageMap，而是烘焙在 Texture2D 里；uGUI 实际通过 SpriteAtlas `pack_c_ui`（`c_ui/img.xab`，2048×2048 打包图 `sactx-0-2048x2048-ETC2-pack_c_ui-bcd7d845`）与 `pack_hako`（`hako/img.xab`，1024×1024 打包图 `sactx-1-1024x1024-ETC2-pack_hako-44a8d0bb`）渲染，只改独立贴图不生效。必须按 Sprite 的 `m_RenderDataKey` 在 SpriteAtlas `m_RenderDataMap` 找到 `atlasRectOffset`，把重绘后的像素写入打包图对应矩形，仅回写被改像素覆盖的 16 字节 ETC2 块，其余块逐字节保留。
- 工具：`python3 tools/ui-localization/localize_ui_images.py --c-ui-img <原始 c_ui/img.xab> --hako-img <原始 hako/img.xab> --font <NotoSansCJKsc-Regular.otf> --out-dir <out> --report <json> [--preview-dir <dir>]`，schema `kosuzu.ui_image_localization.v1`。输入为原始解密 bundle（`_local/ui_localization/decrypted/android_layout_c_ui_img.xab` SHA-256 `e3926741…` 与 `..._hako_img.xab` SHA-256 `b1628bbb…`）；输出 `layout_c_ui_img.xab`（2,085,923 B，`6fec6d99…`）与 `layout_hako_img.xab`（2,791,829 B，`eca3332a…`）。报告列出每个目标 `atlas_texture`、`atlas_rect_x/y`、`atlas_blocks_written`、字色/视觉字高/描边/渲染宽高。
- 17 个映射：`btn_c_ui_hako_1..4` = 编辑/剧情/同好圈/剧情；`btn_c_ui_home_br_1..6` = 弹幕神乐/箱庭/外出/角色/梦见签/商店；`btn_hako_obj_1..6,8` = 装饰物/角色/主题/一键收纳/我的预设/主页设置/主页BGM。未在截图内的 `btn_hako_obj_5`（ナカヨシクラウド）、`_7`（クラブセット）及右侧小图标不改。

### 10.3 运行时内嵌覆盖与打包

- 原生模块新增第 6 个 hook `AssetBundleProvider.IsEmbeddedBundle`（RVA `0x292a504`，prologue `a9bd7bfd f9000bf5 a9024ff4 910003fd`，adapter hook id `is_embedded_bundle` / kind 5）：原版返回 true 时保持；否则仅对 `layout/c_ui/img.xab`、`layout/hako/img.xab` 在 APK 确实内嵌时返回 true，让 `LoadRequest` 走 `Co_AsyncLodingFromStreamingAsset` → `AssetBundle.LoadFromFileAsync` 读取补丁 APK 内嵌文件。日志：`ui overrides: c_ui=present hako=present`、`ui override embedded: layout/...`。
- `crates/patch-core/src/bundle.rs` 新增可选角色 `ui_c_ui_img`（bundle 路径 `ui/layout/c_ui/img.xab` → APK `assets/layout/c_ui/img.xab`）与 `ui_hako_img`（`ui/layout/hako/img.xab` → APK `assets/layout/hako/img.xab`），bundle 角色由 5 个扩为 7 个（可选角色校验 `UnityFS` 魔数）。CLI 新增 `bundle create --ui-c-ui-image <xab> --ui-hako-image <xab>`。
- `crates/patch-core/src/bundle.rs` / `patcher.rs` / `apk.rs`：UI 覆盖项以 ZIP STORED（method 0、固定时间戳 2026-01-01）替换或追加到 APK；`verify` 将 7 个角色文件全部计入哈希。
- `AssetBundleProvider` 无需改动原版资源路径，联网/下载/校验逻辑完全不触碰。

### 10.4 v8.1 产物与模拟器验收

- 字形审计：90,660 条 / 1,499,001 去重码点 / 缺字 0（`_local/stage4/prod_v8/glyph_audit.json`；普通 `python3` 运行）。
- KZTP：`_local/stage4/prod_v8/payload/kosuzu_zh_hans.bin` 9,911,444 B，SHA-256 `0aece5efbf0099465da569e90df93b9bfef65b070df33235f3204ad20a568fa2`，`source_set_id` `13985206876550151488`，CRC32 `466499326`，display 72,524 / template 18,136 / protected 1,040。
- 原生模块 `_local/stage2/build_native/libkosuzu_patch.so` 251,864 B，SHA-256 `dbe4729b88b2d17dcc7079d00164a6617c6dbe87d32aa52592cf6dfd3150eaf8`；adapter `payload/adapters/dankagu_android_2.1.0_2092_arm64.json` 6 hooks（3,994 B，bundle 内 SHA-256 `b0ad8614…`）；wrapper `7473eab2…`；font `681263c5…`。
- Bundle `_local/stage4/prod_v8/bundle` **v0.8.1**（7 files）；APK `_local/stage4/prod_v8/patched_stage4_v8.apk` **118,732,531 B**，SHA-256 `6bd1330766d366efbe098c9bb27b4a31b1a71fef2a821392550fe95ae76c8884`；CLI verify valid=true、7 files、v1/v2/v3 均 true；apksigner v1/v2/v3 通过。
- 模拟器 `emulator-5554` 覆盖安装：原 UID 10196 / 约 3.0G 外部数据保留；启动日志 `pack ok: entries=90660 ... source_set=13985206876550151488`、`ui overrides: c_ui=present hako=present`、`ACTIVE ... hooks=6`、`ui override embedded: layout/c_ui/img.xab`、`ui override embedded: layout/hako/img.xab`；实机截图确认首页顶部“编辑/同好圈/剧情”、底部“商店/梦见签/角色/外出/箱庭/弹幕神乐”、编辑栏“主页设置/主页BGM/装饰物/角色/主题/一键收纳/我的预设”均为中文且颜色/字号/描边贴合原图标；无 Curl/UNITYTLS/FATAL/SIGSEGV/10017。注意 v8 首次尝试只改独立贴图未生效（首版 APK `5b057c80…` 已废弃），确认 SpriteAtlas 实际渲染后改为打包图块级回写，v8.1 为生效版本。


## 11. v9：术语“地标/幻想箱庭”、剧情选择“好”、按钮字号与剧情入口横幅（2026-12-28）

### 11.1 全局术语与剧情选择按钮

- 输入 v8 payload（`payload/translations/zh_Hans.json`，90,660 条）、合并清单 `_local/stage4/prod_v8/inventory.json` 与规则 `_local/stage4/prod_v9/rules.json`：
  1. `spot_to_dibiao`：`景点`→`地标`，layers `display/template`；
  2. `hakoniwa_to_gensouhakoniwa`：`箱庭`→`幻想箱庭`，layers `display/template`（替换前确认不存在“幻想箱庭”，不会出现“幻想幻想箱庭”）；
  3. `story_yes_to_hao`：`是`→`好`，`source_exact: ["はい"]`，layers `["display"]`，模板 `btn_yes` 保持“是”。
- 命令：`python3 -I tools/translation-prod/replace_terms.py --translations payload/translations/zh_Hans.json --inventory _local/stage4/prod_v8/inventory.json --rules _local/stage4/prod_v9/rules.json --out _local/stage4/prod_v9/payload/zh_Hans.json --report _local/stage4/prod_v9/rules_report.json`。
- 结果：扫描 90,660 条，变更 **245 条**（display 118 / template 127）：`景点→地标` 186 条 / 198 处，`箱庭→幻想箱庭` 72 条 / 80 处，`はい→好` 1 条 / 1 处；残留“景点” 0、“幻想幻想箱庭” 0。结果写回 `payload/translations/zh_Hans.json`（保持一空格缩进格式），三条规则追加至 `payload/translations/term_replacements_zh_Hans.json`。
- 最终 payload：18,231,111 B，SHA-256 `230bd6658ec6ef9c3b3cde3bd446d5aca229092a3146e2a9f916784032991aa2`；字形审计 90,660 条 / **1,499,161** 去重码点 / 缺字 0（`_local/stage4/prod_v9/glyph_audit.json`；普通 `python3`）。
- KZTP：`_local/stage4/prod_v9/payload/kosuzu_zh_hans.bin` **9,911,764 B**，SHA-256 `d341b53d620370f4a1942b79400859c4217779dace979db616b3f03fb2c38e35`，`source_set_id` `16834690783564021723`，CRC32 `1314940257`，display 72,524 / template 18,136 / protected 1,040（`_local/stage4/prod_v9/source_cache.json` 沿用 74,171 源键）。

### 11.2 UI 图标与剧情入口横幅

- 工具 `tools/ui-localization/localize_ui_images.py` 扩展：
  - `CIRCLE_SPECS`：`btn_c_ui_home_br_1` 弹幕神乐 ink 19→**21**；`btn_c_ui_home_br_2` 箱庭→**幻想箱庭**，采用与 `br_1` 相同的 cx 96 / cy 150 / ink 21 / 字色 (85,68,51) / stroke 2，清理原字区域后重绘，`max_w=150`。
  - 新增 `BANNER_SPECS` 与 `--m-ep-img`（可选第 3 个输入）：4 张 `btn_m_ep_top_1..4` 在 `SpriteAtlas pack_m_ep` 定位并仅改写变化像素覆盖的 ETC2 块；主/副标题原像素保持不动，新行放在主标题上方空白天际区域（先检查该插入带为不透明浅色底）；参数 left_x 62、top_y 19、ink_height 15、color (115,110,104)、max_w 240、stroke 0，映射 主线故事/地标剧情/角色剧情/活动剧情。允许 `atlasRectOffset.x = -1`（`btn_m_ep_top_1/_4` 贴图在打包图左缘被裁 1 px）：只要求变化像素落在图集内，未改动边缘保持原样。
- 命令：`python3 tools/ui-localization/localize_ui_images.py --c-ui-img _local/ui_localization/decrypted/android_layout_c_ui_img.xab --hako-img _local/ui_localization/decrypted/android_layout_hako_img.xab --m-ep-img _local/ui_localization/decrypted/android_layout_m_ep_img.xab --font _local/stage1/NotoSansCJKsc-Regular.otf --out-dir _local/stage4/prod_v9/ui_built --report _local/stage4/prod_v9/ui_localization_report.json --preview-dir /tmp/kp_ui_v9_preview`。
- 输入：`c_ui/img.xab` SHA-256 `e3926741…`（2,075,744 B）、`hako/img.xab` SHA-256 `b1628bbb…`（2,781,946 B）、`m_ep/img.xab` SHA-256 `b5ed18f357822732329fef674286fdd4d61ff7c0aa32db1fab7309b672b5c3fe`（1,388,097 B）。
- 输出（`_local/stage4/prod_v9/ui_built/`，共 21 个 Texture2D：c_ui 10 / hako 7 / m_ep 4）：
  - `layout_c_ui_img.xab` 2,086,035 B SHA-256 `dd926ab79ab08e62eb706136824eb02ef26d03d43d53b4c8d6b434b803fb1a78`；
  - `layout_hako_img.xab` 2,791,829 B SHA-256 `eca3332a4acd833d395279ef33d178871c76f757d2afdecfe7d259afd9828cde`（与 v8 相同）；
  - `layout_m_ep_img.xab` 1,394,929 B SHA-256 `5a5addad455ca897b340d605fc178128431e9b465ffc737862fe87c7ac33046b`。

### 11.3 运行时第 3 个 UI 覆盖与 bundle/APK

- 原生：`patch_runtime.cpp` 在已有 `IsEmbeddedBundle` hook（仍为 6 个 hook，无新增 hook 数）内增加 `layout/m_ep/img.xab` 判断与 `asset_exists` 标志；loader 启动日志变为 `ui overrides: c_ui=present hako=present m_ep=present`，并按需记录 `ui override embedded: layout/m_ep/img.xab`。重建模块 `_local/stage2/build_native/libkosuzu_patch.so` **252,696 B**，SHA-256 `99ae6b977b8148220a7ba4498b5251025aa88050c4e116ed6a7b0934c01d6824`。
- Rust：bundle 新增第 3 个可选 UI 角色 `ui_m_ep_img`（bundle `ui/layout/m_ep/img.xab` → APK `assets/layout/m_ep/img.xab`，ZIP STORED），`bundle create --ui-m-ep-image`；可选 UI 角色 3 个、总角色/文件数 **8**。Stage 3 测试 `test_optional_ui_image_bundles` 扩展至 8 角色/8 文件（12 项通过）。
- Bundle `_local/stage4/prod_v9/bundle` id `dankagu-zh-hans-2092`，version **`0.9.0`**，8 个文件：adapter（3,994 B，SHA-256 `b0ad8614…`，仍为 6 hooks）、module（252,696 B，`99ae6b97…`）、wrapper（15,040 B，`7473eab2…`）、translation（9,911,764 B，`d341b53d…`）、font（21,996,998 B，`681263c5…`）、`ui_c_ui_img`（2,086,035 B，`dd926ab7…`）、`ui_hako_img`（2,791,829 B，`eca3332a…`）、`ui_m_ep_img`（1,394,929 B，`5a5addad…`）。
- APK `_local/stage4/prod_v9/patched_stage4_v9.apk`：**120,128,354 B**，SHA-256 `f98a6eb82d5b8f49188a0ba0212dc9d4432ec93c1c9dd2536da6b2cda932a036`；CLI `verify` valid=true、`files_verified=8`、v1/v2/v3 true；`apksigner` v1/v2/v3 通过，证书 SHA-256 `078b07a2…`。

### 11.4 模拟器验收

- `adb -s emulator-5554 install -r _local/stage4/prod_v9/patched_stage4_v9.apk` 成功，原 UID 10196 / 约 3.0G 外部数据保留。
- 启动日志：`pack ok: entries=90660 display=72524 template=18136 protected=1040 source_set=16834690783564021723`、`ui overrides: c_ui=present hako=present m_ep=present`、`ACTIVE adapter=dankagu-android-2.1.0-2092-arm64 hooks=6 translation=enabled`；随后依次 `ui override embedded: layout/c_ui/img.xab`、`layout/hako/img.xab`、`layout/m_ep/img.xab`；无 Curl/UNITYTLS/FATAL/SIGSEGV/10017。
- 实机截图确认：首页顶部“编辑/同好圈/剧情”；底部“商店/梦见签/角色/外出/幻想箱庭/弹幕神乐”，其中“弹幕神乐”字号明显增大一号、“幻想箱庭”与其同字号同中心位置；编辑栏 7 个中文标签（主页设置/主页BGM/装饰物/角色/主题/一键收纳/我的预设）；剧情入口界面 4 张横幅保留原主、副标题，并在主标题上方显示“主线故事/地标剧情/角色剧情/活动剧情”中文行（与原副标题同字号同色、左对齐）；旧截图 `/tmp/kp_v9_home2.png`、`/tmp/kp_v9_edit.png`、`/tmp/kp_v9_home.png`。
- 测试：Stage 3 12 + adapter-gen 7 + host 89 core / 113 music-part / 18 story-script + Rust 2 + translation-prod 30 + story-prod 16 + census 9 全部通过。


## 12. v10：非剧情主数据标点清理（2026-12-28）

- 工具 `tools/translation-prod/cleanup_master_punctuation.py`（schema `kosuzu.punctuation_cleanup_report.v1`）：只处理非受保护文本，先屏蔽 `protected_terms.json`（1,040 条）、TMP `<...>` 标签与 `{...}` 名称占位符；规则：`…+。`→`……`、`「」`→`“”`、`『』`→`‘’`、中文标点后 `U+3000` 去除；字面首尾空白保留；`--check` 可在发现待改项时返回码 1；`--out` 不允许等于 `--input`。
- 命令：`python3 -I tools/translation-prod/cleanup_master_punctuation.py --input payload/translations/zh_Hans.json --protected _local/stage4/story_style/protected_terms.json --out _local/stage4/prod_v10/payload/zh_Hans.json --report _local/stage4/prod_v10/punctuation_cleanup_report.json`。
- 结果（`_local/stage4/prod_v10/punctuation_cleanup_report.json`）：扫描 90,660、变更 1,879；`ellipsis_fullstops_removed` 31、`corner_quotes_converted` 3,516、`punctuation_spaces_removed` 430；`protected_terms_loaded` 1,040、`protected_relevant_entries` 527、`protected_spans_preserved` 64；不改受保护曲名内 `...`（2 处）与源文首尾空白（68 处）。结果写回 `payload/translations/zh_Hans.json`（indent=1 + 末尾换行）：18,229,737 B，SHA-256 `b430bc953bba0fc46c8485065da733ac5b23de5e8ac25a6ba1e83404b6567056`。
- 字形审计：`python3 tools/translation-prod/audit_glyphs.py --translations payload/translations/zh_Hans.json --font _local/stage1/NotoSansCJKsc-Regular.otf --report _local/stage4/prod_v10/glyph_audit.json` → 90,660 条 / 1,498,703 去重码点 / 缺字 0（须用普通 `python3`，`fontTools` 处于用户 site-packages）。
- 测试：`tests/translation-prod/test_translation_prod.py` 34 项通过；v10 KZTP / bundle / APK 见 `docs/STAGE4_PRODUCTION_REPORT.md` §17；Stage 5 发布打包见 `docs/STAGE5_REPORT.md`。


## 13. 术语一致性审计（Stage 6，2026-12-29）

- 工具：`tools/translation-prod/audit_terminology.py`（仅标准库，只核查中文译文，不读取原始日文），报告 schema `kosuzu.terminology_audit.v1`：
  - error：`legacy_club`（`俱乐部`，排除专名 `秘封俱乐部`）、`legacy_spot`（`景点`）、`bare_hakoniwa`（裸 `箱庭`，排除 `幻想箱庭`）；
  - warning：`narrative_heroine`（普通叙事中的 `女主角`，需人工确认不是系统术语 Heroine=“少女”）。
- 命令：`python3 -I tools/translation-prod/audit_terminology.py --translations payload/translations/zh_Hans.json --out _local/stage6/terminology_audit.json`（可选 `--strict-warnings` 让 warning 也返回非零；CI/发布前默认 error 必须为 0）。
- 当前结果（`payload/translations/zh_Hans.json`，90,660 条）：error 0；warning 1 = 剧情叙事句“成为女主角”（display sha256 `1958ee0cfc2da3ae1d254173099f81562a44a07ee3f97eb2423adc3f74b824c8`），人工复核为自然叙述用法，保留；残留 `秘封俱乐部` 12 条（6 组 display/template，东方固定专名，故意保留“俱乐部”）、`社团` 3 条（来源 `サークル` 与模板 `Club/ClubName`）、`扭蛋` 47 条（普通扭蛋券/卡池文本，与底部烘焙按钮“梦见签”区分）、独立裸 `箱庭` 0 条。
- 测试：`tests/translation-prod/test_translation_prod.py::TerminologyAuditTests`（`test_flags_deprecated_terms_but_allows_proper_names`），translation-prod 共 35 项通过；结果与发布校验见 `docs/STAGE6_REPORT.md`。


## 14. v11：Clear 修订、地标角色气泡、下载变体与活动页图标（2026-12-29）

### 14.1 Label 级术语修订与新增显示条目

- `tools/translation-prod/replace_terms.py` 规则新增可选 `label_exact`（列表；只对 template 层精确匹配 label 生效，`rule_matches_label` 在所有层安全忽略；`rewrite_text` 与 occurrence 统计都传 label）。测试 `test_label_exact_limits_template_rule`。
- v10 基线（90,660 条）复制为 `_local/stage4/prod_v11/base_v10.json`。Clear 规则 `_local/stage4/prod_v11/clear_rules.json`（仅 template，不改 display 与 `ClearMusicNum`）：
  - `{id:"clear_preset_panel",replace:"通关",with:"清除",label_exact:["PresetMenuPanel01"]}`（源 `クリア`）
  - `{id:"clear_preset_dialog_title",replace:"{0}通关",with:"{0}清除",label_exact:["PresetClearDialogTitle"]}`（源 `{0}クリア`）
  - `{id:"clear_cache_button",replace:"通关",with:"清除",label_exact:["Cacheclear_button"]}`（源 `クリア`）
  - 命令：`python3 -I tools/translation-prod/replace_terms.py --translations _local/stage4/prod_v11/base_v10.json --inventory _local/stage4/prod_v8/inventory.json --rules _local/stage4/prod_v11/clear_rules.json --out _local/stage4/prod_v11/payload/zh_Hans.json --report _local/stage4/prod_v11/clear_report.json` → 变更 3 条。确认 `ClearMusicNum` 仍为“通关”、display `クリア`（sha `c101ca6f…`）仍为“通关”。
- 下载中变体 additions（`_local/stage4/prod_v11/download_additions.json`，schema `kosuzu.translation_additions.v1`，无模板 label）：`ダウンロード中.`→`下载中.`、`ダウンロード中..`→`下载中..`、`ダウンロード中...`→`下载中...`；`apply_additions.py` 应用后暂为 90,663 条。`DownloadingDisp.DOWNLOAD_STRING`（dump.cs:1044441）经 `SetDownloadingText` → `DispBase.SetUguiTextMesh` → `UIWrapperTextMeshPro.set_text` 走已 hook 的 TMP 路径。

### 14.2 地标角色气泡工作台、批次与合并

- 语料来源：`/common/db/sd_episode_*.dat`（33 文件，`sdEpisode[].talkList` 长 36，非空索引 0,1,7,13,19,25,31）与 `sd_random_episode_*.dat`（90 文件，`sdRandomEpisode[].talkList` 长 5，仅索引 0）；解密提取 9,764 出现 / 9,736 唯一（24 已存在，待译 **9,712**，约 21.8 万字符）。工作台 `_local/stage4/spot_prod/`：`inventory.json`（`kosuzu.spot_inventory.v1`）、`protected_terms.json`（1,040）、`AGENT_INSTRUCTIONS.md`、25 批 `batches/spot_001..025.json`（每批 400，`spot_025` 112）；结果 `results/spot_001..025.json`（schema `kosuzu.translation_batch_result.v1`，`{batch,translations:{id:text}}`）。
- 风格与换行：角色口吻自然中文；源文硬换行按“句中合并、句末保留”重排，仅当上一行（rstrip）以 `。！？…` 或其后闭引号 `”’` 结尾才允许 `\n`；禁 `……。`、直角引号、`<style=`、`...`、中文标点后空格、`U+3000`。并发 ≤5，仅完成通知后补位；每个结果用 `validate_result.py` 校验 errors=0，并用 `/tmp/validate_spot.py spot_XXX` 做严格换行/禁用模式扫描（人工修正 009/013/016/018/019 与 024 的 57 处句中换行），全 25 批最终 issues 0。
- 合并目录 `_local/stage4/prod_v11/spot_merge/`：规范化 `inventory.json` 9,736 条（9,712 待译 + 24 已存在）、`source_cache.json` 合并为 83,886 键（含 3 条下载变体）、`protected_terms.json`。命令 `python3 -I tools/translation-prod/merge_translations.py --work-dir _local/stage4/prod_v11/spot_merge --results-dir _local/stage4/spot_prod/results --base _local/stage4/prod_v11/payload/zh_Hans.json --out _local/stage4/prod_v11/payload/merged_zh_Hans.json --report _local/stage4/prod_v11/spot_merge_report.json` → processed/new_display 9,712，总 **100,375 条**（display 82,239 / template 18,136；protected 1,040）；告警 130（129 `protected_substring_changed` 短假名子串误报 + 1 `kana_remaining` 保留原作作者名 `アガサクリスQ`，人工复核 benign）。结果以 indent=1 + 末尾换行写到 `payload/translations/zh_Hans.json` 与 `_local/stage4/prod_v11/payload/zh_Hans.json`（20,355,844 B，SHA-256 `abc36fb55ff676d0c026cced20626b77c53e34b8bea2b8007c2ca6fba471292a`）。
- 审计：术语审计 error 0 / warning 1（`narrative_heroine` 已复核）；字形审计（普通 `python3 tools/translation-prod/audit_glyphs.py --translations payload/translations/zh_Hans.json --font _local/stage1/NotoSansCJKsc-Regular.otf --report _local/stage4/prod_v11/glyph_audit.json`）100,375 / 1,666,843 / 缺字 0。
- 条目上限：KZTP 首次构建报 `error: too many entries`；`MAX_ENTRIES` / `kMaxEntries` 100,000→500,000 同步到 `tools/translation-pack/build_translation_pack.py`、`native/kosuzu_patch/core/translation_pack_format.h`、`crates/patch-core/src/kztp.rs`、`docs/TRANSLATION_PACK.md`。KZTP `_local/stage4/prod_v11/payload/kosuzu_zh_hans.bin` 11,003,370 B，SHA-256 `abb42661595e3ba372ace6a674cdc2e17c459f9e05b3b3642fc19f617515e1f5`，source_set_id `16217986433265707005`，CRC32 `3340669850`。

### 14.3 活动页图标、神乐连奏与 m_event 覆盖

- `tools/ui-localization/localize_ui_images.py` 新增 `--m-event-img`、`EVENT_ICON_SPECS`（`btn_m_event_sub_2..5`=奖励/排行榜/说明/详情；100×100，ink17，cx50/cy76，max_w74，字色 (102,85,68)，stroke1，清理区 rows 66:86 cols 10:90 采样背景 (255,249,241)）、`MEDLEY_BUTTON`（`btn_c_ui_home_br_8` 单行“神乐连奏”，ink21 / stroke2 / 字色 (85,68,51) / 中心 (96,150) / max_w150，清字 rows 120:165 cols 58:136，`smooth_iters=120` 调和松弛）。`clean_circle(..., smooth_iters=)` 为新增参数。
- 命令：`python3 tools/ui-localization/localize_ui_images.py --c-ui-img _local/ui_localization/decrypted/android_layout_c_ui_img.xab --hako-img _local/ui_localization/decrypted/android_layout_hako_img.xab --m-ep-img _local/ui_localization/decrypted/android_layout_m_ep_img.xab --m-event-img _local/ui_localization/decrypted/android_layout_m_event_img.xab --font _local/stage1/NotoSansCJKsc-Regular.otf --out-dir _local/stage4/prod_v11/ui_built --report _local/stage4/prod_v11/ui_localization_report.json --preview-dir /tmp/kp_ui_v11_preview`（26 textures changed）。输出 `layout_c_ui_img.xab` `ba709595…`、`layout_hako_img.xab` `eca3332a…`、`layout_m_ep_img.xab` `5a5addad…`、`layout_m_event_img.xab` `f74f03c1…`（完整字节数见 `docs/STAGE4_PRODUCTION_REPORT.md` §18.3）。
- 原生 `patch_runtime.cpp` 第 4 个内嵌 UI 覆盖 `layout/m_event/img.xab`（仍 6 hook），日志 `ui overrides: c_ui=... hako=... m_ep=... m_event=...`；重建模块 253,488 B SHA-256 `0a1e76a6…`。Rust bundle 第 9 角色 `ui_m_event_img`（`ui/layout/m_event/img.xab` → `assets/layout/m_event/img.xab`，ZIP STORED），CLI `--ui-m-event-image`，`test_stage3.py` 断言 9 角色 / 9 文件；版本 0.12.0（`Cargo.toml`/`Cargo.lock`/workflow）。
- v11 产物与验证：bundle `_local/stage4/prod_v11/bundle` v0.12.0（9 文件）verify 通过；APK `_local/stage4/prod_v11/patched_stage4_v11.apk` 122,032,458 B SHA-256 `d7da346a973dc91e028061380986aa1ce84af50803ee4fce01cd39cd89f8056d`，CLI verify valid / files_verified=9 / v1/v2/v3 true，apksigner 通过（证书 `078b07a2…`）。**未运行模拟器或真机**，待用户连接真机验收地标气泡、5 个图标、Clear 修订、下载变体与联网。
- 测试：translation-prod 37；Rust workspace 3；host 89 core + 113 music-part + 18 story-script；stage3 12 + adapter-gen 7；story-prod 16；census 9；release 9。结果与哈希见 `docs/STAGE4_PRODUCTION_REPORT.md` §18。

## 15. v12：偏好设置、活动名统一、角色详情与圆钮比例（2026-12-29）

- 工作目录 `_local/stage4/prod_v12/`：`payload_base.json` 为 v11 基线（100,375 条）；合并库存 `inventory.json` = `_local/stage4/prod_v8/inventory.json`（74,171 条）+ 地标气泡 9,712 条（合计 83,883 条）。源缓存 `source_cache.json` 在 `_local/stage4/prod_v11/spot_merge/source_cache.json`（83,886 键）基础上补入 `キャラ詳細`（83,887 键）。
- 术语修订规则 `_local/stage4/prod_v12/rules.json`（schema `kosuzu.term_replacement_rules.v1`）：
  - `expedition_setting_preference`：`replace "讲究" → "偏好设置"`，`source_exact: ["こだわり"]`，layers display+template（2 条）。
  - `event_name_junebride_final`：`replace "白刃与六月新娘游戏" → "纯白之刃与六月新娘游戏"`，`source_exact: ["白き刃とジューンブライド・ゲーム、決戦！"]`，layers display+template（2 条）。
  - 命令：`python3 -I tools/translation-prod/replace_terms.py --translations _local/stage4/prod_v12/payload_base.json --inventory _local/stage4/prod_v12/inventory.json --rules _local/stage4/prod_v12/rules.json --out _local/stage4/prod_v12/payload_replaced.json --report _local/stage4/prod_v12/replace_report.json`（changed 4 = display 2 + template 2）。两条规则已追加到 `payload/translations/term_replacements_zh_Hans.json`（共 16 条）。
- 新增字面量 `_local/stage4/prod_v12/additions.json`：`{"source":"キャラ詳細","translation":"角色详情"}`；命令 `python3 -I tools/translation-prod/apply_additions.py --translations _local/stage4/prod_v12/payload_replaced.json --additions _local/stage4/prod_v12/additions.json --out _local/stage4/prod_v12/payload/zh_Hans.json --report _local/stage4/prod_v12/additions_report.json`（added_display 1 → 100,376 条）。
- 烘焙贴图：`tools/ui-localization/localize_ui_images.py` 将原 `MEDLEY_BUTTON` 泛化为 `LARGE_BUTTONS`（`btn_c_ui_home_br_7` 外出、`btn_c_ui_home_br_8` 神乐连奏，共享 `LARGE_BUTTON_STYLE`）；按主界面 `btn_c_ui_home_br_1`（环径 183、ink 21、中心 (96,150)）等比缩放，二者均 ink 19、中心 (91,143)、max_w 150、stroke 2、字色 (85,68,51)、`smooth_iters=120`；`br_7` 清字区 rows 128..152 / x 48..136，`br_8` 保持 rows 120..165 / x 58..136。`EVENT_ICON_SPECS` 新增 `btn_m_event_sub_1` 角色详情（ink 17、中心 (50,76)、max_w 74）。
- 命令：`python3 tools/ui-localization/localize_ui_images.py --c-ui-img _local/ui_localization/decrypted/android_layout_c_ui_img.xab --hako-img _local/ui_localization/decrypted/android_layout_hako_img.xab --m-ep-img _local/ui_localization/decrypted/android_layout_m_ep_img.xab --m-event-img _local/ui_localization/decrypted/android_layout_m_event_img.xab --font _local/stage1/NotoSansCJKsc-Regular.otf --out-dir _local/stage4/prod_v12/ui_built --report _local/stage4/prod_v12/ui_localization_report.json --preview-dir /tmp/kp_ui_v12_preview`（28 textures changed）。输出 `layout_c_ui_img.xab` 2,086,131 B `e5801059…`、`layout_hako_img.xab` 2,791,829 B `eca3332a…`、`layout_m_ep_img.xab` 1,394,929 B `5a5addad…`、`layout_m_event_img.xab` 1,331,603 B `747b9210…`。
- 字形审计（普通 `python3`，fontTools）：entries 100,376 / checked_code_points **1,666,855** / missing 0。术语审计 error 0 / warning 1（`narrative_heroine`，已复核）。
- 构建：版本升至 **0.13.0**；`python3 -I tools/translation-pack/build_translation_pack.py --translations _local/stage4/prod_v12/payload/zh_Hans.json --source-cache _local/stage4/prod_v12/source_cache.json --protected _local/stage4/story_style/protected_terms.json --out _local/stage4/prod_v12/payload/kosuzu_zh_hans.bin` → 11,003,436 B `caf698f8…`，source_set_id `2840863476821790798`，CRC32 `3637052699`，display 82,240 / template 18,136 / protected 1,040。
- Bundle `_local/stage4/prod_v12/bundle` v0.13.0（9 文件，`--bundle-version 0.13.0`）与重签 APK `_local/stage4/prod_v12/patched_stage4_v12.apk`：**122,032,370 B**，SHA-256 `1c682798d72ce4b0e1ab1fabdf00dc637fb9218870f6def49893629595a02c68`；CLI verify valid / files_verified=9 / v1/v2/v3 true / app_label 东方弹幕神乐 Reborn；apksigner v1/v2/v3 通过（证书 `078b07a2…`）。
- **未运行模拟器或真机**（模拟器按用户电池要求保持关闭，真机需用户连接/授权），待用户真机验收圆钮比例、角色详情图标与弹窗标题、偏好设置、活动名统一与联网回归。测试：Rust 3、translation-prod 37、story-prod 16、census 9、release 9、stage3 12、adapter-gen 7、host 89+113+18。

## 16. v14：对话段末句号省略（2026-12-29，开发中）

- 需求：移除剧情脚本与角色语音/地标气泡对话中“一段话结尾的句号”（仅段落最后一个可见 `。`），若段末是其他标点则保持不动；段内句号保留。
- 新增工具 `tools/translation-prod/trim_dialogue_period.py`（报告 schema `kosuzu.dialogue_period_trim_report.v1`）：从 `_local/stage4/prod_v2/inventory.json` 的 `raw:CharacterVoiceMotionText-1.raw` / `-2.raw` / `raw:CharacterParameter.raw` 与 `_local/stage4/spot_prod/inventory.json` 选取气泡 display 条目；`trailing_period_index` 向后跳过空白（空格/制表/U+3000）与尾部 TMP 标签但不跳过闭引号/括号；仅当该位置为 `。` 时删除单个字符并保留其余后缀；末尾属于受保护词（`_local/stage4/story_style/protected_terms.json` 中以 `。` 结尾的 7 个词条）则跳过。模板层不动。
- 命令：`python3 -I tools/translation-prod/trim_dialogue_period.py --input payload/translations/zh_Hans.json --prod-inventory _local/stage4/prod_v2/inventory.json --spot-inventory _local/stage4/spot_prod/inventory.json --protected _local/stage4/story_style/protected_terms.json --out _local/stage4/prod_v14/payload/zh_Hans.json --report _local/stage4/prod_v14/period_trim_report.json`。结果：selected 14,429（bubble 4,693 + spot 9,736），matched 14,429，changed 6,844（bubble 2,911 + spot 3,933），periods_trimmed 6,844，without trailing period 7,585，skipped_protected 0；全部差异均为单个 `。` 删除且仅 display 层；`payload/translations/zh_Hans.json` 20,335,514 B，SHA-256 `d4ec6e65d90fd40eead406572cfcc14cd188a9d5ca32a61ab14ec86ac3522b3f`。
- 剧情脚本：`native/kosuzu_patch/core/story_script.cpp` 在运行时对每个文本块的**最后一行译文**（含 `TALK`/`TALK_SD`/`SET_TALK_POPUP` 合并块的最后一行、单行块、`SET_CARD_TEXT`/`INFO_BOARD`/`CHOICE_MESSAGE` 的末行）通过 `find_trailing_full_stop` / `append_dialogue_line` 省略末尾 `。`；同一 display 条目若在段中出现则保留句中句号。`tests/host/test_story_script.cpp` 扩充到 19 项（覆盖单行、标签包裹、`。”` 保留、多行合并内句号保留、回退块等）。
- 测试：translation-prod 40 项（新增 `DialoguePeriodTrimTests` 3 项）；host 100 core + 113 music-part + 19 story-script；Rust 4；其余 story-prod 16 / census 9 / stage3 13 / adapter-gen 7 / release 9 通过。字形审计 100,376 条 / 1,660,011 去重码点 / 缺字 0；术语审计 error 0 / warning 1（已知人工复核保留 `narrative_heroine`）。
- 原生模块 `_local/stage2/build_native/libkosuzu_patch.so` 258,896 B，SHA-256 `772d879ad6f22658602f28e7733873601961948fa3785c5988d6bd9db246d57d`；KZTP `_local/stage4/prod_v14/payload/kosuzu_zh_hans.bin` 10,989,748 B，SHA-256 `fdd62b5331857e81011b8d2ad3e7517e7d8a31c067bc81e898a164dfd61e61d3`，source_set_id `693236827069934507`，CRC32 `2030143298`，display 82,240 / template 18,136 / protected 1,040。
- 开发包（未改发布版本号，bundle 为本地 `0.15.0-dev`）：`_local/stage4/prod_v14/bundle` 9 文件；module `772d879a…`、adapter `e695cbb4…`、wrapper `7473eab2…`、translation `fdd62b53…`、font `681263c5…`、c_ui `e5801059…`、hako `eca3332a…`、m_ep `5a5addad…`、m_event `747b9210…`；APK `_local/stage4/prod_v14/patched_stage4_v14.apk` 122,034,559 B，SHA-256 `8d9aff9c565866e15250ff60bc157aeadec14dd5b51d90da8d17199668baf1d1`（`--feature high-fps`），CLI verify valid / files_verified 9 / v1-v3 true / app_label 东方弹幕神乐 Reborn，apksigner 通过（证书 `078b07a2…`）。**未运行模拟器或真机**，待用户真机验收。

## 17. v15：剧情“肥皂泡”→“泡泡”（2026-12-29，开发中）

- 用户反馈“肥皂泡”译法生硬，确认改为更口语自然的“泡泡”。词条仅限剧情对话 13 条 display 译文（`source_contains: ["シャボン玉"]`），共 13 处；模板层与其它语境不动。本地规则 `_local/stage4/prod_v15/rules.json`，未写入历史累计 `term_replacements_zh_Hans.json`（非全局术语规则）。
- 命令：`python3 -I tools/translation-prod/replace_terms.py --translations payload/translations/zh_Hans.json --inventory _local/stage4/prod_v8/inventory.json --rules _local/stage4/prod_v15/rules.json --out _local/stage4/prod_v15/payload/zh_Hans.json --report _local/stage4/prod_v15/replace_report.json`；输出按 1 空格缩进 + 末尾 LF 规范化后复制到 `payload/translations/zh_Hans.json`。报告：entries_scanned 100,376，entries_changed 13（display 13 / template 0），occurrences 13；逐条核对仅 13 条译文各发生 1 处 `肥皂泡→泡泡`，`source_sha256`/`status`/顺序不变，残留 `肥皂泡` 0。
- 审计：字形审计（普通 `python3`，fontTools）entries 100,376 / checked_code_points **1,659,998** / missing 0（`_local/stage4/prod_v15/glyph_audit.json`）；术语审计 error 0 / warning 1（已知人工复核保留 `narrative_heroine`，`_local/stage4/prod_v15/term_audit.json`）；payload 20,335,475 B，SHA-256 `7108161211ba7a45c3cb8127fa5199eaabae8b9fa31f06eaf3a8c1d2c17c51df`。
- 构建：KZTP `_local/stage4/prod_v15/payload/kosuzu_zh_hans.bin` 10,989,722 B，SHA-256 `e46e98967320733b750ad0a4f2e4be913e4c3948154bda6981b28811a5121b3a`，source_set_id `11303635888373522011`，CRC32 `825399441`，display 82,240 / template 18,136 / protected 1,040。原生模块与 UI 贴图沿用 v14/v12（module `772d879a…`、adapter `e695cbb4…`、wrapper `7473eab2…`、font `681263c5…`、c_ui `e5801059…`、hako `eca3332a…`、m_ep `5a5addad…`、m_event `747b9210…`）。
- 本地开发 bundle `_local/stage4/prod_v15/bundle` 版本 `0.15.0-dev.2`（9 文件，manifest SHA-256 `316df367cc2e9e4fd02577abd817ce38f0673e4d13d040c528676f2d9b6be62a`）；APK `_local/stage4/prod_v15/patched_stage4_v15.apk` 122,034,426 B，SHA-256 `ebac5ce26079dd721cd921858f196d9f70a4ccdf50fc97077b2e3f2b039c4d5a`（`--feature high-fps`）：CLI verify valid=true / files_verified 9 / features `["high-fps"]` / app_label 东方弹幕神乐 Reborn / v1/v2/v3 true；apksigner v1/v2/v3 通过（证书 `078b07a2…`）。**未运行模拟器或操作真机**，待用户验收。

## 18. v16：术语统一、射击属性修正与 m_cloud 贴图（2026-12-29，开发中）

### 18.1 术语规则（局部修订，不写入历史累计 rules）

- 本地规则 `_local/stage4/prod_v16/rules.json`（6 条）：`my_space_to_personal_space`（`replace "我的空间"→"个人空间"`，`source_contains:["マイスペース"]`，layers display+template，319 条/319 处）；`yumenoshizuku_to_dew`（“梦之水滴”→“梦之露水”，`source_contains:["ユメのしずく"]`，display+template，55 条/58 处）；`yumenoshizuku_to_dew_di`（“梦之滴”→“梦之露水”，3 个源句的 `source_exact`，6 条/6 处）；`yumenoshizuku_to_dew_lu`（“梦之露”→“梦之露水”，`source_exact` 2 句，3 条/3 处）；`nakayoshi_youyi`（“好友”→“友谊”，`source_contains:["ナカヨシ"]`，display+template，20 条/22 处）；`shot_stat_to_shooting`（“镜头”→“射击”，源含 `ショット`，display+template，2 条/2 处）。`フレンド` 真实玩家好友系统与叙述性“好友”（親友/友人）保留不动；相机语境“镜头”（ベストショット/レンズ等）保留不动。
- 命令：`python3 -I tools/translation-prod/replace_terms.py --translations payload/translations/zh_Hans.json --inventory _local/stage4/prod_v8/inventory.json --rules _local/stage4/prod_v16/rules.json --out _local/stage4/prod_v16/payload/zh_Hans.json --report _local/stage4/prod_v16/replace_report.json`；输出按 1 空格缩进 + 末尾 LF 规范化后复制到 `payload/translations/zh_Hans.json`。报告：entries_scanned 100,376，entries_changed **405**（display 45 / template 360），occurrences 415。核对残留：“我的空间”0；“梦之水滴/梦之滴”0；“梦之露水”65 条/68 处；“友谊”20 条/22 处；“好友”残留 7 条（真实好友系统 2 条 + 叙述 5 条）；“镜头”残留 7 条均为相机语境；“ショット”display 与 `Shot_LB` 模板已为“射击”。

### 18.2 m_cloud 贴图与第 5 个 UI 覆盖

- 用户截图右下按钮 `キャラ選択` 定位为 `_local/ui_localization/decrypted/android_layout_m_cloud_img.xab`（49,945 B，SHA-256 `37595a41…`）中的 `btn_m_cloud_br`（120×120），渲染于 SpriteAtlas `sactx-0-512x512-ETC2-pack_m_cloud-08292b2e`（512×512，resS `CAB-ef5ddaa4b91fd450a2e72ebae95fc0b4.resS`，offset 16320，rect (288,232)）。`tools/ui-localization/localize_ui_images.py` 新增 `M_CLOUD_BUTTON`/`M_CLOUD_STYLE` 与 `--m-cloud-img`、输出 `layout_m_cloud_img.xab`、report `m_cloud_img`（apk_path `assets/layout/m_cloud/img.xab`）；译文“选择角色”，ink 18、中心 (58,89)、字色 (85,68,51)、stroke 2、max_w 92（72×18）。共 29 个 textures_changed（25 图标 + 4 横幅）。
- `layout_m_cloud_img.xab` 输出 50,631 B，SHA-256 `1dfafac2e05155de7fe5393d5e4f7b622a68a84568368a7fa921e30f7871cce1`（其余 4 个 UI 文件沿用 v12：c_ui `e5801059…`、hako `eca3332a…`、m_ep `5a5addad…`、m_event `747b9210…`）。命令参数在原 5 参数基础上加 `--m-cloud-img _local/ui_localization/decrypted/android_layout_m_cloud_img.xab`，全部输出到 `_local/stage4/prod_v16/ui_built/`。
- Native `patch_runtime.cpp` 新增第 5 个原子开关 `g_ui_m_cloud_override`/`g_ui_logged_m_cloud`；`AssetBundleProvider.IsEmbeddedBundle` 分支加入 `layout/m_cloud/img.xab`；加载日志 `ui overrides: c_ui=%s hako=%s m_ep=%s m_event=%s m_cloud=%s`。Rust bundle 新增可选角色 `ui_m_cloud_img`（`BundleRole::UiMCloudImg` → `ui/layout/m_cloud/img.xab` → `assets/layout/m_cloud/img.xab`，ZIP_STORED，UnityFS 校验），CLI 新增 `--ui-m-cloud-image`；`tests/stage3/test_stage3.py` 的 `test_optional_ui_image_bundles` 扩为 5 个 UI fixture、10 个角色/文件。

### 18.3 v16 产物与审计

- 审计：字形审计（普通 `python3`）100,376 条 / **1,660,007** 去重码点 / 缺字 0（`_local/stage4/prod_v16/glyph_audit.json`）；术语审计 error 0 / warning 1（已知人工复核保留 `narrative_heroine`，`_local/stage4/prod_v16/term_audit.json`）。payload 100,376 条（display 82,240 / template 18,136；protected 1,040），**20,335,502 B**，SHA-256 `e83a10a15296b0a5830b2cf4540474eae662be45980195030d39bf2a7184f5a1`。
- KZTP `_local/stage4/prod_v16/payload/kosuzu_zh_hans.bin` **10,989,740 B**，SHA-256 `1e564366d280fe2a2da17203d6febd3ab2ad75e6cd22abd0008f0fb5c36763a2`，source_set_id `12256390534543235218`，CRC32 `1386033010`。模块 `_local/stage2/build_native/libkosuzu_patch.so` 259,736 B，SHA-256 `dbaff4322e9cc34e132cbb3c482f65b2937d210dc07169cdceb224462026b2d1`；adapter（`e695cbb4…`）、wrapper（`7473eab2…`）、font（`681263c5…`）不变。
- 本地开发 bundle `_local/stage4/prod_v16/bundle` 版本 `0.16.0-dev`（**10 文件**，manifest SHA-256 `db2f8cd4099a2fd6a796b93f4c95d19caea14e921ca3a6d3d3703d7ba26dab1b`）；APK `_local/stage4/prod_v16/patched_stage4_v16.apk` **122,085,604 B**，SHA-256 `b7e01bf46c9aadc127fdce4a7a806095855284f15deb28028d92e67eb8c1a5f2`（`--feature high-fps`）：CLI verify valid=true / files_verified 10 / features `["high-fps"]` / app_label 东方弹幕神乐 Reborn / v1/v2/v3 true；apksigner v1/v2/v3 通过（证书 `078b07a2…`）。仓库发布版本号保持 0.14.0，未建 Release；**未运行模拟器或操作真机**，待用户验收。
- 测试：Rust workspace 4；host 100 core + 113 music-part + 19 story-script；translation-prod 40；story-prod 16；census 9；stage3 13（更新后的 optional UI 用例为 10 角色/10 文件）；adapter-gen 7；release 9。

## 19. v17：「加成值」统一与 v0.15.0 发布（2026-12-29）

- 用户决定仅统一 `補正値` 的“补正值/修正值/加成值”为“**加成值**”，其余候选暂不改。局部规则 `_local/stage4/prod_v17/rules.json`（2 条；`source_contains: ["補正値"]`；`layers: ["display","template"]`）：
  - `correction_value_bu_to_jia`：`补正值→加成值`，changed_entries 58 / occurrences 74；
  - `correction_value_xiu_to_jia`：`修正值→加成值`，changed_entries 12 / occurrences 14。
- 命令：`python3 -I tools/translation-prod/replace_terms.py --translations payload/translations/zh_Hans.json --inventory _local/stage4/prod_v8/inventory.json --rules _local/stage4/prod_v17/rules.json --out _local/stage4/prod_v17/payload/zh_Hans.json --report _local/stage4/prod_v17/replace_report.json`；输出按 1 空格缩进 + 末尾 LF 规范化后复制到 `payload/translations/zh_Hans.json`。报告：entries_scanned 100,376，entries_changed **70**（display 33 / template 37），occurrences 88；统一后“加成值”76 条/94 处，残留“补正值”“修正值”均 0。`高さ補正値の計算`→“高度补正计算”（display+template 共 2 条）不含三种完整词形，保持不动。
- 审计：字形审计 100,376 条 / **1,660,007** 去重码点 / 缺字 0（`_local/stage4/prod_v17/glyph_audit.json`）；术语审计 error 0 / warning 1（已知 `narrative_heroine`）。payload **20,335,502 B**，SHA-256 `2fb7dbc455b4cb9b1a56f37f5478a62528657dda956458ffab1f4195f1af3e05`。
- 发布构建（版本号 0.15.0，`Cargo.toml`/`Cargo.lock`/workflow `RELEASE_VERSION` 同步；README 教程示例更新为 0.15.0）：KZTP `_local/stage4/prod_v17/payload/kosuzu_zh_hans.bin` **10,989,740 B**，SHA-256 `d2f10f8a540ec20fb506aa64c4be6a7d2de1f3d7596eea01beb6fbb86efff524`，source_set_id `14596272165884831640`，CRC32 `4050036304`，display 82,240 / template 18,136 / protected 1,040。原生模块（`dbaff432…`，含 5 个 UI 覆盖）、adapter（`e695cbb4…`）、wrapper（`7473eab2…`）、font（`681263c5…`）、UI 贴图（c_ui `e5801059…`、hako `eca3332a…`、m_ep `5a5addad…`、m_event `747b9210…`、m_cloud `1dfafac2…`）沿用 v16。
- release bundle `_local/stage4/prod_v17/bundle` 版本 **0.15.0**（10 文件，manifest SHA-256 `9cb28b6267464776354569bebaf05a59704ae195e74cd24dc5b00ebe27f7c83d`）；APK `_local/stage4/prod_v17/patched_stage4_v17.apk` **122,085,546 B**，SHA-256 `8ffcb82ab7fccd3bbfd7d1827c1f2c6d0b0c421f08867b9e3318ba3036ea8a3b`（`--feature high-fps`）：CLI verify valid=true / files_verified 10 / features `["high-fps"]` / app_label 东方弹幕神乐 Reborn / v1/v2/v3 true；apksigner v1/v2/v3 通过。已按用户明确授权用 `adb -s <目标> install -r` 覆盖安装到 Android 17 真机（未卸载、未清数据、未操作界面），待用户验收。发布归档与 GitHub Release v0.15.0 见 `docs/STAGE4_PRODUCTION_REPORT.md` §24 与 Release 页面。

## 20. v18：两套下载 TMP 字体替换为上图东观体（2026-12-29，未发布）

- 目标：替换运行时下载的 `font/matissevpro.xab` 与 `font/tsukuminpr6nb.xab`（原本内嵌日文字形）为项目指定的 `上图东观体-粗体.ttf`。原版解密 bundle 放于 `_local/stage4/prod_v18/source_fonts/`；用户字体放于 `_local/stage1/STDongGuanTi-Bld.ttf`。
- 烘焙命令（需普通 `python3`，fontTools + UnityPy）：
  `python3 tools/font-baker/bake_localized_font_xab.py --profiles payload/fonts/localized_font_profiles.json --source-dir _local/stage4/prod_v18/source_fonts --font-ttf _local/stage1/STDongGuanTi-Bld.ttf --fallback-otf _local/stage1/NotoSansCJKsc-Regular.otf --translations payload/translations/zh_Hans.json --out-dir _local/stage4/prod_v18/fonts --merged-ttf _local/stage4/prod_v18/fonts/STDongGuanTi-Bld-merged.ttf`
- 结果：合并 TTF 11,449,976 B `ada0d43f4b42ef1096ecf494b1d584d09740adb21f11424b1654ecf86ad7ab1b`（448 个 Noto fallback glyphs）；字形审计 100,376 条 / 1,660,007 码点 / 缺字 0；`matissevpro.xab` 16,715,516 B `8e670e96389ac27bb9da83e8ff842c337520732f8889f5ba91c21a7e34f9213d`、`tsukuminpr6nb.xab` 5,219,138 B `a95c8176968244478a24d337ae3aa717c17098b09f60602acd7e0620edf4b0e2`。
- 覆盖与打包：`patch_runtime.cpp` 在 `IsEmbeddedBundle` hook 中增加 `font/matissevpro.xab`/`font/tsukuminpr6nb.xab` 覆盖（`asset_exists` 检测 APK 内 `assets/font/...`；日志 `font overrides:`、`font override embedded:`）；Rust `BundleRole` 新增可选 `font_matissevpro` / `font_tsukuminpr6nb`，CLI `bundle create --font-matissevpro ... --font-tsukuminpr6nb ...`；仍 ZIP_STORED。模块 261,816 B `0494183a7fbcab8e5e3821b1dc507c6db84eae4e24ce098ddd1c5fc8389e9dbf`。
- 本地开发 bundle `_local/stage4/prod_v18/bundle` `0.16.0-dev.1`（12 文件，manifest `b1da350f55ec865b2e56d80a440ef4c2ba7d6b25012dc739a57e146672036aa4`）；APK `_local/stage4/prod_v18/patched_stage4_v18.apk` 144,021,553 B `1bf5b13c1b506e8d246966f5f1a0766e8436011b19bfa518f403c112e63ad693`（含 `--feature high-fps`，与已安装的 v0.15.0 一致；verify valid、12 文件、v1/v2/v3 true；apksigner 通过）。未运行模拟器或真机，等待用户安装验收。

## 21. v19：两套下载 TMP 字体替换为极影毁片辉宋（2026-12-29，随 v0.16.0 发布）

- 目标：按用户指示将 v18 的东观体替换为用户提供的 `极影毁片辉宋.ttf`（`/Users/hakujinsorahane/Downloads/极影毁片辉宋/极影毁片辉宋.ttf`，本地副本 `_local/stage1/JiyingHuisong-Bold.ttf`，27,898,044 B，SHA-256 `0cdd47224490fc0be4240cd5839437f9ab4230354dcc9c68181edce0cc993e40`，30,542 glyphs / 30,996 cmap，family `极影毁片辉宋`，OFL 1.1）。
- 覆盖：payload 100,376 条译文的 3,923 个不同码点全部被该字体覆盖（缺字 0），故无需合并 Noto fallback；原 TTF 原样嵌入（`fallback_used=false`）；字形审计 100,376 条 / 1,660,007 去重码点 / 缺字 0。
- 烘焙命令（需普通 `python3`，fontTools + UnityPy；`--fallback-otf` 已改为可选）：
  `python3 tools/font-baker/bake_localized_font_xab.py --profiles payload/fonts/localized_font_profiles.json --source-dir _local/stage4/prod_v19/source_fonts --font-ttf _local/stage1/JiyingHuisong-Bold.ttf --translations payload/translations/zh_Hans.json --out-dir _local/stage4/prod_v19/fonts --merged-ttf _local/stage4/prod_v19/fonts/JiyingHuisong.ttf`
- 结果：`_local/stage4/prod_v19/fonts/matissevpro.xab` 26,776,658 B `76365a54065f53644c36ebe02eb3d1adde578404affb6c0434835463aa6bab4d`、`tsukuminpr6nb.xab` 12,324,853 B `268089ab2911a7e8dd4d6f49159f9396215299c11e83e7437caf26e4cbfa3467`；family `极影毁片辉宋`；bake_report `_local/stage4/prod_v19/fonts/bake_report.json`。
- 覆盖与打包沿用 v18：`patch_runtime.cpp` 的 `IsEmbeddedBundle` 字体覆盖、Rust `font_matissevpro` / `font_tsukuminpr6nb` 可选角色与 CLI 参数不变；开发 bundle `_local/stage4/prod_v19/bundle` `0.16.0-dev.2`（12 文件，manifest `8c58c40b…`），预发布 APK `_local/stage4/prod_v19/patched_stage4_v19.apk` 161,188,403 B `d58323aa…`（含 `--feature high-fps`）已按用户授权在 Android 17 真机覆盖安装成功（保留数据）。
- 发布：版本号 0.16.0（`Cargo.toml`/`Cargo.lock`/workflow 同步，提交 `46fc679`）；release bundle `_local/stage4/prod_v19/bundle_release` 版本 `0.16.0`（12 文件，manifest `378f1b7d…`）；用其重签并 verify 的本地 release APK `_local/stage4/prod_v19/patched_stage4_v19_release.apk` 161,188,402 B `9c8803fe…`（CLI/apksigner v1/v2/v3 通过）。发布包 `python3 -I scripts/release/package_release.py bundle --bundle-dir _local/stage4/prod_v19/bundle_release --version 0.16.0 --out-dir _local/stage4/prod_v19/dist` 得 `patch-bundle-0.16.0.zip` 70,382,491 B `c1cdce3a…`；三端 CLI 取自 CI run `52498559434`（四 job 成功），`package_release.py sums` 生成 `SHA256SUMS` 416 B `009ffb7e…`。GitHub Release v0.16.0 已发布（https://github.com/sorahane0227/KosuzuRebornPatch/releases/tag/v0.16.0 ，tag `v0.16.0` → `46fc679`，5 资产不含 APK）。审计 `ok=true`。


## 22. v20：高帧率严格模式（2026-12-29，开发版）

- 需求：用户希望消除选歌/进入游戏后 60→120 切换延迟，改为 App 全局锁定 120 fps。
- 原生：`core/frame_rate_policy.h` 启用时任何 `Application.set_targetFrameRate` 请求均映射为 120（关闭时不变）；`patch_runtime.cpp` 第一次调用记录 `apply high-fps strict: targetFrameRate %d -> %d`，loader 记录 `optional features: high_fps=enabled(strict 120)`；仍由 `assets/kosuzu_feature_high_fps`（27 B，`kosuzu.feature.high_fps.v1\n`）显式启用第 7 个 hook。
- 构建命令沿用 v19 角色，仅替换 module：`bundle create ... --module _local/stage2/build_native/libkosuzu_patch.so --bundle-version 0.17.0-dev.1 --out _local/stage4/prod_v20/bundle --force`，再 `patch <原版APK> --bundle _local/stage4/prod_v20/bundle --output _local/stage4/prod_v20/patched_stage4_v20_highfps.apk --key _local/stage3/stage3_real_key.json --feature high-fps --force`。
- 结果：模块 261,056 B `f0b91c10…`；bundle manifest `40b4f9df…`（12 文件）；APK 161,188,110 B `12068435…`（verify valid、features `["high-fps"]`、v1/v2/v3 true、apksigner 通过）；译文/KZTP/UI/字体未变。测试：host 100+113+19、Rust 4、stage3 14、adapter-gen 7 通过。未实机验证。


### 22.1 v0.17.0 发布记录（2026-12-29）

- 版本号 0.17.0 提交 `3a1a3e2`；release bundle `_local/stage4/prod_v20/bundle_release`（12 文件，manifest `65e56a10…`）；本地 release APK `64f46780…`（161,188,109 B，含 `--feature high-fps`，CLI/apksigner v1–v3 通过，不发布 APK）；真机安装预发布 APK `12068435…` 并启动，日志 `optional features: high_fps=enabled(strict 120)`、`apply high-fps strict: targetFrameRate 100 -> 120`、`hooks=7`，用户确认可以 release。
- `scripts/release/package_release.py bundle --bundle-dir _local/stage4/prod_v20/bundle_release --version 0.17.0 --out-dir _local/stage4/prod_v20/dist` 生成 `patch-bundle-0.17.0.zip` 70,382,273 B `351ae786…`（18 条目，不含 APK）；三端 CLI 取自 CI run `52524626983`（四 job 成功）：linux 787,357 B `32fc325c…`、macOS 1,344,440 B `51f3d7cd…`、Windows 684,593 B `229926ab…`；`package_release.py sums` 生成 `SHA256SUMS` 416 B `e4c7261f…`；`audit_release.py` 结果 `ok=true`。
- GitHub Release v0.17.0 已发布：https://github.com/sorahane0227/KosuzuRebornPatch/releases/tag/v0.17.0 （tag `v0.17.0` → `3a1a3e2`）。测试：Rust 4、host 100+113+19、stage3 14、adapter-gen 7、release 9 全部通过。
