#include "elf_guard.h"

#include <elf.h>
#include <link.h>
#include <string.h>

namespace kosuzu {
namespace platform {
namespace {

uint32_t read_le32(const uint8_t* p) {
    return static_cast<uint32_t>(p[0]) | (static_cast<uint32_t>(p[1]) << 8) |
           (static_cast<uint32_t>(p[2]) << 16) | (static_cast<uint32_t>(p[3]) << 24);
}

char lower_ascii(char c) {
    return (c >= 'A' && c <= 'Z') ? static_cast<char>(c - 'A' + 'a') : c;
}

struct FindContext {
    const char* suffix;
    LibraryInfo* out;
};

int find_callback(struct dl_phdr_info* info, size_t size, void* data) {
    (void)size;
    FindContext* ctx = static_cast<FindContext*>(data);
    if (!info || !info->dlpi_name || info->dlpi_name[0] == '\0') return 0;
    const size_t name_len = strlen(info->dlpi_name);
    const size_t suffix_len = strlen(ctx->suffix);
    if (name_len < suffix_len) return 0;
    if (strcmp(info->dlpi_name + name_len - suffix_len, ctx->suffix) != 0) return 0;
    ctx->out->base = static_cast<uintptr_t>(info->dlpi_addr);
    ctx->out->found = true;
    return 1;
}

struct NoteContext {
    uintptr_t base;
    uint32_t phnum;
    BuildId* out;
    bool found;
};

int note_callback(struct dl_phdr_info* info, size_t size, void* data) {
    (void)size;
    NoteContext* ctx = static_cast<NoteContext*>(data);
    if (!info || static_cast<uintptr_t>(info->dlpi_addr) != ctx->base) return 0;
    const ElfW(Phdr)* phdrs = info->dlpi_phdr;
    for (uint32_t i = 0; i < info->dlpi_phnum && i < ctx->phnum; ++i) {
        const ElfW(Phdr)& ph = phdrs[i];
        if (ph.p_type != PT_NOTE || ph.p_memsz < sizeof(ElfW(Nhdr))) continue;
        const uint8_t* seg = reinterpret_cast<const uint8_t*>(ctx->base + ph.p_vaddr);
        const size_t seg_size = static_cast<size_t>(ph.p_memsz);
        size_t off = 0;
        while (off + 12 <= seg_size) {
            const uint32_t namesz = read_le32(seg + off);
            const uint32_t descsz = read_le32(seg + off + 4);
            const uint32_t type = read_le32(seg + off + 8);
            const size_t name_off = off + 12;
            const size_t name_aligned = (static_cast<size_t>(namesz) + 3u) & ~size_t(3u);
            if (name_off > seg_size || name_aligned > seg_size - name_off) break;
            const size_t desc_off = name_off + name_aligned;
            const size_t desc_aligned = (static_cast<size_t>(descsz) + 3u) & ~size_t(3u);
            if (desc_off > seg_size || desc_aligned > seg_size - desc_off) break;
            if (type == NT_GNU_BUILD_ID && namesz == 4 &&
                memcmp(seg + name_off, "GNU", 4) == 0 && descsz > 0 && descsz <= sizeof(ctx->out->bytes)) {
                memcpy(ctx->out->bytes, seg + desc_off, descsz);
                ctx->out->size = descsz;
                ctx->found = true;
                return 1;
            }
            off = desc_off + desc_aligned;
            if (off <= desc_off) break;
        }
    }
    return 0;
}

}  // namespace

bool find_loaded_library(const char* suffix, LibraryInfo* out) {
    if (!suffix || !out) return false;
    LibraryInfo info;
    FindContext ctx{suffix, &info};
    dl_iterate_phdr(find_callback, &ctx);
    *out = info;
    return info.found;
}

bool read_gnu_build_id(const LibraryInfo& library, BuildId* out) {
    if (!out || !library.found) return false;
    BuildId id;
    NoteContext ctx{library.base, 0xFFFFu, &id, false};
    dl_iterate_phdr(note_callback, &ctx);
    if (!ctx.found) return false;
    *out = id;
    return true;
}

bool build_id_matches_hex(const BuildId& id, const char* hex) {
    if (!hex || id.size == 0) return false;
    static const char kHex[] = "0123456789abcdef";
    for (uint32_t i = 0; i < id.size; ++i) {
        const char hi = kHex[(id.bytes[i] >> 4) & 0xF];
        const char lo = kHex[id.bytes[i] & 0xF];
        if (lower_ascii(hex[i * 2]) != hi || lower_ascii(hex[i * 2 + 1]) != lo) return false;
    }
    return hex[id.size * 2] == '\0';
}

}  // namespace platform
}  // namespace kosuzu
