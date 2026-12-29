// KosuzuRebornPatch runtime patch module (Android arm64-v8a).
// Version-guarded inline hooks + KZTP translation engine.
// No C++ standard library / exceptions / RTTI dependencies.
#include <android/log.h>
#include <dlfcn.h>
#include <jni.h>
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include <new>

#include "asset_loader.h"
#include "elf_guard.h"
#include "frame_rate_policy.h"
#include "hash.h"
#include "hook.h"
#include "kosuzu_patch.h"
#include "log.h"
#include "music_part.h"
#include "story_script.h"
#include "text_validator.h"
#include "translation_pack.h"
#include "translation_pack_format.h"
#include "utf16.h"

#include "kosuzu_adapter_config.h"

namespace kosuzu {
namespace generated {
enum HandlerKind : uint32_t {
    kHandlerPopulateString = 0,
    kHandlerPopulateStringBuilder = 1,
    kHandlerPopulateCharArray = 2,
    kHandlerGetMessageByLabel = 3,
    kHandlerSetCommandList = 4,
    kHandlerIsEmbeddedBundle = 5,
    kHandlerSetTargetFrameRate = 6,
};
}  // namespace generated
}  // namespace kosuzu

// ---- Generated trampoline/return-slot symbols ------------------------------
extern "C" void kp_tramp_populate_string(void* self, void* text, int start, int length);
extern "C" void kp_tramp_populate_stringbuilder(void* self, void* text, int start, int length);
extern "C" void kp_tramp_populate_chararray(void* self, void* text, int start, int length);
extern "C" void* kp_tramp_getmessage_by_label(void* self, void* ctx, void* label);
extern "C" bool kp_tramp_set_command_list(void* self, void* file);
extern "C" bool kp_tramp_is_embedded_bundle(void* self, void* name);
extern "C" void kp_tramp_set_target_frame_rate(int requested);

extern "C" __attribute__((visibility("hidden"))) void* kp_ret_populate_string = nullptr;
extern "C" __attribute__((visibility("hidden"))) void* kp_ret_populate_stringbuilder = nullptr;
extern "C" __attribute__((visibility("hidden"))) void* kp_ret_populate_chararray = nullptr;
extern "C" __attribute__((visibility("hidden"))) void* kp_ret_getmessage_by_label = nullptr;
extern "C" __attribute__((visibility("hidden"))) void* kp_ret_set_command_list = nullptr;
extern "C" __attribute__((visibility("hidden"))) void* kp_ret_is_embedded_bundle = nullptr;
extern "C" __attribute__((visibility("hidden"))) void* kp_ret_set_target_frame_rate = nullptr;

namespace {

using kosuzu::TranslationEngine;
using kosuzu::PackStatus;

constexpr const char* kPackAssetName = "kosuzu_zh_hans.bin";
constexpr const char* kHighFpsFeatureAssetName = "kosuzu_feature_high_fps";
constexpr int kMaxHooks = 8;
constexpr uint32_t kMaxBackingUnits = 16384;
constexpr uint32_t kMaxLabelUnits = 256;
constexpr uint32_t kMaxOriginalUnits = 4096;
constexpr uint32_t TMP_OFF_BACKING_ARRAY = 0x6A8;
constexpr uint32_t TMP_OFF_BACKING_COUNT = 0x6B0;
constexpr uint32_t MANAGED_STRING_LENGTH = 0x10;
constexpr uint32_t MANAGED_STRING_CHARS = 0x14;
constexpr uint32_t STRING_DOWNLOAD_M_STRING_DATA = 0x10;
constexpr uint32_t kMaxStoryScriptUnits = 4u * 1024u * 1024u;

typedef void* (*Il2CppStringNewUtf16Fn)(const uint16_t*, int32_t);
typedef void (*Il2CppWbarrierSetFieldFn)(void*, void*, void*);

JavaVM* g_vm = nullptr;
pthread_t g_loader;
int g_loader_started = 0;       // atomic
int g_shutdown_requested = 0;   // atomic
int g_active = 0;               // atomic: hooks enabled for translation
int g_init_started = 0;         // atomic

alignas(TranslationEngine) unsigned char g_engine_storage[sizeof(TranslationEngine)];
TranslationEngine* g_engine = nullptr;
uint8_t* g_pack_bytes = nullptr;
size_t g_pack_size = 0;
Il2CppStringNewUtf16Fn g_string_new_utf16 = nullptr;
Il2CppWbarrierSetFieldFn g_wbarrier_set_field = nullptr;
kosuzu::platform::HookRecord g_records[kMaxHooks];
int g_enabled_hook_count = 0;
int g_ui_c_ui_override = 0;     // atomic: localized c_ui/img.xab present in APK
int g_ui_hako_override = 0;     // atomic: localized hako/img.xab present in APK
int g_ui_m_ep_override = 0;     // atomic: localized m_ep/img.xab present in APK
int g_ui_m_event_override = 0;  // atomic: localized m_event/img.xab present in APK
int g_ui_m_cloud_override = 0;  // atomic: localized m_cloud/img.xab present in APK
int g_ui_logged_cui = 0;        // atomic
int g_ui_logged_hako = 0;       // atomic
int g_ui_logged_m_ep = 0;       // atomic
int g_ui_logged_m_event = 0;    // atomic
int g_ui_logged_m_cloud = 0;    // atomic
int g_font_matissevpro_override = 0;  // atomic: localized matissevpro.xab present in APK
int g_font_tsukuminpr6nb_override = 0;  // atomic: localized tsukuminpr6nb.xab present in APK
int g_font_logged_matissevpro = 0;    // atomic
int g_font_logged_tsukuminpr6nb = 0;  // atomic
int g_feature_high_fps = 0;     // atomic: optional high-fps marker present in APK
int g_feature_logged_fps_30 = 0;  // atomic
int g_feature_logged_fps_60 = 0;  // atomic

// Bounded thread-safe dedup log set (only used for diagnostics).
struct DedupSet {
    static constexpr int kCapacity = 2048;
    uint64_t hashes[kCapacity];
    int count;
    volatile int lock;

