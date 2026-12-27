// KosuzuRebornPatch Stage 1 runtime spike (Android arm64-v8a).
// Minimal text display-layer inline hooks + diagnostics + keyword font test.
// No STL dependency: compiled with NDK clang and -nostdlib++.
#include <jni.h>
#include <android/log.h>
#include <dlfcn.h>
#include <link.h>
#include <pthread.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <fcntl.h>
#include <unistd.h>
#include <errno.h>
#include <stdint.h>
#include <stdarg.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <strings.h>

static const char* kTag = "KosuzuPatch";

// Baseline RVAs in the 2.1.0 (versionCode 2092) libil2cpp.so.
static constexpr uint32_t RVA_POPULATE_STRING = 0x2975BF0;
static constexpr uint32_t RVA_POPULATE_SB     = 0x2975D10;
static constexpr uint32_t RVA_POPULATE_CHAR   = 0x2975E54;
static constexpr uint32_t RVA_GETMSG_BY_LABEL = 0x251E3A4;
// Exported IL2CPP API virtual addresses (used as a load-integrity cross-check).
static constexpr uint32_t RVA_IL2CPP_STRING_NEW_UTF16 = 0x1471D18;

static constexpr uint32_t kExpectedString[4] = {0xD10143FFu, 0xA9017BFDu, 0xA9025FF8u, 0xA90357F6u};
static constexpr uint32_t kExpectedSb[4]     = {0xD10143FFu, 0xA9017BFDu, 0xA9025FF8u, 0xA90357F6u};
static constexpr uint32_t kExpectedChar[4]   = {0xD10183FFu, 0xA9017BFDu, 0xA90267FAu, 0xA9035FF8u};
static constexpr uint32_t kExpectedGetMsg[4] = {0xD10103FFu, 0xA9017BFDu, 0xA90257F6u, 0xA9034FF4u};

// Trampolines defined in trampolines.S.
extern "C" void kp_tramp_string(void* self, void* text, int start, int length);
extern "C" void kp_tramp_sb(void* self, void* sb, int start, int length);
extern "C" void kp_tramp_char(void* self, void* arr, int start, int length);
extern "C" void* kp_tramp_getmsg(void* self, void* ctx, void* label);

extern "C" __attribute__((visibility("hidden"))) void* kp_ret_string = nullptr;
extern "C" __attribute__((visibility("hidden"))) void* kp_ret_sb = nullptr;
extern "C" __attribute__((visibility("hidden"))) void* kp_ret_char = nullptr;
extern "C" __attribute__((visibility("hidden"))) void* kp_ret_getmsg = nullptr;

typedef void* (*Il2CppStringNewUtf16Fn)(const uint16_t*, int32_t);
static Il2CppStringNewUtf16Fn g_string_new_utf16 = nullptr;

// ---- Diagnostics -----------------------------------------------------------

static inline void log_line(int prio, const char* fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    __android_log_vprint(prio, kTag, fmt, ap);
    va_end(ap);
}

// ---- Translation table (spike) --------------------------------------------
// Stage 1 spike: a tiny embedded table to prove the display-layer pipeline.
// Entries are exact full-text matches in UTF-16. The production format will be
// generated from translation packages; this is not the final engine.
struct TranslationEntry {
    const char16_t* src;
    const char16_t* dst;
};

static const TranslationEntry kTranslations[] = {
    // Filled in after runtime string capture (or via generated header).
#include "spike_translations.inc"
};

static int utf16_to_utf8(const uint16_t* in, int in_len, char* out, int out_cap) {
    int o = 0;
    for (int i = 0; i < in_len && o + 4 < out_cap; ++i) {
        uint32_t c = in[i];
        if (c >= 0xD800 && c <= 0xDBFF && i + 1 < in_len) {
            uint32_t d = in[i + 1];
            if (d >= 0xDC00 && d <= 0xDFFF) {
                c = 0x10000 + ((c - 0xD800) << 10) + (d - 0xDC00);
                ++i;
            }
        }
        if (c < 0x80) {
            out[o++] = (char)c;
        } else if (c < 0x800) {
            out[o++] = (char)(0xC0 | (c >> 6));
            out[o++] = (char)(0x80 | (c & 0x3F));
        } else if (c < 0x10000) {
            out[o++] = (char)(0xE0 | (c >> 12));
            out[o++] = (char)(0x80 | ((c >> 6) & 0x3F));
            out[o++] = (char)(0x80 | (c & 0x3F));
        } else {
            out[o++] = (char)(0xF0 | (c >> 18));
            out[o++] = (char)(0x80 | ((c >> 12) & 0x3F));
            out[o++] = (char)(0x80 | ((c >> 6) & 0x3F));
            out[o++] = (char)(0x80 | (c & 0x3F));
        }
    }
    out[o] = '\0';
    return o;
}

