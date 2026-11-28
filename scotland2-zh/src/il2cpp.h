// 最小 il2cpp 运行时接口声明 —— 直接 dlsym 自 libil2cpp.so。
// 只声明本 mod 用得到的几个函数，避免引入整份 il2cpp-api.h 与游戏版本冲突。
#pragma once
#include <cstdint>
#include <string>

struct Il2CppString;      // { void* klass; void* monitor; int32_t length; uint16_t chars[]; }
struct Il2CppDomain;
struct Il2CppAssembly;
struct Il2CppImage;
struct Il2CppClass;

struct MethodInfo {
    void *methodPointer;   // 其它字段本 mod 不用
};

namespace il2cpp {

// 把当前线程挂到 il2cpp 运行时（非 Unity 线程调用 il2cpp API 前必须做）。
// 返回 false 表示 il2cpp 还没就绪。
bool AttachThread();

// 把托管字符串转成 UTF-8；空指针返回空串
std::string ToUtf8(Il2CppString *s);

// 新建托管字符串（失败返回 nullptr）
Il2CppString *NewString(const std::string &utf8);

// 用 UTF-16 缓冲区新建托管字符串（char[] 转 string 用）
Il2CppString *NewStringUtf16(const uint16_t *chars, int32_t len);

// 托管数组长度（char[] 用）
int32_t ArrayLength(void *arr);

// 按 命名空间 / 类名 / 方法名 / 参数个数 找方法，返回 MethodInfo*
void *FindMethod(const char *ns, const char *klass, const char *method, int argc);

// 找类的 MethodInfo 指针（内部用）
MethodInfo *FindMethodInfo(const char *ns, const char *klass, const char *method, int argc);

}  // namespace il2cpp