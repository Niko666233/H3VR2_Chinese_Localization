// libmain.so 代理：把原版 libmain 改名成 libmain_orig.so，本 .so 取而代之。
//
// 做两件事：
//   1. JNI_OnLoad 原样转发给原版（Unity 的 Java 侧调用 System.loadLibrary("main") 时不能失败）
//   2. 起一个线程等 il2cpp 起来，然后 dlopen 我们的汉化 mod，依次调 setup/load/late_load
//
// 本文件故意不使用任何 C++ 标准库设施（不用 std::string / std::chrono / std::thread），
// 也不用异常与 RTTI。原因：上一版静态链了 libc++，把 __cxa_* 全套符号导出到全局符号表，
// il2cpp 自己的 libc++_shared 解析时被这份顶掉，启动阶段直接 SIGSEGV（2026-11-27 18:29 崩溃）。
// 保持纯 C 接口 + 零 C++ 运行时依赖，导出表里只剩 JNI_OnLoad / JNI_OnUnload。
#include <jni.h>
#include <android/log.h>
#include <dlfcn.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#define LOG_TAG "h3vr2zh-proxy"
#define LOGI(...) __android_log_print(ANDROID_LOG_INFO, LOG_TAG, __VA_ARGS__)
#define LOGW(...) __android_log_print(ANDROID_LOG_WARN, LOG_TAG, __VA_ARGS__)

namespace {

const char *const kOriginalLib = "libmain_orig.so";
const char *const kModLib = "libh3vr2zh.so";

typedef jint (*JNIOnLoadFn)(JavaVM *, void *);
typedef void (*SetupFn)(void *);
typedef void (*VoidFn)(void);

struct CModInfo {
    const char *id;
    const char *version;
    const char *version_long;
};

void SleepMs(int ms) { usleep((useconds_t)ms * 1000); }

// 只读 /proc/self/maps 判断 libil2cpp.so 有没有挂上 —— 全程不碰 il2cpp 的任何函数。
// 早期版本在 libil2cpp 还在初始化时就去调 il2cpp_domain_get()，直接 SIGSEGV（18:29 那次崩溃）。
int LibIl2CppMapped(void) {
    int found = 0;
    FILE *f = fopen("/proc/self/maps", "r");
    if (!f) return 0;
    char line[512];
    while (fgets(line, sizeof(line), f)) {
        if (strstr(line, "libil2cpp.so")) { found = 1; break; }
    }
    fclose(f);
    return found;
}

void WaitForIl2CppAndLoadMod(void) {
    int seen = 0;
    for (int i = 0; i < 900; ++i) {          // 最多等 3 分钟
        if (LibIl2CppMapped()) { seen = 1; break; }
        SleepMs(200);
    }
    if (!seen) {
        LOGW("libil2cpp.so 一直没挂上，放弃");
        return;
    }
    LOGI("libil2cpp.so 已映射，等 Unity 初始化完");

    // 关键：映射出现 ≠ 初始化完成。il2cpp_init 还要跑一段时间，期间调用任何 il2cpp_* 都可能炸。
    // 这里给足 10 秒缓冲，再从 mod 内部安全地取类与方法（mod 自己还会再确认 domain 非空）。
    SleepMs(10000);

    void *mod = dlopen(kModLib, RTLD_NOW | RTLD_LOCAL);
    if (!mod) {
        LOGW("dlopen(%s) 失败：%s", kModLib, dlerror());
        return;
    }
    SetupFn setup = (SetupFn)dlsym(mod, "setup");
    VoidFn load = (VoidFn)dlsym(mod, "load");
    VoidFn late_load = (VoidFn)dlsym(mod, "late_load");
    LOGI("mod 符号：setup=%p load=%p late_load=%p", (void *)setup, (void *)load, (void *)late_load);

    if (setup) {
        CModInfo info;
        info.id = "h3vr2-zh";
        info.version = "0.1.0";
        info.version_long = nullptr;
        setup(&info);
    }
    if (load) load();
    if (late_load) late_load();
}

void *ThreadMain(void *) {
    WaitForIl2CppAndLoadMod();
    return nullptr;
}

void *g_orig = nullptr;
JNIOnLoadFn g_orig_onload = nullptr;

}  // namespace

extern "C" __attribute__((visibility("default"))) jint JNI_OnLoad(JavaVM *vm, void *reserved) {
    LOGI("proxy JNI_OnLoad 进入");

    if (!g_orig) {
        g_orig = dlopen(kOriginalLib, RTLD_NOW);
        if (!g_orig) {
            LOGW("找不到 %s：%s", kOriginalLib, dlerror());
        } else {
            g_orig_onload = (JNIOnLoadFn)dlsym(g_orig, "JNI_OnLoad");
        }
    }

    pthread_t tid;
    if (pthread_create(&tid, nullptr, ThreadMain, nullptr) == 0) {
        pthread_detach(tid);
    } else {
        LOGW("pthread_create 失败");
    }

    if (g_orig_onload) {
        jint v = g_orig_onload(vm, reserved);
        LOGI("原版 JNI_OnLoad 返回 %d", v);
        return v;
    }
    return JNI_VERSION_1_6;
}

extern "C" __attribute__((visibility("default"))) void JNI_OnUnload(JavaVM *vm, void *reserved) {
    typedef void (*UnloadFn)(JavaVM *, void *);
    void *orig = dlopen(kOriginalLib, RTLD_NOW | RTLD_NOLOAD);
    if (orig) {
        UnloadFn fn = (UnloadFn)dlsym(orig, "JNI_OnUnload");
        if (fn) fn(vm, reserved);
    }
}
