// Optional non-default high frame rate feature policy.
// Enabled only when the APK carries the high-fps marker asset; the native hook
// otherwise stays uninstalled and Application.set_targetFrameRate is untouched.
#pragma once

namespace kosuzu {

constexpr int kDefaultMenuTargetFrameRate = 30;
constexpr int kHighMenuTargetFrameRate = 60;
constexpr int kDefaultGameTargetFrameRate = 60;
constexpr int kHighGameTargetFrameRate = 120;

// Simple deterministic mapping approved for the optional feature:
//   menu 30 -> 60, gameplay 60 -> 120, every other requested rate unchanged.
inline int map_target_frame_rate(int requested, bool high_fps_enabled) {
    if (!high_fps_enabled) return requested;
    if (requested == kDefaultMenuTargetFrameRate) return kHighMenuTargetFrameRate;
    if (requested == kDefaultGameTargetFrameRate) return kHighGameTargetFrameRate;
    return requested;
}

}  // namespace kosuzu
