// Host-side tests for the reviewed Music_Part role-prefix rule.
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include <string>

#include "music_part.h"

static int g_failures = 0;
static int g_checks = 0;

#define CHECK(condition)                                                           \
    do {                                                                           \
        ++g_checks;                                                                \
        if (!(condition)) {                                                        \
            ++g_failures;                                                          \
            fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #condition);   \
        }                                                                          \
    } while (0)

static std::u16string u16(const char16_t* text) {
    return std::u16string(text);
}

static bool translate(const std::u16string& source, std::u16string* out) {
    uint16_t buffer[512];
    uint32_t len = 0;
    const bool ok = kosuzu::translate_music_part(
        reinterpret_cast<const uint16_t*>(source.data()),
        static_cast<uint32_t>(source.size()), buffer, 512, &len);
    if (ok) out->assign(reinterpret_cast<const char16_t*>(buffer), len);
    return ok;
}

static bool label_match(const std::u16string& label) {
    return kosuzu::is_music_part_label(
        reinterpret_cast<const uint16_t*>(label.data()),
        static_cast<uint32_t>(label.size()));
}

static void expect_translation(const char16_t* source, const char16_t* expected) {
    std::u16string out;
    CHECK(translate(u16(source), &out));
    CHECK(out == u16(expected));
}

static void expect_no_translation(const char16_t* source) {
    std::u16string out = u16(source);
    CHECK(!translate(u16(source), &out));
    CHECK(out == u16(source));
}

