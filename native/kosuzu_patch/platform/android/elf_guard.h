#pragma once

#include <stdint.h>

namespace kosuzu {
namespace platform {

struct LibraryInfo {
    uintptr_t base = 0;
    bool found = false;
};

struct BuildId {
    uint8_t bytes[32] = {0};
    uint32_t size = 0;
};

// Finds a loaded shared object whose path ends with suffix (for example
// "/libil2cpp.so") using dl_iterate_phdr.
bool find_loaded_library(const char* suffix, LibraryInfo* out);

// Reads the first NT_GNU_BUILD_ID note from the loaded library's PT_NOTE
// segments. Returns false when no valid note exists.
bool read_gnu_build_id(const LibraryInfo& library, BuildId* out);

// Case-insensitive hex comparison (build-id is normally stored lowercase).
bool build_id_matches_hex(const BuildId& id, const char* hex);

}  // namespace platform
}  // namespace kosuzu
