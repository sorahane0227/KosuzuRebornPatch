#include "asset_loader.h"

#include <android/asset_manager.h>
#include <android/asset_manager_jni.h>
#include <android/log.h>
#include <jni.h>
#include <limits.h>
#include <stdlib.h>

#include "log.h"
#include "translation_pack_format.h"

namespace kosuzu {
namespace platform {
namespace {

void clear_exception(JNIEnv* env) {
    if (env->ExceptionCheck()) env->ExceptionClear();
}

jobject current_application(JNIEnv* env) {
    jclass activity_thread = env->FindClass("android/app/ActivityThread");
    if (!activity_thread) {
        clear_exception(env);
        return nullptr;
    }
    jobject app = nullptr;
    jmethodID current_app =
        env->GetStaticMethodID(activity_thread, "currentApplication", "()Landroid/app/Application;");
    if (current_app) {
        app = env->CallStaticObjectMethod(activity_thread, current_app);
        if (env->ExceptionCheck()) {
            env->ExceptionClear();
            app = nullptr;
        }
    } else {
        clear_exception(env);
    }
    if (!app) {
        jmethodID current_thread = env->GetStaticMethodID(
            activity_thread, "currentActivityThread", "()Landroid/app/ActivityThread;");
        if (current_thread) {
            jobject thread = env->CallStaticObjectMethod(activity_thread, current_thread);
            if (env->ExceptionCheck()) {
                env->ExceptionClear();
                thread = nullptr;
            }
            if (thread) {
                jmethodID get_app = env->GetMethodID(thread == nullptr ? nullptr : env->GetObjectClass(thread),
                                                     "getApplication", "()Landroid/app/Application;");
                if (get_app) {
                    app = env->CallObjectMethod(thread, get_app);
                    if (env->ExceptionCheck()) {
                        env->ExceptionClear();
                        app = nullptr;
                    }
                } else {
                    clear_exception(env);
                }
                env->DeleteLocalRef(thread);
            }
        } else {
            clear_exception(env);
        }
    }
    env->DeleteLocalRef(activity_thread);
    return app;
}

}  // namespace

bool load_asset_bytes(void* java_vm, const char* asset_name, uint8_t** out_bytes,
                      size_t* out_size) {
    if (!java_vm || !asset_name || !out_bytes || !out_size) return false;
    *out_bytes = nullptr;
    *out_size = 0;
    JavaVM* vm = static_cast<JavaVM*>(java_vm);
    JNIEnv* env = nullptr;
    bool attached = false;
    const jint get_env = vm->GetEnv(reinterpret_cast<void**>(&env), JNI_VERSION_1_6);
    if (get_env == JNI_EDETACHED) {
        if (vm->AttachCurrentThread(&env, nullptr) != JNI_OK || !env) {
            log_printf(ANDROID_LOG_ERROR, "asset: AttachCurrentThread failed");
            return false;
        }
        attached = true;
    } else if (get_env != JNI_OK || !env) {
        log_printf(ANDROID_LOG_ERROR, "asset: GetEnv failed (%d)", static_cast<int>(get_env));
        return false;
    }

    jobject app = nullptr;
    jobject manager = nullptr;
    AAsset* asset = nullptr;
    uint8_t* bytes = nullptr;
    size_t total = 0;
    bool ok = false;

    app = current_application(env);
    if (!app) {
        log_printf(ANDROID_LOG_ERROR, "asset: currentApplication unavailable");
        goto cleanup;
    }
    {
        jclass app_class = env->GetObjectClass(app);
        jmethodID get_assets = app_class
                                   ? env->GetMethodID(app_class, "getAssets",
                                                      "()Landroid/content/res/AssetManager;")
                                   : nullptr;
        if (!get_assets) {
            clear_exception(env);
            log_printf(ANDROID_LOG_ERROR, "asset: getAssets method unavailable");
        } else {
            manager = env->CallObjectMethod(app, get_assets);
            if (env->ExceptionCheck()) {
                env->ExceptionClear();
                manager = nullptr;
            }
        }
        if (app_class) env->DeleteLocalRef(app_class);
    }
    if (!manager) {
        log_printf(ANDROID_LOG_ERROR, "asset: AssetManager unavailable");
        goto cleanup;
    }

    {
        AAssetManager* native_manager = AAssetManager_fromJava(env, manager);
        if (!native_manager) {
            log_printf(ANDROID_LOG_ERROR, "asset: AAssetManager_fromJava failed");
            goto cleanup;
        }
        asset = AAssetManager_open(native_manager, asset_name, AASSET_MODE_STREAMING);
        if (!asset) {
            log_printf(ANDROID_LOG_ERROR, "asset: open failed: %s", asset_name);
            goto cleanup;
        }
        const off64_t length = AAsset_getLength64(asset);
        if (length <= 0 || static_cast<uint64_t>(length) > format::kMaxPackageBytes) {
            log_printf(ANDROID_LOG_ERROR, "asset: invalid size %lld for %s",
                       static_cast<long long>(length), asset_name);
            goto cleanup;
        }
        total = static_cast<size_t>(length);
        bytes = static_cast<uint8_t*>(malloc(total));
        if (!bytes) {
            log_printf(ANDROID_LOG_ERROR, "asset: out of memory (%zu bytes)", total);
            goto cleanup;
        }
        size_t done = 0;
        while (done < total) {
            const size_t remaining = total - done;
            const int chunk = remaining > static_cast<size_t>(INT_MAX) ? INT_MAX : static_cast<int>(remaining);
            const int nread = AAsset_read(asset, bytes + done, static_cast<size_t>(chunk));
            if (nread <= 0) {
                log_printf(ANDROID_LOG_ERROR, "asset: short read at %zu/%zu", done, total);
                goto cleanup;
            }
            done += static_cast<size_t>(nread);
        }
        ok = true;
    }

cleanup:
    if (asset) AAsset_close(asset);
    if (manager) env->DeleteLocalRef(manager);
    if (app) env->DeleteLocalRef(app);
    if (attached) vm->DetachCurrentThread();
    if (!ok) {
        free(bytes);
        return false;
    }
    *out_bytes = bytes;
    *out_size = total;
    return true;
}


bool asset_exists(void* java_vm, const char* asset_name) {
    if (!java_vm || !asset_name) return false;
    JavaVM* vm = static_cast<JavaVM*>(java_vm);
    JNIEnv* env = nullptr;
    bool attached = false;
    const jint get_env = vm->GetEnv(reinterpret_cast<void**>(&env), JNI_VERSION_1_6);
    if (get_env == JNI_EDETACHED) {
        if (vm->AttachCurrentThread(&env, nullptr) != JNI_OK || !env) return false;
        attached = true;
    } else if (get_env != JNI_OK || !env) {
        return false;
    }
    jobject app = nullptr;
    jobject manager = nullptr;
    AAsset* asset = nullptr;
    bool exists = false;
    app = current_application(env);
    if (app) {
        jclass app_class = env->GetObjectClass(app);
        jmethodID get_assets = app_class
                                   ? env->GetMethodID(app_class, "getAssets",
                                                      "()Landroid/content/res/AssetManager;")
                                   : nullptr;
        if (get_assets) {
            manager = env->CallObjectMethod(app, get_assets);
            if (env->ExceptionCheck()) {
                env->ExceptionClear();
                manager = nullptr;
            }
        } else {
            clear_exception(env);
        }
        if (app_class) env->DeleteLocalRef(app_class);
    } else {
        clear_exception(env);
    }
    if (manager) {
        AAssetManager* native_manager = AAssetManager_fromJava(env, manager);
        if (native_manager) {
            asset = AAssetManager_open(native_manager, asset_name, AASSET_MODE_BUFFER);
            if (asset) {
                exists = true;
                AAsset_close(asset);
            }
        }
    }
    if (manager) env->DeleteLocalRef(manager);
    if (app) env->DeleteLocalRef(app);
    if (attached) vm->DetachCurrentThread();
    return exists;
}
}  // namespace platform
}  // namespace kosuzu
