// Scotland2 / flamingo 的最小外部接口。
//
// ⚠️ 这两个头是“按 scotland2 仓库里 modloader.hpp / flamingo 的导出符号”写的薄封装。
//    拉下 scotland2 源码后，请对照 `libs/flamingo/include/flamingo.h` 与
//    `include/modloader.hpp` 核对名字；若你用的版本提供的是
//    `INSTALL_HOOK_DIRECT(logger, name, addr)` 之类的宏，把 InstallHook 换成那个宏即可，
//    main.cpp 不用动。
#pragma once
#include <cstddef>

// scotland2 传给每个 mod 的元信息结构（字段名以 modloader.hpp 为准）
struct CModInfo {
    const char *id;
    const char *version;        // 短版本，如 "0.1.0"
    const char *version_long;   // 可选，可为 nullptr
};

// flamingo 是 scotland2 自带的 inline-hook 库。mod 不需要链接它：libsl2 会把符号导出到
// 全局作用域，这里用 dlsym(RTLD_DEFAULT) 现找 —— 符号名对不上时只是钩子装不上，
// 不会让 .so 链接/加载失败。实际命中的名字会写进日志（见 flamingo.cpp 的候选表）。

namespace flamingo {

// 安装内联钩子，返回原函数指针（失败返回 nullptr）。name 只用于日志。
void *InstallHook(const char *name, void *addr, void *hook);

// 实际命中的符号名；nullptr 表示一个候选都没找到
const char *ResolvedSymbol();

}  // namespace flamingo