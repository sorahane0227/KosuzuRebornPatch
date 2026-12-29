// Host-side unit tests for the portable KZTP translation engine and validators.
// Built and run by tests/host/run_host_tests.sh (no Android dependencies).
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include <string>
#include <vector>

#include "frame_rate_policy.h"
#include "text_validator.h"
#include "translation_pack.h"
#include "utf16.h"

using kosuzu::PackStatus;
using kosuzu::TranslationEngine;

static int g_failures = 0;
static int g_checks = 0;

#define CHECK(condition)                                                           \
    do {                                                                           \
        ++g_checks;                                                                \
        if (!(condition)) {                                                        \
            ++g_failures;                                                          \
            fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #condition);   \
        }                                                                          \
    } while (0)

static bool load_file(const char* path, std::vector<uint8_t>* out) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    fseek(f, 0, SEEK_END);
    const long size = ftell(f);
    fseek(f, 0, SEEK_SET);
    if (size <= 0) {
        fclose(f);
        return false;
    }
    out->resize(static_cast<size_t>(size));
    const size_t got = fread(out->data(), 1, out->size(), f);
    fclose(f);
    return got == out->size();
}

static const uint16_t* U(const char16_t* s, uint32_t* len) {
    *len = static_cast<uint32_t>(kosuzu::utf16_length(reinterpret_cast<const uint16_t*>(s)));
    return reinterpret_cast<const uint16_t*>(s);
}

static bool validate_pair(const char16_t* src, const char16_t* dst) {
    uint32_t sl = 0, dl = 0;
    const uint16_t* s = U(src, &sl);
    const uint16_t* d = U(dst, &dl);
    return kosuzu::validate_display_pair(s, sl, d, dl);
}

static bool bind_ok(const char16_t* orig, const char16_t* tmpl) {
    uint32_t ol = 0, tl = 0;
    const uint16_t* o = U(orig, &ol);
    const uint16_t* t = U(tmpl, &tl);
    return kosuzu::validate_template_binding(o, ol, t, tl);
}

static bool lookup_eq(const TranslationEngine& engine, bool layer, const char16_t* key,
                      const char16_t* expected) {
    uint32_t kl = 0;
    const uint16_t* k = U(key, &kl);
    const uint16_t* value = nullptr;
    uint32_t value_len = 0;
    if (!engine.lookup(layer, k, kl, &value, &value_len)) return false;
    uint32_t el = 0;
    const uint16_t* e = U(expected, &el);
    return value_len == el && memcmp(value, e, static_cast<size_t>(el) * 2) == 0;
}

static bool lookup_misses(const TranslationEngine& engine, bool layer, const char16_t* key) {
    uint32_t kl = 0;
    const uint16_t* k = U(key, &kl);
    const uint16_t* value = nullptr;
    uint32_t value_len = 0;
    return !engine.lookup(layer, k, kl, &value, &value_len) && value == nullptr;
}

static void test_utf16() {
    const uint16_t ok[] = {0x4F60, 0x597D};
    const uint16_t nul[] = {0x41, 0x0000, 0x42};
    const uint16_t lone_high[] = {0xD800, 0x41};
    const uint16_t lone_low[] = {0xDC00};
    const uint16_t pair[] = {0xD83D, 0xDE00};
    CHECK(kosuzu::utf16_is_valid_units(ok, 2));
    CHECK(!kosuzu::utf16_is_valid_units(nul, 3));
    CHECK(!kosuzu::utf16_is_valid_units(lone_high, 2));
    CHECK(!kosuzu::utf16_is_valid_units(lone_low, 1));
    CHECK(kosuzu::utf16_is_valid_units(pair, 2));
    CHECK(!kosuzu::utf16_is_valid_units(nullptr, 0));
    char out[32];
    const uint32_t n = kosuzu::utf16_to_utf8(ok, 2, out, sizeof(out));
    CHECK(n == 6 && memcmp(out, "\xE4\xBD\xA0\xE5\xA5\xBD", 6) == 0 && out[6] == '\0');
    const uint16_t bad[] = {0xD800, 0x41};
    const uint32_t bn = kosuzu::utf16_to_utf8(bad, 2, out, sizeof(out));
    CHECK(bn == 4 && memcmp(out, "\xEF\xBF\xBD" "A", 4) == 0);
}

