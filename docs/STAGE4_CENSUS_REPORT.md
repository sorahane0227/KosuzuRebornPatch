# Stage 4 远程文本普查报告（First Gate）

- 日期：2026-12-27
- 状态：**普查完成，分类与范围已由用户确认（2026-12-27，见 §8）；正式翻译生产（主机侧）已完成（见 `docs/STAGE4_PRODUCTION_REPORT.md`），设备回归待执行**
- 对应计划：`docs/DEVELOPMENT_PLAN.md` §5.1.1 / Stage 4“远程文本普查第一道闸门”
- 数据来源：模拟器 `kosuzu_api34` 的本地合法热更新缓存（当前 master 数据）；只复制/解析本地文件，未修改游戏目录、缓存、tar 或网络
- 工具：`tools/census/master_census.py`（仅 Python 标准库）；脱敏统计输出 schema `kosuzu.master_census.v1`
- 原始字符串/明文快照只保存在 gitignored 的 `_local/stage4/census/`；本报告和仓库提交**不含**任何完整原版文本串、解密密钥、tar、二进制资源

## 1. 结论摘要

1. 远程热更新 master 中共有 **589 个 `.raw` FlatBuffer 表**（来自当前缓存 tar）。本次精确解析了 5 张消息/错误映射表，并用通用 FlatBuffer 字符串扫描覆盖其余表。
2. 消息表中：
   - 条目总数：**30,329**
   - 非空文本字段：**23,374**
   - 全部唯一非空值（含非日文）：**13,522**
   - 含日文的值（按行）：**21,782 行**
   - 5 表去重后的日文唯一值：**12,650 条 / 250,251 全字符**
3. 对全部 589 个 `.raw` 做字符串扫描：
   - **68** 个文件含日文
   - 日文出现次数：**28,084 次 / 582,490 全字符**
   - 全量唯一日文值：**17,484 条 / 400,061 全字符 / 316,138 日文字符**
   - 其中仅出现在非消息表（raw-only）的新增唯一值：**4,834 条 / 149,810 全字符**
4. 按字段形态与来源分类后，**可直接进入简体中文翻译范围的唯一值约 15,617 条 / 379,827 全字符 / 301,435 日文字符**：
   - UI/系统/帮助：**2,432 条 / 73,329 全字符**
   - 剧情/角色台词/风味文本：**6,271 条 / 205,197 全字符**
   - 社交分享/推文叙事：**1,960 条 / 18,903 全字符**
   - 图鉴/任务/道具/技能/商店等内容元数据：**4,954 条 / 82,398 全字符**
5. 普查阶段隔离、不计入原始可翻译量的项目（用户确认后的归属见 §8 及上方口径调整）：
   - 严格受保护专有名词：**1,040 条唯一值 / 13,560 全字符**（歌曲名、原曲名、社团、作词/编曲/歌手等 Music_Part、插画作者、谱面作者等）
   - 待确认的声优/演员名：**89 条**
   - 待确认的活动 bot 展示名：**125 条**
   - 读音/Yomi 辅助字段：**606 条**
   - 明显的内部/非展示测试名与占位符：**7 条**

> 用户确认后的口径调整（2026-12-27）：声优/演员名 89 条与活动 bot 展示名 125 条纳入可翻译；读音/Yomi 606 条保留原样、内部/非展示 7 条排除。调整后可翻译候选为 **15,831 条 / 380,667 全字符 / 302,265 日文字符**；`Music_PartN_N` 另按「只译角色前缀、姓名与分隔符原样」处理（前缀词表待 Stage 4 抽取，不把这些整串计入新的 display 条目）。社交推文 1,960 条降优先级；Ruby 注音 95 条单独批次；剧情/语音后于 UI/内容元数据。
6. 受保护值与非受保护字段存在**跨字段精确重值 21 个**，以及**309 条可翻译值包含受保护子串**。因此翻译/构建流水线必须继续做字段级保护、整串白名单和碰撞审计；不能简单全局按字符串替换。
7. 高重复率明显：5 张消息/错误表合计的 21,782 个日文行对应 15,617 条左右去重后可翻译字符串（还含 raw-only 表内复用）。正式翻译前应建立**源文哈希/字段上下文**的复用表，而不是逐行重复翻译。
8. 用户已确认的处理口径见 §8；正式翻译生产/差异流水线按该口径与批次优先级执行，不把本报告当作“所有字符串同时全量开翻”的授权。

