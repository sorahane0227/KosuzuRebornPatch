#pragma once

#include <stddef.h>
#include <stdint.h>

namespace kosuzu {

enum class PackStatus : uint32_t {
    kOk = 0,
    kBadArgument,
    kTooSmall,
    kBadMagic,
    kUnsupportedVersion,
    kBadHeader,
    kBadChecksum,
    kBadLayout,
    kBadEntry,
    kDuplicateEntry,
    kValidationFailed,
    kOutOfMemory,
};

// Immutable, read-only view over a preloaded KZTP translation package plus a
// hash table built once at init. Lookup returns pointers into the caller-owned
// package buffer and performs no allocation. Safe for concurrent readers after
// init() succeeds.
class TranslationEngine final {
public:
    TranslationEngine();
    ~TranslationEngine();

    TranslationEngine(const TranslationEngine&) = delete;
    TranslationEngine& operator=(const TranslationEngine&) = delete;

    PackStatus init(const uint8_t* bytes, size_t size);
    void reset();

    // template_layer=false -> display exact-string layer; true -> label layer.
    // Returns false on miss, for protected values, or when not initialized.
    bool lookup(bool template_layer, const uint16_t* key, uint32_t key_len,
                const uint16_t** out_value, uint32_t* out_value_len) const;

    bool is_protected(const uint16_t* key, uint32_t key_len) const;

    PackStatus status() const { return status_; }
    const char* status_string() const;
    uint32_t entry_count() const { return entry_count_; }
    uint32_t display_count() const { return display_count_; }
    uint32_t template_count() const { return template_count_; }
    uint32_t protected_count() const { return protected_count_; }
    uint64_t source_set_id() const { return source_set_id_; }

private:
    struct ParsedEntry {
        uint64_t hash;
        uint32_t key_off;
        uint32_t key_bytes;
        uint32_t val_off;
        uint32_t val_bytes;
        uint32_t flags;
    };
    struct ParsedProtected {
        uint64_t hash;
        uint32_t key_off;
        uint32_t key_bytes;
    };

    const uint8_t* bytes_ = nullptr;
    uint32_t size_ = 0;
    uint32_t blob_offset_ = 0;
    uint32_t blob_size_ = 0;
    ParsedEntry* entries_ = nullptr;
    uint32_t entry_count_ = 0;
    ParsedProtected* protected_ = nullptr;
    uint32_t protected_count_ = 0;
    uint32_t* buckets_ = nullptr;
    uint32_t bucket_count_ = 0;
    uint32_t bucket_mask_ = 0;
    uint32_t* protected_buckets_ = nullptr;
    uint32_t protected_bucket_count_ = 0;
    uint32_t protected_bucket_mask_ = 0;
    uint32_t display_count_ = 0;
    uint32_t template_count_ = 0;
    uint64_t source_set_id_ = 0;
    PackStatus status_ = PackStatus::kOk;
    bool initialized_ = false;

    const uint16_t* key_units(const ParsedEntry& e) const;
    const uint16_t* value_units(const ParsedEntry& e) const;
    const uint16_t* protected_units(const ParsedProtected& p) const;
    bool probe_lookup(const uint32_t* buckets, uint32_t bucket_count, uint32_t mask,
                      uint64_t hash, const uint16_t* key, uint32_t key_len,
                      uint32_t wanted_flags, const ParsedEntry* entries,
                      uint32_t* out_index) const;
};

}  // namespace kosuzu