// Log dedup table: logs each distinct backing text once (bounded).
static constexpr int kSeenCap = 4096;
static uint64_t g_seen_hashes[kSeenCap];
static int g_seen_count = 0;
static volatile int g_seen_lock = 0;

static uint64_t hash_u16(const uint16_t* s, int n) {
    uint64_t h = 1469598103934665603ull;
    for (int i = 0; i < n; ++i) {
        h ^= (uint64_t)s[i];
        h *= 1099511628211ull;
    }
    return h ? h : 1;
}

static bool mark_seen_and_log(const uint16_t* s, int n) {
    uint64_t h = hash_u16(s, n);
    bool first = false;
    while (__atomic_test_and_set(&g_seen_lock, __ATOMIC_ACQUIRE)) { /* spin */ }
    for (int i = 0; i < g_seen_count; ++i) {
        if (g_seen_hashes[i] == h) { first = false; goto unlock; }
    }
    if (g_seen_count < kSeenCap) g_seen_hashes[g_seen_count++] = h;
    first = true;
unlock:
    __atomic_clear(&g_seen_lock, __ATOMIC_RELEASE);
    if (!first) return false;
    static char utf8[16384];
    int max_u16 = n > 3000 ? 3000 : n;
    int len = utf16_to_utf8(s, max_u16, utf8, sizeof(utf8));
    __android_log_print(ANDROID_LOG_INFO, "KosuzuText", "TEXT[%d] len=%d: %s", n, len, utf8);
    return true;
}

// ---- Hooking core ----------------------------------------------------------

static bool patch_code_16(void* addr, const uint32_t words[4], const char* name) {
    long page = sysconf(_SC_PAGESIZE);
    uintptr_t start = (uintptr_t)addr & ~(uintptr_t)(page - 1);
    uintptr_t end = ((uintptr_t)addr + 16 + (uintptr_t)page - 1) & ~(uintptr_t)(page - 1);
    // Android 14 SELinux denies execmod when restoring X after the file-backed
    // page became dirty, so request RWX in one step and leave the page RWX.
    if (mprotect((void*)start, (size_t)(end - start), PROT_READ | PROT_WRITE | PROT_EXEC) != 0) {
        log_line(ANDROID_LOG_ERROR, "mprotect RWX failed for %s @%p: %d (%s)", name, addr, errno, strerror(errno));
        return false;
    }
    memcpy(addr, words, 16);
    __builtin___clear_cache((char*)addr, (char*)addr + 16);
    asm volatile("isb" ::: "memory");
    log_line(ANDROID_LOG_INFO, "patched %s @%p (page left RWX)", name, addr);
    return true;
}

static bool install_hook(uintptr_t target, const uint32_t expected[4], void* hook, const char* name, void** return_slot) {
    const uint32_t* p = (const uint32_t*)target;
    if (p[0] != expected[0] || p[1] != expected[1] || p[2] != expected[2] || p[3] != expected[3]) {
        log_line(ANDROID_LOG_ERROR, "prologue mismatch for %s @%p: %08x %08x %08x %08x - refusing hook",
                 name, (void*)target, p[0], p[1], p[2], p[3]);
        return false;
    }
    *return_slot = (void*)(target + 16);
    uint64_t hook_addr = (uint64_t)(uintptr_t)hook;
    uint32_t words[4] = {0x58000051u, 0xD61F0220u, (uint32_t)(hook_addr & 0xFFFFFFFFu), (uint32_t)(hook_addr >> 32)};
    return patch_code_16((void*)target, words, name);
}

// ---- Text backing array access --------------------------------------------
// TMP_Text::m_TextBackingArray lives at 0x6A8: { uint32[] m_Array; int m_Count; }
// which matches the 2.1.0 metadata layout (TMP_Text field offset 0x6A8/count 0x6B0).
static constexpr uint32_t TMP_OFF_BACKING_ARRAY = 0x6A8;
static constexpr uint32_t TMP_OFF_BACKING_COUNT = 0x6B0;

static bool read_backing_u16(void* self, uint16_t* out, int out_cap, int* out_len) {
    uint8_t* base = (uint8_t*)self;
    void* arr = *(void**)(base + TMP_OFF_BACKING_ARRAY);
    int count = *(int*)(base + TMP_OFF_BACKING_COUNT);
    if (!arr || count <= 0) { *out_len = 0; return false; }
    if (count > out_cap) count = out_cap;
    // Il2CppArray: klass(0), monitor(8), bounds(0x10), max_length(0x18), data(0x20).
    const uint32_t* data = (const uint32_t*)((uint8_t*)arr + 0x20);
    for (int i = 0; i < count; ++i) out[i] = (uint16_t)data[i];
    *out_len = count;
    return true;
}