## 2. 数据来源与解密/提取说明（仅方法，不含密钥）

- 来源为模拟器游戏外置数据目录下 `files/data/4/41/83/0b/830b1953386ff8f89754adb3de7d989c506be4e0`（1,343,248 B，sha256 `514f422817b423a23e8c82731ccd078f6aa11655bf4a8fcfa445079e8c9ec628`）。
- 该项在本地缓存中的格式对应 `MasterDataProvider` 的 master tar 下载缓存：外层 LightWeightEncryptor（key registry id 2003，`DownloadOption & 0xfff` 作为 salt）→ Rijndael/AES-128-CBC（key registry id 1501，PBKDF2-HMAC-SHA1 117 轮）→ gzip → POSIX tar。
- 解密后 tar：6,092,800 B，sha256 `eb5828ca7485c579c1c40b8a39957e13a7de06a3d0d30f5dae01188fd237c778`，含 **590** 个成员：589 个 `.raw` 表 + `SchemaHash.json`（13,914 B）。
- 仅将 tar 解压到本地 `_local/stage4/census/master_extracted/` 供统计；未写回设备缓存，也未替换任何 master/资产。
- 解密密钥、口令、数据库和原始字符串均不写入仓库或本报告。

## 3. 消息/错误映射表精确统计

解析方式：对 `MessageMap*.raw` 和 `ErrorMessage.raw` 使用 FlatBuffer `D4AO` 根表→entry 向量→slot 1/2 字符串精确读取。  
列说明：条目数 = 表记录行数；非空字段 = 有文本的字段数（`ErrorMessage` 每行有 title/message 两个展示字段）；日文行 = 至少一个字段匹配日文正则的记录/字段行数；唯一日文 = 去重后的日文值条数；全字符 = 字符串总长度（含标签、空白）；日文唯一全字符 = 唯一日文值总长度。

| 映射表 | 条目数 | 非空字段 | 日文行 | 唯一日文 | 唯一日文全字符 | 日文行全字符 |
|---|---:|---:|---:|---:|---:|---:|
| `MessageMap.raw` | 27,890 | 20,926 | 19,515 | 10,779 | 200,481 | 357,486 |
| `MessageMap-Menu.raw` | 2,224 | 2,223 | 2,049 | 1,866 | 37,475 | 38,912 |
| `MessageMap-Refund.raw` | 9 | 9 | 5 | 5 | 3,322 | 3,322 |
| `MessageMap-Rom.raw` | 196 | 196 | 193 | 178 | 9,988 | 10,084 |
| `ErrorMessage.raw` | 10 | 20 | 20 | 14 | 457 | 475 |
| **合计（未跨表去重）** | **30,329** | **23,374** | **21,782** | — | — | **410,279** |

跨 5 表去重（日文唯一值）：**12,650 条 / 250,251 全字符**。

- `MessageMap-Rom.raw` 的 196 条与 APK 内本地 Rom 映射同源同规模；远程热更新另外提供 Menu/主表/Refund/Error。
- `ErrorMessage.raw` 的 slot1（`ErrorTitle`）和 slot2（`ErrorMessage`）都按展示文本统计（不是 label/value 关系）。
- 非日文唯一值 872 条（如纯 ASCII、数字、URL 等）未计入翻译量。

## 4. 全量 raw 表字符串扫描（含非消息表）

工具对 589 个 `.raw` 采用只读的 `u32 length + UTF-8 + NUL` 候选字符串扫描，并与 5 张消息表的精确解析交叉核对。该扫描用于估算其余 master 表的文本规模；非消息表可能混入内部字段/编辑器名/URL 等候选，已在分类中保守处理。

### 4.1 汇总

