#include "log.h"

#include <android/log.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <sys/system_properties.h>

#include "utf16.h"

namespace kosuzu {
namespace platform {
namespace {

constexpr const char* kTag = "KosuzuPatch";
volatile int g_min_priority = ANDROID_LOG_INFO;

int parse_level(const char* value) {
    if (!value || value[0] == '\0') return 3;
    if (value[1] != '\0') return 3;
    switch (value[0]) {
        case '0': return 0;
        case '1': return 1;
        case '2': return 2;
        case '3': return 3;
        case '4': return 4;
        default: return 3;
    }
}

}  // namespace

void log_init() {
    char value[PROP_VALUE_MAX];
    memset(value, 0, sizeof(value));
    const int len = __system_property_get("debug.kosuzu_patch.log", value);
    const int level = parse_level(len > 0 ? value : "");
    int min_prio = ANDROID_LOG_INFO;
    switch (level) {
        case 0: min_prio = ANDROID_LOG_FATAL + 1; break;  // nothing
        case 1: min_prio = ANDROID_LOG_ERROR; break;
        case 2: min_prio = ANDROID_LOG_WARN; break;
        case 3: min_prio = ANDROID_LOG_INFO; break;
        case 4: min_prio = ANDROID_LOG_VERBOSE; break;
        default: min_prio = ANDROID_LOG_INFO; break;
    }
    __atomic_store_n(&g_min_priority, min_prio, __ATOMIC_RELEASE);
}

bool log_enabled(int priority) {
    return priority >= __atomic_load_n(&g_min_priority, __ATOMIC_ACQUIRE);
}

void log_printf(int priority, const char* format, ...) {
    if (!log_enabled(priority)) return;
    char buffer[1024];
    va_list ap;
    va_start(ap, format);
    vsnprintf(buffer, sizeof(buffer), format, ap);
    va_end(ap);
    __android_log_write(priority, kTag, buffer);
}

void log_utf16(int priority, const char* prefix, const uint16_t* text, uint32_t length) {
    if (!log_enabled(priority)) return;
    char utf8[768];
    utf16_to_utf8(text, length, utf8, sizeof(utf8));
    __android_log_print(priority, kTag, "%s%s", prefix ? prefix : "", utf8);
}

}  // namespace platform
}  // namespace kosuzu
