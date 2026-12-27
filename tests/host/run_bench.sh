#!/usr/bin/env bash
# Build and run the host-side KZTP lookup microbenchmark.
# Usage: tests/host/run_bench.sh [iterations]
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$ROOT/_local/tests_host"
CXX="${CXX:-c++}"
ITERATIONS="${1:-1000000}"

bash "$ROOT/tests/host/run_host_tests.sh" >/dev/null
"$CXX" -std=c++17 -O2 -DNDEBUG -Wall -Wextra -Werror \
    -I "$ROOT/native/kosuzu_patch/core" \
    "$ROOT/native/kosuzu_patch/core/translation_pack.cpp" \
    "$ROOT/native/kosuzu_patch/core/text_validator.cpp" \
    "$ROOT/native/kosuzu_patch/core/utf16.cpp" \
    "$ROOT/tests/host/bench_lookup.cpp" \
    -o "$OUT/bench_lookup"
"$OUT/bench_lookup" "$OUT/good.bin" "$ITERATIONS"
