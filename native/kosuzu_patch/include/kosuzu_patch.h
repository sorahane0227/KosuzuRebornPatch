#pragma once

#ifdef __cplusplus
extern "C" {
#endif

// KosuzuRebornPatch native module ABI (arm64-v8a / Android).
// All functions are thread-safe. The module is loaded by the libmain wrapper
// and does nothing until kosuzu_patch_init() is called.
#define KOSUZU_PATCH_ABI_VERSION 1

// Starts the asynchronous loader/validator thread. Returns 1 when the loader
// thread was started, 0 on failure (for example invalid JavaVM). The loader
// verifies the adapter fingerprint, loads the translation package from APK
// assets, and only then installs hooks. Any failure leaves the game untouched.
int kosuzu_patch_init(void* java_vm);

// Deactivates translation hooks and restores original code words when
// possible. Safe to call when init failed or was never called.
void kosuzu_patch_shutdown(void);

// 1 while translation hooks are installed and enabled, otherwise 0.
int kosuzu_patch_is_active(void);

int kosuzu_patch_abi_version(void);

#ifdef __cplusplus
}
#endif
