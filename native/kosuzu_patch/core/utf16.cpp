#include "utf16.h"

namespace kosuzu {

uint32_t utf16_length(const uint16_t* s) {
    if (!s) return 0;
    uint32_t n = 0;
    while (s[n] != 0) ++n;
    return n;
}

bool utf16_is_valid_units(const uint16_t* s, uint32_t length) {
    if (!s || length == 0) return false;
    for (uint32_t i = 0; i < length; ++i) {
        const uint16_t c = s[i];
        if (c == 0) return false;
        if (c >= 0xD800 && c <= 0xDBFF) {
            if (i + 1 >= length) return false;
            const uint16_t d = s[i + 1];
            if (d < 0xDC00 || d > 0xDFFF) return false;
            ++i;
        } else if (c >= 0xDC00 && c <= 0xDFFF) {
            return false;
        }
    }
    return true;
}

uint32_t utf16_to_utf8(const uint16_t* in, uint32_t in_len, char* out, uint32_t out_capacity) {
    if (!out || out_capacity == 0) return 0;
    uint32_t o = 0;
    const uint32_t limit = out_capacity - 1;  // reserve NUL
    uint32_t i = 0;
    while (i < in_len && in) {
        uint32_t c = in[i++];
        if (c >= 0xD800 && c <= 0xDBFF && i < in_len) {
            const uint32_t d = in[i];
            if (d >= 0xDC00 && d <= 0xDFFF) {
                c = 0x10000u + ((c - 0xD800u) << 10) + (d - 0xDC00u);
                ++i;
            } else {
                c = 0xFFFDu;
            }
        } else if (c >= 0xDC00 && c <= 0xDFFF) {
            c = 0xFFFDu;
        }

        uint8_t enc[4];
        uint32_t enc_len = 0;
        if (c < 0x80) {
            enc[0] = static_cast<uint8_t>(c);
            enc_len = 1;
        } else if (c < 0x800) {
            enc[0] = static_cast<uint8_t>(0xC0u | (c >> 6));
            enc[1] = static_cast<uint8_t>(0x80u | (c & 0x3Fu));
            enc_len = 2;
        } else if (c < 0x10000) {
            enc[0] = static_cast<uint8_t>(0xE0u | (c >> 12));
            enc[1] = static_cast<uint8_t>(0x80u | ((c >> 6) & 0x3Fu));
            enc[2] = static_cast<uint8_t>(0x80u | (c & 0x3Fu));
            enc_len = 3;
        } else {
            enc[0] = static_cast<uint8_t>(0xF0u | (c >> 18));
            enc[1] = static_cast<uint8_t>(0x80u | ((c >> 12) & 0x3Fu));
            enc[2] = static_cast<uint8_t>(0x80u | ((c >> 6) & 0x3Fu));
            enc[3] = static_cast<uint8_t>(0x80u | (c & 0x3Fu));
            enc_len = 4;
        }
        if (o + enc_len > limit) break;
        for (uint32_t k = 0; k < enc_len; ++k) out[o++] = static_cast<char>(enc[k]);
    }
    out[o] = '\0';
    return o;
}

}  // namespace kosuzu