static void test_validator() {
    CHECK(validate_pair(u"同意する", u"同意"));
    CHECK(validate_pair(u"Hello {0} <b>friend</b>", u"你好 {0} <b>朋友</b>"));
    // Composite placeholders require the same multiset, not the same order.
    CHECK(validate_pair(u"{0} then {1}", u"{1}，然后 {0}"));
    CHECK(!validate_pair(u"{0} then {1}", u"{0}，然后 {0}"));
    CHECK(validate_pair(u"{0}", u"{0} extra"));  // literal text is unrestricted
    // Placeholder count mismatch fails.
    CHECK(!validate_pair(u"{0} {1}", u"{0}"));
    // Raw TMP tags must match in order.
    CHECK(!validate_pair(u"<b>hi</b>", u"<i>hi</i>"));
    CHECK(!validate_pair(u"<b>hi</b>", u"hi"));
    CHECK(validate_pair(u"<b>hi</b>", u"<b>你好</b>"));
    // Escaped braces are literal, not placeholders.
    CHECK(validate_pair(u"{{literal}}", u"{{字面}}"));
    CHECK(!validate_pair(u"{0}", u"{{0}}"));
    // Named brace placeholders (e.g. game date/format tokens) are preserved.
    uint32_t l = 0;
    CHECK(validate_pair(u"{yyyy}年{mm}月", u"{yyyy}年{mm}月"));
    CHECK(validate_pair(u"{Target}個", u"{Target}个"));
    CHECK(!validate_pair(u"{yyyy}", u"{mm}"));
    CHECK(!validate_pair(u"{Target}", u"{target}"));
    CHECK(validate_pair(u"{Target}{0}", u"{0}：{Target}"));
    CHECK(!bind_ok(u"{Target}", u"{target}"));
    const uint16_t* bad_named = U(u"{Target", &l);
    CHECK(!kosuzu::validate_template_syntax(bad_named, l));
    const uint16_t* bad_mixed = U(u"{1a}", &l);
    CHECK(!kosuzu::validate_template_syntax(bad_mixed, l));
    // printf tokens must match in order.
    CHECK(validate_pair(u"%d of %s", u"第 %d 个，共 %s 个"));
    CHECK(!validate_pair(u"%d of %s", u"%s 的 %d"));
    CHECK(!validate_pair(u"%d", u"没有参数"));
    CHECK(validate_pair(u"100%です", u"100%完成"));  // bare % is literal
    CHECK(validate_pair(u"%% %d", u"%d"));            // %% is an escaped literal
    CHECK(!validate_pair(u"%%", u"%d"));              // no token in source
    CHECK(validate_pair(u"%-05.2f", u"%-05.2f"));     // long flags/width/precision
    CHECK(!validate_pair(u"%-05.2f", u"%5.2f"));
    // Ruby <style=pN> spans: Japanese readings may be dropped in translation;
    // pinyin style spans are rejected; emphasis dots remain allowed; other
    // TMP tags must still match exactly.
    CHECK(validate_pair(u"<size=2em>「後戸<style=p2>うしろど</style>の国へ」</size>",
                        u"<size=2em>「后户之国」</size>"));
    CHECK(!validate_pair(u"<size=2em>「後戸<style=p2>うしろど</style>の国へ」</size>",
                         u"<size=2em>「后户<style=p2>hòu hù</style>之国」</size>"));
    CHECK(!validate_pair(u"<size=2em>「後戸<style=p2>うしろど</style>の国へ」</size>",
                         u"<size=3em>「后户之国」</size>"));
    CHECK(validate_pair(u"ま<style=p1>・</style>と<style=p1>・</style>も<style=p1>・</style>",
                        u"好<style=p1>·</style>东<style=p1>·</style>西<style=p1>·</style>"));
    const uint16_t* pinyin_tmpl = U(u"名字<style=p1>míng zi</style>", &l);
    CHECK(!kosuzu::validate_template_syntax(pinyin_tmpl, l));
    const uint16_t* dot_tmpl = U(u"名字<style=p1>·</style>", &l);
    CHECK(kosuzu::validate_template_syntax(dot_tmpl, l));
    const uint16_t* ruby_orig = U(u"後戸<style=p2>うしろど</style>", &l);
    const uint16_t* ruby_tmpl = U(u"后户", &l);
    CHECK(kosuzu::validate_template_binding(ruby_orig, l, ruby_tmpl, l));
    // Syntax rules.
    CHECK(!kosuzu::validate_template_syntax(nullptr, 0));
    const uint16_t* ws = U(u"   ", &l);
    CHECK(!kosuzu::validate_template_syntax(ws, l));
    const uint16_t* bad_brace = U(u"你好 {", &l);
    CHECK(!kosuzu::validate_template_syntax(bad_brace, l));
    // Template binding against runtime original messages.
    CHECK(bind_ok(u"Ver.{0}", u"版本 {0}"));
    CHECK(bind_ok(u"次へ", u"下一步"));
    CHECK(!bind_ok(u"Ver.{0}.{1}", u"版本 {0}"));
    CHECK(!bind_ok(u"<b>{0}</b>", u"<i>{0}</i>"));
    CHECK(!bind_ok(u"%d items", u"共 %s 项"));
}

static void test_frame_rate_policy() {
    using kosuzu::map_target_frame_rate;
    // Disabled: every requested rate is passed through untouched.
    CHECK(map_target_frame_rate(30, false) == 30);
    CHECK(map_target_frame_rate(60, false) == 60);
    CHECK(map_target_frame_rate(120, false) == 120);
    CHECK(map_target_frame_rate(0, false) == 0);
    // Enabled: simple approved mapping only for the game's two base states.
    CHECK(map_target_frame_rate(30, true) == 60);
    CHECK(map_target_frame_rate(60, true) == 120);
    CHECK(map_target_frame_rate(120, true) == 120);
    CHECK(map_target_frame_rate(90, true) == 90);
    CHECK(map_target_frame_rate(100, true) == 100);
    CHECK(map_target_frame_rate(0, true) == 0);
    CHECK(map_target_frame_rate(-1, true) == -1);
}

