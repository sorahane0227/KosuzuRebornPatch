// Host tests for the story-script text transformer (no Android dependencies).
#include "story_script.h"

#include <cstdio>
#include <cstring>
#include <string>
#include <utility>
#include <vector>

namespace {

int g_checks = 0;
int g_failures = 0;

void check(bool ok, const char* what) {
    ++g_checks;
    if (!ok) {
        ++g_failures;
        std::fprintf(stderr, "FAIL: %s\n", what);
    }
}

std::u16string U(const char* ascii) {
    std::u16string out;
    for (const unsigned char* p = reinterpret_cast<const unsigned char*>(ascii); *p; ++p) out.push_back(*p);
    return out;
}

struct Entry {
    std::u16string key;
    std::u16string value;
};

struct Fixture {
    std::vector<Entry> entries;
    int calls = 0;
};

bool lookup(void* ctx, const uint16_t* key, uint32_t key_len, const uint16_t** value, uint32_t* value_len) {
    Fixture* f = static_cast<Fixture*>(ctx);
    ++f->calls;
    const std::u16string k(reinterpret_cast<const char16_t*>(key), key_len);
    for (const auto& e : f->entries) {
        if (e.key == k) {
            *value = reinterpret_cast<const uint16_t*>(e.value.data());
            *value_len = static_cast<uint32_t>(e.value.size());
            return true;
        }
    }
    return false;
}

std::u16string run(const std::u16string& src, Fixture& f, bool* changed = nullptr,
                   kosuzu::StoryTranslationStats* out_stats = nullptr) {
    uint16_t* out = nullptr;
    uint32_t out_len = 0;
    kosuzu::StoryTranslationStats stats{};
    bool ok = kosuzu::translate_story_script(
        reinterpret_cast<const uint16_t*>(src.data()), static_cast<uint32_t>(src.size()),
        &lookup, &f, &out, &out_len, &stats);
    if (changed) *changed = ok;
    if (out_stats) *out_stats = stats;
    if (!ok) return src;
    std::u16string result(reinterpret_cast<const char16_t*>(out), out_len);
    kosuzu::free_story_script(out);
    return result;
}

}  // namespace