    bool first(uint64_t hash) {
        while (__atomic_test_and_set(&lock, __ATOMIC_ACQUIRE)) {
        }
        bool seen = false;
        for (int i = 0; i < count; ++i) {
            if (hashes[i] == hash) {
                seen = true;
                break;
            }
        }
        if (!seen && count < kCapacity) hashes[count++] = hash;
        __atomic_clear(&lock, __ATOMIC_RELEASE);
        return !seen;
    }
};

DedupSet g_text_log_seen = {{0}, 0, 0};
DedupSet g_apply_log_seen = {{0}, 0, 0};
DedupSet g_story_log_seen = {{0}, 0, 0};

uint64_t text_hash(uint8_t kind, const uint16_t* text, uint32_t length) {
    return kosuzu::fnv1a_u16(kind, text, length);
}

bool read_backing_u16(void* self, uint16_t* out, int out_cap, uint32_t* out_len) {
    if (!self || !out || !out_len || out_cap <= 0) return false;
    const uint8_t* base = static_cast<const uint8_t*>(self);
    void* arr = nullptr;
    int32_t count = 0;
    memcpy(&arr, base + TMP_OFF_BACKING_ARRAY, sizeof(arr));
    memcpy(&count, base + TMP_OFF_BACKING_COUNT, sizeof(count));
    if (!arr || count <= 0 || count > out_cap) return false;
    const uint32_t* data = reinterpret_cast<const uint32_t*>(static_cast<const uint8_t*>(arr) + 0x20);
    for (int i = 0; i < count; ++i) {
        const uint32_t c = data[i];
        if (c > 0xFFFFu) return false;
        out[i] = static_cast<uint16_t>(c);
    }
    *out_len = static_cast<uint32_t>(count);
    return true;
}

bool read_managed_string_u16(void* str, uint16_t* out, uint32_t cap, uint32_t* out_len) {
    if (!str || !out || !out_len || cap == 0) return false;
    int32_t length = 0;
    memcpy(&length, static_cast<const uint8_t*>(str) + MANAGED_STRING_LENGTH, sizeof(length));
    if (length <= 0 || static_cast<uint32_t>(length) > cap) return false;
    memcpy(out, static_cast<const uint8_t*>(str) + MANAGED_STRING_CHARS,
           static_cast<size_t>(length) * sizeof(uint16_t));
    *out_len = static_cast<uint32_t>(length);
    return true;
}

bool utf16_equals_ascii_units(const uint16_t* s, uint32_t length, const char* ascii) {
    if (!s || !ascii) return false;
    uint32_t i = 0;
    for (; ascii[i] != '\0'; ++i) {
        if (i >= length || s[i] != static_cast<uint8_t>(ascii[i])) return false;
    }
    return i == length;
}

bool replace_backing(void* self, const uint16_t* value, uint32_t length) {
    if (!self || !value || length == 0) return false;
    if (!g_string_new_utf16) {
        kosuzu::platform::log_printf(ANDROID_LOG_ERROR, "replace: string API unavailable");
        return false;
    }
    void* managed = g_string_new_utf16(value, static_cast<int32_t>(length));
    if (!managed) {
        kosuzu::platform::log_printf(ANDROID_LOG_ERROR, "replace: il2cpp_string_new_utf16 returned null");
        return false;
    }
    kp_tramp_populate_string(self, managed, 0, static_cast<int>(length));
    return true;
}

void process_backing(void* self, const char* origin) {
    if (!__atomic_load_n(&g_active, __ATOMIC_ACQUIRE)) return;
    TranslationEngine* engine = g_engine;
    if (!self || !engine) return;
    uint16_t source[kMaxBackingUnits];
    uint32_t source_len = 0;
    if (!read_backing_u16(self, source, static_cast<int>(kMaxBackingUnits), &source_len)) return;
    if (!kosuzu::utf16_is_valid_units(source, source_len)) return;

    if (kosuzu::platform::log_enabled(ANDROID_LOG_DEBUG)) {
        if (g_text_log_seen.first(text_hash(0x80, source, source_len))) {
            kosuzu::platform::log_utf16(ANDROID_LOG_DEBUG, "text: ", source, source_len);
        }
    }

    const uint16_t* value = nullptr;
    uint32_t value_len = 0;
    if (!engine->lookup(false, source, source_len, &value, &value_len)) return;
    if (!replace_backing(self, value, value_len)) return;
    if (kosuzu::platform::log_enabled(ANDROID_LOG_INFO)) {
        if (g_apply_log_seen.first(text_hash(0x81, source, source_len))) {
            kosuzu::platform::log_utf16(ANDROID_LOG_INFO, "apply display: ", value, value_len);
        }
    }
    (void)origin;
}

}  // namespace

