#include "il2cpp.h"

#include <dlfcn.h>
#include <vector>

namespace {

using fn_domain_get = Il2CppDomain *(*)();
using fn_domain_get_assemblies = const Il2CppAssembly **(*)(const Il2CppDomain *, size_t *);
using fn_assembly_get_image = const Il2CppImage *(*)(const Il2CppAssembly *);
using fn_class_from_name = Il2CppClass *(*)(const Il2CppImage *, const char *, const char *);
using fn_class_get_method = const MethodInfo *(*)(Il2CppClass *, const char *, int);
using fn_string_new = Il2CppString *(*)(const char *);
using fn_string_length = int32_t (*)(Il2CppString *);
using fn_string_chars = uint16_t *(*)(Il2CppString *);

struct Api {
    fn_domain_get domain_get = nullptr;
    fn_domain_get_assemblies domain_get_assemblies = nullptr;
    fn_assembly_get_image assembly_get_image = nullptr;
    fn_class_from_name class_from_name = nullptr;
    fn_class_get_method class_get_method = nullptr;
    fn_string_new string_new = nullptr;
    fn_string_length string_length = nullptr;
    fn_string_chars string_chars = nullptr;
    bool ok = false;
};

Api &api() {
    static Api a;
    static bool tried = false;
    if (tried) return a;
    tried = true;

    void *h = dlopen("libil2cpp.so", RTLD_LAZY | RTLD_NOLOAD);
    if (!h) h = dlopen("libil2cpp.so", RTLD_LAZY);
    if (!h) return a;

    a.domain_get = reinterpret_cast<fn_domain_get>(dlsym(h, "il2cpp_domain_get"));
    a.domain_get_assemblies = reinterpret_cast<fn_domain_get_assemblies>(dlsym(h, "il2cpp_domain_get_assemblies"));
    a.assembly_get_image = reinterpret_cast<fn_assembly_get_image>(dlsym(h, "il2cpp_assembly_get_image"));
    a.class_from_name = reinterpret_cast<fn_class_from_name>(dlsym(h, "il2cpp_class_from_name"));
    a.class_get_method = reinterpret_cast<fn_class_get_method>(dlsym(h, "il2cpp_class_get_method_from_name"));
    a.string_new = reinterpret_cast<fn_string_new>(dlsym(h, "il2cpp_string_new"));
    a.string_length = reinterpret_cast<fn_string_length>(dlsym(h, "il2cpp_string_length"));
    a.string_chars = reinterpret_cast<fn_string_chars>(dlsym(h, "il2cpp_string_chars"));

    a.ok = a.domain_get && a.domain_get_assemblies && a.assembly_get_image && a.class_from_name &&
           a.class_get_method && a.string_new && a.string_length && a.string_chars;
    return a;
}

Il2CppClass *FindClass(const char *ns, const char *klass) {
    Api &a = api();
    if (!a.ok) return nullptr;
    Il2CppDomain *domain = a.domain_get();
    size_t count = 0;
    const Il2CppAssembly **asms = a.domain_get_assemblies(domain, &count);
    if (!asms) return nullptr;
    for (size_t i = 0; i < count; ++i) {
        const Il2CppImage *img = a.assembly_get_image(asms[i]);
        if (!img) continue;
        Il2CppClass *cls = a.class_from_name(img, ns, klass);
        if (cls) return cls;
    }
    return nullptr;
}

}  // namespace

namespace il2cpp {

bool AttachThread() {
    Api &a = api();
    if (!a.ok) return false;
    Il2CppDomain *domain = a.domain_get();
    if (!domain) return false;
    void *h = dlopen("libil2cpp.so", RTLD_LAZY);
    if (!h) return false;
    using AttachFn = void *(*)(Il2CppDomain *);
    AttachFn attach = reinterpret_cast<AttachFn>(dlsym(h, "il2cpp_thread_attach"));
    if (!attach) return false;
    attach(domain);          // 重复挂同一个线程是安全的
    return true;
}

std::string ToUtf8(Il2CppString *s) {
    Api &a = api();
    if (!s || !a.ok) return {};
    const int32_t len = a.string_length(s);
    const uint16_t *chars = a.string_chars(s);
    if (!chars || len <= 0) return {};

    std::string out;
    out.reserve(static_cast<size_t>(len) * 3);
    for (int32_t i = 0; i < len; ++i) {
        uint32_t cp = chars[i];
        if (cp >= 0xD800 && cp <= 0xDBFF && i + 1 < len) {          // 代理对
            uint32_t lo = chars[i + 1];
            if (lo >= 0xDC00 && lo <= 0xDFFF) {
                cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
                ++i;
            }
        }
        if (cp < 0x80) {
            out.push_back(static_cast<char>(cp));
        } else if (cp < 0x800) {
            out.push_back(static_cast<char>(0xC0 | (cp >> 6)));
            out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
        } else if (cp < 0x10000) {
            out.push_back(static_cast<char>(0xE0 | (cp >> 12)));
            out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
            out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
        } else {
            out.push_back(static_cast<char>(0xF0 | (cp >> 18)));
            out.push_back(static_cast<char>(0x80 | ((cp >> 12) & 0x3F)));
            out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
            out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
        }
    }
    return out;
}

Il2CppString *NewString(const std::string &utf8) {
    Api &a = api();
    if (!a.ok) return nullptr;
    return a.string_new(utf8.c_str());     // il2cpp_string_new 需要 UTF-8
}

Il2CppString *NewStringUtf16(const uint16_t *chars, int32_t len) {
    using Fn = Il2CppString *(*)(const uint16_t *, int32_t);
    static Fn fn = nullptr;
    static bool tried = false;
    if (!tried) {
        tried = true;
        void *h = dlopen("libil2cpp.so", RTLD_LAZY | RTLD_NOLOAD);
        if (!h) h = dlopen("libil2cpp.so", RTLD_LAZY);
        if (h) fn = reinterpret_cast<Fn>(dlsym(h, "il2cpp_string_new_utf16"));
    }
    return fn ? fn(chars, len) : nullptr;
}

int32_t ArrayLength(void *arr) {
    using Fn = int32_t (*)(void *);
    static Fn fn = nullptr;
    static bool tried = false;
    if (!tried) {
        tried = true;
        void *h = dlopen("libil2cpp.so", RTLD_LAZY | RTLD_NOLOAD);
        if (!h) h = dlopen("libil2cpp.so", RTLD_LAZY);
        if (h) fn = reinterpret_cast<Fn>(dlsym(h, "il2cpp_array_length"));
    }
    return fn ? fn(arr) : 0;
}

MethodInfo *FindMethodInfo(const char *ns, const char *klass, const char *method, int argc) {
    Api &a = api();
    if (!a.ok) return nullptr;
    Il2CppClass *cls = FindClass(ns, klass);
    if (!cls) return nullptr;
    return const_cast<MethodInfo *>(a.class_get_method(cls, method, argc));
}

void *FindMethod(const char *ns, const char *klass, const char *method, int argc) {
    MethodInfo *mi = FindMethodInfo(ns, klass, method, argc);
    return mi ? mi->methodPointer : nullptr;
}

}  // namespace il2cpp