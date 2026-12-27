#pragma once

#include <stdint.h>

namespace kosuzu {

// Length in UTF-16 code units, excluding a NUL terminator if present.
uint32_t utf16_length(const uint16_t* s);

// Validates UTF-16 code units: no U+0000 and no unpaired surrogates.
bool utf16_is_valid_units(const uint16_t* s, uint32_t length);

// Debug/log helper. Writes UTF-8 (replacement on invalid units) and always
// NUL-terminates when out_capacity > 0. Returns bytes written excluding NUL.
uint32_t utf16_to_utf8(const uint16_t* in, uint32_t in_len, char* out, uint32_t out_capacity);

}  // namespace kosuzu
