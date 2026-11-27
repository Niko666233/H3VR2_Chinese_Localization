"""把 main.cpp 里硬编码的规则表换成「外部 JSON 驱动的规则引擎」。

保留：LogMiss/CountHit/DictLookupLocked/HasCJK/TranslateHook/InstallTextHooks 等。
删除：diag_* 三个表、LookupPattern、LookupLines 的旧实现。
新增：g_rules（编译后的正则 + 模板）、ApplyRules、LookupLines（拆分后逐段查表/规则）。
"""
import io
import re

P = "src/main.cpp"
s = io.open(P, encoding="utf-8").read()

start = s.index("static const char *diag_label_zh")
end = s.index("bool TranslateCore(const std::string &key, std::string &zh) {")

engine = r'''// ---------------------------------------------------------------- 规则引擎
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
        if (tpl[i] == '{' && tpl.compare(i, 3, "{t:") == 0) {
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
                if (!DictLookupLocked(lower, hit)) return false;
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

'''

s = s[:start] + engine + s[end:]

# TranslateCore 里把 LookupPattern 换成 ApplyRules
s = s.replace("if (!found) found = LookupPattern(key, zh);", "if (!found) found = ApplyRules(key, zh);")
s = s.replace("if (!found) found = LookupPattern(plain, zh);", "if (!found) found = ApplyRules(plain, zh);")

# 载入：把 embedded 词表换成 JSON（词表 + 规则）
old_load = '''        size_t n = 0;
        for (const char *path : kDictPaths) {
            n = dict::LoadJson(path, g_dict);
            zhlog::Info("词表 %s：%zu 条", path, n);
            if (n > 0) break;
        }
        if (n == 0) {
            n = dict::ParseJson(embedded::kDictJson, g_dict);
            zhlog::Info("使用内置词表：%zu 条", n);
        }'''
new_load = '''        size_t n = 0;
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
        if (n == 0) zhlog::Info("没找到外部词表文件（zh-cn.json），保持原文");'''
assert old_load in s
s = s.replace(old_load, new_load, 1)

# 顶部：去掉 embedded_dict.h，加 <regex>/<vector>
s = s.replace('#include "embedded_dict.h"\n', '')
if "#include <regex>" not in s:
    s = s.replace('#include "dict.h"', '#include <regex>\n#include <vector>\n\n#include "dict.h"', 1)

io.open(P, "w", encoding="utf-8").write(s)
print("main.cpp 已改为规则引擎；行数", len(s.splitlines()))