| 指标 | 数值 |
|---|---:|
| 扫描 `.raw` 文件数 | 589 |
| 含日文候选的文件 | 68 |
| 日文候选出现次数 | 28,084 |
| 出现次数全字符 | 582,490 |
| 全量唯一日文值 | 17,484 |
| 全量唯一日文全字符 | 400,061 |
| 全量唯一日文字符（仅日文匹配字符） | 316,138 |
| 仅非消息表新增的唯一日文值（raw-only） | 4,834 |
| raw-only 全字符 | 149,810 |
| raw-only 日文字符 | 124,468 |

> raw-only 的 4,834 条由 `17,484 - 12,650` 得到；按文件新增数相加为 4,835，是因为 `Boss.raw` 与 `Danmaku.raw` 的同一短占位符跨文件去重后只计一次。

### 4.2 raw-only 分类明细

| 分类 | 唯一值 | 全字符 | 日文字符 |
|---|---:|---:|---:|
| 剧情/角色台词（story_dialogue） | 4,698 | 136,084 | 116,014 |
| UI/系统帮助（ui_system_help） | 4 | 13,196 | 7,948 |
| 待确认 bot 展示名（pending_raid_bot_names） | 125 | 462 | 453 |
| 内部/非展示（internal_non_display） | 7 | 68 | 53 |
| **合计** | **4,834** | **149,810** | **124,468** |

### 4.3 产生 raw-only 字符串的文件

| 文件 | 分类 | 日文出现次数 | 文件内唯一日文 | 新增唯一值 | 新增全字符 |
|---|---|---:|---:|---:|---:|
| `CharacterVoiceMotionText-2.raw` | story_dialogue | 3,960 | 3,959 | 3,959 | 121,809 |
| `CharacterVoiceMotionText-1.raw` | story_dialogue | 744 | 740 | 530 | 8,674 |
| `CharacterParameter.raw` | story_dialogue | 372 | 360 | 204 | 5,519 |
| `BingoCharacterMessage.raw` | story_dialogue | 10 | 10 | 5 | 82 |
| `GpxTemplate-1.raw` | ui_system_help | 4 | 4 | 4 | 13,196 |
| `EventRaidBot-1.raw` | pending_raid_bot_names | 128 | 128 | 125 | 462 |
| `BarrageData.raw` | internal_non_display | 97 | 96 | 6 | 63 |
| `Boss.raw` | internal_non_display | 93 | 1 | 1 | 5 |
| `Danmaku.raw` | internal_non_display | 1 | 1 | 1 | 5 |

其余 59 个含日文候选的 raw 文件（如 `Emblem.raw`、`Music.raw` 所在消息字段以外的表、`EventInfo-*.raw`、`TutorialAdv.raw` 等）中的日文串全部与消息表值重叠，不增加新的唯一源文；这类重叠反映同一文本既在消息表被引用、也在业务表中存有源文。

### 4.4 关键原始表的字段判断

- `CharacterVoiceMotionText-1/2.raw`：字段为 `ID, CharacterID, ConditionID, MotionID, FaceID, VoiceTypeID, VoiceID, VoiceText, MouceOff`；`VoiceText` 是角色语音字幕/台词，是最大新增文本源（3,959 条新串、约 12 万全字符）。
- `CharacterParameter.raw`：含 `MenuText1..4`、`Voice1..4` 等；raw-only 204 条主要是角色菜单台词。
- `GpxTemplate-1.raw`：4 条超长规则/帮助文档，共 13,196 全字符，含 `$FreeSizeImage`、`$GachaBanner` 等模板指令。
- `EventRaidBot-1.raw`：128 条 `DispName`，125 条新增；属于活动 bot/随机展示名，是否展示及如何本地化需确认。
- `BarrageData.raw`：新增 6 条是内部测试/编辑器名；`Boss.raw`/`Danmaku.raw` 是同一短占位符（非展示文本）；均不应直接进入展示翻译。
- `Music.raw` 本身没有新增展示字符串；歌曲展示字段实际在 `MessageMap.raw` 的 `Music_*` label 下，`MusicScore.raw` 只有 ID/等级等字段。