static void replace_backing_with_u16(void* self, const uint16_t* s, int n, const char* why) {
    if (!g_string_new_utf16) return;
    void* managed = g_string_new_utf16(s, n);
    if (!managed) {
        log_line(ANDROID_LOG_ERROR, "il2cpp_string_new_utf16 returned null (%s)", why);
        return;
    }
    // Re-enter the original string overload via its trampoline: full replacement.
    kp_tramp_string(self, managed, 0, n);
    log_line(ANDROID_LOG_INFO, "APPLY (%s) len=%d", why, n);
}

static int find_translation(const uint16_t* text, int len) {
    for (size_t i = 0; i < sizeof(kTranslations) / sizeof(kTranslations[0]); ++i) {
        const char16_t* src = kTranslations[i].src;
        int n = 0;
        while (src[n]) ++n;
        if (n != len) continue;
        bool eq = true;
        for (int k = 0; k < len; ++k) {
            if ((uint16_t)src[k] != text[k]) { eq = false; break; }
        }
        if (eq) return (int)i;
    }
    return -1;
}

static void process_backing(void* self, const char* origin) {
    if (!self) return;
    uint16_t buf[16384];
    int len = 0;
    if (!read_backing_u16(self, buf, (int)(sizeof(buf) / sizeof(buf[0])), &len)) return;
    mark_seen_and_log(buf, len);
    int idx = find_translation(buf, len);
    if (idx >= 0) {
        const char16_t* dst = kTranslations[idx].dst;
        int n = 0;
        while (dst[n]) ++n;
        char from8[1024];
        utf16_to_utf8(buf, len > 200 ? 200 : len, from8, sizeof(from8));
        log_line(ANDROID_LOG_INFO, "TRANSLATE match[%d] (%s): %s", idx, origin, from8);
        replace_backing_with_u16(self, (const uint16_t*)dst, n, "text");
    }
}

// ---- Hook entry points -----------------------------------------------------

extern "C" void hook_populate_string(void* self, void* text, int start, int length) {
    kp_tramp_string(self, text, start, length);
    process_backing(self, "string");
}

extern "C" void hook_populate_sb(void* self, void* sb, int start, int length) {
    kp_tramp_sb(self, sb, start, length);
    process_backing(self, "stringbuilder");
}

extern "C" void hook_populate_char(void* self, void* arr, int start, int length) {
    kp_tramp_char(self, arr, start, length);
    process_backing(self, "chararray");
}

// Template-layer overrides keyed by MessageMap label (Stage 1 spike demo).
// Values keep runtime placeholders such as {0} so callers still format them.
struct LabelTranslation {
    const char* label;
    const char16_t* dst;
};
static const LabelTranslation kLabelTranslations[] = {
    {"title_version", u"版本 {0}"},
    {"permit", u"下一步"},
};

// Read an IL2CPP System.String: length at +0x10, UTF-16 chars at +0x14.
static int read_managed_string_u16(void* str, uint16_t* out, int cap) {
    if (!str) return 0;
    int n = *(int*)((uint8_t*)str + 0x10);
    if (n <= 0) return 0;
    if (n > cap) n = cap;
    memcpy(out, (const uint8_t*)str + 0x14, (size_t)n * 2);
    return n;
}

// Template-layer hook (Stage 1 task 4). Instance method:
//   string MessageMapAccessor.GetMessageByLabel(IMessageMapContext, string label)
// x0 = this, x1 = context, x2 = label.
extern "C" void* hook_getmsg_by_label(void* self, void* ctx, void* label) {
    void* result = kp_tramp_getmsg(self, ctx, label);
    static int calls = 0;
    int c = __atomic_add_fetch(&calls, 1, __ATOMIC_RELAXED);
    uint16_t lb[256];
    int ln = read_managed_string_u16(label, lb, 255);
    if (c <= 24) {
        lb[ln] = 0;
        char l8[1024];
        utf16_to_utf8(lb, ln, l8, sizeof(l8));
        log_line(ANDROID_LOG_INFO, "LABEL #%d: %s -> %p", c, l8, result);
    }
    for (size_t i = 0; i < sizeof(kLabelTranslations) / sizeof(kLabelTranslations[0]); ++i) {
        const char* key = kLabelTranslations[i].label;
        int kn = 0;
        while (key[kn]) ++kn;
        if (kn != ln) continue;
        bool eq = true;
        for (int k = 0; k < ln; ++k) {
            if ((uint16_t)(unsigned char)key[k] != lb[k]) { eq = false; break; }
        }
        if (!eq) continue;
        if (!g_string_new_utf16) break;
        const char16_t* dst = kLabelTranslations[i].dst;
        int dn = 0;
        while (dst[dn]) ++dn;
        void* translated = g_string_new_utf16((const uint16_t*)dst, dn);
        if (translated) {
            log_line(ANDROID_LOG_INFO, "APPLY_LABEL (%s) len=%d", key, dn);
            return translated;
        }
    }
    return result;
}

