#include "music_part.h"

namespace kosuzu {
namespace {

struct PrefixRule {
    const char16_t* from;
    const char16_t* to;
};

// Reviewed role prefixes only.  Values are organization/instrument credit
// labels, not game master text.  Keep this list in sync with
// docs/TRANSLATION_STYLE_GUIDE.md and tools/translation-prod/audit_music_parts.py.
const PrefixRule kRules[] = {
    {u"原曲作曲者", u"原曲作曲"},
    {u"ストリングスアレンジ", u"弦乐编曲"},
    {u"All Other Instruments & Programming", u"其他乐器与编程"},
    {u"Drum Programming", u"鼓编程"},
    {u"Instrumental Programming", u"器乐编程"},
    {u"All Instruments & Programming ", u"全部乐器与编程"},
    {u"Programming & All Instruments ", u"编程与全部乐器"},
    {u"ギター・ミックス", u"吉他混音"},
    {u"Vo.Recording", u"人声录音"},
    {u"全楽器演奏", u"全乐器演奏"},
    {u"原曲", u"原曲"},
    {u"編曲者", u"编曲"},
    {u"作詞者", u"作词"},
    {u"ボーカル", u"主唱"},
    {u"Vocal", u"主唱"},
    {u"ギター", u"吉他"},
    {u"Guitar", u"吉他"},
    {u"A.Guitar", u"原声吉他"},
    {u"E.Guitar", u"电吉他"},
    {u"Bass", u"贝斯"},
    {u"ベース", u"贝斯"},
    {u"Violin", u"小提琴"},
    {u"Viola", u"中提琴"},
    {u"ボイス", u"人声"},
    {u"演奏", u"演奏"},
    {u"Chorus", u"和声"},
    {u"コーラス", u"和声"},
    {u"Drum", u"鼓"},
    {u"Drums", u"鼓"},
    {u"ドラム", u"鼓"},
    {u"Mastering", u"母带"},
    {u"Mix", u"混音"},
    {u"Piano", u"钢琴"},
    {u"ピアノ", u"钢琴"},
    {u"サックス", u"萨克斯"},
    {u"トランペット", u"小号"},
    {u"寸劇", u"短剧"},
    {u"歌編曲", u"歌曲编曲"},
    {u"音編曲", u"音乐编曲"},
};

uint32_t units_len(const char16_t* text) {
    uint32_t n = 0;
    while (text[n] != 0) ++n;
    return n;
}

bool is_delimiter(uint16_t unit) {
    return unit == u':' || unit == u'：';
}

bool is_ascii_digit(uint16_t unit) {
    return unit >= u'0' && unit <= u'9';
}

}  // namespace

bool is_music_part_label(const uint16_t* label, uint32_t label_len) {
    static const char16_t kPrefix[] = u"Music_Part";
    const uint32_t prefix_len = 10;
    if (!label || label_len < prefix_len + 3) return false;
    for (uint32_t i = 0; i < prefix_len; ++i) {
        if (label[i] != static_cast<uint16_t>(kPrefix[i])) return false;
    }
    uint32_t i = prefix_len;
    uint32_t digits = 0;
    while (i < label_len && is_ascii_digit(label[i])) {
        ++i;
        ++digits;
    }
    if (digits == 0 || i >= label_len || label[i] != u'_') return false;
    ++i;
    digits = 0;
    while (i < label_len && is_ascii_digit(label[i])) {
        ++i;
        ++digits;
    }
    return digits > 0 && i == label_len;
}

bool translate_music_part(const uint16_t* source, uint32_t source_len,
                          uint16_t* out, uint32_t out_capacity, uint32_t* out_len) {
    if (!source || !out || !out_len || source_len == 0) return false;
    const PrefixRule* best = nullptr;
    uint32_t best_from_len = 0;

    for (const PrefixRule& rule : kRules) {
        const uint32_t from_len = units_len(rule.from);
        if (from_len > source_len || from_len <= best_from_len) continue;
        bool match = true;
        for (uint32_t i = 0; i < from_len; ++i) {
            if (source[i] != static_cast<uint16_t>(rule.from[i])) {
                match = false;
                break;
            }
        }
        if (!match) continue;
        if (from_len >= source_len || !is_delimiter(source[from_len])) continue;
        if (source_len <= from_len + 1) continue;  // delimiter only, no suffix
        best = &rule;
        best_from_len = from_len;
    }
    if (!best) return false;

    const uint32_t to_len = units_len(best->to);
    const uint32_t rest_len = source_len - best_from_len;
    if (to_len + rest_len > out_capacity) return false;
    for (uint32_t i = 0; i < to_len; ++i) out[i] = static_cast<uint16_t>(best->to[i]);
    for (uint32_t i = 0; i < rest_len; ++i) out[to_len + i] = source[best_from_len + i];
    *out_len = to_len + rest_len;
    return true;
}

}  // namespace kosuzu
