#!/usr/bin/env bash
# Build and run the portable translation-engine host tests.
# Usage: tests/host/run_host_tests.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$ROOT/_local/tests_host"
CXX="${CXX:-c++}"

mkdir -p "$OUT"

python3 -I "$ROOT/tools/translation-pack/build_translation_pack.py" \
    --translations "$ROOT/tests/host/fixtures/translations.json" \
    --source-cache "$ROOT/tests/host/fixtures/source_cache.json" \
    --out "$OUT/good.bin" >/dev/null

python3 -I "$ROOT/tools/translation-pack/build_translation_pack.py" \
    --translations "$ROOT/tests/host/fixtures/translations.json" \
    --source-cache "$ROOT/tests/host/fixtures/source_cache.json" \
    --protected "$ROOT/tests/host/fixtures/protected.json" \
    --out "$OUT/protected.bin" >/dev/null

"$CXX" -std=c++17 -O2 -Wall -Wextra -Werror \
    -I "$ROOT/native/kosuzu_patch/core" \
    "$ROOT/native/kosuzu_patch/core/music_part.cpp" \
    "$ROOT/native/kosuzu_patch/core/text_validator.cpp" \
    "$ROOT/native/kosuzu_patch/core/translation_pack.cpp" \
    "$ROOT/native/kosuzu_patch/core/utf16.cpp" \
    "$ROOT/tests/host/test_core.cpp" \
    -o "$OUT/test_core"

"$OUT/test_core" "$OUT/good.bin" "$OUT/protected.bin"

"$CXX" -std=c++17 -O2 -Wall -Wextra -Werror \
    -I "$ROOT/native/kosuzu_patch/core" \
    "$ROOT/native/kosuzu_patch/core/music_part.cpp" \
    "$ROOT/tests/host/test_music_part.cpp" \
    -o "$OUT/test_music_part"

"$OUT/test_music_part"

"$CXX" -std=c++17 -O2 -Wall -Wextra -Werror \
    -I "$ROOT/native/kosuzu_patch/core" \
    "$ROOT/native/kosuzu_patch/core/story_script.cpp" \
    "$ROOT/tests/host/test_story_script.cpp" \
    -o "$OUT/test_story_script"

"$OUT/test_story_script"
