#pragma once

#include <stdint.h>

namespace kosuzu {

// FNV-1a 64-bit over a one-byte kind prefix followed by UTF-16 code units.
// This definition is mirrored by tools/translation-pack/build_translation_pack.py.
constexpr uint64_t kFnvOffsetBasis = 14695981039346656037ULL;
constexpr uint64_t kFnvPrime = 1099511628211ULL;

inline uint64_t fnv1a_u16(uint8_t kind, const uint16_t* s, uint32_t n) {
    uint64_t h = kFnvOffsetBasis;
    h ^= static_cast<uint64_t>(kind);
    h *= kFnvPrime;
    for (uint32_t i = 0; i < n; ++i) {
        h ^= static_cast<uint64_t>(s[i]);
        h *= kFnvPrime;
    }
    // Zero marks an empty hash-table bucket.
    return h == 0 ? 1 : h;
}

}  // namespace kosuzu
