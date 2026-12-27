// Microbenchmark for the read-only KZTP hash-table lookup path.
// Build/run via tests/host/run_bench.sh. Not a correctness test.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#include <chrono>
#include <vector>

#include "translation_pack.h"

using kosuzu::PackStatus;
using kosuzu::TranslationEngine;

namespace {

bool load_file(const char* path, std::vector<uint8_t>* out) {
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

double bench(bool template_layer, const uint16_t* key, uint32_t key_len, uint32_t iters,
             const TranslationEngine& engine, uint64_t* sink) {
    const auto start = std::chrono::steady_clock::now();
    uint64_t acc = 0;
    for (uint32_t i = 0; i < iters; ++i) {
        const uint16_t* value = nullptr;
        uint32_t value_len = 0;
        if (engine.lookup(template_layer, key, key_len, &value, &value_len)) {
            acc += value_len + (value ? value[0] : 0);
        }
    }
    const auto end = std::chrono::steady_clock::now();
    *sink += acc;
    return std::chrono::duration<double, std::nano>(end - start).count();
}

}  // namespace

int main(int argc, char** argv) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <good-pack> <iterations>\n", argv[0]);
        return 2;
    }
    std::vector<uint8_t> bytes;
    if (!load_file(argv[1], &bytes)) {
        fprintf(stderr, "cannot read pack: %s\n", argv[1]);
        return 2;
    }
    const uint32_t iters = static_cast<uint32_t>(strtoul(argv[2], nullptr, 10));
    if (iters == 0) return 2;

    TranslationEngine engine;
    if (engine.init(bytes.data(), bytes.size()) != PackStatus::kOk) {
        fprintf(stderr, "invalid pack: %s\n", engine.status_string());
        return 2;
    }
    const uint16_t display_key[] = {'H', 'e', 'l', 'l', 'o', ' ', '{', '0', '}', ' ',
                                    '<', 'b', '>', 'f', 'r', 'i', 'e', 'n', 'd', '<', '/', 'b', '>'};
    const uint16_t display_miss[] = {'u', 'n', 'k', 'n', 'o', 'w', 'n'};
    const uint16_t template_key[] = {'g', 'r', 'e', 'e', 't', 'i', 'n', 'g'};
    const uint16_t template_miss[] = {'n', 'o', 'p', 'e'};
    uint64_t sink = 0;
    const double d_hit = bench(false, display_key, sizeof(display_key) / 2, iters, engine, &sink);
    const double d_miss = bench(false, display_miss, sizeof(display_miss) / 2, iters, engine, &sink);
    const double t_hit = bench(true, template_key, sizeof(template_key) / 2, iters, engine, &sink);
    const double t_miss = bench(true, template_miss, sizeof(template_miss) / 2, iters, engine, &sink);
    printf("entries=%u display=%u template=%u iterations=%u\n",
           engine.entry_count(), engine.display_count(), engine.template_count(), iters);
    printf("display hit:  %.1f ns/lookup\n", d_hit / iters);
    printf("display miss: %.1f ns/lookup\n", d_miss / iters);
    printf("template hit: %.1f ns/lookup\n", t_hit / iters);
    printf("template miss:%.1f ns/lookup\n", t_miss / iters);
    fprintf(stderr, "sink=%llu\n", static_cast<unsigned long long>(sink));
    return 0;
}
