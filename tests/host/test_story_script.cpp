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
        check(out == U("evmain,2,50\r\nTALK,灵梦,-1,CH00101,NONE,0,2,\r\n你好\r\n再见\r\nmain_000_000_00_1\r\n"
                       "TALK_SD,-1,0,CH00101,1,face_01,NONE,0,3,\r\n你好\r\n说明\r\n弹窗\r\nmain_000_000_00_2\r\n"
                       "SET_ACTION_CHARA,1,2,\r\nmain_000_000_00_3\r\n"),
              "TALK/TALK_SD translation and CRLF preserved");
        check(st.translated_lines == 5, "five translated lines");
        check(st.translated_speakers == 1, "one translated speaker");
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
