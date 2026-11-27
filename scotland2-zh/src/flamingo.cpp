#include "flamingo.h"

#include "capi.h"     // flamingo 的 C 接口（third_party/flamingo/shared）
#include "log.h"

namespace flamingo {

void *InstallHook(const char *name, void *addr, void *hook) {
    void *orig = nullptr;
    FlamingoInstallationResult r = flamingo_install_hook_no_name(
        hook, reinterpret_cast<uint32_t *>(addr), &orig);
    if (r.result != FLAMINGO_INSTALL_OK) {
        zhlog::Warn("钩子 %s 安装失败：result=%d addr=%p", name, static_cast<int>(r.result), addr);
        return nullptr;
    }
    zhlog::Info("钩子 %s @ %p -> fixups %p", name, addr, orig);
    return orig;
}

const char *ResolvedSymbol() { return "flamingo_install_hook_no_name(静态链接)"; }

}  // namespace flamingo