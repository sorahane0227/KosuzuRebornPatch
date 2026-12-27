// Minimal startup-chain shim for Stage 1.
// Loaded as libmain.so (declared DT_NEEDED by libunity.so). It loads the
// renamed original library (liborig.so), forwards JNI_OnLoad, then loads the
// patch module. No original game code is modified on disk for this step.
#include <jni.h>
#include <dlfcn.h>
#include <android/log.h>
#include <stdio.h>
#include <string.h>

static const char* kTag = "KosuzuPatch";

static void* open_sibling(const void* anchor, const char* name) {
    Dl_info info;
    if (dladdr(anchor, &info) && info.dli_fname) {
        char path[512];
        const char* slash = strrchr(info.dli_fname, '/');
        if (slash) {
            size_t dirlen = (size_t)(slash - info.dli_fname);
            if (dirlen + 1 + strlen(name) + 1 < sizeof(path)) {
                memcpy(path, info.dli_fname, dirlen);
                path[dirlen] = '/';
                strcpy(path + dirlen + 1, name);
                void* h = dlopen(path, RTLD_NOW | RTLD_GLOBAL);
                if (h) return h;
                __android_log_print(ANDROID_LOG_ERROR, kTag, "dlopen(%s) failed: %s", path, dlerror());
            }
        }
    }
    void* h = dlopen(name, RTLD_NOW | RTLD_GLOBAL);
    if (!h) __android_log_print(ANDROID_LOG_ERROR, kTag, "dlopen(%s) failed: %s", name, dlerror());
    return h;
}

extern "C" JNIEXPORT jint JNICALL JNI_OnLoad(JavaVM* vm, void* reserved) {
    __android_log_print(ANDROID_LOG_INFO, kTag, "wrapper JNI_OnLoad begin");
    void* orig = open_sibling((const void*)&JNI_OnLoad, "liborig.so");
    jint version = JNI_VERSION_1_6;
    if (orig) {
        typedef jint (*onload_fn)(JavaVM*, void*);
        onload_fn orig_onload = (onload_fn)dlsym(orig, "JNI_OnLoad");
        if (orig_onload) {
            version = orig_onload(vm, reserved);
            __android_log_print(ANDROID_LOG_INFO, kTag, "original JNI_OnLoad returned 0x%x", (unsigned)version);
        } else {
            __android_log_print(ANDROID_LOG_ERROR, kTag, "liborig.so has no JNI_OnLoad: %s", dlerror());
        }
    }
    void* patch = open_sibling((const void*)&JNI_OnLoad, "libkosuzu_patch.so");
    if (patch) {
        typedef int (*init_fn)(JavaVM*);
        init_fn init = (init_fn)dlsym(patch, "kosuzu_patch_init");
        if (init) {
            __android_log_print(ANDROID_LOG_INFO, kTag, "calling kosuzu_patch_init");
            const int rc = init(vm);
            __android_log_print(ANDROID_LOG_INFO, kTag, "kosuzu_patch_init returned %d", rc);
        } else {
            __android_log_print(ANDROID_LOG_ERROR, kTag, "libkosuzu_patch.so has no init: %s", dlerror());
        }
    }
    return version;
}
