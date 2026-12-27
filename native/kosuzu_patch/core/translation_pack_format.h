#pragma once

#include <stdint.h>

namespace kosuzu {
namespace format {

// KZTP translation package, little-endian. See docs/TRANSLATION_PACK.md.
constexpr uint8_t kMagic[4] = {'K', 'Z', 'T', 'P'};
constexpr uint16_t kVersion = 1;
constexpr uint32_t kHeaderSize = 64;
constexpr uint32_t kEntrySize = 32;
constexpr uint32_t kProtectedEntrySize = 16;
constexpr uint32_t kMaxPackageBytes = 32u * 1024u * 1024u;
constexpr uint32_t kMaxEntries = 100000u;
constexpr uint32_t kMaxBlobBytes = 16u * 1024u * 1024u;

constexpr uint32_t kEntryFlagDisplay = 1u << 0;
constexpr uint32_t kEntryFlagTemplate = 1u << 1;
constexpr uint32_t kEntryKindMask = kEntryFlagDisplay | kEntryFlagTemplate;

constexpr uint8_t kHashKindDisplay = 1;
constexpr uint8_t kHashKindTemplate = 2;
constexpr uint8_t kHashKindProtected = 0;

// Header offsets (bytes).
constexpr uint32_t kOffMagic = 0;
constexpr uint32_t kOffVersion = 4;
constexpr uint32_t kOffHeaderSize = 6;
constexpr uint32_t kOffTotalSize = 8;
constexpr uint32_t kOffFlags = 12;
constexpr uint32_t kOffEntryCount = 16;
constexpr uint32_t kOffProtectedCount = 20;
constexpr uint32_t kOffEntriesOffset = 24;
constexpr uint32_t kOffProtectedOffset = 28;
constexpr uint32_t kOffBlobOffset = 32;
constexpr uint32_t kOffBlobSize = 36;
constexpr uint32_t kOffCrc32 = 40;
constexpr uint32_t kOffSourceSetId = 48;

}  // namespace format
}  // namespace kosuzu