// ---- Loader / IL2CPP discovery --------------------------------------------

static uintptr_t g_il2cpp_base = 0;

static int phdr_cb(struct dl_phdr_info* info, size_t size, void* data) {
    (void)size; (void)data;
    if (!info->dlpi_name) return 0;
    const char* n = info->dlpi_name;
    size_t len = strlen(n);
    const char* suffix = "/libil2cpp.so";
    size_t sl = strlen(suffix);
    if (len >= sl && strcmp(n + len - sl, suffix) == 0) {
        g_il2cpp_base = (uintptr_t)info->dlpi_addr;
        return 1;
    }
    if (strcmp(n, "libil2cpp.so") == 0) {
        g_il2cpp_base = (uintptr_t)info->dlpi_addr;
        return 1;
    }
    return 0;
}

static bool install_all_hooks(void* il2cpp_handle) {
    g_il2cpp_base = 0;
    dl_iterate_phdr(phdr_cb, nullptr);
    if (!g_il2cpp_base) {
        log_line(ANDROID_LOG_ERROR, "could not resolve libil2cpp base address");
        return false;
    }
    void* api = dlsym(il2cpp_handle, "il2cpp_string_new_utf16");
    if (!api) {
        log_line(ANDROID_LOG_ERROR, "il2cpp_string_new_utf16 export missing: %s", dlerror());
        return false;
    }
    uintptr_t expected_api = g_il2cpp_base + RVA_IL2CPP_STRING_NEW_UTF16;
    if ((uintptr_t)api != expected_api) {
        log_line(ANDROID_LOG_ERROR, "il2cpp export mismatch: api=%p expected=%p base=%p - refusing hooks",
                 api, (void*)expected_api, (void*)g_il2cpp_base);
        return false;
    }
    g_string_new_utf16 = (Il2CppStringNewUtf16Fn)api;
    log_line(ANDROID_LOG_INFO, "libil2cpp base=%p string_new_utf16=%p", (void*)g_il2cpp_base, api);

    bool ok = true;
    ok &= install_hook(g_il2cpp_base + RVA_POPULATE_STRING, kExpectedString,
                       (void*)&hook_populate_string, "PopulateTextBackingArray(string)", &kp_ret_string);
    ok &= install_hook(g_il2cpp_base + RVA_POPULATE_SB, kExpectedSb,
                       (void*)&hook_populate_sb, "PopulateTextBackingArray(StringBuilder)", &kp_ret_sb);
    ok &= install_hook(g_il2cpp_base + RVA_POPULATE_CHAR, kExpectedChar,
                       (void*)&hook_populate_char, "PopulateTextBackingArray(char[])", &kp_ret_char);
    ok &= install_hook(g_il2cpp_base + RVA_GETMSG_BY_LABEL, kExpectedGetMsg,
                       (void*)&hook_getmsg_by_label, "MessageMapAccessor.GetMessageByLabel", &kp_ret_getmsg);
    log_line(ANDROID_LOG_INFO, "hook installation %s (translations=%d)", ok ? "complete" : "completed with failures",
             (int)(sizeof(kTranslations) / sizeof(kTranslations[0])));
    return ok;
}

static void* loader_thread(void*) {
    void* h = nullptr;
    for (int i = 0; i < 6000; ++i) { // up to ~30s
        h = dlopen("libil2cpp.so", RTLD_NOLOAD | RTLD_NOW);
        if (h) break;
        usleep(5000);
    }
    if (!h) {
        log_line(ANDROID_LOG_ERROR, "libil2cpp.so did not appear; patch inactive");
        return nullptr;
    }
    log_line(ANDROID_LOG_INFO, "libil2cpp.so observed loaded handle=%p (poll %d)", h, 0);
    install_all_hooks(h);
    return nullptr;
}

extern "C" __attribute__((visibility("default"))) void kosuzu_patch_init(JavaVM* vm) {
    (void)vm;
    log_line(ANDROID_LOG_INFO, "KosuzuRebornPatch Stage 1 spike module init");
    pthread_t th;
    if (pthread_create(&th, nullptr, loader_thread, nullptr) != 0) {
        log_line(ANDROID_LOG_ERROR, "pthread_create failed");
    } else {
        pthread_detach(th);
    }
}
