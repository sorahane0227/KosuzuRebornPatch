#include "text_validator.h"

#include "utf16.h"

namespace kosuzu {
namespace {

constexpr uint32_t kMaxTokens = 128;

struct Token {
    uint32_t off;
    uint32_t len;
};

struct TokenList {
    Token items[kMaxTokens];
    uint32_t count = 0;
    bool overflow = false;

    bool add(uint32_t off, uint32_t len) {
        if (count >= kMaxTokens) {
            overflow = true;
            return false;
        }
        items[count].off = off;
        items[count].len = len;
        ++count;
        return true;
    }
};

bool is_ascii_digit(uint16_t c) { return c >= '0' && c <= '9'; }

bool is_name_start(uint16_t c) {
    return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || c == '_';
}

bool is_name_char(uint16_t c) { return is_name_start(c) || is_ascii_digit(c); }

bool equal_token(const uint16_t* a, const Token& ta, const uint16_t* b, const Token& tb) {
    if (ta.len != tb.len) return false;
    for (uint32_t i = 0; i < ta.len; ++i) {
        if (a[ta.off + i] != b[tb.off + i]) return false;
    }
    return true;
}

bool is_pinyin_letter(uint16_t c) {
    return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= 0x00c0 && c <= 0x024f);
}

// Ruby annotation span `<style=pN>...</style>` (N digits). On success returns
// the content start and the index just past the closing `</style>`.
bool find_style_span(const uint16_t* s, uint32_t n, uint32_t i,
                     uint32_t* content_start, uint32_t* span_end) {
    if (i + 10 > n) return false;
    if (s[i] != '<' || s[i + 1] != 's' || s[i + 2] != 't' || s[i + 3] != 'y' ||
        s[i + 4] != 'l' || s[i + 5] != 'e' || s[i + 6] != '=' || s[i + 7] != 'p') {
        return false;
    }
    uint32_t j = i + 8;
    const uint32_t digits_start = j;
    while (j < n && is_ascii_digit(s[j])) ++j;
    if (j == digits_start || j >= n || s[j] != '>') return false;
    const uint32_t cstart = j + 1;
    for (uint32_t k = cstart; k + 8 <= n; ++k) {
        if (s[k] == '<' && s[k + 1] == '/' && s[k + 2] == 's' && s[k + 3] == 't' &&
            s[k + 4] == 'y' && s[k + 5] == 'l' && s[k + 6] == 'e' && s[k + 7] == '>') {
            *content_start = cstart;
            *span_end = k + 8;
            return true;
        }
    }
    return false;
}

bool has_pinyin_ruby(const uint16_t* s, uint32_t n) {
    for (uint32_t i = 0; i < n; ++i) {
        uint32_t content_start = 0;
        uint32_t span_end = 0;
        if (!find_style_span(s, n, i, &content_start, &span_end)) continue;
        for (uint32_t k = content_start; k + 8 < span_end; ++k) {
            if (is_pinyin_letter(s[k])) return true;
        }
        i = span_end - 1;
    }
    return false;
}

// Raw '<...>' tokens in order, skipping optional ruby <style=pN> spans.
// An unmatched '<' is treated as literal text.
bool collect_tags(const uint16_t* s, uint32_t n, TokenList* out) {
    for (uint32_t i = 0; i < n; ++i) {
        if (s[i] != '<') continue;
        uint32_t content_start = 0;
        uint32_t span_end = 0;
        if (find_style_span(s, n, i, &content_start, &span_end)) {
            i = span_end - 1;
            continue;
        }
        uint32_t j = i + 1;
        while (j < n && s[j] != '>') ++j;
        if (j >= n) break;
        if (!out->add(i, j - i + 1)) return false;
        i = j;
    }
    return true;
}

// .NET composite format placeholders: {N}, {N,align}, {N:format}.
// Doubled braces are escapes and are not tokens. Malformed braces fail.
bool collect_composite(const uint16_t* s, uint32_t n, TokenList* out) {
    uint32_t i = 0;
    while (i < n) {
        const uint16_t c = s[i];
        if (c == '{') {
            if (i + 1 < n && s[i + 1] == '{') {
                i += 2;
                continue;
            }
            uint32_t j = i + 1;
            if (j >= n) return false;
            if (is_ascii_digit(s[j])) {
                while (j < n && is_ascii_digit(s[j])) ++j;
                if (j < n && s[j] == ',') {
                    ++j;
                    if (j < n && s[j] == '-') ++j;
                    if (j >= n || !is_ascii_digit(s[j])) return false;
                    while (j < n && is_ascii_digit(s[j])) ++j;
                }
                if (j < n && s[j] == ':') {
                    ++j;
                    while (j < n && s[j] != '}' && s[j] != '{') ++j;
                    if (j < n && s[j] == '{') return false;
                }
                if (j >= n || s[j] != '}') return false;
            } else if (is_name_start(s[j])) {
                ++j;
                while (j < n && is_name_char(s[j])) ++j;
                if (j >= n || s[j] != '}') return false;
            } else {
                return false;
            }
            if (!out->add(i, j - i + 1)) return false;
            i = j + 1;
        } else if (c == '}') {
            if (i + 1 < n && s[i + 1] == '}') {
                i += 2;
                continue;
            }
            return false;
        } else {
            ++i;
        }
    }
    return true;
}

bool is_printf_flag(uint16_t c) {
    return c == '-' || c == '+' || c == ' ' || c == '#' || c == '0';
}

bool is_printf_length(uint16_t c) {
    return c == 'h' || c == 'l' || c == 'j' || c == 'z' || c == 't' || c == 'L';
}

bool is_printf_conv(uint16_t c) {
    return c == 'd' || c == 'i' || c == 'o' || c == 'u' || c == 'x' || c == 'X' ||
           c == 'f' || c == 'F' || c == 'e' || c == 'E' || c == 'g' || c == 'G' ||
           c == 'c' || c == 's' || c == 'p';
}

// Ordered printf placeholders. A '%' that does not form a valid conversion
// specifier is treated as literal text (e.g. "100%です").
bool collect_printf(const uint16_t* s, uint32_t n, TokenList* out) {
    uint32_t i = 0;
    while (i < n) {
        if (s[i] != '%') {
            ++i;
            continue;
        }
        if (i + 1 < n && s[i + 1] == '%') {
            i += 2;
            continue;
        }
        uint32_t j = i + 1;
        while (j < n && is_printf_flag(s[j])) ++j;
        if (j < n && s[j] == '*') {
            ++j;
        } else {
            while (j < n && is_ascii_digit(s[j])) ++j;
        }
        if (j < n && s[j] == '.') {
            ++j;
            if (j < n && s[j] == '*') {
                ++j;
            } else {
                while (j < n && is_ascii_digit(s[j])) ++j;
            }
        }
        if (j < n && is_printf_length(s[j])) {
            const uint16_t first = s[j++];
            if ((first == 'h' || first == 'l') && j < n && s[j] == first) ++j;
        }
        if (j < n && is_printf_conv(s[j])) {
            ++j;
            if (!out->add(i, j - i)) return false;
            i = j;
        } else {
            // Literal percent sign.
            ++i;
        }
    }
    return true;
}

bool composite_multiset_equal(const uint16_t* a, const TokenList& ta,
                              const uint16_t* b, const TokenList& tb) {
    if (ta.overflow || tb.overflow || ta.count != tb.count) return false;
    bool used[kMaxTokens] = {};
    for (uint32_t i = 0; i < ta.count; ++i) {
        bool found = false;
        for (uint32_t j = 0; j < tb.count; ++j) {
            if (used[j]) continue;
            if (equal_token(a, ta.items[i], b, tb.items[j])) {
                used[j] = true;
                found = true;
                break;
            }
        }
        if (!found) return false;
    }
    return true;
}

bool ordered_tokens_equal(const uint16_t* a, const TokenList& ta,
                          const uint16_t* b, const TokenList& tb) {
    if (ta.overflow || tb.overflow || ta.count != tb.count) return false;
    for (uint32_t i = 0; i < ta.count; ++i) {
        if (!equal_token(a, ta.items[i], b, tb.items[i])) return false;
    }
    return true;
}

bool tags_equal(const uint16_t* a, uint32_t an, const uint16_t* b, uint32_t bn) {
    TokenList ta;
    TokenList tb;
    if (!collect_tags(a, an, &ta) || !collect_tags(b, bn, &tb)) return false;
    return ordered_tokens_equal(a, ta, b, tb);
}

bool has_non_whitespace(const uint16_t* s, uint32_t n) {
    for (uint32_t i = 0; i < n; ++i) {
        const uint16_t c = s[i];
        if (c != ' ' && c != '\t' && c != '\n' && c != '\r') return true;
    }
    return false;
}

bool syntax_ok(const uint16_t* s, uint32_t n) {
    if (!utf16_is_valid_units(s, n) || !has_non_whitespace(s, n)) return false;
    TokenList braces;
    TokenList printf_tokens;
    if (!collect_composite(s, n, &braces)) return false;
    if (!collect_printf(s, n, &printf_tokens)) return false;
    return true;
}

bool pair_ok(const uint16_t* src, uint32_t sn, const uint16_t* dst, uint32_t dn) {
    if (!syntax_ok(src, sn) || !syntax_ok(dst, dn)) return false;
    if (has_pinyin_ruby(dst, dn)) return false;
    if (!tags_equal(src, sn, dst, dn)) return false;
    TokenList sb;
    TokenList db;
    if (!collect_composite(src, sn, &sb) || !collect_composite(dst, dn, &db)) return false;
    if (!composite_multiset_equal(src, sb, dst, db)) return false;
    TokenList sp;
    TokenList dp;
    if (!collect_printf(src, sn, &sp) || !collect_printf(dst, dn, &dp)) return false;
    return ordered_tokens_equal(src, sp, dst, dp);
}

}  // namespace

bool validate_display_pair(const uint16_t* src, uint32_t src_len,
                           const uint16_t* dst, uint32_t dst_len) {
    return pair_ok(src, src_len, dst, dst_len);
}

bool validate_template_syntax(const uint16_t* tmpl, uint32_t tmpl_len) {
    return syntax_ok(tmpl, tmpl_len) && !has_pinyin_ruby(tmpl, tmpl_len);
}

bool validate_template_binding(const uint16_t* original, uint32_t original_len,
                               const uint16_t* tmpl, uint32_t tmpl_len) {
    return pair_ok(original, original_len, tmpl, tmpl_len);
}

}  // namespace kosuzu
