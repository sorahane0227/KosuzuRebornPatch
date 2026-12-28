#pragma once

#include <stdint.h>

namespace kosuzu {

// Validates a display-layer translation pair (source key -> translation).
// Rules: valid UTF-16 without NUL, non-empty translation, identical TMP tag
// token sequence (after stripping optional <style=pN> ruby spans; pinyin in a
// translation's style span is rejected), identical multiset of .NET composite
// placeholders, and identical ordered printf placeholders.
bool validate_display_pair(const uint16_t* src, uint32_t src_len,
                           const uint16_t* dst, uint32_t dst_len);

// Validates a template translation on its own (syntax only): valid UTF-16,
// non-empty, syntactically valid .NET/printf placeholders, no pinyin ruby span.
bool validate_template_syntax(const uint16_t* tmpl, uint32_t tmpl_len);

// Validates a template against the original message returned for the same
// label: tag sequence and placeholder sets must match the original.
bool validate_template_binding(const uint16_t* original, uint32_t original_len,
                               const uint16_t* tmpl, uint32_t tmpl_len);

}  // namespace kosuzu
