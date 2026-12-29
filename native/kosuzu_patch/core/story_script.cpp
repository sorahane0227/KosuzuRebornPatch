#include "story_script.h"

#include <stdlib.h>
#include <string.h>

namespace kosuzu {
namespace {

constexpr uint32_t kMaxExpansionFactor = 4;
constexpr uint32_t kSlackUnits = 1024;
constexpr uint32_t kMaxCountDigits = 7;
constexpr uint32_t kMaxMergeLines = 16;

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
bool parse_tail_count(const uint16_t* line, uint32_t len, uint32_t* count,
                      uint32_t* count_begin_out = nullptr, uint32_t* count_end_out = nullptr) {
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
    if (count_begin_out) *count_begin_out = begin;
    if (count_end_out) *count_end_out = end;
    return true;
}

bool has_line_break(const uint16_t* data, uint32_t len) {
    if (!data) return false;
    for (uint32_t i = 0; i < len; ++i) {
        if (data[i] == '\r' || data[i] == '\n') return true;
    }
    return false;
}

bool is_sentence_end(uint16_t c) {
    return c == 0x3002u || c == 0xFF01u || c == 0xFF1Fu || c == 0x2026u;
}

bool is_closing_quote(uint16_t c) {
    return c == 0x201Du || c == 0x2019u || c == 0x300Du || c == 0x300Fu ||
           c == 0xFF09u || c == ')' || c == 0x3011u || c == ']';
}

// True when the last visible character of a translated line ends a sentence
// (。！？…), ignoring trailing spaces, closing quotes and TMP tags.
bool ends_sentence(const uint16_t* data, uint32_t len) {
    if (!data) return false;
    uint32_t e = len;
    while (true) {
        while (e > 0 && (data[e - 1] == ' ' || data[e - 1] == '\t' || data[e - 1] == 0x3000u)) --e;
        if (e > 0 && data[e - 1] == '>') {
            uint32_t i = e - 1;
            while (i > 0 && data[i - 1] != '<') --i;
            if (i > 0) {
                e = i - 1;
                continue;
            }
        }
        if (e > 0 && is_closing_quote(data[e - 1])) {
            --e;
            continue;
        }
        break;
    }
    return e > 0 && is_sentence_end(data[e - 1]);
}

// Finds a paragraph-final visible full stop (。), ignoring trailing spaces,
// tabs, U+3000 and trailing TMP tags.  Closing quotes are deliberately not
// skipped: a paragraph ending in 。” ends with a quote, not a full stop, and
// stays unchanged.
bool find_trailing_full_stop(const uint16_t* data, uint32_t len, uint32_t* index) {
    if (!data) return false;
    uint32_t e = len;
    while (true) {
        while (e > 0 && (data[e - 1] == ' ' || data[e - 1] == '\t' || data[e - 1] == 0x3000u)) --e;
        if (e > 0 && data[e - 1] == '>') {
            uint32_t i = e - 1;
            while (i > 0 && data[i - 1] != '<') --i;
            if (i > 0) {
                e = i - 1;
                continue;
            }
        }
        break;
    }
    if (e > 0 && data[e - 1] == 0x3002u) {
        if (index) *index = e - 1;
        return true;
    }
    return false;
}

// Appends a translated dialogue line, optionally omitting its paragraph-final
// full stop while keeping any trailing TMP tag / whitespace suffix verbatim.
void append_dialogue_line(Writer& w, const uint16_t* data, uint32_t len, bool strip_period) {
    uint32_t period = 0;
    if (strip_period && find_trailing_full_stop(data, len, &period)) {
        w.append(data, period);
        w.append(data + period + 1, len - period - 1);
    } else {
        w.append(data, len);
    }
}

// True when no further non-empty text line occurs before the next block marker
// (or end of script) starting at `start`.  Used in marker mode to identify the
// last line of a block so only its paragraph-final full stop is removed.
bool is_last_marker_text_line(const uint16_t* source, uint32_t source_len, uint32_t start) {
    uint32_t p = start;
    while (p < source_len) {
        uint32_t e = p;
        while (e < source_len && source[e] != '\r' && source[e] != '\n') ++e;
        if (e > p) return is_marker_line(source + p, e - p);
        if (e < source_len) {
            if (source[e] == '\r' && e + 1 < source_len && source[e + 1] == '\n') {
                e += 2;
            } else {
                e += 1;
            }
        }
        p = e;
    }
    return true;
}

void append_decimal(Writer& w, uint32_t value) {
    uint16_t digits[10];
    uint32_t n = 0;
    do {
        digits[n++] = static_cast<uint16_t>('0' + value % 10);
        value /= 10;
    } while (value != 0);
    while (n > 0) w.append_u16(digits[--n]);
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
                    // Only the last line of the dialogue block is the end of
                    // the paragraph; drop a single trailing full stop there.
                    append_dialogue_line(w, value, value_len, remaining == 1);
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
                    append_dialogue_line(w, value, value_len,
                                         is_last_marker_text_line(source, source_len, next));
                    ++st.translated_lines;
                } else {
                    w.append(line, line_len);
                }
            }
        } else if (has_command) {
            ++st.commands;

            // Multiline dialogue blocks (TALK / TALK_SD / SET_TALK_POPUP) are
            // hard-wrapped to the Japanese source layout.  When every line in
            // the block has a single-line Chinese replacement, remove breaks
            // that split a sentence in the middle, keep the break when the
            // preceding line ends a sentence (。！？…), and rewrite the block
            // count to the resulting number of text lines so the engine's text
            // widget can wrap the joined Chinese naturally.  If any line is
            // not translated, fall back to the original line-by-line behavior.
            bool merged_block = false;
            uint32_t tail_count = 0;
            uint32_t count_begin = 0;
            uint32_t count_end = 0;
            const bool has_tail = parse_tail_count(line, line_len, &tail_count,
                                                   &count_begin, &count_end);
            const bool mergeable = span_eq(command, "TALK") || span_eq(command, "TALK_SD") ||
                                   span_eq(command, "SET_TALK_POPUP");
            if (mergeable && has_tail && tail_count >= 2 && tail_count <= kMaxMergeLines) {
                uint32_t term_starts[kMaxMergeLines];
                uint32_t term_lens[kMaxMergeLines];
                const uint16_t* value_ptrs[kMaxMergeLines];
                uint32_t value_lens[kMaxMergeLines];
                uint32_t cursor = next;
                bool block_ok = true;
                for (uint32_t k = 0; k < tail_count; ++k) {
                    if (cursor >= source_len) {
                        block_ok = false;
                        break;
                    }
                    uint32_t end = cursor;
                    while (end < source_len && source[end] != '\r' && source[end] != '\n') ++end;
                    if (end == cursor) {
                        block_ok = false;
                        break;
                    }
                    uint32_t after = end;
                    if (after < source_len) {
                        if (source[after] == '\r' && after + 1 < source_len && source[after + 1] == '\n') {
                            after += 2;
                        } else {
                            after += 1;
                        }
                    }
                    const uint16_t* value = nullptr;
                    uint32_t value_len = 0;
                    if (!lookup_into(source + cursor, end - cursor, lookup, ctx, &value, &value_len) ||
                        has_line_break(value, value_len)) {
                        block_ok = false;
                        break;
                    }
                    term_starts[k] = end;
                    term_lens[k] = after - end;
                    value_ptrs[k] = value;
                    value_lens[k] = value_len;
                    cursor = after;
                }
                if (block_ok) {
                    uint32_t out_lines = 1;
                    for (uint32_t k = 0; k + 1 < tail_count; ++k) {
                        if (ends_sentence(value_ptrs[k], value_lens[k])) ++out_lines;
                    }
                    bool speaker_replaced = false;
                    if (span_eq(command, "TALK")) {
                        uint32_t speaker_begin = comma + 1;
                        uint32_t speaker_end = speaker_begin;
                        while (speaker_end < line_len && line[speaker_end] != ',') ++speaker_end;
                        if (speaker_end > speaker_begin) {
                            const uint16_t* value = nullptr;
                            uint32_t value_len = 0;
                            if (lookup_into(line + speaker_begin, speaker_end - speaker_begin, lookup,
                                            ctx, &value, &value_len)) {
                                w.append(line, speaker_begin);
                                w.append(value, value_len);
                                w.append(line + speaker_end, count_begin - speaker_end);
                                speaker_replaced = true;
                                ++st.translated_speakers;
                            }
                        }
                    }
                    if (!speaker_replaced) w.append(line, count_begin);
                    append_decimal(w, out_lines);
                    w.append(line + count_end, line_len - count_end);
                    // Command line terminator.
                    w.append(source + line_end, next - line_end);
                    for (uint32_t k = 0; k < tail_count; ++k) {
                        // Drop the paragraph-final full stop only from the last
                        // translated line of the block; periods inside the
                        // block stay so sentence breaks are preserved.
                        append_dialogue_line(w, value_ptrs[k], value_lens[k],
                                             k + 1 == tail_count);
                        ++st.translated_lines;
                        if (k + 1 < tail_count) {
                            // Keep the original line ending only at a sentence
                            // boundary; drop mid-sentence hard wraps.
                            if (ends_sentence(value_ptrs[k], value_lens[k])) {
                                w.append(source + term_starts[k], term_lens[k]);
                            }
                        } else {
                            // Terminator of the last original text line.
                            w.append(source + term_starts[k], term_lens[k]);
                        }
                    }
                    if (w.overflow) {
                        free(buf);
                        return false;
                    }
                    pos = cursor;
                    mode = Mode::kMarker;
                    remaining = 0;
                    merged_block = true;
                }
            }
            if (merged_block) continue;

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