// ---- Hook handlers ---------------------------------------------------------

extern "C" void kosuzu_hook_populate_string(void* self, void* text, int start, int length) {
    kp_tramp_populate_string(self, text, start, length);
    process_backing(self, "string");
}

extern "C" void kosuzu_hook_populate_stringbuilder(void* self, void* text, int start, int length) {
    kp_tramp_populate_stringbuilder(self, text, start, length);
    process_backing(self, "stringbuilder");
}

extern "C" void kosuzu_hook_populate_chararray(void* self, void* text, int start, int length) {
    kp_tramp_populate_chararray(self, text, start, length);
    process_backing(self, "chararray");
}

extern "C" void* kosuzu_hook_getmessage_by_label(void* self, void* ctx, void* label) {
    void* result = kp_tramp_getmessage_by_label(self, ctx, label);
    if (!__atomic_load_n(&g_active, __ATOMIC_ACQUIRE) || !label) return result;
    TranslationEngine* engine = g_engine;
    if (!engine) return result;
    uint16_t key[kMaxLabelUnits];
    uint32_t key_len = 0;
    if (!read_managed_string_u16(label, key, kMaxLabelUnits, &key_len)) return result;
    const uint16_t* tmpl = nullptr;
    uint32_t tmpl_len = 0;
    if (engine->lookup(true, key, key_len, &tmpl, &tmpl_len)) {
        // Bind template placeholders/tags against the original message returned by
        // the game. A mismatch falls back to the original (fail-safe).
        uint16_t original[kMaxOriginalUnits];
        uint32_t original_len = 0;
        if (!result || !read_managed_string_u16(result, original, kMaxOriginalUnits, &original_len)) {
            return result;
        }
        if (!kosuzu::validate_template_binding(original, original_len, tmpl, tmpl_len)) {
            if (kosuzu::platform::log_enabled(ANDROID_LOG_WARN)) {
                kosuzu::platform::log_utf16(ANDROID_LOG_WARN, "template binding mismatch, keep original: ", key, key_len);
            }
            return result;
        }
        if (!g_string_new_utf16) return result;
        void* managed = g_string_new_utf16(tmpl, static_cast<int32_t>(tmpl_len));
        if (!managed) return result;
        if (kosuzu::platform::log_enabled(ANDROID_LOG_INFO)) {
            if (g_apply_log_seen.first(text_hash(0x82, key, key_len))) {
                kosuzu::platform::log_utf16(ANDROID_LOG_INFO, "apply template: ", tmpl, tmpl_len);
            }
        }
        return managed;
    }

    // Music_Part master rows carry role+delimiter+name credits.  Only reviewed
    // role prefixes are translated, scoped to the Music_Part label and copied
    // behind an unchanged delimiter/suffix.  Unknown or unsplit values pass
    // through untouched for the drift report.
    if (result && kosuzu::is_music_part_label(key, key_len)) {
        uint16_t original[kMaxOriginalUnits];
        uint32_t original_len = 0;
        if (!read_managed_string_u16(result, original, kMaxOriginalUnits, &original_len)) return result;
        uint16_t translated[kMaxOriginalUnits];
        uint32_t translated_len = 0;
        if (!kosuzu::translate_music_part(original, original_len, translated,
                                          kMaxOriginalUnits, &translated_len)) {
            return result;
        }
        if (!g_string_new_utf16) return result;
        void* managed = g_string_new_utf16(translated, static_cast<int32_t>(translated_len));
        if (!managed) return result;
        if (kosuzu::platform::log_enabled(ANDROID_LOG_INFO)) {
            if (g_apply_log_seen.first(text_hash(0x83, translated, translated_len))) {
                kosuzu::platform::log_utf16(ANDROID_LOG_INFO, "apply music-part: ", translated, translated_len);
            }
        }
        return managed;
    }
    return result;
}

