#!/usr/bin/env bash
# Stage 1 spike native build (arm64-v8a only). Outputs to _local/stage1/build.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
NDK="${ANDROID_NDK_HOME:-$HOME/Library/Android/sdk/ndk/27.3.13750724}"
CC="$NDK/toolchains/llvm/prebuilt/darwin-x86_64/bin/aarch64-linux-android23-clang++"
OUT="$ROOT/_local/stage1/build"
mkdir -p "$OUT"
COMMON_FLAGS=(-shared -fPIC -O2 -std=c++17 -fno-exceptions -fno-rtti -nostdlib++ -fvisibility=hidden
              -Wall -Wextra -Wno-unused-parameter -Wl,-z,max-page-size=16384)
"$CC" "${COMMON_FLAGS[@]}" -Wl,-soname,libkosuzu_patch.so \
    -I"$ROOT/native/kosuzu_patch/src" \
    -o "$OUT/libkosuzu_patch.so" \
    "$ROOT/native/kosuzu_patch/src/patch.cpp" \
    "$ROOT/native/kosuzu_patch/src/trampolines.S" \
    -llog -ldl
"$CC" "${COMMON_FLAGS[@]}" -Wl,-soname,libmain.so \
    -o "$OUT/libmain.so" \
    "$ROOT/native/kosuzu_patch/wrapper/libmain_wrapper.cpp" \
    -llog -ldl
echo "built:"
ls -l "$OUT"/*.so