## 5. 分类统计与工作量拆分

分类优先级（保证每条唯一源文只归入一个主分类）：

`protected` > `pending_voice_actor_names` > `pending_raid_bot_names` > `aux_reading` > `internal_non_display` > `ui_system_help` > `story_dialogue` > `tweets_narrative` > `content_metadata` > `unclassified_raw`

其中 `protected` 为字段级核心保护；`Character_ActorName_N` 作为待确认声优/演员名单列；含 `Yomi` 的字段除歌曲保护字段外归入读音辅助；消息/错误映射表中非 `MessageMap` 的四张表全部视为 UI/系统帮助；其余按字段名规则与 raw 文件规则归类。

| 分类 | 唯一值 | 全字符 | 日文字符 | 日文行（消息表） | 行全字符 | 行日文字符 |
|---|---:|---:|---:|---:|---:|---:|
| 受保护原文 `protected` | 1,040 | 13,560 | 8,203 | 2,176 | 26,078 | 14,754 |
| 待确认声优/演员名 | 89 | 378 | 377 | 91 | 384 | 383 |
| 待确认活动 bot 名 | 125 | 462 | 453 | 0 | 0 | 0 |
| 读音辅助 `aux_reading` | 606 | 5,766 | 5,617 | 1,417 | 11,851 | 11,672 |
| 内部/非展示 | 7 | 68 | 53 | 0 | 0 | 0 |
| UI/系统/帮助 | 2,432 | 73,329 | 52,139 | 3,848 | 89,537 | 69,574 |
| 剧情/角色台词 | 6,271 | 205,197 | 176,246 | 1,707 | 75,762 | 66,169 |
| 社交推文/叙事 | 1,960 | 18,903 | 18,044 | 1,960 | 18,903 | 18,044 |
| 内容元数据 | 4,954 | 82,398 | 55,006 | 10,583 | 187,764 | 116,884 |
| **合计** | **17,484** | **400,061** | **316,138** | **21,782** | — | — |

- 可翻译四类合计：**15,617 条 / 379,827 全字符 / 301,435 日文字符**。
- 按日文字符占比：剧情 58.5%、内容元数据 18.3%、UI/帮助 17.3%、社交推文 6.0%。
- 翻译总量应以**去重后的唯一源文**估算，不能直接按消息表 21,782 个日文行或全量 23,374 个非空字段逐行计费；消息表内部已有大量相同值复用（例如技能/被动描述、商店商品名、任务说明等）。

### 5.1 主要工作量字段（按唯一全字符排序，前 24）

| 字段形态（shape） | 分类 | 总行数 | 日文行 | 唯一日文 | 唯一全字符 | 日文行全字符 |
|---|---|---:|---:|---:|---:|---:|
| `Card_FlavorText_N` | story | 498 | 498 | 443 | 41,134 | 46,854 |
| `Tweet_Title_N` | tweets | 1,937 | 1,937 | 1,937 | 18,407 | 18,407 |
| `Episode_Title_N` | content | 1,473 | 1,469 | 1,469 | 16,023 | 16,023 |
| `Mission_N_Description_N` | content | 1,585 | 1,585 | 725 | 14,772 | 28,243 |
| `Card_Name_N` | content | 498 | 498 | 479 | 9,134 | 9,589 |
| `Character_LoginMessageN_N` | story | 550 | 550 | 547 | 9,044 | 9,069 |
| `Heroine_FlavorText_N` | story | 90 | 90 | 90 | 8,531 | 8,531 |
| `ShopProduct_N_ProductName_N` | content | 1,663 | 1,663 | 697 | 7,652 | 17,531 |
| `Music_PartN_N` | protected | 1,174 | 969 | 425 | 7,310 | 15,128 |
| `ExpeditionMission_Name_N` | content | 410 | 410 | 390 | 5,681 | 5,934 |
| `ActiveSkill_Description_N` | content | 43 | 43 | 39 | 5,326 | 5,798 |
| `Emblem_Description_N` | content | 595 | 595 | 245 | 4,424 | 10,603 |
| `Card_SecondName_N` | content | 498 | 487 | 362 | 4,153 | 5,278 |
| `PassiveSkill_Description_N` | content | 263 | 263 | 25 | 4,137 | 41,894 |
| `ImageHelp_Description_N` | ui | 522 | 522 | 84 | 4,006 | 23,901 |
| `Character_NameDispText_N` | content | 96 | 96 | 95 | 3,529 | 3,575 |
| `PassiveSkill_Name_N` | content | 263 | 263 | 263 | 3,513 | 3,513 |
| `SpotObject_ReconstructionMesssage_N` | story | 175 | 175 | 175 | 3,258 | 3,258 |
| `Heroine_MenuTextN_N` | story | 159 | 159 | 159 | 2,879 | 2,879 |
| `Music_Title_N` | protected | 239 | 177 | 174 | 2,540 | 2,593 |
| `GenericItem_HeroineFragment_Description_N` | content | 98 | 98 | 92 | 2,388 | 2,464 |
| `SpotObjectItem_NameYomi_N` | aux | 269 | 269 | 261 | 2,305 | 2,369 |
| `Card_GachaMessage_N` | story | 171 | 171 | 114 | 2,246 | 2,932 |
| `TutorialAdv_Msg_N` | ui | 75 | 75 | 69 | 1,936 | 1,980 |