int main() {
    CHECK(label_match(u"Music_Part1_1"));
    CHECK(label_match(u"Music_Part4_9976"));
    CHECK(label_match(u"Music_Part11_12345"));
    CHECK(!label_match(u""));
    CHECK(!label_match(u"Music_Part"));
    CHECK(!label_match(u"Music_Part_1"));
    CHECK(!label_match(u"Music_Part1"));
    CHECK(!label_match(u"Music_Part1_"));
    CHECK(!label_match(u"Music_PartX_1"));
    CHECK(!label_match(u"Music_Part1_X"));
    CHECK(!label_match(u"Music_Part1_1_2"));
    CHECK(!label_match(u"music_part1_1"));
    CHECK(!label_match(u"XMusic_Part1_1"));

    expect_translation(u"編曲者：ACTRock", u"编曲：ACTRock");
    expect_translation(u"作詞者：96", u"作词：96");
    expect_translation(u"ボーカル：3L", u"主唱：3L");
    expect_translation(u"Vocal：あやぽんず＊", u"主唱：あやぽんず＊");
    expect_translation(u"A.Guitar：中嶋康孝", u"原声吉他：中嶋康孝");
    expect_translation(u"E.Guitar：佐々木正明", u"电吉他：佐々木正明");
    expect_translation(u"原曲:童祭 ～Innocent Treasures/ZUN", u"原曲:童祭 ～Innocent Treasures/ZUN");
    expect_translation(u"原曲作曲者：ZUN", u"原曲作曲：ZUN");
    expect_translation(u"ギター：Josh", u"吉他：Josh");
    expect_translation(u"Guitar:あをき", u"吉他:あをき");
    expect_translation(u"Bass:鷹", u"贝斯:鷹");
    expect_translation(u"ベース：Pira", u"贝斯：Pira");
    expect_translation(u"Violin：室屋光一郎、小寺里奈", u"小提琴：室屋光一郎、小寺里奈");
    expect_translation(u"Viola：萩谷金太郎、千原正裕\u3000Cello：水野由紀",
                       u"中提琴：萩谷金太郎、千原正裕\u3000Cello：水野由紀");
    expect_translation(u"ボイス：quim", u"人声：quim");
    expect_translation(u"演奏：AWOKI(Guitar)", u"演奏：AWOKI(Guitar)");
    expect_translation(u"Chorus：秀三", u"和声：秀三");
    expect_translation(u"コーラス：しゃばフレンズ(miko、七誌、コバヤシユウヤ)",
                       u"和声：しゃばフレンズ(miko、七誌、コバヤシユウヤ)");
    expect_translation(u"Drum:ばーちー", u"鼓:ばーちー");
    expect_translation(u"Drums：みっちゃん", u"鼓：みっちゃん");
    expect_translation(u"ドラム：みっちゃん", u"鼓：みっちゃん");
    expect_translation(u"Drum Programming：マツバケンタ", u"鼓编程：マツバケンタ");
    expect_translation(u"Mastering：坂本昌一郎", u"母带：坂本昌一郎");
    expect_translation(u"Mix：熊本義典", u"混音：熊本義典");
    expect_translation(u"Vo.Recording：藤原亮英", u"人声录音：藤原亮英");
    expect_translation(u"ギター・ミックス：eba", u"吉他混音：eba");
    expect_translation(u"サックス：山石本薫", u"萨克斯：山石本薫");
    expect_translation(u"ストリングスアレンジ：有木 竜郎", u"弦乐编曲：有木 竜郎");
    expect_translation(u"トランペット：ヒロコマン", u"小号：ヒロコマン");
    expect_translation(u"ピアノ：紅維流星", u"钢琴：紅維流星");
    expect_translation(u"Piano：宇都圭輝", u"钢琴：宇都圭輝");
    expect_translation(u"全楽器演奏：IRON-CHINO", u"全乐器演奏：IRON-CHINO");
    expect_translation(u"寸劇：狐夢想", u"短剧：狐夢想");
    expect_translation(u"歌編曲：ARM", u"歌曲编曲：ARM");
    expect_translation(u"音編曲：柏木るざりん(電開製作所)", u"音乐编曲：柏木るざりん(電開製作所)");
    expect_translation(u"All Instruments & Programming : Maurits\"禅\"Cornelis",
                       u"全部乐器与编程: Maurits\"禅\"Cornelis");
    expect_translation(u"All Other Instruments & Programming：矢鴇つかさ（Arte Refact）",
                       u"其他乐器与编程：矢鴇つかさ（Arte Refact）");
    expect_translation(u"Instrumental Programming：草野華余子、伊藤翼",
                       u"器乐编程：草野華余子、伊藤翼");
    expect_translation(u"Programming & All Instruments : 小室哲哉",
                       u"编程与全部乐器: 小室哲哉");

    expect_no_translation(u"");
    expect_no_translation(u"EXTRA STAGE / ボス曲");
    expect_no_translation(u"\u3000Extra / ボス曲");
    expect_no_translation(u"Cello：水野由紀");
    expect_no_translation(u"Sound Directed by 宮家智彦（Arte Refact）：x");
    expect_no_translation(u"原曲：");
    expect_no_translation(u"原曲 :ZUN");
    expect_no_translation(u":ZUN");
    expect_no_translation(u"不明：ZUN");

    // Buffer bounds: fail without writing beyond capacity.
    const std::u16string source = u16(u"Mastering：坂本昌一郎");
    uint16_t small[4] = {0xAAAA, 0xAAAA, 0xAAAA, 0xAAAA};
    uint32_t len = 0;
    CHECK(!kosuzu::translate_music_part(
        reinterpret_cast<const uint16_t*>(source.data()),
        static_cast<uint32_t>(source.size()), small, 4, &len));
    CHECK(small[0] == 0xAAAA && small[3] == 0xAAAA);
    uint16_t exact[8];
    CHECK(kosuzu::translate_music_part(
        reinterpret_cast<const uint16_t*>(source.data()),
        static_cast<uint32_t>(source.size()), exact, 8, &len));
    CHECK(len == 8);

    if (g_failures != 0) {
        fprintf(stderr, "test_music_part: %d failure(s) / %d checks\n", g_failures, g_checks);
        return 1;
    }
    printf("ok: %d music-part checks passed\n", g_checks);
    return 0;
}
