#ifndef KOSUZU_CORE_STORY_SCRIPT_H
#define KOSUZU_CORE_STORY_SCRIPT_H

#include <stdint.h>

namespace kosuzu {

// Translation lookup callback used while walking a story script.  The returned
// pointer must remain valid until the callback is invoked again (the engine's
// pack blob satisfies this).
typedef bool (*StoryLookupFn)(void* ctx, const uint16_t* key, uint32_t key_len,
                              const uint16_t** value, uint32_t* value_len);

struct StoryTranslationStats {
    uint32_t commands;
    uint32_t translated_lines;
    uint32_t translated_speakers;
};

// Translates dialogue lines and TALK speaker names in a decoded story script
// while preserving commands, markers, blank lines and exact line endings.
// Returns false (and leaves *out untouched) when no replacement was found or
// the output would exceed the bounded expansion limit.
bool translate_story_script(const uint16_t* source, uint32_t source_len,
                            StoryLookupFn lookup, void* ctx,
                            uint16_t** out, uint32_t* out_len,
                            StoryTranslationStats* stats);

void free_story_script(uint16_t* buffer);

}  // namespace kosuzu

#endif