### 5.2 剧情/角色台词字段（可翻译量最大）

| 字段 | 总行数 | 日文行 | 唯一日文 | 唯一全字符 | 日文行全字符 |
|---|---:|---:|---:|---:|---:|
| `Card_FlavorText_N` | 498 | 498 | 443 | 41,134 | 46,854 |
| `Character_LoginMessageN_N` | 550 | 550 | 547 | 9,044 | 9,069 |
| `Heroine_FlavorText_N` | 90 | 90 | 90 | 8,531 | 8,531 |
| `SpotObject_ReconstructionMesssage_N` | 175 | 175 | 175 | 3,258 | 3,258 |
| `Heroine_MenuTextN_N` | 159 | 159 | 159 | 2,879 | 2,879 |
| `Card_GachaMessage_N` | 171 | 171 | 114 | 2,246 | 2,932 |
| `Spot_MapFlavorText_N` | 32 | 32 | 24 | 1,680 | 1,744 |
| `Spot_FirstFlavorText_N` | 32 | 32 | 21 | 341 | 495 |

加上 raw-only 的 `CharacterVoiceMotionText` / `CharacterParameter` / `BingoCharacterMessage`（4,698 条 / 136,084 全字符）构成本阶段最大文本块；用户确认先做 UI/内容元数据，剧情/语音字幕作为后续批次。

### 5.3 UI/帮助字段（前 12）

| 字段 | 总行数 | 日文行 | 唯一日文 | 唯一全字符 | 日文行全字符 |
|---|---:|---:|---:|---:|---:|
| `ImageHelp_Description_N` | 522 | 522 | 84 | 4,006 | 23,901 |
| `TutorialAdv_Msg_N` | 75 | 75 | 69 | 1,936 | 1,980 |
| `ImageHelp_Name_N` | 522 | 522 | 123 | 1,624 | 7,560 |
| `SortFilterString_Name_N` | 335 | 315 | 139 | 609 | 1,191 |
| `DownloadBG_Description_N` | 4 | 4 | 4 | 574 | 574 |
| `TutorialRGame_Msg_N` | 16 | 16 | 15 | 485 | 497 |
| `TransitionID_Name_N` | 42 | 42 | 42 | 290 | 290 |
| `GachaTicketType_Description_N` | 5 | 5 | 5 | 159 | 159 |
| `MissionTypeID_Name_N` | 12 | 12 | 12 | 79 | 79 |
| `SelectTicketType_Description_N` | 2 | 2 | 2 | 72 | 72 |
| `GachaProductType_Name_N` | 8 | 8 | 8 | 65 | 65 |
| `ShopCategoryID_Name_N` | 14 | 13 | 13 | 65 | 65 |

