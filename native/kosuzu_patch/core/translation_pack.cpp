#include "translation_pack.h"

#include <stdlib.h>
#include <string.h>

#include "hash.h"
#include "text_validator.h"
#include "translation_pack_format.h"
#include "utf16.h"

namespace kosuzu {
namespace {

inline uint16_t load_u16(const uint8_t* p) {
    return static_cast<uint16_t>(p[0]) | static_cast<uint16_t>(static_cast<uint16_t>(p[1]) << 8);
}

inline uint32_t load_u32(const uint8_t* p) {
    return static_cast<uint32_t>(p[0]) | (static_cast<uint32_t>(p[1]) << 8) |
           (static_cast<uint32_t>(p[2]) << 16) | (static_cast<uint32_t>(p[3]) << 24);
}

inline uint64_t load_u64(const uint8_t* p) {
    return static_cast<uint64_t>(load_u32(p)) | (static_cast<uint64_t>(load_u32(p + 4)) << 32);
}

uint32_t crc32_ieee(const uint8_t* data, size_t size) {
    uint32_t crc = 0xFFFFFFFFu;
    for (size_t i = 0; i < size; ++i) {
        crc ^= data[i];
        for (int bit = 0; bit < 8; ++bit) {
            const uint32_t mask = static_cast<uint32_t>(-(static_cast<int32_t>(crc & 1u)));
            crc = (crc >> 1) ^ (0xEDB88320u & mask);
        }
    }
    return ~crc;
}

uint32_t next_pow2_at_least(uint32_t wanted) {
    uint32_t v = 8;
    while (v < wanted && v < (1u << 30)) v <<= 1;
    return v;
}

bool ranges_ok(uint32_t off, uint32_t len, uint32_t total) {
    return off <= total && len <= total - off;
}

}  // namespace

TranslationEngine::TranslationEngine() = default;
TranslationEngine::~TranslationEngine() { reset(); }

const char* TranslationEngine::status_string() const {
    switch (status_) {
        case PackStatus::kOk: return "ok";
        case PackStatus::kBadArgument: return "bad-argument";
        case PackStatus::kTooSmall: return "too-small";
        case PackStatus::kBadMagic: return "bad-magic";
        case PackStatus::kUnsupportedVersion: return "unsupported-version";
        case PackStatus::kBadHeader: return "bad-header";
        case PackStatus::kBadChecksum: return "bad-checksum";
        case PackStatus::kBadLayout: return "bad-layout";
        case PackStatus::kBadEntry: return "bad-entry";
        case PackStatus::kDuplicateEntry: return "duplicate-entry";
        case PackStatus::kValidationFailed: return "validation-failed";
        case PackStatus::kOutOfMemory: return "out-of-memory";
    }
    return "unknown";
}

void TranslationEngine::reset() {
    free(entries_);
    free(protected_);
    free(buckets_);
    free(protected_buckets_);
    bytes_ = nullptr;
    size_ = 0;
    blob_offset_ = 0;
    blob_size_ = 0;
    entries_ = nullptr;
    entry_count_ = 0;
    protected_ = nullptr;
    protected_count_ = 0;
    buckets_ = nullptr;
    bucket_count_ = 0;
    bucket_mask_ = 0;
    protected_buckets_ = nullptr;
    protected_bucket_count_ = 0;
    protected_bucket_mask_ = 0;
    display_count_ = 0;
    template_count_ = 0;
    source_set_id_ = 0;
    initialized_ = false;
}

const uint16_t* TranslationEngine::key_units(const ParsedEntry& e) const {
    return reinterpret_cast<const uint16_t*>(bytes_ + blob_offset_ + e.key_off);
}

const uint16_t* TranslationEngine::value_units(const ParsedEntry& e) const {
    return reinterpret_cast<const uint16_t*>(bytes_ + blob_offset_ + e.val_off);
}

const uint16_t* TranslationEngine::protected_units(const ParsedProtected& p) const {
    return reinterpret_cast<const uint16_t*>(bytes_ + blob_offset_ + p.key_off);
}

bool TranslationEngine::probe_lookup(const uint32_t* buckets, uint32_t bucket_count, uint32_t mask,
                                     uint64_t hash, const uint16_t* key, uint32_t key_len,
                                     uint32_t wanted_flags, const ParsedEntry* entries,
                                     uint32_t* out_index) const {
    if (!buckets || bucket_count == 0) return false;
    uint32_t slot = static_cast<uint32_t>(hash) & mask;
    for (uint32_t step = 0; step < bucket_count; ++step) {
        const uint32_t stored = buckets[slot];
        if (stored == 0) return false;
        const uint32_t idx = stored - 1;
        const ParsedEntry& e = entries[idx];
        if (e.flags == wanted_flags && e.hash == hash && e.key_bytes == key_len * 2 &&
            memcmp(key_units(e), key, static_cast<size_t>(key_len) * 2) == 0) {
            *out_index = idx;
            return true;
        }
        slot = (slot + 1) & mask;
    }
    return false;
}

PackStatus TranslationEngine::init(const uint8_t* bytes, size_t size) {
    reset();
    status_ = PackStatus::kOk;
    if (!bytes || size == 0) {
        status_ = PackStatus::kBadArgument;
        return status_;
    }
    if (size < format::kHeaderSize) {
        status_ = PackStatus::kTooSmall;
        return status_;
    }
    if (size > format::kMaxPackageBytes) {
        status_ = PackStatus::kBadHeader;
        return status_;
    }
    if (memcmp(bytes, format::kMagic, 4) != 0) {
        status_ = PackStatus::kBadMagic;
        return status_;
    }
    const uint16_t version = load_u16(bytes + format::kOffVersion);
    const uint16_t header_size = load_u16(bytes + format::kOffHeaderSize);
    if (version != format::kVersion) {
        status_ = PackStatus::kUnsupportedVersion;
        return status_;
    }
    if (header_size != format::kHeaderSize) {
        status_ = PackStatus::kBadHeader;
        return status_;
    }
    const uint32_t total_size = load_u32(bytes + format::kOffTotalSize);
    const uint32_t flags = load_u32(bytes + format::kOffFlags);
    const uint32_t entry_count = load_u32(bytes + format::kOffEntryCount);
    const uint32_t protected_count = load_u32(bytes + format::kOffProtectedCount);
    const uint32_t entries_offset = load_u32(bytes + format::kOffEntriesOffset);
    const uint32_t protected_offset = load_u32(bytes + format::kOffProtectedOffset);
    const uint32_t blob_offset = load_u32(bytes + format::kOffBlobOffset);
    const uint32_t blob_size = load_u32(bytes + format::kOffBlobSize);
    const uint32_t expected_crc = load_u32(bytes + format::kOffCrc32);
    const uint64_t source_set_id = load_u64(bytes + format::kOffSourceSetId);

    if (flags != 0 || total_size != size || entry_count > format::kMaxEntries ||
        protected_count > format::kMaxEntries || blob_size > format::kMaxBlobBytes ||
        (blob_offset & 1u) != 0) {
        status_ = PackStatus::kBadHeader;
        return status_;
    }
    if (entries_offset != format::kHeaderSize) {
        status_ = PackStatus::kBadLayout;
        return status_;
    }
    const uint64_t entries_end = static_cast<uint64_t>(entries_offset) +
                                 static_cast<uint64_t>(entry_count) * format::kEntrySize;
    const uint64_t protected_end = entries_end +
                                   static_cast<uint64_t>(protected_count) * format::kProtectedEntrySize;
    const uint64_t expected_end = protected_end + static_cast<uint64_t>(blob_size);
    if (protected_offset != entries_end || blob_offset != protected_end ||
        expected_end != total_size) {
        status_ = PackStatus::kBadLayout;
        return status_;
    }
    if (crc32_ieee(bytes + format::kHeaderSize, static_cast<size_t>(total_size) - format::kHeaderSize) !=
        expected_crc) {
        status_ = PackStatus::kBadChecksum;
        return status_;
    }

    bytes_ = bytes;
    size_ = total_size;
    blob_offset_ = blob_offset;
    blob_size_ = blob_size;

    entries_ = entry_count ? static_cast<ParsedEntry*>(calloc(entry_count, sizeof(ParsedEntry))) : nullptr;
    protected_ = protected_count
                     ? static_cast<ParsedProtected*>(calloc(protected_count, sizeof(ParsedProtected)))
                     : nullptr;
    if ((entry_count && !entries_) || (protected_count && !protected_)) {
        reset();
        status_ = PackStatus::kOutOfMemory;
        return status_;
    }
    entry_count_ = entry_count;
    protected_count_ = protected_count;

    if (entry_count_) {
        bucket_count_ = next_pow2_at_least(entry_count_ * 2u);
        buckets_ = static_cast<uint32_t*>(calloc(bucket_count_, sizeof(uint32_t)));
        if (!buckets_) {
            reset();
            status_ = PackStatus::kOutOfMemory;
            return status_;
        }
        bucket_mask_ = bucket_count_ - 1u;
    }
    if (protected_count_) {
        protected_bucket_count_ = next_pow2_at_least(protected_count_ * 2u);
        protected_buckets_ = static_cast<uint32_t*>(calloc(protected_bucket_count_, sizeof(uint32_t)));
        if (!protected_buckets_) {
            reset();
            status_ = PackStatus::kOutOfMemory;
            return status_;
        }
        protected_bucket_mask_ = protected_bucket_count_ - 1u;
    }

    for (uint32_t i = 0; i < entry_count_; ++i) {
        const uint8_t* d = bytes + entries_offset + static_cast<size_t>(i) * format::kEntrySize;
        ParsedEntry& e = entries_[i];
        e.hash = load_u64(d + 0);
        e.key_off = load_u32(d + 8);
        e.key_bytes = load_u32(d + 12);
        e.val_off = load_u32(d + 16);
        e.val_bytes = load_u32(d + 20);
        e.flags = load_u32(d + 24);
        const uint32_t reserved = load_u32(d + 28);
        if (reserved != 0 || (e.key_bytes == 0) || (e.val_bytes == 0) ||
            (e.key_bytes & 1u) != 0 || (e.val_bytes & 1u) != 0 ||
            !ranges_ok(e.key_off, e.key_bytes, blob_size) ||
            !ranges_ok(e.val_off, e.val_bytes, blob_size)) {
            reset();
            status_ = PackStatus::kBadEntry;
            return status_;
        }
        uint8_t kind = 0;
        if (e.flags == format::kEntryFlagDisplay) {
            kind = format::kHashKindDisplay;
            ++display_count_;
        } else if (e.flags == format::kEntryFlagTemplate) {
            kind = format::kHashKindTemplate;
            ++template_count_;
        } else {
            reset();
            status_ = PackStatus::kBadEntry;
            return status_;
        }
        const uint32_t key_len = e.key_bytes / 2u;
        const uint32_t val_len = e.val_bytes / 2u;
        if (fnv1a_u16(kind, key_units(e), key_len) != e.hash) {
            reset();
            status_ = PackStatus::kBadEntry;
            return status_;
        }
        if (!utf16_is_valid_units(key_units(e), key_len) || !utf16_is_valid_units(value_units(e), val_len)) {
            reset();
            status_ = PackStatus::kValidationFailed;
            return status_;
        }
        if (!(e.flags == format::kEntryFlagDisplay
                  ? validate_display_pair(key_units(e), key_len, value_units(e), val_len)
                  : validate_template_syntax(value_units(e), val_len))) {
            reset();
            status_ = PackStatus::kValidationFailed;
            return status_;
        }
        // Insert and reject duplicate (layer, key).
        uint32_t slot = static_cast<uint32_t>(e.hash) & bucket_mask_;
        for (uint32_t step = 0; step < bucket_count_; ++step) {
            const uint32_t stored = buckets_[slot];
            if (stored == 0) {
                buckets_[slot] = i + 1u;
                break;
            }
            const ParsedEntry& other = entries_[stored - 1u];
            if (other.flags == e.flags && other.hash == e.hash && other.key_bytes == e.key_bytes &&
                memcmp(key_units(other), key_units(e), e.key_bytes) == 0) {
                reset();
                status_ = PackStatus::kDuplicateEntry;
                return status_;
            }
            slot = (slot + 1) & bucket_mask_;
            if (step + 1 == bucket_count_) {
                reset();
                status_ = PackStatus::kBadLayout;
                return status_;
            }
        }
    }

    for (uint32_t i = 0; i < protected_count_; ++i) {
        const uint8_t* d = bytes + protected_offset + static_cast<size_t>(i) * format::kProtectedEntrySize;
        ParsedProtected& p = protected_[i];
        p.hash = load_u64(d + 0);
        p.key_off = load_u32(d + 8);
        p.key_bytes = load_u32(d + 12);
        if (p.key_bytes == 0 || (p.key_bytes & 1u) != 0 ||
            !ranges_ok(p.key_off, p.key_bytes, blob_size)) {
            reset();
            status_ = PackStatus::kBadEntry;
            return status_;
        }
        const uint32_t key_len = p.key_bytes / 2u;
        if (fnv1a_u16(format::kHashKindProtected, protected_units(p), key_len) != p.hash) {
            reset();
            status_ = PackStatus::kBadEntry;
            return status_;
        }
        if (!utf16_is_valid_units(protected_units(p), key_len)) {
            reset();
            status_ = PackStatus::kValidationFailed;
            return status_;
        }
        uint32_t slot = static_cast<uint32_t>(p.hash) & protected_bucket_mask_;
        for (uint32_t step = 0; step < protected_bucket_count_; ++step) {
            const uint32_t stored = protected_buckets_[slot];
            if (stored == 0) {
                protected_buckets_[slot] = i + 1u;
                break;
            }
            const ParsedProtected& other = protected_[stored - 1u];
            if (other.hash == p.hash && other.key_bytes == p.key_bytes &&
                memcmp(protected_units(other), protected_units(p), p.key_bytes) == 0) {
                reset();
                status_ = PackStatus::kDuplicateEntry;
                return status_;
            }
            slot = (slot + 1) & protected_bucket_mask_;
            if (step + 1 == protected_bucket_count_) {
                reset();
                status_ = PackStatus::kBadLayout;
                return status_;
            }
        }
    }

    source_set_id_ = source_set_id;
    initialized_ = true;
    status_ = PackStatus::kOk;
    return status_;
}

bool TranslationEngine::is_protected(const uint16_t* key, uint32_t key_len) const {
    if (!initialized_ || !protected_buckets_ || !key || key_len == 0) return false;
    const uint64_t hash = fnv1a_u16(format::kHashKindProtected, key, key_len);
    uint32_t slot = static_cast<uint32_t>(hash) & protected_bucket_mask_;
    for (uint32_t step = 0; step < protected_bucket_count_; ++step) {
        const uint32_t stored = protected_buckets_[slot];
        if (stored == 0) return false;
        const ParsedProtected& p = protected_[stored - 1u];
        if (p.hash == hash && p.key_bytes == key_len * 2u &&
            memcmp(protected_units(p), key, static_cast<size_t>(key_len) * 2u) == 0) {
            return true;
        }
        slot = (slot + 1) & protected_bucket_mask_;
    }
    return false;
}

bool TranslationEngine::lookup(bool template_layer, const uint16_t* key, uint32_t key_len,
                               const uint16_t** out_value, uint32_t* out_value_len) const {
    if (!initialized_ || !key || key_len == 0 || !buckets_ || !out_value || !out_value_len) return false;
    if (is_protected(key, key_len)) return false;
    const uint32_t wanted_flags = template_layer ? format::kEntryFlagTemplate : format::kEntryFlagDisplay;
    const uint8_t kind = template_layer ? format::kHashKindTemplate : format::kHashKindDisplay;
    const uint64_t hash = fnv1a_u16(kind, key, key_len);
    uint32_t idx = 0;
    if (!probe_lookup(buckets_, bucket_count_, bucket_mask_, hash, key, key_len,
                      wanted_flags, entries_, &idx)) {
        return false;
    }
    const ParsedEntry& e = entries_[idx];
    *out_value = value_units(e);
    *out_value_len = e.val_bytes / 2u;
    return true;
}

}  // namespace kosuzu
