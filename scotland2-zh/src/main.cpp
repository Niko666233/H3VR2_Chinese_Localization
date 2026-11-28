// H3VR2 简体中文 — TMP 文本运行时覆盖层（Scotland2 + flamingo）
//
// 思路：不碰资源包，只在 TMP_Text.set_text 被调用时把英文换成中文。
//   优点：能覆盖“代码里拼出来的文本”（NPC 对话、存档卡片、Resume 之类），翻译可热更新。
//   代价：需要 NDK 交叉编译成 arm64 .so，并且要由 Scotland2 加载（APK 里要装 libsl2.so）。
//
// 依赖：scotland2/libsl2（mod 入口 + flamingo 钩子）、il2cpp 导出符号（libil2cpp.so）。
// 编译：见 CMakeLists.txt / build.ps1。
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <mutex>
#include <sys/stat.h>
#include <unistd.h>

#include "il2cpp.h"
#include "flamingo.h"
#include <regex>
#include <vector>

#include "dict.h"
#include "log.h"

#if defined(_WIN32)
#define ZH_EXPORT extern "C" __declspec(dllexport)
#else
#define ZH_EXPORT extern "C" __attribute__((visibility("default")))
#endif

namespace {

constexpr const char *kModId = "h3vr2-zh";
constexpr const char *kModVersion = "0.1.0";
// 词表与日志都放这里（Quest 上 /sdcard/ModData/<包名>/ 可写）
constexpr const char *kModDataDir = "/sdcard/ModData/com.rustltd.h3vr2";
// 词表按顺序尝试：应用专属外部目录（一定有写权限）→ ModData（Scotland2 惯例）
constexpr const char *kDictPaths[] = {
    "/sdcard/Android/data/com.rustltd.h3vr2/files/zh-CN.json",
    "/sdcard/ModData/com.rustltd.h3vr2/zh-CN.json",
};
constexpr const char *kLogPath = "/sdcard/Android/data/com.rustltd.h3vr2/files/zh-cn.log";

using SetTextFn = void (*)(void *self, Il2CppString *value);

SetTextFn g_origSetText = nullptr;    // TMPro.TMP_Text.set_text
SetTextFn g_origSetText2 = nullptr;   // TMPro.TMP_Text.SetText
SetTextFn g_origUiText = nullptr;     // UnityEngine.UI.Text.set_text
SetTextFn g_origMeshText = nullptr;   // UnityEngine.TextMesh.set_text
std::unordered_map<std::string, std::string> g_dict;
std::mutex g_dictMutex;

bool HasCJK(const std::string &s) {
    for (size_t i = 0; i + 2 < s.size(); ++i) {
        unsigned char c = static_cast<unsigned char>(s[i]);
        if (c >= 0xE4 && c <= 0xE9) return true;   // 基本汉字 UTF-8 首字节区间
    }
    return false;
}

// ---- 未命中记录：把运行时真正传入的英文串抓下来，便于补齐词表 ----
std::unordered_set<std::string> g_misses;
size_t g_hits = 0;
constexpr size_t kMissCap = 400;

void LogMiss(const std::string &s) {
    std::lock_guard<std::mutex> lock(g_dictMutex);
    if (g_misses.size() >= kMissCap) return;
    if (!g_misses.insert(s).second) return;
    std::string shown = s;
    for (char &c : shown) {
        if (c == '\n') c = '|';
        if (c == '\r') c = ' ';
    }
    if (shown.size() > 140) shown = shown.substr(0, 140) + "...";
    zhlog::Warn("[miss] %s", shown.c_str());
}

void CountHit() {
    std::lock_guard<std::mutex> lock(g_dictMutex);
    ++g_hits;
    if (g_hits % 25 == 0) zhlog::Info("[hit] 累计替换 %zu 条", g_hits);
}

// 词表查不到时的补救：
//   1) 动态串（"Slot 2"、"76 Meat cannot be extracted."）
//   2) 逐行翻译（存档摘要那种 "Event: Equip\nEvent: Visit" 的拼接串）
std::string Trim(const std::string &s) {
    size_t b = s.find_first_not_of(" \t\r\n");
    if (b == std::string::npos) return {};
    size_t e = s.find_last_not_of(" \t\r\n");
    return s.substr(b, e - b + 1);
}

bool DictLookupLocked(const std::string &key, std::string &zh) {
    auto it = g_dict.find(key);
    if (it == g_dict.end()) it = g_dict.find(Trim(key));
    if (it == g_dict.end()) return false;
    zh = it->second;
    return true;
}

// ---------------------------------------------------------------- 规则引擎
// 规则来自外部 JSON：{"patterns": [{"re": "...", "zh": "..."}, ...]}
//   $1..$9      = 正则捕获组
//   {t:$1}      = 把捕获组当词条去词表里查（查不到这条规则就不命中）
//   {t:WORD}    = 固定词条（等同词表查询）
struct CompiledRule {
    std::regex re;
    std::string zh;
};

std::vector<CompiledRule> g_rules;

bool all_digits(const std::string &v) {
    if (v.empty()) return false;
    for (char c : v) if (!isdigit((unsigned char)c) && c != ',' && c != '.' && c != '%') return false;
    return true;
}

std::string TrimSemi(const std::string &in) {
    std::string out = in;
    while (!out.empty() && (out.back() == ' ' || out.back() == ';' || out.back() == ':'))
        out.pop_back();
    return out;
}

// 用捕获组填充模板；返回 false 表示有 {t:...} 没查到，整条规则作废
bool ExpandRule(const CompiledRule &rule, const std::smatch &m, std::string &out) {
    out.clear();
    const std::string &tpl = rule.zh;
    for (size_t i = 0; i < tpl.size();) {
        if (tpl[i] == '$' && i + 1 < tpl.size() && isdigit((unsigned char)tpl[i + 1])) {
            size_t idx = static_cast<size_t>(tpl[i + 1] - '0');
            if (idx < m.size()) out += m[idx].str();
            i += 2;
            continue;
        }
        // {t:X} 查不到就整条作废；{T:X} 查不到时退回原文（用于“前缀 + 物品名”这类拼接）
        const bool soft = (tpl.compare(i, 3, "{T:") == 0);
        if (tpl[i] == '{' && (tpl.compare(i, 3, "{t:") == 0 || soft)) {
            size_t close = tpl.find('}', i);
            if (close == std::string::npos) return false;
            std::string spec = tpl.substr(i + 3, close - i - 3);
            std::string word;
            if (!spec.empty() && spec[0] == '$' && spec.size() == 2 && isdigit((unsigned char)spec[1])) {
                size_t idx = static_cast<size_t>(spec[1] - '0');
                if (idx >= m.size()) return false;
                word = TrimSemi(m[idx].str());
            } else {
                word = TrimSemi(spec);
            }
            std::string hit;
            if (!DictLookupLocked(word, hit)) {
                std::string lower = word;
                for (char &c : lower) c = static_cast<char>(tolower((unsigned char)c));
                if (!DictLookupLocked(lower, hit)) {
                    if (!soft) return false;
                    hit = word;          // {T:} 查不到就保留原文
                }
            }
            out += hit;
            i = close + 1;
            continue;
        }
        out.push_back(tpl[i]);
        ++i;
    }
    return true;
}

bool ApplyRules(const std::string &key, std::string &zh) {
    for (const auto &rule : g_rules) {
        std::smatch m;
        if (!std::regex_match(key, m, rule.re)) continue;
        std::string out;
        if (!ExpandRule(rule, m, out)) continue;
        zh = out;
        return true;
    }
    return false;
}

bool LookupLines(const std::string &key, std::string &zh) {
    // 多行文本按 '\n' 拆；有些地方是 "Event: A|Event: B" 的 '|' 拼串
    bool nl_mode = key.find('\n') != std::string::npos;
    if (!nl_mode && key.find('|') == std::string::npos) return false;
    const char sep = nl_mode ? '\n' : '|';
    std::string out;
    size_t start = 0;
    bool any = false;
    while (true) {
        size_t nl = key.find(sep, start);
        std::string line = (nl == std::string::npos) ? key.substr(start) : key.substr(start, nl - start);
        std::string line_zh;
        if (!line.empty() && DictLookupLocked(line, line_zh)) { out += line_zh; any = true; }
        else if (!line.empty() && ApplyRules(line, line_zh)) { out += line_zh; any = true; }
        else out += line;
        if (nl == std::string::npos) break;
        out += sep;
        start = nl + 1;
    }
    if (any) { zh = out; return true; }
    return false;
}

bool TranslateCore(const std::string &key, std::string &zh) {
    bool found = false;
    std::lock_guard<std::mutex> lock(g_dictMutex);
    found = DictLookupLocked(key, zh);
    if (!found) found = ApplyRules(key, zh);
    if (!found) found = LookupLines(key, zh);
    if (!found && key.find('<') != std::string::npos) {
        std::string plain;
        bool in_tag = false;
        for (char c : key) {
            if (c == '<') { in_tag = true; continue; }
            if (c == '>') { in_tag = false; continue; }
            if (!in_tag) plain.push_back(c);
        }
        found = DictLookupLocked(plain, zh);
        if (!found) found = ApplyRules(plain, zh);
    }
    return found;
}

void TranslateHook(void *self, Il2CppString *value) {
    if (!g_origSetText) return;
    if (!value) { g_origSetText(self, value); return; }

    // 只在命中词表时新建字符串，避免无谓的分配
    std::string key = il2cpp::ToUtf8(value);
    if (key.size() < 2 || key.size() > 4096) { g_origSetText(self, value); return; }

    // 入参本身就是中文（静态补丁改过的文本）→ 原样放行
    if (HasCJK(key)) { g_origSetText(self, value); return; }

    std::string zh;
    bool found = TranslateCore(key, zh);
    if (!found) {
        LogMiss(key);
        g_origSetText(self, value);
        return;
    }
    CountHit();
    Il2CppString *zhStr = il2cpp::NewString(zh);
    g_origSetText(self, zhStr ? zhStr : value);
}

// 通用实现：不同组件的 set_text 各有自己的原函数指针，必须分开保存
void HookGeneric(SetTextFn &orig, void *self, Il2CppString *value, const char *tag) {
    if (!orig) return;
    if (!value) { orig(self, value); return; }
    std::string key = il2cpp::ToUtf8(value);
    if (key.size() < 2 || key.size() > 4096) { orig(self, value); return; }
    if (HasCJK(key)) { orig(self, value); return; }
    std::string zh;
    if (!TranslateCore(key, zh)) {
        LogMiss(key);
        orig(self, value);
        return;
    }
    CountHit();
    Il2CppString *zhStr = il2cpp::NewString(zh);
    orig(self, zhStr ? zhStr : value);
    (void)tag;
}

void UguiTextHook(void *self, Il2CppString *value) { HookGeneric(g_origUiText, self, value, "ui"); }
void MeshTextHook(void *self, Il2CppString *value) { HookGeneric(g_origMeshText, self, value, "mesh"); }

// TMP_Text.SetText(string) 的重载名与上面的属性 setter 不同，单独包一层。
// 注意：这里也必须走同一套长度/中文守卫，否则键盘键帽这种单字符会被词表改写。
void SetTextHook(void *self, Il2CppString *value) {
    if (!g_origSetText2) return;
    if (!value) { g_origSetText2(self, value); return; }
    std::string key = il2cpp::ToUtf8(value);
    if (key.size() < 2 || key.size() > 4096) { g_origSetText2(self, value); return; }
    if (HasCJK(key)) { g_origSetText2(self, value); return; }
    std::string zh;
    if (!TranslateCore(key, zh)) { LogMiss(key); g_origSetText2(self, value); return; }
    CountHit();
    Il2CppString *zhStr = il2cpp::NewString(zh);
    g_origSetText2(self, zhStr ? zhStr : value);
}

bool InstallTextHooks() {
    void *setter = il2cpp::FindMethod("TMPro", "TMP_Text", "set_text", 1);
    void *setText = il2cpp::FindMethod("TMPro", "TMP_Text", "SetText", 1);
    void *uiText = il2cpp::FindMethod("UnityEngine.UI", "Text", "set_text", 1);
    // 死亡结算、警报条这类世界空间文字用的是旧版 TextMesh，不走 TMP 钩子
    void *meshText = il2cpp::FindMethod("UnityEngine", "TextMesh", "set_text", 1);

    bool any = false;
    if (setter) {
        g_origSetText = reinterpret_cast<SetTextFn>(flamingo::InstallHook("TMP_Text.set_text", setter,
                                                                         reinterpret_cast<void *>(&TranslateHook)));
        any = any || g_origSetText != nullptr;
    }
    if (setText) {
        g_origSetText2 = reinterpret_cast<SetTextFn>(flamingo::InstallHook("TMP_Text.SetText", setText,
                                                                           reinterpret_cast<void *>(&SetTextHook)));
        any = any || g_origSetText2 != nullptr;
    }
    if (uiText) {
        g_origUiText = reinterpret_cast<SetTextFn>(
            flamingo::InstallHook("UI.Text.set_text", uiText,
                                  reinterpret_cast<void *>(&UguiTextHook)));
        any = any || g_origUiText != nullptr;
    }
    if (meshText) {
        g_origMeshText = reinterpret_cast<SetTextFn>(
            flamingo::InstallHook("TextMesh.set_text", meshText,
                                  reinterpret_cast<void *>(&MeshTextHook)));
        any = any || g_origMeshText != nullptr;
    }
    zhlog::Info("钩子：TMP set_text=%s SetText=%s UI.Text=%s TextMesh=%s",
                g_origSetText ? "ok" : "-", g_origSetText2 ? "ok" : "-",
                g_origUiText ? "ok" : "-", g_origMeshText ? "ok" : "-");
    return any;
}

}  // namespace

