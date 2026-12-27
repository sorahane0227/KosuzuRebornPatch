#pragma once

#include <stdarg.h>
#include <stdint.h>

namespace kosuzu {
namespace platform {

// Reads debug.kosuzu_patch.log: 0 off, 1 error, 2 warn, 3 info (default),
// 4 debug. Takes effect once at loader start.
void log_init();

// Android log priorities (ANDROID_LOG_*): 3 debug, 4 info, 5 warn, 6 error.
bool log_enabled(int priority);
void log_printf(int priority, const char* format, ...)
    __attribute__((format(printf, 2, 3)));

// Logs prefix plus a truncated UTF-8 rendering of UTF-16 text.
void log_utf16(int priority, const char* prefix, const uint16_t* text, uint32_t length);

}  // namespace platform
}  // namespace kosuzu
