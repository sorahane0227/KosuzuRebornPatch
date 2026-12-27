#include "hook.h"

#include <android/log.h>
#include <errno.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

#include "log.h"

namespace kosuzu {
namespace platform {
namespace {

bool write_words(uintptr_t target, const uint32_t words[4], const char* name) {
    if ((target & 3u) != 0) {
        log_printf(ANDROID_LOG_ERROR, "hook %s: unaligned target %p", name, (void*)target);
        return false;
    }
    const long page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0 || (page_size & (page_size - 1)) != 0) return false;
    const uintptr_t page_mask = static_cast<uintptr_t>(page_size - 1);
    const uintptr_t start = target & ~page_mask;
    const uintptr_t end = (target + 16u + page_mask) & ~page_mask;
    if (mprotect((void*)start, static_cast<size_t>(end - start),
                 PROT_READ | PROT_WRITE | PROT_EXEC) != 0) {
        log_printf(ANDROID_LOG_ERROR, "hook %s: mprotect RWX failed @%p: %d (%s)", name,
                   (void*)target, errno, strerror(errno));
        return false;
    }
    memcpy((void*)target, words, 16);
    __builtin___clear_cache(reinterpret_cast<char*>(target), reinterpret_cast<char*>(target + 16));
    __asm__ __volatile__("isb" ::: "memory");
    return true;
}

}  // namespace

bool install_inline_hook(uintptr_t target, const uint32_t expected[4], void* handler,
                         HookRecord* record, const char* name) {
    if (!record || !handler || !expected || target == 0) return false;
    const volatile uint32_t* p = reinterpret_cast<const volatile uint32_t*>(target);
    for (int i = 0; i < 4; ++i) {
        if (p[i] != expected[i]) {
            log_printf(ANDROID_LOG_ERROR,
                       "hook %s: prologue mismatch @%p got %08x %08x %08x %08x expected %08x %08x %08x %08x",
                       name, (void*)target, p[0], p[1], p[2], p[3], expected[0], expected[1],
                       expected[2], expected[3]);
            return false;
        }
    }
    HookRecord rec;
    rec.target = target;
    for (int i = 0; i < 4; ++i) rec.original[i] = expected[i];
    const uint64_t handler_addr = static_cast<uint64_t>(reinterpret_cast<uintptr_t>(handler));
    rec.patched[0] = 0x58000051u;  // ldr x17, #8
    rec.patched[1] = 0xD61F0220u;  // br x17
    rec.patched[2] = static_cast<uint32_t>(handler_addr & 0xFFFFFFFFu);
    rec.patched[3] = static_cast<uint32_t>(handler_addr >> 32);
    if (!write_words(target, rec.patched, name)) return false;
    rec.installed = true;
    *record = rec;
    log_printf(ANDROID_LOG_INFO, "hook %s installed @%p handler=%p", name, (void*)target, handler);
    return true;
}

bool remove_inline_hook(HookRecord* record, const char* name) {
    if (!record || !record->installed) return true;
    if (!write_words(record->target, record->original, name)) return false;
    record->installed = false;
    log_printf(ANDROID_LOG_INFO, "hook %s removed @%p", name, (void*)record->target);
    return true;
}

}  // namespace platform
}  // namespace kosuzu
