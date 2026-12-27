#pragma once

#include <stdint.h>

namespace kosuzu {

// Reviewed structural handling for master credit rows `Music_PartN_N`.
// Only the leading role label is translated; the delimiter and the remainder
// (performer/author names and order) are copied unchanged.  The caller scopes
// this rule to Music_Part labels so arbitrary text and protected values are
// never touched.
bool is_music_part_label(const uint16_t* label, uint32_t label_len);

bool translate_music_part(const uint16_t* source, uint32_t source_len,
                          uint16_t* out, uint32_t out_capacity, uint32_t* out_len);

}  // namespace kosuzu