`MessageMap-Menu` / `Refund` / `Rom` / `ErrorMessage` 的所有非空日文行也已计入 UI 分类（共 2,267 个日文行字段，见 §3 表）。`GpxTemplate-1.raw` 的 4 条长帮助为 raw-only，已计入 UI 总量。

### 5.4 高重复字段（示例）

| 字段 | 总行数 | 日文行 | 唯一日文 | 说明 |
|---|---:|---:|---:|---|
| `PassiveSkill_Description_N` | 263 | 263 | 25 | 大量重复/模板复用，日文行全字符 41,894 |
| `ShopProduct_N_ProductName_N` | 1,663 | 1,663 | 697 | 商品名复用 |
| `Mission_N_Description_N` | 1,585 | 1,585 | 725 | 任务说明复用 |
| `Emblem_Description_N` | 595 | 595 | 245 | 纹章说明复用 |
| `SpotObjectItem_Description_N` | 269 | 269 | 2 | 接近完全复用 |
| `ClubObjectItem_Description_N` | 139 | 139 | 2 | 接近完全复用 |
| `VC_Description_N` | 18 | 18 | 1 | 单模板复用 |
| `ClubTheme_Description_N` | 16 | 16 | 1 | 单模板复用 |

## 6. 受保护专有名词审计

### 6.1 受保护字段明细（按用户 m01924 规则）

| 字段形态 | 日文行 | 唯一值 | 唯一全字符 | 唯一日文字符 |
|---|---:|---:|---:|---:|
| `Music_Title_N`（歌曲名） | 177 | 174 | 2,540 | 1,538 |
| `Music_TitleYomi_N`（歌曲名读音） | 239 | 140 | 1,841 | 1,722 |
| `Music_OriginalName_N`（原曲名） | 50 | 1 | 26 | 2 |
| `Music_Circle_N`（编曲者/社团） | 109 | 42 | 498 | 321 |
| `Music_PartN_N`（作词/编曲/歌手等角色+姓名混合串） | 969 | 425 | 7,310 | 3,530 |
| `Music_Vocal_N`（歌手名） | 74 | 41 | 374 | 254 |
| `Music_IllustratorName_N`（音乐插画作者） | 150 | 101 | 453 | 433 |
| `Card_IllustratorName_N`（卡牌插画作者） | 311 | 139 | 655 | 533 |
| `Heroine_IllustratorName_N`（角色插画作者） | 90 | 15 | 100 | 83 |
| `CreaterName_CreaterName_N`（推断为谱面作者/creator 名称） | 7 | 7 | 29 | 29 |
| **合计（跨字段去重）** | **2,176** | **1,040** | **13,560** | **8,203** |

> 各字段唯一值直接相加会大于合计（同一受保护字符串可能同时出现在多个受保护字段），因此唯一值/字符合计按跨字段去重口径；行数合计 2,176 为各字段日文行数之和，两者口径不同。

说明：
- `Music_PartN_N` 的值是角色前缀和创作者名混合的整串（如作词者/编曲者/Vocal/具体乐器 + 姓名）；按当前政策整串保持原文，因此角色前缀本身也不会翻译。若希望只翻译角色前缀而保持姓名字节不变，需要拆分规则和额外审计，属待确认事项（见 §8）。
- `CreaterName_CreaterName_N` 的字段名来自消息表推断（`MusicEntry`/`MusicModel` 有 `CreaterNo`/`CreaterName`），当前版本无独立 `CreaterName.raw`；保守按谱面作者保护，需后续真机显示确认。
- `Character_ActorName_N`（91 行 / 89 唯一 / 378 全字符）**不在**用户列出的受保护清单内，单列为待确认声优/演员名；本报告暂不把它计入可翻译量。

### 6.2 碰撞审计结果

