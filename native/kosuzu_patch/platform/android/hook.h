#pragma once

#include <stdint.h>

namespace kosuzu {
namespace platform {

struct HookRecord {
    uintptr_t target = 0;
    uint32_t original[4] = {0, 0, 0, 0};
    uint32_t patched[4] = {0, 0, 0, 0};
    bool installed = false;
};

// Writes a 16-byte absolute jump to handler at target:
//   ldr x17, #8 ; br x17 ; <handler u64>
// The caller must already have verified the prologue at target. On success
// original[] holds the replaced four instruction words. On Android the page is
// left RWX because Android 14+ SELinux denies restoring X after execmod.
bool install_inline_hook(uintptr_t target, const uint32_t expected[4], void* handler,
                         HookRecord* record, const char* name);

// Writes back the saved original words and clears record->installed.
bool remove_inline_hook(HookRecord* record, const char* name);

}  // namespace platform
}  // namespace kosuzu