ZH_EXPORT void setup(CModInfo *info) {
    info->id = kModId;
    info->version = kModVersion;
    info->version_long = nullptr;
}

ZH_EXPORT void load() {
    mkdir(kModDataDir, 0770);
    zhlog::Init(kLogPath);
    zhlog::Info("h3vr2-zh %s 载入", kModVersion);
}

ZH_EXPORT void late_load() {
    // 此时 il2cpp 已初始化、Unity 对象可以创建
    {
        std::lock_guard<std::mutex> lock(g_dictMutex);
        size_t n = 0;
        for (const char *path : kDictPaths) {
            std::vector<dict::Rule> rules;
            n = dict::LoadBundle(path, g_dict, rules);
            if (n > 0) {
                g_rules.clear();
                for (const auto &r : rules) {
                    try {
                        g_rules.push_back(CompiledRule{std::regex(r.re), r.zh});
                    } catch (const std::regex_error &e) {
                        zhlog::Info("规则编译失败：%s（%s）", r.re.c_str(), e.what());
                    }
                }
                zhlog::Info("词表 %s：%zu 条，规则 %zu 条", path, n, g_rules.size());
                break;
            }
        }
        if (n == 0) zhlog::Info("没找到外部词表文件（zh-cn.json），保持原文");
    }
    // 本线程不是 Unity 主线程：必须先挂到 il2cpp 运行时；没就绪就重试（最多 ~30s）
    bool attached = false;
    for (int i = 0; i < 30 && !attached; ++i) {
        attached = il2cpp::AttachThread();
        if (!attached) usleep(1000 * 1000);
    }
    zhlog::Info("线程挂载 il2cpp：%s", attached ? "成功" : "失败（后续调用可能不安全）");

    bool ok = InstallTextHooks();
    zhlog::Info("文本钩子：%s", ok ? "已安装" : "全部失败（TMP 类找不到？）");
    zhlog::Info("未命中样本写日志（最多 400 条），命中数每 25 条打印一次");
    zhlog::Info("flamingo 命中符号：%s", flamingo::ResolvedSymbol() ? flamingo::ResolvedSymbol() : "(无)");
}