1. **跨字段精确重值（raw 层面）**：**21 个唯一受保护值**同时出现在非受保护消息字段中（按 shape 对统计出现 22 对）：
   - `Music_Title_N -> Card_SecondName_N`：16
   - `Music_Title_N -> SpellCard_Name_N`：4
   - `Heroine_IllustratorName_N -> BookVoiceInfo_Name_N`：1
   - `Music_TitleYomi_N -> Card_SecondName_N`：1
   这些值在主分类中优先归入 `protected`；显示层/翻译流水线必须将其视为全局禁译值，即使同一文本出现在 `SpellCard_Name` 等其它字段也不能翻译。
2. **子串碰撞**：可翻译唯一值中有 **309 条**包含长度 >= 2 的受保护值作为子串：
   - 内容元数据 191
   - 剧情/台词 85
   - 社交推文 14
   - UI/系统/帮助 19
   显示层精确匹配不会误改独立文本，但翻译记忆/机翻辅助/QA 必须告警；正式翻译建议保持这些子串原文或人工审核。
3. **同一唯一值的多来源分类重叠**（消息表字段间）：
   - `content_metadata + protected`：30
   - `content_metadata + tweets_narrative`：338
   - `content_metadata + ui_system_help`：44
   - `aux_reading + content_metadata`：6
   - `pending_voice_actor_names + protected + ui_system_help`：1
   这些重叠会造成“同一源文在不同上下文含义/是否可译不同”的问题。当前 KZTP display 是按源文哈希精确匹配的显示层表；后续翻译生产必须决定是否增加上下文/字段作用域，不能把 338 条跨内容与推文的值盲目合并成同一译文而不审查。

## 7. 文本格式与排版风险统计（可翻译 15,617 条）

| 特征 | 条数 | 处理要点 |
|---|---:|---|
| 含换行 `\n` | 6,164 | 保留人工换行/段落，不得随意压成单行 |
| 含 `<...>` 标签 | 459 | 多为 TMP 富文本标签；需保留结构/标签数量与顺序 |
| 含 `{...}` 占位符 | 350 | 与现有模板验证规则相关；保持占位符绑定 |
| 含 printf `%s`/`%d` 等 | 0 | 未发现 |
| 含 `@数字` | 30 | 自定义颜色/动画/占位令牌，需保留 |
| 含 `?数字` | 130 | 开关/条件令牌，需保留 |
| 含 `$Directive` | 4 | 主要在 Gpx 模板规则文本中，不可丢失 |
| 含全角空格 `U+3000` | 434 | 排版字符，按原样保留策略 |

高频标签模式（归一化后的出现次数，前 24 种中的主要项）：

- `<color_ed_?N>` 241、`<color_st_?N>` 241（PassiveSkill 自定义颜色标签，数字被归一化为 `N`）
- `</color>` 191、`<align="left">` 149
- `</style>` 136、`<style=pN>` 136（`Character_NameDispText_N` 的注音/ruby 结构）
- `<color=#eeNc>` 119、`<sprite=N>` 99、`<color=#ffN>` 60
- `</size>` 53、`</indent>` 47、`<indent=N%>` 47、`<size=N>` 38
- `<color_ed_@N>` 25、`<color_st_@N>` 25、`<size=N%>` 18

长度分布（去重可翻译值）：

| 长度区间（全字符） | 条数 | 全字符合计 |
|---|---:|---:|
| 1–10 | 4,160 | 28,808 |
| 11–25 | 6,285 | 104,849 |
| 26–50 | 4,274 | 139,946 |
| 51–100 | 627 | 50,724 |
| 101–300 | 255 | 32,560 |
| 301–1000 | 9 | 4,388 |
| >1000 | 7 | 18,552 |

- 最长可翻译串 6,734 全字符；>1000 字符的 7 条全部属于 Gpx/长帮助文本。
- 短串（<=25）占 10,445 条（约 67% 条数但只占约 35% 字符）；长文和剧情文本占总字符大部分，排期时应分开估算 UI 短词翻译与长文/剧情翻译。

## 8. 分类与范围问题（2026-12-27 用户已确认）

以下项目在普查中单独隔离；用户已按编号确认如下处理：

