#include "story_script.h"

#include <stdlib.h>
#include <string.h>

namespace kosuzu {
namespace {

constexpr uint32_t kMaxExpansionFactor = 4;
constexpr uint32_t kSlackUnits = 1024;
constexpr uint32_t kMaxCountDigits = 7;

struct Span {
    const uint16_t* data;
    uint32_t len;
};

enum class Mode {
    kNone,
    kCount,   // consume the next N lines as dedicated text lines
    kMarker,  // consume text lines until a block marker line
};

struct Writer {
    uint16_t* buf;
    uint32_t cap;
    uint32_t len;
    bool overflow;

    void append(const uint16_t* data, uint32_t n) {
        if (overflow || n > cap - len) {
            overflow = true;
            return;
        }
        if (n) memcpy(buf + len, data, static_cast<size_t>(n) * sizeof(uint16_t));
        len += n;
    }
    void append_u16(uint16_t c) {
        if (overflow || len >= cap) {
            overflow = true;
            return;
        }
        buf[len++] = c;
    }
};

bool is_upper(uint16_t c) { return c >= 'A' && c <= 'Z'; }
bool is_digit(uint16_t c) { return c >= '0' && c <= '9'; }
bool is_cmd_char(uint16_t c) {
    return is_upper(c) || is_digit(c) || c == '_';
}
bool is_marker_char(uint16_t c) {
    return is_upper(c) || (c >= 'a' && c <= 'z') || is_digit(c) || c == '_';
}
bool is_blank_char(uint16_t c) { return c == ' ' || c == '\t'; }

bool span_eq(Span s, const char* lit) {
    const uint32_t n = static_cast<uint32_t>(strlen(lit));
    if (s.len != n) return false;
    for (uint32_t i = 0; i < n; ++i) {
        if (s.data[i] != static_cast<unsigned char>(lit[i])) return false;
    }
    return true;
}

// Returns whether the line starts with an uppercase command token followed by
// a comma.  On success sets *command and *comma position.
bool parse_command(const uint16_t* line, uint32_t len, Span* command, uint32_t* comma) {
    if (len < 2 || !is_upper(line[0])) return false;
    uint32_t i = 0;
    while (i < len && line[i] != ',') {
        if (!is_cmd_char(line[i]) || i >= 48) return false;
        ++i;
    }
    if (i == 0 || i >= len || line[i] != ',') return false;
    command->data = line;
    command->len = i;
    *comma = i;
    return true;
}

// Matches the block marker grammar: [A-Za-z0-9_]+_[0-9]+, after trimming
// surrounding ASCII spaces/tabs.
bool is_marker_line(const uint16_t* line, uint32_t len) {
    uint32_t b = 0;
    uint32_t e = len;
    while (b < e && is_blank_char(line[b])) ++b;
    while (e > b && is_blank_char(line[e - 1])) --e;
    if (e - b < 3) return false;
    uint32_t us = e;
    for (uint32_t i = e; i > b; --i) {
        if (line[i - 1] == '_') {
            us = i - 1;
            break;
        }
    }
    if (us == e || us == b) return false;
    for (uint32_t i = b; i < us; ++i) {
        if (!is_marker_char(line[i])) return false;
    }
    if (e - (us + 1) > 9) return false;
    for (uint32_t i = us + 1; i < e; ++i) {
        if (!is_digit(line[i])) return false;
    }
    return true;
}

// Reads the last non-empty comma-separated field as an unsigned decimal count.
bool parse_tail_count(const uint16_t* line, uint32_t len, uint32_t* count) {
    uint32_t end = len;
    while (end > 0) {
        // Skip any trailing run of empty fields (commas).
        if (line[end - 1] == ',') {
            --end;
            continue;
        }
        break;
    }
    if (end == 0) return false;
    uint32_t begin = end;
    while (begin > 0 && line[begin - 1] != ',') --begin;
    const uint32_t n = end - begin;
    if (n == 0 || n > kMaxCountDigits) return false;
    uint32_t value = 0;
    for (uint32_t i = begin; i < end; ++i) {
        if (!is_digit(line[i])) return false;
        value = value * 10 + static_cast<uint32_t>(line[i] - '0');
    }
    if (value > 1000000u) return false;
    *count = value;
    return true;
}

bool lookup_into(const uint16_t* key, uint32_t key_len, StoryLookupFn lookup,
                 void* ctx, const uint16_t** value, uint32_t* value_len) {
    *value = nullptr;
    *value_len = 0;
    if (!lookup || key_len == 0) return false;
    if (!lookup(ctx, key, key_len, value, value_len)) return false;
    return *value != nullptr && *value_len > 0;
}

}  // namespace

bool translate_story_script(const uint16_t* source, uint32_t source_len,
                            StoryLookupFn lookup, void* ctx,
                            uint16_t** out, uint32_t* out_len,
                            StoryTranslationStats* stats) {
    if (!out) return false;
    *out = nullptr;
    if (out_len) *out_len = 0;
    if (stats) *stats = StoryTranslationStats{0, 0, 0};
    if (!source || source_len == 0 || !lookup) return false;

    // Bounded output allocation: enough for generous, shorter Chinese lines.
    if (source_len > (0xFFFFFFFFu - kSlackUnits) / kMaxExpansionFactor) return false;
    const uint32_t cap = source_len * kMaxExpansionFactor + kSlackUnits;
    uint16_t* buf = static_cast<uint16_t*>(malloc(static_cast<size_t>(cap) * sizeof(uint16_t)));
    if (!buf) return false;

    Writer w{buf, cap, 0, false};
    StoryTranslationStats st{0, 0, 0};
    Mode mode = Mode::kNone;
    uint32_t remaining = 0;

    uint32_t pos = 0;
    while (pos < source_len) {
        uint32_t line_end = pos;
        while (line_end < source_len && source[line_end] != '\r' && source[line_end] != '\n') {
            ++line_end;
        }
        const uint16_t* line = source + pos;
        const uint32_t line_len = line_end - pos;
        uint32_t next = line_end;
        if (next < source_len) {
            if (source[next] == '\r' && next + 1 < source_len && source[next + 1] == '\n') {
                next += 2;
            } else {
                next += 1;
            }
        }

        Span command{nullptr, 0};
        uint32_t comma = 0;
        const bool has_command = parse_command(line, line_len, &command, &comma);

        if (mode == Mode::kCount && remaining > 0) {
            if (line_len > 0) {
                const uint16_t* value = nullptr;
                uint32_t value_len = 0;
                if (lookup_into(line, line_len, lookup, ctx, &value, &value_len)) {
                    w.append(value, value_len);
                    ++st.translated_lines;
                } else {
                    w.append(line, line_len);
                }
            }
            --remaining;
            if (remaining == 0) mode = Mode::kMarker;
        } else if (mode == Mode::kMarker && is_marker_line(line, line_len)) {
            mode = Mode::kNone;
            w.append(line, line_len);
        } else if (mode == Mode::kMarker) {
            if (line_len > 0) {
                const uint16_t* value = nullptr;
                uint32_t value_len = 0;
                if (lookup_into(line, line_len, lookup, ctx, &value, &value_len)) {
                    w.append(value, value_len);
                    ++st.translated_lines;
                } else {
                    w.append(line, line_len);
                }
            }
        } else if (has_command) {
            ++st.commands;
            mode = Mode::kNone;
            remaining = 0;
            if (span_eq(command, "TALK")) {
                // Speaker name is the second CSV field; translate it in place
                // while preserving the command prefix and remaining fields.
                uint32_t speaker_begin = comma + 1;
                uint32_t speaker_end = speaker_begin;
                while (speaker_end < line_len && line[speaker_end] != ',') ++speaker_end;
                bool replaced = false;
                if (speaker_end > speaker_begin) {
                    const uint16_t* value = nullptr;
                    uint32_t value_len = 0;
                    if (lookup_into(line + speaker_begin, speaker_end - speaker_begin, lookup, ctx,
                                    &value, &value_len)) {
                        w.append(line, speaker_begin);
                        w.append(value, value_len);
                        w.append(line + speaker_end, line_len - speaker_end);
                        ++st.translated_speakers;
                        replaced = true;
                    }
                }
                if (!replaced) w.append(line, line_len);
                uint32_t count = 0;
                if (parse_tail_count(line, line_len, &count)) {
                    mode = Mode::kCount;
                    remaining = count;
                    if (count == 0) mode = Mode::kMarker;
                }
            } else if (span_eq(command, "TALK_SD")) {
                w.append(line, line_len);
                uint32_t count = 0;
                if (parse_tail_count(line, line_len, &count)) {
                    mode = Mode::kCount;
                    remaining = count;
                    if (count == 0) mode = Mode::kMarker;
                }
            } else if (span_eq(command, "SET_CARD_TEXT") || span_eq(command, "INFO_BOARD") ||
                       span_eq(command, "SET_TALK_POPUP") || span_eq(command, "CHOICE_MESSAGE")) {
                w.append(line, line_len);
                mode = Mode::kMarker;
            } else {
                w.append(line, line_len);
            }
        } else {
            w.append(line, line_len);
        }

        if (w.overflow) {
            free(buf);
            return false;
        }

        // Preserve exact line terminator.
        if (next > line_end) w.append(source + line_end, next - line_end);
        if (w.overflow) {
            free(buf);
            return false;
        }
        pos = next;
    }

    if (st.translated_lines == 0 && st.translated_speakers == 0) {
        free(buf);
        return false;
    }
    *out = buf;
    if (out_len) *out_len = w.len;
    if (stats) *stats = st;
    return true;
}

void free_story_script(uint16_t* buffer) { free(buffer); }

}  // namespace kosuzu