int main() {
    Fixture f;
    f.entries = {
        {U("霊夢"), U("灵梦")},
        {U("こんにちは"), U("你好")},
        {U("さようなら"), U("再见")},
        {U("説明"), U("说明")},
        {U("選択肢"), U("选项")},
        {U("ポップ"), U("弹窗")},
        {U("注意書き"), U("注意事项")},
        {U("未使用コメント"), U("不应使用")},
    };

    // TALK with speaker + two lines, TALK_SD with three lines, CRLF preserved.
    {
        const std::u16string src =
            U("evmain,2,50\r\nTALK,霊夢,-1,CH00101,NONE,0,2,\r\nこんにちは\r\nさようなら\r\nmain_000_000_00_1\r\n"
              "TALK_SD,-1,0,CH00101,1,face_01,NONE,0,3,\r\nこんにちは\r\n説明\r\nポップ\r\nmain_000_000_00_2\r\n"
              "SET_ACTION_CHARA,1,2,\r\nmain_000_000_00_3\r\n");
        bool changed = false;
        kosuzu::StoryTranslationStats st{};
        const std::u16string out = run(src, f, &changed, &st);
        check(changed, "story script changed");
        check(out == U("evmain,2,50\r\nTALK,灵梦,-1,CH00101,NONE,0,1,\r\n你好再见\r\nmain_000_000_00_1\r\n"
                       "TALK_SD,-1,0,CH00101,1,face_01,NONE,0,1,\r\n你好说明弹窗\r\nmain_000_000_00_2\r\n"
                       "SET_ACTION_CHARA,1,2,\r\nmain_000_000_00_3\r\n"),
              "multiline TALK/TALK_SD joined with count rewritten and CRLF preserved");
        check(st.translated_lines == 5, "five translated lines");
        check(st.translated_speakers == 1, "one translated speaker");
    }

    // Sentence-ending punctuation keeps the original line break; mid-sentence
    // breaks are removed and the block count is rewritten to the resulting
    // number of lines.  Closing quotes and trailing TMP tags are ignored when
    // deciding whether a line ends a sentence.
    {
        Fixture g;
        g.entries = {
            {u"一行目", u"第一句。"}, {u"二行目", u"第二句"}, {u"三行目", u"第三句！"},
            {u"五", u"还在说"}, {u"六", u"没说完。"},
            {u"七", u"他说：“走吧。”"}, {u"八", u"于是出发了。"},
            {u"九", u"带<size=100%>标签。</size>"}, {u"十", u"下一句。"},
        };
        const std::u16string src = std::u16string(
            u"TALK,？？？,0,3,\n一行目\n二行目\n三行目\nmain_1_1\n"
            u"TALK,？？？,0,2,\n五\n六\nmain_1_2\n"
            u"TALK,？？？,0,2,\n七\n八\nmain_1_3\n"
            u"TALK,？？？,0,2,\n九\n十\nmain_1_4\n");
        const std::u16string out = run(src, g);
        check(out == std::u16string(
                  u"TALK,？？？,0,2,\n第一句。\n第二句第三句！\nmain_1_1\n"
                  u"TALK,？？？,0,1,\n还在说没说完\nmain_1_2\n"
                  u"TALK,？？？,0,2,\n他说：“走吧。”\n于是出发了\nmain_1_3\n"
                  u"TALK,？？？,0,2,\n带<size=100%>标签。</size>\n下一句\nmain_1_4\n"),
              "sentence breaks kept, mid-sentence breaks removed, final full stop dropped");
    }

    // Paragraph-final full stops are dropped from the last line of every
    // dialogue block while interior sentence periods, closing quotes, other
    // punctuation and trailing whitespace/TMP tag suffixes stay unchanged.
    {
        Fixture g;
        g.entries = {
            {u"単文", u"单句。"},
            {u"二文", u"保留第一句。保留最后句。"},
            {u"引用", u"他说：“好。”"},
            {u"カード一", u"卡片第一句。"}, {u"カード二", u"卡片最后一句。"},
            {u"掲示", u"公告说明。"}, {u"選択", u"选项内容。"},
            {u"ポップ単", u"弹窗单行。"},
            {u"空間付き", u"带空格。<size=100%>尾。</size>\u3000 "},
            {u"途中", u"中间句。"}, {u"末尾", u"结尾句。"},
        };
        const std::u16string src = std::u16string(
            u"TALK,？？？,0,1,\n単文\nmain_2_1\n"
            u"TALK_SD,-1,0,CH00101,1,face_01,NONE,0,1,\n二文\nmain_2_2\n"
            u"TALK,？？？,0,1,\n引用\nmain_2_3\n"
            u"SET_CARD_TEXT,1,1,\nカード一\n\nカード二\ncard_2\n"
            u"INFO_BOARD,1,2,\n掲示\ninfo_2\n"
            u"CHOICE_MESSAGE,1,\n選択\nchoice_2\n"
            u"SET_TALK_POPUP,-1,0,CH00201,0,0,200,1,\nポップ単\npop_2\n"
            u"TALK,？？？,0,1,\n空間付き\nmain_2_4\n"
            u"TALK,？？？,0,2,\n途中\n末尾\nmain_2_5\n"
            u"TALK,？？？,0,2,\n途中\n引用\nmain_2_7\n"
            u"TALK,？？？,0,2,\n途中\n欠落\nmain_2_6\n");
        const std::u16string out = run(src, g);
        check(out == std::u16string(
                  u"TALK,？？？,0,1,\n单句\nmain_2_1\n"
                  u"TALK_SD,-1,0,CH00101,1,face_01,NONE,0,1,\n保留第一句。保留最后句\nmain_2_2\n"
                  u"TALK,？？？,0,1,\n他说：“好。”\nmain_2_3\n"
                  u"SET_CARD_TEXT,1,1,\n卡片第一句。\n\n卡片最后一句\ncard_2\n"
                  u"INFO_BOARD,1,2,\n公告说明\ninfo_2\n"
                  u"CHOICE_MESSAGE,1,\n选项内容\nchoice_2\n"
                  u"SET_TALK_POPUP,-1,0,CH00201,0,0,200,1,\n弹窗单行\npop_2\n"
                  u"TALK,？？？,0,1,\n带空格。<size=100%>尾</size>\u3000 \nmain_2_4\n"
                  u"TALK,？？？,0,2,\n中间句。\n结尾句\nmain_2_5\n"
                  u"TALK,？？？,0,2,\n中间句。\n他说：“好。”\nmain_2_7\n"
                  u"TALK,？？？,0,2,\n中间句。\n欠落\nmain_2_6\n"),
              "final full stop dropped across block types; interior periods/quotes/tags kept");
    }

    // Multiline POPUP joins too; a missing line falls back to line-by-line with count kept.
    {
        Fixture g;
        g.entries = {{U("一行目"), U("第一行")}, {U("二行目"), U("第二行")}, {U("三行目"), U("第三行")},
                     {U("霊夢"), U("灵梦")}};
        const std::u16string src =
            U("SET_TALK_POPUP,-1,0,CH00201,0,0,200,2,\n一行目\n二行目\npop_1\n"
              "TALK,霊夢,0,2,\n一行目\n欠落行\nmain_1_1\n"
              "TALK_SD,-1,0,CH00101,1,face_01,NONE,0,3,\n一行目\n二行目\n三行目\nmain_1_2\n");
        const std::u16string out = run(src, g);
        check(out == U("SET_TALK_POPUP,-1,0,CH00201,0,0,200,1,\n第一行第二行\npop_1\n"
                       "TALK,灵梦,0,2,\n第一行\n欠落行\nmain_1_1\n"
                       "TALK_SD,-1,0,CH00101,1,face_01,NONE,0,1,\n第一行第二行第三行\nmain_1_2\n"),
              "popup joins, partial TALK falls back, TALK_SD three lines joins");
    }

    // Translation containing a line break cannot be merged safely; fallback keeps lines.
    {
        Fixture g;
        g.entries = {{U("一行目"), U("第一\n行")}, {U("二行目"), U("第二行")}};
        const std::u16string src = U("TALK,？？？,0,2,\n一行目\n二行目\nmain_1_1\n");
        const std::u16string out = run(src, g);
        check(out == U("TALK,？？？,0,2,\n第一\n行\n第二行\nmain_1_1\n"),
              "embedded translation newline disables merge");
    }

    // Single-line TALK keeps its count; blank interior line disables merge.
    {
        Fixture g;
        g.entries = {{U("一行目"), U("第一行")}, {U("二行目"), U("第二行")}};
        const std::u16string one = U("TALK,？？？,0,1,\n一行目\nmain_1_1\n");
        check(run(one, g) == U("TALK,？？？,0,1,\n第一行\nmain_1_1\n"), "single-line TALK unchanged count");
        const std::u16string blank = U("TALK,？？？,0,2,\n一行目\n\nmain_1_1\n");
        check(run(blank, g) == U("TALK,？？？,0,2,\n第一行\n\nmain_1_1\n"),
              "blank line keeps block unmerged");
    }

    // SET_CARD_TEXT with blank interior lines and tags; INFO_BOARD; POPUP; CHOICE.
    {
        const std::u16string src =
            U("SET_CARD_TEXT,1,1,\nこんにちは\n\n説明\ncard_000_1_1\n"
              "INFO_BOARD,1,2,\n注意書き\ninfo_1\n"
              "SET_TALK_POPUP,-1,0,CH00201,0,0,200,1,\nポップ\npop_1\n"
              "CHOICE_MESSAGE,1,\n選択肢\nchoice_1\n"
              "EVENT_END,\n");
        const std::u16string out = run(src, f);
        check(out == U("SET_CARD_TEXT,1,1,\n你好\n\n说明\ncard_000_1_1\n"
                       "INFO_BOARD,1,2,\n注意事项\ninfo_1\n"
                       "SET_TALK_POPUP,-1,0,CH00201,0,0,200,1,\n弹窗\npop_1\n"
                       "CHOICE_MESSAGE,1,\n选项\nchoice_1\n"
                       "EVENT_END,\n"),
              "card/info/popup/choice blocks translated");
    }

    // Unknown command + manual comment lines must never be translated.
    {
        const std::u16string src = U("SEE,0,1,\n未使用コメント\ncmd_1\nTALK,？？？,0,1,\n未使用コメント\nmain_1_1\n");
        const std::u16string out = run(src, f);
        check(out == U("SEE,0,1,\n未使用コメント\ncmd_1\nTALK,？？？,0,1,\n不应使用\nmain_1_1\n"),
              "non-dialogue comment lines untouched while TALK text translates");
    }

    // TALK speaker only maps; text lines in other commands untouched; fallback keeps original.
    {
        Fixture g;
        g.entries = {{U("霊夢"), U("灵梦")}};
        const std::u16string src = U("SEE,0,1,\nこんにちは\ncmd_1\nTALK,霊夢,0,1,\nこんにちは\nmain_1_1\n");
        const std::u16string out = run(src, g);
        check(out == U("SEE,0,1,\nこんにちは\ncmd_1\nTALK,灵梦,0,1,\nこんにちは\nmain_1_1\n"),
              "only speaker replaced when dialogue lines have no hit");
    }

    // No hits: returns false.
    {
        Fixture empty;
        bool changed = true;
        const std::u16string src = U("TALK,霊夢,0,1,\nこんにちは\nmain_1_1\n");
        const std::u16string out = run(src, empty, &changed);
        check(!changed, "no hit returns false");
        check(out == src, "no hit preserves source");
    }

    // Final line without newline; malformed count falls back to no text scan.
    {
        Fixture g;
        g.entries = {{U("こんにちは"), U("你好")}};
        const std::u16string src = U("TALK,霊夢,0,1,\nこんにちは\nmain_1_1");
        const std::u16string out = run(src, g);
        check(out == U("TALK,霊夢,0,1,\n你好\nmain_1_1"), "EOF without newline preserved");
        const std::u16string bad = U("TALK,霊夢,0,x,\nこんにちは\nmain_1_1\n");
        const std::u16string bad_out = run(bad, g);
        check(bad_out == bad, "non-numeric tail count keeps original lines");
    }

    // No lookup hit and empty source.
    {
        Fixture g;
        uint16_t* out = nullptr;
        uint32_t out_len = 0;
        check(!kosuzu::translate_story_script(nullptr, 0, &lookup, &g, &out, &out_len, nullptr),
              "null source rejected");
        uint16_t tiny = 0;
        check(!kosuzu::translate_story_script(&tiny, 1, &lookup, &g, &out, &out_len, nullptr) || out != nullptr,
              "one-code-unit source handled safely");
        if (out) kosuzu::free_story_script(out);
    }

    if (g_failures) {
        std::fprintf(stderr, "story-script tests failed: %d/%d\n", g_failures, g_checks);
        return 1;
    }
    std::printf("ok: %d story-script checks passed\n", g_checks);
    return 0;
}