1. **声优/演员名（`Character_ActorName_N`，89 条唯一 / 91 行）**：**用户确认：可以翻译**（纳入可翻译量，不再按待确认名单隔离）。
2. **活动 bot 展示名（`EventRaidBot-1.raw`，125 条新增）**：**用户确认：翻译**（纳入可翻译量）。
3. **社交推文/叙事（`Tweet_Title_N` 1,937 + `SpotVisit_FirstTweetText_N` 23 = 1,960 条）**：**用户确认：翻译，但优先级降低**。
4. **读音/Yomi 辅助字段（606 条）**：**用户确认：保留原样（不翻译）**。
5. **内部/非展示 7 条（BarrageData 测试名等）**：**用户确认：排除**。
6. **`Character_NameDispText_N`（95 条 / 3,529 全字符）**：**用户确认：单独批次**（保留 `<style=pN>…</style>` ruby 结构/重排标签后处理，不与普通 UI 批次混合）。
7. **`Music_PartN_N` 角色前缀**：**用户确认：允许拆分，只译角色前缀**。处理规则：仅按已审核分隔符（`：` / `:` 等，Stage 4 验证实际分布）拆为「角色前缀 + 分隔符 + 姓名」；只替换前缀为审核过的简体中文角色词；姓名后缀、分隔符及顺序原样保留；无法识别前缀或无分隔符时整串保持原文并进入漂移报告；禁止对整串做子串/正则替换。
8. **剧情/语音字幕范围**：**用户确认：先 UI/内容元数据，后剧情**。剧情 + CV 台词（约 6,271 唯一值 / 20.5 万全字符）保留在后续批次，不在首批翻译中全量铺开。
9. **WebView/服务器动态公告/图片字**：**用户确认：不考虑**（不纳入本次本地化采集/翻译范围）。

## 9. 后续流程（按用户确认的口径）

> 进度（2026-12-27）：以下流程的主机侧实现与全量翻译生产已完成，详见 `docs/TRANSLATION_WORKFLOW.md` 与 `docs/STAGE4_PRODUCTION_REPORT.md`；设备侧回归与热更新增量仍按本节机制执行。

- **翻译生产前**：按 §8 已确认的分类表建立“字段上下文 + 源文哈希”的复用/审校清单和受保护值禁译表；`Music_PartN_N` 先抽取并审核角色前缀词表及分隔符形态，Ruby 注音单列批次；把 21 个精确重值、309 个子串碰撞、338 个跨内容/推文重叠作为首轮 QA 规则。
- **翻译包**：优先从 UI/系统/帮助、核心内容元数据开始，与现有 KZTP v1 的 display/template 双层模型对齐；模板字符串只在固定标签层翻译，源文哈希与模板绑定规则保持；剧情/推文可分批增量加入。
- **热更新适配**：按已确认方案保留本地私有 raw 快照（当前 `snapshot_20261227.json` 仅在 `_local/`），后续快照只对比字段/唯一值/占位符/受保护碰撞变化，再生成增量待译清单；不修改游戏 cache/tar，不重新引入网络依赖。
- **测试与报告**：本次新增 `tools/census/master_census.py` 与合成夹具测试 `tests/census/`；回归命令 `bash tests/census/run_census_tests.sh`，仅使用合成字符串，不携带原版文本。

## 10. 局限性与复现

- 本报告是对当前本地缓存快照的一次性统计，不代表未来版本；热更新内容需重新运行工具并做前后差异。
- 非消息表的通用扫描可能包含内部标签/非展示字符串；已按文件名和字段保守分类，并按用户 2026-12-27 确认的口径确定纳入/排除（见 §8）。
- 语言/字符统计仅基于字符形态，不等同于人工语义审核；同一源文跨字段的上下文意义仍需翻译审校。
- 工具要求提取目录含恰好 589 个 `.raw`（另含 `SchemaHash.json`）；原始目录和快照位于 gitignored `_local/stage4/census/`，不随仓库或发布分发。
- 验证：`python3 -I tests/census/test_master_census.py` 9 项通过；真实数据脱敏统计见 `_local/stage4/census/census_stats.json`（本地，不入库）。
