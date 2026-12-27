#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BIN="${KOSUZU_PATCH_BIN:-$ROOT/target/release/kosuzu-reborn-patch}"
if [ ! -x "$BIN" ]; then
  export PATH="$HOME/.cargo/bin:$PATH"
  (cd "$ROOT" && cargo build --release -p patcher-app)
fi
export KOSUZU_PATCH_BIN="$BIN"

if [ -z "${KOSUZU_APKSIGNER:-}" ]; then
  for base in "${ANDROID_HOME:-}" "$HOME/Library/Android/sdk" "$HOME/Android/Sdk"; do
    if [ -n "$base" ] && [ -d "$base/build-tools" ]; then
      candidate="$(ls -d "$base"/build-tools/*/apksigner 2>/dev/null | sort -V | tail -n 1 || true)"
      if [ -n "$candidate" ] && [ -x "$candidate" ]; then
        export KOSUZU_APKSIGNER="$candidate"
        break
      fi
    fi
  done
fi

if [ -n "${KOSUZU_APKSIGNER:-}" ] && [ -z "${JAVA_HOME:-}" ] && [ "$(uname -s)" = "Darwin" ]; then
  export JAVA_HOME="$(/usr/libexec/java_home -v 17 2>/dev/null || /usr/libexec/java_home 2>/dev/null || true)"
fi

python3 "$ROOT/tests/stage3/test_stage3.py" "$@"
python3 -I "$ROOT/tests/adapter-gen/test_adapter_gen.py"