static void test_pack_good(const std::vector<uint8_t>& bytes) {
    TranslationEngine engine;
    CHECK(engine.init(bytes.data(), bytes.size()) == PackStatus::kOk);
    CHECK(engine.status() == PackStatus::kOk);
    CHECK(engine.entry_count() == 5);
    CHECK(engine.display_count() == 3);
    CHECK(engine.template_count() == 2);
    CHECK(engine.protected_count() == 0);
    CHECK(engine.source_set_id() != 0);
    CHECK(lookup_eq(engine, false, u"Hello {0} <b>friend</b>", u"你好 {0} <b>朋友</b>"));
    CHECK(lookup_eq(engine, false, u"Line %d of %s", u"第 %d 行，%s"));
    CHECK(lookup_eq(engine, false, u"Safe message", u"安全消息"));
    CHECK(lookup_eq(engine, true, u"greeting", u"问候 {0}"));
    CHECK(lookup_eq(engine, true, u"button", u"按钮"));
    CHECK(lookup_misses(engine, false, u"greeting"));   // layer separation
    CHECK(lookup_misses(engine, true, u"Hello {0} <b>friend</b>"));
    CHECK(lookup_misses(engine, false, u"unknown"));
    CHECK(lookup_misses(engine, true, u"unknown"));
    // Prefix keys must not collide with a different length key.
    CHECK(lookup_misses(engine, false, u"Hello {0}"));
    CHECK(lookup_misses(engine, false, u"Hello {0} <b>friend</b> extra"));
}

static void test_pack_protected(const std::vector<uint8_t>& bytes) {
    TranslationEngine engine;
    CHECK(engine.init(bytes.data(), bytes.size()) == PackStatus::kOk);
    CHECK(engine.entry_count() == 4);
    CHECK(engine.display_count() == 2);
    CHECK(engine.template_count() == 2);
    CHECK(engine.protected_count() == 1);
    uint32_t l = 0;
    const uint16_t* protected_key = U(u"Safe message", &l);
    CHECK(engine.is_protected(protected_key, l));
    CHECK(lookup_misses(engine, false, u"Safe message"));
    CHECK(lookup_eq(engine, false, u"Hello {0} <b>friend</b>", u"你好 {0} <b>朋友</b>"));
    CHECK(lookup_eq(engine, false, u"Line %d of %s", u"第 %d 行，%s"));
}

static void test_pack_corruption(const std::vector<uint8_t>& good) {
    TranslationEngine engine;
    std::vector<uint8_t> bytes = good;

    // Bad argument / small / magic / version / header.
    CHECK(engine.init(nullptr, 0) == PackStatus::kBadArgument);
    CHECK(engine.init(good.data(), 10) == PackStatus::kTooSmall);
    bytes = good;
    bytes[0] = 'X';
    CHECK(engine.init(bytes.data(), bytes.size()) == PackStatus::kBadMagic);
    bytes = good;
    bytes[4] = 2;
    CHECK(engine.init(bytes.data(), bytes.size()) == PackStatus::kUnsupportedVersion);
    bytes = good;
    bytes[6] = 0;
    CHECK(engine.init(bytes.data(), bytes.size()) == PackStatus::kBadHeader);
    bytes = good;
    bytes[12] = 1;  // flags
    CHECK(engine.init(bytes.data(), bytes.size()) == PackStatus::kBadHeader);
    // Layout: change entries_offset.
    bytes = good;
    bytes[24] = 65;
    CHECK(engine.init(bytes.data(), bytes.size()) == PackStatus::kBadLayout);
    // Checksum: flip a payload byte (last byte is in blob).
    bytes = good;
    bytes[bytes.size() - 1] ^= 1;
    CHECK(engine.init(bytes.data(), bytes.size()) == PackStatus::kBadChecksum);
    // after failures engine stays unusable
    CHECK(lookup_misses(engine, false, u"Safe message"));
    CHECK(engine.status() != PackStatus::kOk);
    // Recovers when a valid pack is supplied.
    CHECK(engine.init(good.data(), good.size()) == PackStatus::kOk);
    CHECK(lookup_eq(engine, false, u"Safe message", u"安全消息"));
}

int main(int argc, char** argv) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <good-pack> <protected-pack>\n", argv[0]);
        return 2;
    }
    std::vector<uint8_t> good;
    std::vector<uint8_t> protected_pack;
    if (!load_file(argv[1], &good) || !load_file(argv[2], &protected_pack)) {
        fprintf(stderr, "failed to read test packs\n");
        return 2;
    }
    test_utf16();
    test_validator();
    test_frame_rate_policy();
    test_pack_good(good);
    test_pack_protected(protected_pack);
    test_pack_corruption(good);
    if (g_failures) {
        fprintf(stderr, "%d/%d checks failed\n", g_failures, g_checks);
        return 1;
    }
    printf("ok: %d checks passed\n", g_checks);
    return 0;
}
