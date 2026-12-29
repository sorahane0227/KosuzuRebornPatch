// Optional non-default high frame rate feature policy.
// Enabled only when the APK carries the high-fps marker asset; the native hook
// otherwise stays uninstalled and Application.set_targetFrameRate is untouched.
#pragma once

namespace kosuzu {

constexpr int kStrictTargetFrameRate = 120;

// Strict mode: every requested target frame rate (menu 30, loading 30/60,
// gameplay 60, -1 default, or any other value) is forced to 120 fps so the
// whole app is locked to 120 from the first Application.set_targetFrameRate
// call and never switches back or lags behind during scene transitions.
inline int map_target_frame_rate(int requested, bool high_fps_enabled) {
    return high_fps_enabled ? kStrictTargetFrameRate : requested;
}

}  // namespace kosuzu
