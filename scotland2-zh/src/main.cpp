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
SetTextFn g_origSetTextInternal = nullptr;  // TMPro.TMP_Text.SetTextInternal（SetCharArray 等最终都走这里）
std::unordered_map<std::string, std::string> g_dict;
// 全小写索引：警报条、结算界面那种全大写文本（"ACTIVE ALERT IN EFFECT"）靠它兜底
std::unordered_map<std::string, std::string> g_dictLower;
std::mutex g_dictMutex;

std::string ToLowerAscii(const std::string &s) {
    std::string out = s;
    for (char &c : out) c = static_cast<char>(tolower(static_cast<unsigned char>(c)));
    return out;
}

bool HasCJK(const std::string &s) {
    for (size_t i = 0; i + 2 < s.size(); ++i) {
        unsigned char c = static_cast<unsigned char>(s[i]);
        if (c >= 0xE4 && c <= 0xE9) return true;   // 基本汉字 UTF-8 首字节区间
    }
    return false;
}

// 有没有 A..Z/a..z：完全没有字母的串（纯数字、"0/5000"、已经是中文的）一律不碰。
// 注意不能用 HasCJK 当“已翻译”的判据：RecyclR 那种 "Object 1|  名字（+30 发） |"
// 里已经带了中文后缀，但前半截仍是英文，还得继续处理。
bool HasAsciiLetter(const std::string &s) {
    for (char c : s) {
        if ((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z')) return true;
    }
    return false;
}

// ---- 未命中记录：把运行时真正传入的英文串抓下来，便于补齐词表 ----
std::unordered_set<std::string> g_misses;
size_t g_hits = 0;
// 上限放宽到 3000：400 条时后期（死亡界面、警报条）的样本会被截掉，看不到真正的漏译
constexpr size_t kMissCap = 3000;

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

// 精确 → Trim → 全小写 三级查表（全大写文本靠最后一级兜底）
bool DictLookupCI(const std::string &key, std::string &zh) {
    if (DictLookupLocked(key, zh)) return true;
    auto it = g_dictLower.find(ToLowerAscii(Trim(key)));
    if (it == g_dictLower.end()) return false;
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

// 递归应用规则（{T:...} 里嵌套命中时用），depth 防止无限递归
bool ApplyRulesDepth(const std::string &key, std::string &zh, int depth);

// 用捕获组填充模板；返回 false 表示有 {t:...} 没查到，整条规则作废
bool ExpandRule(const CompiledRule &rule, const std::smatch &m, std::string &out, int depth = 0) {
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
            if (!DictLookupCI(word, hit)) {
                std::string sub;
                if (depth < 3 && ApplyRulesDepth(word, sub, depth + 1)) {
                    hit = sub;                      // 名字本身能被某条规则翻掉（如 "X 20rd Magazine"）
                } else {
                    if (!soft) return false;
                    hit = word;                     // {T:} 查不到就保留原文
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

bool ApplyRulesDepth(const std::string &key, std::string &zh, int depth) {
    for (const auto &rule : g_rules) {
        std::smatch m;
        if (!std::regex_match(key, m, rule.re)) continue;
        std::string out;
        if (!ExpandRule(rule, m, out, depth)) continue;
        zh = out;
        return true;
    }
    return false;
}

bool ApplyRules(const std::string &key, std::string &zh) { return ApplyRulesDepth(key, zh, 0); }

// 单段纯文本（不含富文本标签）：查表 → 规则
bool TranslatePlain(const std::string &s, std::string &zh) {
    if (s.empty()) return false;
    if (DictLookupCI(s, zh)) return true;
    return ApplyRules(s, zh);
}

// 富文本分段翻译：把 <...> 标签原样保留，只翻译标签之外的纯文本片段。
//   <color=#FFFFFF40>Free Play</color>  →  <color=#FFFFFF40>自由游玩</color>
//   <color=#C30000>Killed By:  </color> Yourself  →  <color=#C30000>击杀者：</color> Yourself
// 只要有一段翻出来就算命中（数字、日志串那种翻不出来的片段原样保留）。
bool TranslateSegments(const std::string &key, std::string &out) {
    if (key.find('<') == std::string::npos) return false;
    std::string res;
    bool any = false;
    size_t i = 0;
    while (i < key.size()) {
        if (key[i] == '<') {
            size_t close = key.find('>', i);
            if (close == std::string::npos) { res.append(key, i, std::string::npos); break; }
            res.append(key, i, close - i + 1);
            i = close + 1;
            continue;
        }
        size_t next = key.find('<', i);
        std::string seg = key.substr(i, next == std::string::npos ? std::string::npos : next - i);
        size_t b = seg.find_first_not_of(" \t\r\n");
        size_t e = seg.find_last_not_of(" \t\r\n");
        if (b == std::string::npos) {
            res += seg;
        } else {
            std::string lead = seg.substr(0, b);
            std::string core = seg.substr(b, e - b + 1);
            std::string trail = seg.substr(e + 1);
            std::string zh;
            if (TranslatePlain(core, zh) || TranslatePlain(TrimSemi(core), zh)) {
                res += lead + zh + trail;
                any = true;
            } else {
                res += seg;
            }
        }
        if (next == std::string::npos) break;
        i = next;
    }
    if (!any) return false;
    out = res;
    return true;
}

// 一行文本的完整处理：查表 → 规则 → 富文本分段
bool TranslateLine(const std::string &line, std::string &zh) {
    if (line.empty()) return false;
    if (TranslatePlain(line, zh)) return true;
    return TranslateSegments(line, zh);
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
        if (TranslateLine(line, line_zh)) { out += line_zh; any = true; }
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
    found = DictLookupCI(key, zh);
    if (!found) found = ApplyRules(key, zh);
    if (!found) found = LookupLines(key, zh);
    if (!found) found = TranslateSegments(key, zh);
    return found;
}

void TranslateHook(void *self, Il2CppString *value) {
    if (!g_origSetText) return;
    if (!value) { g_origSetText(self, value); return; }

    // 只在命中词表时新建字符串，避免无谓的分配
    std::string key = il2cpp::ToUtf8(value);
    if (key.size() < 2 || key.size() > 4096) { g_origSetText(self, value); return; }

    // 完全没有字母（纯数字 / 已经是中文）→ 原样放行；带中英混排的还要继续处理
    if (!HasAsciiLetter(key)) { g_origSetText(self, value); return; }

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
    if (!HasAsciiLetter(key)) { orig(self, value); return; }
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
    if (!HasAsciiLetter(key)) { g_origSetText2(self, value); return; }
    std::string zh;
    if (!TranslateCore(key, zh)) { LogMiss(key); g_origSetText2(self, value); return; }
    CountHit();
    Il2CppString *zhStr = il2cpp::NewString(zh);
    g_origSetText2(self, zhStr ? zhStr : value);
}

// ---- 兜底扫描：有些界面不走 set_text/SetText（死亡结算的 Time 行、拔芯片的滚动警报条） ----
// 在这些组件"渲染前"的回调里读一次当前文本，命中词表就重设一遍。组件自己 render 前必然被调用，
// 所以不管上游用哪种写法（char[]、StringBuilder、直接改 m_text）都能补上。
using GetTextFn = Il2CppString *(*)(void *self, void *method);
using PreRenderFn = void (*)(void *self, void *method);

GetTextFn g_getText = nullptr;
void *g_getTextMI = nullptr;
PreRenderFn g_origPreTmp = nullptr;
PreRenderFn g_origPrePro = nullptr;
PreRenderFn g_origPreUGUI = nullptr;
PreRenderFn g_origPreObjTmp = nullptr;   // TMP_Text.OnPreRenderObject（3D 文本）
PreRenderFn g_origPreObjPro = nullptr;   // TextMeshPro.OnPreRenderObject

void SweepTranslate(void *self) {
    if (!g_getText || !g_origSetText) return;
    Il2CppString *cur = g_getText(self, g_getTextMI);
    if (!cur) return;
    std::string key = il2cpp::ToUtf8(cur);
    if (key.size() < 2 || key.size() > 4096) return;
    if (!HasAsciiLetter(key)) return;          // 已经是中文 / 纯数字
    std::string zh;
    if (!TranslateCore(key, zh)) return;
    if (zh == key) return;                     // 没有实际变化就别重设，免得反复触发重建
    Il2CppString *zhStr = il2cpp::NewString(zh);
    if (!zhStr) return;
    CountHit();
    g_origSetText(self, zhStr);
}

void PreRenderHookCommon(void *self, void *method, PreRenderFn orig) {
    if (!orig) return;
    SweepTranslate(self);
    orig(self, method);
}

void PreTmpHook(void *s, void *m) { PreRenderHookCommon(s, m, g_origPreTmp); }
void PreProHook(void *s, void *m) { PreRenderHookCommon(s, m, g_origPrePro); }
void PreUGUIHook(void *s, void *m) { PreRenderHookCommon(s, m, g_origPreUGUI); }
void PreObjTmpHook(void *s, void *m) { PreRenderHookCommon(s, m, g_origPreObjTmp); }
void PreObjProHook(void *s, void *m) { PreRenderHookCommon(s, m, g_origPreObjPro); }

// SetCharArray(char[] sourceText, int start, int length) —— 不经过任何 string setter，
// 所以之前的钩子全都看不到它。VendOS 的列表行（RecyclR 物品名）和滚动警报条都走这条。
// 只处理“整块 char[]”（start==0 且 length==数组长度），避免打字机效果被逐字改写。
using SetCharArray3Fn = void (*)(void *self, void *chars, int32_t start, int32_t length);
using SetCharArray1Fn = void (*)(void *self, void *chars);

SetCharArray3Fn g_origCharArray3 = nullptr;
SetCharArray1Fn g_origCharArray1 = nullptr;

bool TryTranslateCharArray(void *self, void *chars, int32_t start, int32_t length) {
    if (!g_origSetText || !chars || start != 0 || length < 2 || length > 512) return false;
    const int32_t total = il2cpp::ArrayLength(chars);
    if (total != length) return false;
    const uint16_t *data = reinterpret_cast<const uint16_t *>(
        reinterpret_cast<const char *>(chars) + 32);      // Il2CppArray 头 32 字节（64 位）
    Il2CppString *asStr = il2cpp::NewStringUtf16(data, length);
    if (!asStr) return false;
    std::string key = il2cpp::ToUtf8(asStr);
    if (key.size() < 2 || key.size() > 4096) return false;
    if (!HasAsciiLetter(key)) return false;
    std::string zh;
    if (!TranslateCore(key, zh)) { LogMiss(key); return false; }
    if (zh == key) return false;
    Il2CppString *zhStr = il2cpp::NewString(zh);
    if (!zhStr) return false;
    CountHit();
    g_origSetText(self, zhStr);
    return true;
}

void CharArray3Hook(void *self, void *chars, int32_t start, int32_t length) {
    if (!g_origCharArray3) return;
    if (TryTranslateCharArray(self, chars, start, length)) return;
    g_origCharArray3(self, chars, start, length);
}

void CharArray1Hook(void *self, void *chars) {
    if (!g_origCharArray1) return;
    const int32_t total = chars ? il2cpp::ArrayLength(chars) : 0;
    if (TryTranslateCharArray(self, chars, 0, total)) return;
    g_origCharArray1(self, chars);
}

// SetCharArray / SetText(StringBuilder) 之类最终都会落到 SetTextInternal(string)
void SetTextInternalHook(void *self, Il2CppString *value) {
    if (!g_origSetTextInternal) return;
    if (!value) { g_origSetTextInternal(self, value); return; }
    std::string key = il2cpp::ToUtf8(value);
    if (key.size() < 2 || key.size() > 4096) { g_origSetTextInternal(self, value); return; }
    if (!HasAsciiLetter(key)) { g_origSetTextInternal(self, value); return; }
    std::string zh;
    if (!TranslateCore(key, zh)) { LogMiss(key); g_origSetTextInternal(self, value); return; }
    CountHit();
    Il2CppString *zhStr = il2cpp::NewString(zh);
    g_origSetTextInternal(self, zhStr ? zhStr : value);
}

bool InstallSweepHooks() {
    void *getText = il2cpp::FindMethod("TMPro", "TMP_Text", "get_text", 0);
    if (getText) {
        g_getTextMI = il2cpp::FindMethodInfo("TMPro", "TMP_Text", "get_text", 0);
        g_getText = reinterpret_cast<GetTextFn>(getText);
    }
    void *preTmp = il2cpp::FindMethod("TMPro", "TMP_Text", "OnPreRenderCanvas", 0);
    void *prePro = il2cpp::FindMethod("TMPro", "TextMeshPro", "OnPreRenderCanvas", 0);
    void *preUGUI = il2cpp::FindMethod("TMPro", "TextMeshProUGUI", "OnPreRenderCanvas", 0);
    if (preTmp) {
        g_origPreTmp = reinterpret_cast<PreRenderFn>(
            flamingo::InstallHook("TMP_Text.OnPreRenderCanvas", preTmp,
                                  reinterpret_cast<void *>(&PreTmpHook)));
    }
    if (prePro) {
        g_origPrePro = reinterpret_cast<PreRenderFn>(
            flamingo::InstallHook("TextMeshPro.OnPreRenderCanvas", prePro,
                                  reinterpret_cast<void *>(&PreProHook)));
    }
    if (preUGUI) {
        g_origPreUGUI = reinterpret_cast<PreRenderFn>(
            flamingo::InstallHook("TextMeshProUGUI.OnPreRenderCanvas", preUGUI,
                                  reinterpret_cast<void *>(&PreUGUIHook)));
    }
    void *preObjTmp = il2cpp::FindMethod("TMPro", "TMP_Text", "OnPreRenderObject", 0);
    void *preObjPro = il2cpp::FindMethod("TMPro", "TextMeshPro", "OnPreRenderObject", 0);
    if (preObjTmp) {
        g_origPreObjTmp = reinterpret_cast<PreRenderFn>(
            flamingo::InstallHook("TMP_Text.OnPreRenderObject", preObjTmp,
                                  reinterpret_cast<void *>(&PreObjTmpHook)));
    }
    if (preObjPro) {
        g_origPreObjPro = reinterpret_cast<PreRenderFn>(
            flamingo::InstallHook("TextMeshPro.OnPreRenderObject", preObjPro,
                                  reinterpret_cast<void *>(&PreObjProHook)));
    }
    zhlog::Info("兜底扫描：get_text=%s Canvas(TMP=%s 3D=%s UGUI=%s) Object(TMP=%s 3D=%s)",
                g_getText ? "ok" : "-", g_origPreTmp ? "ok" : "-",
                g_origPrePro ? "ok" : "-", g_origPreUGUI ? "ok" : "-",
                g_origPreObjTmp ? "ok" : "-", g_origPreObjPro ? "ok" : "-");
    return g_getText && (g_origPreTmp || g_origPrePro || g_origPreUGUI ||
                         g_origPreObjTmp || g_origPreObjPro);
}

bool InstallTextHooks() {
    void *setter = il2cpp::FindMethod("TMPro", "TMP_Text", "set_text", 1);
    void *setText = il2cpp::FindMethod("TMPro", "TMP_Text", "SetText", 1);
    void *uiText = il2cpp::FindMethod("UnityEngine.UI", "Text", "set_text", 1);
    // 死亡结算、警报条这类世界空间文字用的是旧版 TextMesh，不走 TMP 钩子
    void *meshText = il2cpp::FindMethod("UnityEngine", "TextMesh", "set_text", 1);
    void *setTextInternal = il2cpp::FindMethod("TMPro", "TMP_Text", "SetTextInternal", 1);
    void *charArray3 = il2cpp::FindMethod("TMPro", "TMP_Text", "SetCharArray", 3);
    void *charArray1 = il2cpp::FindMethod("TMPro", "TMP_Text", "SetCharArray", 1);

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
    if (setTextInternal) {
        g_origSetTextInternal = reinterpret_cast<SetTextFn>(
            flamingo::InstallHook("TMP_Text.SetTextInternal", setTextInternal,
                                  reinterpret_cast<void *>(&SetTextInternalHook)));
        any = any || g_origSetTextInternal != nullptr;
    }
    zhlog::Info("钩子：TMP set_text=%s SetText=%s SetTextInternal=%s UI.Text=%s TextMesh=%s",
                g_origSetText ? "ok" : "-", g_origSetText2 ? "ok" : "-",
                g_origSetTextInternal ? "ok" : "-",
                g_origUiText ? "ok" : "-", g_origMeshText ? "ok" : "-");
    if (charArray3) {
        g_origCharArray3 = reinterpret_cast<SetCharArray3Fn>(
            flamingo::InstallHook("TMP_Text.SetCharArray3", charArray3,
                                  reinterpret_cast<void *>(&CharArray3Hook)));
        any = any || g_origCharArray3 != nullptr;
    }
    if (charArray1) {
        g_origCharArray1 = reinterpret_cast<SetCharArray1Fn>(
            flamingo::InstallHook("TMP_Text.SetCharArray1", charArray1,
                                  reinterpret_cast<void *>(&CharArray1Hook)));
        any = any || g_origCharArray1 != nullptr;
    }
    zhlog::Info("char[] 钩子：SetCharArray(3)=%s (1)=%s",
                g_origCharArray3 ? "ok" : "-", g_origCharArray1 ? "ok" : "-");
    if (InstallSweepHooks()) any = true;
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
                g_dictLower.clear();
                for (const auto &kv : g_dict) {
                    std::string k = ToLowerAscii(Trim(kv.first));
                    if (!k.empty()) g_dictLower.emplace(k, kv.second);
                }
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