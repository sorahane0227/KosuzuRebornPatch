#pragma once

#include <stddef.h>
#include <stdint.h>

namespace kosuzu {
namespace platform {

// Reads an APK asset from the running application via JNI + AAssetManager.
// Allocates *out_bytes with malloc(); caller owns it and frees with free().
// Detaches/attaches the loader thread around JNI calls.
bool load_asset_bytes(void* java_vm, const char* asset_name, uint8_t** out_bytes,
                      size_t* out_size);

// Returns true when an APK asset exists (does not read its contents).
bool asset_exists(void* java_vm, const char* asset_name);

}  // namespace platform
}  // namespace kosuzu