namespace {

bool story_lookup_cb(void* ctx, const uint16_t* key, uint32_t key_len,
                     const uint16_t** value, uint32_t* value_len) {
    TranslationEngine* engine = static_cast<TranslationEngine*>(ctx);
    if (!engine) return false;
    return engine->lookup(false, key, key_len, value, value_len);
}

}  // namespace

// SetCommandList(StringDownloadFile): translate the loaded script text before
// the original parser runs.  All story text widgets consume the parsed
// commands, so replacing the source string here covers every dialogue path.
extern "C" bool kosuzu_hook_set_command_list(void* self, void* file) {
    if (__atomic_load_n(&g_active, __ATOMIC_ACQUIRE) && file && g_engine &&
        g_string_new_utf16 && g_wbarrier_set_field) {
        void* managed = nullptr;
        memcpy(&managed, static_cast<const uint8_t*>(file) + STRING_DOWNLOAD_M_STRING_DATA,
               sizeof(managed));
        if (managed) {
            int32_t length = 0;
            memcpy(&length, static_cast<const uint8_t*>(managed) + MANAGED_STRING_LENGTH,
                   sizeof(length));
            if (length > 0 && static_cast<uint32_t>(length) <= kMaxStoryScriptUnits) {
                const uint16_t* source = reinterpret_cast<const uint16_t*>(
                    static_cast<const uint8_t*>(managed) + MANAGED_STRING_CHARS);
                const uint32_t source_len = static_cast<uint32_t>(length);
                if (kosuzu::utf16_is_valid_units(source, source_len)) {
                    uint16_t* translated = nullptr;
                    uint32_t translated_len = 0;
                    kosuzu::StoryTranslationStats st{};
                    if (kosuzu::translate_story_script(source, source_len, &story_lookup_cb,
                                                       g_engine, &translated, &translated_len,
                                                       &st)) {
                        void* out = g_string_new_utf16(translated, static_cast<int32_t>(translated_len));
                        kosuzu::free_story_script(translated);
                        if (out) {
                            g_wbarrier_set_field(
                                file, static_cast<uint8_t*>(file) + STRING_DOWNLOAD_M_STRING_DATA, out);
                            if (kosuzu::platform::log_enabled(ANDROID_LOG_INFO)) {
                                if (g_story_log_seen.first(text_hash(0x84, source, source_len))) {
                                    kosuzu::platform::log_printf(
                                        ANDROID_LOG_INFO,
                                        "apply story: lines=%u speakers=%u bytes=%u",
                                        st.translated_lines, st.translated_speakers, translated_len);
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    return kp_tramp_set_command_list(self, file);
}

// UnityEngine.Application.set_targetFrameRate(int): optional non-default high
// frame rate feature. Only installed when the marker asset exists; maps the
// game's 30 fps menu requests to 60 and 60 fps gameplay requests to 120. The
// mapped value is forwarded to the real setter so get_targetFrameRate and all
// time-based logic observe the same value.
extern "C" void kosuzu_hook_set_target_frame_rate(int requested) {
    int mapped = requested;
    if (__atomic_load_n(&g_feature_high_fps, __ATOMIC_ACQUIRE) != 0) {
        mapped = kosuzu::map_target_frame_rate(requested, true);
        if (mapped != requested && kosuzu::platform::log_enabled(ANDROID_LOG_INFO)) {
            int* logged = nullptr;
            if (requested == kosuzu::kDefaultMenuTargetFrameRate) {
                logged = &g_feature_logged_fps_30;
            } else if (requested == kosuzu::kDefaultGameTargetFrameRate) {
                logged = &g_feature_logged_fps_60;
            }
            if (logged && __atomic_exchange_n(logged, 1, __ATOMIC_ACQ_REL) == 0) {
                kosuzu::platform::log_printf(ANDROID_LOG_INFO,
                                             "apply high-fps: targetFrameRate %d -> %d", requested,
                                             mapped);
            }
        }
    }
    kp_tramp_set_target_frame_rate(mapped);
}

// AssetBundleProvider.IsEmbeddedBundle(string): when the patched APK ships a
// localized layout/{c_ui,hako,m_ep,m_event,m_cloud}/img.xab or a localized
// font/{matissevpro,tsukuminpr6nb}.xab under assets/, force the embedded path
// so Unity loads it through Application.streamingAssetsPath instead of the
// downloaded cache. Without those assets this is passthrough.
extern "C" bool kosuzu_hook_is_embedded_bundle(void* self, void* name) {
    const bool original = kp_tramp_is_embedded_bundle(self, name);
    if (original || !name) return original;
    uint16_t key[128];
    uint32_t key_len = 0;
    if (!read_managed_string_u16(name, key, 128, &key_len)) return false;
    const bool cui_asset = __atomic_load_n(&g_ui_c_ui_override, __ATOMIC_ACQUIRE) != 0;
    const bool hako_asset = __atomic_load_n(&g_ui_hako_override, __ATOMIC_ACQUIRE) != 0;
    const bool mep_asset = __atomic_load_n(&g_ui_m_ep_override, __ATOMIC_ACQUIRE) != 0;
    const bool mevent_asset = __atomic_load_n(&g_ui_m_event_override, __ATOMIC_ACQUIRE) != 0;
    const bool mcloud_asset = __atomic_load_n(&g_ui_m_cloud_override, __ATOMIC_ACQUIRE) != 0;
    const bool matisse_asset = __atomic_load_n(&g_font_matissevpro_override, __ATOMIC_ACQUIRE) != 0;
    const bool tsukumin_asset = __atomic_load_n(&g_font_tsukuminpr6nb_override, __ATOMIC_ACQUIRE) != 0;
    bool hit = false;
    bool first = false;
    const char* log_prefix = "ui override embedded: ";
    if (cui_asset && utf16_equals_ascii_units(key, key_len, "layout/c_ui/img.xab")) {
        hit = true;
        first = __atomic_exchange_n(&g_ui_logged_cui, 1, __ATOMIC_ACQ_REL) == 0;
    } else if (hako_asset && utf16_equals_ascii_units(key, key_len, "layout/hako/img.xab")) {
        hit = true;
        first = __atomic_exchange_n(&g_ui_logged_hako, 1, __ATOMIC_ACQ_REL) == 0;
    } else if (mep_asset && utf16_equals_ascii_units(key, key_len, "layout/m_ep/img.xab")) {
        hit = true;
        first = __atomic_exchange_n(&g_ui_logged_m_ep, 1, __ATOMIC_ACQ_REL) == 0;
    } else if (mevent_asset && utf16_equals_ascii_units(key, key_len, "layout/m_event/img.xab")) {
        hit = true;
        first = __atomic_exchange_n(&g_ui_logged_m_event, 1, __ATOMIC_ACQ_REL) == 0;
    } else if (mcloud_asset && utf16_equals_ascii_units(key, key_len, "layout/m_cloud/img.xab")) {
        hit = true;
        first = __atomic_exchange_n(&g_ui_logged_m_cloud, 1, __ATOMIC_ACQ_REL) == 0;
    } else if (matisse_asset && utf16_equals_ascii_units(key, key_len, "font/matissevpro.xab")) {
        hit = true;
        first = __atomic_exchange_n(&g_font_logged_matissevpro, 1, __ATOMIC_ACQ_REL) == 0;
        log_prefix = "font override embedded: ";
    } else if (tsukumin_asset && utf16_equals_ascii_units(key, key_len, "font/tsukuminpr6nb.xab")) {
        hit = true;
        first = __atomic_exchange_n(&g_font_logged_tsukuminpr6nb, 1, __ATOMIC_ACQ_REL) == 0;
        log_prefix = "font override embedded: ";
    }
    if (hit && first && kosuzu::platform::log_enabled(ANDROID_LOG_INFO)) {
        kosuzu::platform::log_utf16(ANDROID_LOG_INFO, log_prefix, key, key_len);
    }
    return hit;
}

namespace {

using namespace kosuzu;
using namespace kosuzu::generated;

void* handler_for(uint32_t kind) {
    switch (kind) {
        case kHandlerPopulateString: return reinterpret_cast<void*>(&kosuzu_hook_populate_string);
        case kHandlerPopulateStringBuilder: return reinterpret_cast<void*>(&kosuzu_hook_populate_stringbuilder);
        case kHandlerPopulateCharArray: return reinterpret_cast<void*>(&kosuzu_hook_populate_chararray);
        case kHandlerGetMessageByLabel: return reinterpret_cast<void*>(&kosuzu_hook_getmessage_by_label);
        case kHandlerSetCommandList: return reinterpret_cast<void*>(&kosuzu_hook_set_command_list);
        case kHandlerIsEmbeddedBundle: return reinterpret_cast<void*>(&kosuzu_hook_is_embedded_bundle);
        case kHandlerSetTargetFrameRate: return reinterpret_cast<void*>(&kosuzu_hook_set_target_frame_rate);
        default: return nullptr;
    }
}

void** return_slot_for(uint32_t kind) {
    switch (kind) {
        case kHandlerPopulateString: return &kp_ret_populate_string;
        case kHandlerPopulateStringBuilder: return &kp_ret_populate_stringbuilder;
        case kHandlerPopulateCharArray: return &kp_ret_populate_chararray;
        case kHandlerGetMessageByLabel: return &kp_ret_getmessage_by_label;
        case kHandlerSetCommandList: return &kp_ret_set_command_list;
        case kHandlerIsEmbeddedBundle: return &kp_ret_is_embedded_bundle;
        case kHandlerSetTargetFrameRate: return &kp_ret_set_target_frame_rate;
        default: return nullptr;
    }
}

bool shutdown_requested() {
    return __atomic_load_n(&g_shutdown_requested, __ATOMIC_ACQUIRE) != 0;
}

void rollback_hooks() {
    for (int i = g_enabled_hook_count - 1; i >= 0; --i) {
        if (g_records[i].installed) {
            platform::remove_inline_hook(&g_records[i], "rollback");
        }
    }
    kp_ret_populate_string = nullptr;
    kp_ret_populate_stringbuilder = nullptr;
    kp_ret_populate_chararray = nullptr;
    kp_ret_getmessage_by_label = nullptr;
    kp_ret_set_command_list = nullptr;
    kp_ret_is_embedded_bundle = nullptr;
    kp_ret_set_target_frame_rate = nullptr;
    g_enabled_hook_count = 0;
}

void release_engine() {
    if (g_engine) {
        g_engine->~TranslationEngine();
        g_engine = nullptr;
    }
    if (g_pack_bytes) {
        free(g_pack_bytes);
        g_pack_bytes = nullptr;
        g_pack_size = 0;
    }
    g_string_new_utf16 = nullptr;
    g_wbarrier_set_field = nullptr;
}

bool verify_library_build_id(const char* suffix, const char* expected_hex, const char* label) {
    platform::LibraryInfo info;
    if (!platform::find_loaded_library(suffix, &info)) {
        platform::log_printf(ANDROID_LOG_ERROR, "guard: %s not loaded", label);
        return false;
    }
    platform::BuildId id;
    if (!platform::read_gnu_build_id(info, &id)) {
        platform::log_printf(ANDROID_LOG_ERROR, "guard: %s build-id unreadable", label);
        return false;
    }
    if (!platform::build_id_matches_hex(id, expected_hex)) {
        platform::log_printf(ANDROID_LOG_ERROR, "guard: %s build-id mismatch (refusing hooks)", label);
        return false;
    }
    platform::log_printf(ANDROID_LOG_INFO, "guard: %s build-id ok base=%p", label, (void*)info.base);
    return true;
}

void* loader_main(void*) {
    platform::log_init();
    platform::log_printf(ANDROID_LOG_INFO, "native module start (adapter=%s)", kAdapterId);

    platform::LibraryInfo il2cpp;
    for (int i = 0; i < 6000; ++i) {
        if (shutdown_requested()) return nullptr;
        if (platform::find_loaded_library("/libil2cpp.so", &il2cpp)) break;
        usleep(5000);
    }
    if (!il2cpp.found || il2cpp.base == 0) {
        platform::log_printf(ANDROID_LOG_ERROR, "guard: libil2cpp not observed; patch inactive");
        return nullptr;
    }

    // Version guard: build-id, anchor export and every prologue before patching.
    if (!verify_library_build_id("/libil2cpp.so", kExpectedIl2CppBuildId, "libil2cpp")) return nullptr;
    if (!verify_library_build_id("/libunity.so", kExpectedUnityBuildId, "libunity")) return nullptr;

    void* il2cpp_handle = dlopen("libil2cpp.so", RTLD_NOLOAD | RTLD_NOW);
    if (!il2cpp_handle) {
        platform::log_printf(ANDROID_LOG_ERROR, "guard: cannot reopen libil2cpp");
        return nullptr;
    }
    void* string_api = dlsym(il2cpp_handle, "il2cpp_string_new_utf16");
    void* wbarrier_api = dlsym(il2cpp_handle, "il2cpp_gc_wbarrier_set_field");
    dlclose(il2cpp_handle);
    if (!string_api) {
        platform::log_printf(ANDROID_LOG_ERROR, "guard: il2cpp_string_new_utf16 export missing");
        return nullptr;
    }
    const uintptr_t expected_api = il2cpp.base + kAnchorIl2CppStringNewUtf16Rva;
    if (reinterpret_cast<uintptr_t>(string_api) != expected_api) {
        platform::log_printf(ANDROID_LOG_ERROR,
                             "guard: anchor mismatch got=%p expected=%p base=%p (refusing hooks)",
                             string_api, (void*)expected_api, (void*)il2cpp.base);
        return nullptr;
    }

    const bool high_fps_feature = platform::asset_exists(g_vm, kHighFpsFeatureAssetName);
    __atomic_store_n(&g_feature_high_fps, high_fps_feature ? 1 : 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_feature_logged_fps_30, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_feature_logged_fps_60, 0, __ATOMIC_RELEASE);
    platform::log_printf(ANDROID_LOG_INFO, "optional features: high_fps=%s",
                         high_fps_feature ? "enabled" : "disabled");

    static_assert(kHookCount <= kMaxHooks, "adapter has too many hooks");
    int enabled_count = 0;
    for (uint32_t i = 0; i < kHookCount; ++i) {
        const HookDescriptor& h = kHooks[i];
        if (!h.enabled) continue;
        if (h.handler == kHandlerSetTargetFrameRate && !high_fps_feature) continue;
        if (!handler_for(h.handler)) {
            platform::log_printf(ANDROID_LOG_ERROR, "guard: unsupported handler kind %u", h.handler);
            return nullptr;
        }
        const uintptr_t target = il2cpp.base + h.rva;
        const volatile uint32_t* p = reinterpret_cast<const volatile uint32_t*>(target);
        for (int w = 0; w < 4; ++w) {
            if (p[w] != h.prologue[w]) {
                platform::log_printf(ANDROID_LOG_ERROR,
                                     "guard: prologue mismatch for %s @%p got %08x expected %08x (refusing hooks)",
                                     h.id, (void*)target, p[w], h.prologue[w]);
                return nullptr;
            }
        }
        ++enabled_count;
    }
    if (enabled_count == 0) {
        platform::log_printf(ANDROID_LOG_ERROR, "guard: adapter enables no hooks");
        return nullptr;
    }

    // Load and validate the translation package before touching code.
    uint8_t* pack_bytes = nullptr;
    size_t pack_size = 0;
    if (!platform::load_asset_bytes(g_vm, kPackAssetName, &pack_bytes, &pack_size)) {
        platform::log_printf(ANDROID_LOG_ERROR, "pack: asset load failed (%s); patch inactive", kPackAssetName);
        return nullptr;
    }
    if (shutdown_requested()) {
        free(pack_bytes);
        return nullptr;
    }
    g_engine = new (g_engine_storage) TranslationEngine();
    const PackStatus pack_status = g_engine->init(pack_bytes, pack_size);
    if (pack_status != PackStatus::kOk) {
        platform::log_printf(ANDROID_LOG_ERROR, "pack: invalid (%s); patch inactive", g_engine->status_string());
        g_engine->~TranslationEngine();
        g_engine = nullptr;
        free(pack_bytes);
        return nullptr;
    }
    g_pack_bytes = pack_bytes;
    g_pack_size = pack_size;
    platform::log_printf(ANDROID_LOG_INFO,
                         "pack ok: entries=%u display=%u template=%u protected=%u source_set=%llu",
                         g_engine->entry_count(), g_engine->display_count(), g_engine->template_count(),
                         g_engine->protected_count(), (unsigned long long)g_engine->source_set_id());

    const bool cui_override = platform::asset_exists(g_vm, "layout/c_ui/img.xab");
    const bool hako_override = platform::asset_exists(g_vm, "layout/hako/img.xab");
    const bool mep_override = platform::asset_exists(g_vm, "layout/m_ep/img.xab");
    const bool mevent_override = platform::asset_exists(g_vm, "layout/m_event/img.xab");
    const bool mcloud_override = platform::asset_exists(g_vm, "layout/m_cloud/img.xab");
    __atomic_store_n(&g_ui_c_ui_override, cui_override ? 1 : 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_hako_override, hako_override ? 1 : 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_m_ep_override, mep_override ? 1 : 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_m_event_override, mevent_override ? 1 : 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_m_cloud_override, mcloud_override ? 1 : 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_logged_cui, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_logged_hako, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_logged_m_ep, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_logged_m_event, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_logged_m_cloud, 0, __ATOMIC_RELEASE);
    platform::log_printf(ANDROID_LOG_INFO, "ui overrides: c_ui=%s hako=%s m_ep=%s m_event=%s m_cloud=%s",
                         cui_override ? "present" : "absent", hako_override ? "present" : "absent",
                         mep_override ? "present" : "absent", mevent_override ? "present" : "absent",
                         mcloud_override ? "present" : "absent");

    const bool matisse_override = platform::asset_exists(g_vm, "font/matissevpro.xab");
    const bool tsukumin_override = platform::asset_exists(g_vm, "font/tsukuminpr6nb.xab");
    __atomic_store_n(&g_font_matissevpro_override, matisse_override ? 1 : 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_font_tsukuminpr6nb_override, tsukumin_override ? 1 : 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_font_logged_matissevpro, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_font_logged_tsukuminpr6nb, 0, __ATOMIC_RELEASE);
    platform::log_printf(ANDROID_LOG_INFO, "font overrides: matissevpro=%s tsukuminpr6nb=%s",
                         matisse_override ? "present" : "absent",
                         tsukumin_override ? "present" : "absent");

    g_string_new_utf16 = reinterpret_cast<Il2CppStringNewUtf16Fn>(string_api);
    g_wbarrier_set_field = reinterpret_cast<Il2CppWbarrierSetFieldFn>(wbarrier_api);
    if (!wbarrier_api) {
        platform::log_printf(ANDROID_LOG_WARN, "guard: il2cpp_gc_wbarrier_set_field export missing; story hook inactive");
    }

    // Install hooks. Return slots are set before patching; any failure rolls back.
    for (uint32_t i = 0; i < kHookCount; ++i) {
        const HookDescriptor& h = kHooks[i];
        if (!h.enabled) continue;
        if (h.handler == kHandlerSetTargetFrameRate && !high_fps_feature) continue;
        const uintptr_t target = il2cpp.base + h.rva;
        void* handler = handler_for(h.handler);
        void** slot = return_slot_for(h.handler);
        if (!handler || !slot || g_enabled_hook_count >= kMaxHooks) {
            platform::log_printf(ANDROID_LOG_ERROR, "install: invalid hook descriptor %s", h.id);
            rollback_hooks();
            release_engine();
            return nullptr;
        }
        *slot = reinterpret_cast<void*>(target + 16);
        if (!platform::install_inline_hook(target, h.prologue, handler, &g_records[g_enabled_hook_count], h.id)) {
            platform::log_printf(ANDROID_LOG_ERROR, "install: failed for %s; rolling back", h.id);
            *slot = nullptr;
            rollback_hooks();
            release_engine();
            return nullptr;
        }
        ++g_enabled_hook_count;
    }

    __atomic_store_n(&g_active, 1, __ATOMIC_RELEASE);
    platform::log_printf(ANDROID_LOG_INFO, "ACTIVE adapter=%s hooks=%d translation=%s", kAdapterId,
                         g_enabled_hook_count, g_pack_size ? "enabled" : "disabled");
    return nullptr;
}

}  // namespace

extern "C" __attribute__((visibility("default"))) int kosuzu_patch_init(void* java_vm) {
    if (!java_vm) return 0;
    if (__atomic_exchange_n(&g_init_started, 1, __ATOMIC_ACQ_REL) != 0) return 0;
    g_vm = static_cast<JavaVM*>(java_vm);
    __atomic_store_n(&g_shutdown_requested, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_active, 0, __ATOMIC_RELEASE);
    if (pthread_create(&g_loader, nullptr, loader_main, nullptr) != 0) {
        platform::log_printf(ANDROID_LOG_ERROR, "pthread_create failed");
        g_vm = nullptr;
        __atomic_store_n(&g_init_started, 0, __ATOMIC_RELEASE);
        return 0;
    }
    __atomic_store_n(&g_loader_started, 1, __ATOMIC_RELEASE);
    return 1;
}

extern "C" __attribute__((visibility("default"))) void kosuzu_patch_shutdown(void) {
    __atomic_store_n(&g_active, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_shutdown_requested, 1, __ATOMIC_RELEASE);
    if (__atomic_load_n(&g_loader_started, __ATOMIC_ACQUIRE)) {
        if (!pthread_equal(pthread_self(), g_loader)) {
            pthread_join(g_loader, nullptr);
        }
        __atomic_store_n(&g_loader_started, 0, __ATOMIC_RELEASE);
    }
    rollback_hooks();
    release_engine();
    g_vm = nullptr;
    g_text_log_seen.count = 0;
    g_apply_log_seen.count = 0;
    g_story_log_seen.count = 0;
    __atomic_store_n(&g_ui_c_ui_override, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_hako_override, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_m_ep_override, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_m_event_override, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_m_cloud_override, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_logged_cui, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_logged_hako, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_logged_m_ep, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_logged_m_event, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_ui_logged_m_cloud, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_font_matissevpro_override, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_font_tsukuminpr6nb_override, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_font_logged_matissevpro, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_font_logged_tsukuminpr6nb, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_feature_high_fps, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_feature_logged_fps_30, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_feature_logged_fps_60, 0, __ATOMIC_RELEASE);
    __atomic_store_n(&g_init_started, 0, __ATOMIC_RELEASE);
}

extern "C" __attribute__((visibility("default"))) int kosuzu_patch_is_active(void) {
    return __atomic_load_n(&g_active, __ATOMIC_ACQUIRE);
}

extern "C" __attribute__((visibility("default"))) int kosuzu_patch_abi_version(void) {
    return KOSUZU_PATCH_ABI_VERSION;
}
