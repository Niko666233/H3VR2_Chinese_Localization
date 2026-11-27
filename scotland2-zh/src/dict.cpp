#include "dict.h"

#include <cstdio>
#include <cstdint>
#include <vector>

namespace {

struct Parser {
    const std::string &s;
    size_t i = 0;
    explicit Parser(const std::string &text) : s(text) {}

    void SkipWs() {
        while (i < s.size() && (s[i] == ' ' || s[i] == '\t' || s[i] == '\r' || s[i] == '\n')) ++i;
    }

    bool Expect(char c) {
        SkipWs();
        if (i < s.size() && s[i] == c) { ++i; return true; }
        return false;
    }

    static void AppendUtf8(std::string &out, uint32_t cp) {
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

    bool ParseString(std::string &out) {
        SkipWs();
        if (i >= s.size() || s[i] != '"') return false;
        ++i;
        out.clear();
        while (i < s.size()) {
            char c = s[i++];
            if (c == '"') return true;
            if (c != '\\') { out.push_back(c); continue; }
            if (i >= s.size()) return false;
            char esc = s[i++];
            switch (esc) {
                case '"': out.push_back('"'); break;
                case '\\': out.push_back('\\'); break;
                case '/': out.push_back('/'); break;
                case 'b': out.push_back('\b'); break;
                case 'f': out.push_back('\f'); break;
                case 'n': out.push_back('\n'); break;
                case 'r': out.push_back('\r'); break;
                case 't': out.push_back('\t'); break;
                case 'u': {
                    if (i + 4 > s.size()) return false;
                    uint32_t cp = static_cast<uint32_t>(std::stoul(s.substr(i, 4), nullptr, 16));
                    i += 4;
                    if (cp >= 0xD800 && cp <= 0xDBFF && i + 6 <= s.size() && s[i] == '\\' && s[i + 1] == 'u') {
                        uint32_t lo = static_cast<uint32_t>(std::stoul(s.substr(i + 2, 4), nullptr, 16));
                        if (lo >= 0xDC00 && lo <= 0xDFFF) {
                            cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
                            i += 6;
                        }
                    }
                    AppendUtf8(out, cp);
                    break;
                }
                default: return false;
            }
        }
        return false;
    }
};

}  // namespace

namespace dict {

size_t ParseJson(const std::string &text, std::unordered_map<std::string, std::string> &out) {
    Parser p(text);
    if (!p.Expect('{')) return 0;
    size_t n = 0;
    p.SkipWs();
    if (p.Expect('}')) return 0;
    while (true) {
        std::string key, val;
        if (!p.ParseString(key)) break;
        if (!p.Expect(':')) break;
        if (!p.ParseString(val)) break;
        if (!key.empty()) {
            out[key] = val;
            ++n;
        }
        p.SkipWs();
        if (p.Expect(',')) continue;
        p.Expect('}');
        break;
    }
    return n;
}

size_t LoadJson(const char *path, std::unordered_map<std::string, std::string> &out) {
    FILE *f = fopen(path, "rb");
    if (!f) return 0;
    std::string text;
    char buf[8192];
    size_t got;
    while ((got = fread(buf, 1, sizeof(buf), f)) > 0) text.append(buf, got);
    fclose(f);
    return ParseJson(text, out);
}

// ---------------------------------------------------------------- 扩展格式

namespace {

bool ParseStringMap(Parser &p, std::unordered_map<std::string, std::string> &out, size_t &n) {
    if (!p.Expect('{')) return false;
    p.SkipWs();
    if (p.Expect('}')) return true;
    while (true) {
        std::string k, v;
        if (!p.ParseString(k)) return false;
        if (!p.Expect(':')) return false;
        if (!p.ParseString(v)) return false;
        if (!k.empty()) {
            out[k] = v;
            ++n;
        }
        p.SkipWs();
        if (p.Expect(',')) continue;
        return p.Expect('}');
    }
}

bool ParseRuleArray(Parser &p, std::vector<Rule> &rules) {
    if (!p.Expect('[')) return false;
    p.SkipWs();
    if (p.Expect(']')) return true;
    while (true) {
        if (!p.Expect('{')) return false;
        Rule r;
        p.SkipWs();
        if (!p.Expect('}')) {
            while (true) {
                std::string k, v;
                if (!p.ParseString(k)) return false;
                if (!p.Expect(':')) return false;
                if (!p.ParseString(v)) return false;
                if (k == "re") r.re = v;
                else if (k == "zh") r.zh = v;
                p.SkipWs();
                if (p.Expect(',')) continue;
                if (!p.Expect('}')) return false;
                break;
            }
        }
        if (!r.re.empty() && !r.zh.empty()) rules.push_back(r);
        p.SkipWs();
        if (p.Expect(',')) continue;
        return p.Expect(']');
    }
}

}  // namespace

size_t ParseBundle(const std::string &text, std::unordered_map<std::string, std::string> &out,
                   std::vector<Rule> &rules) {
    Parser p(text);
    if (!p.Expect('{')) return 0;
    size_t n = 0;
    p.SkipWs();
    if (p.Expect('}')) return 0;
    while (true) {
        std::string key;
        if (!p.ParseString(key)) break;
        if (!p.Expect(':')) break;
        if (key == "strings") {
            if (!ParseStringMap(p, out, n)) break;
        } else if (key == "patterns" || key == "rules") {
            if (!ParseRuleArray(p, rules)) break;
        } else {
            std::string val;
            if (!p.ParseString(val)) break;
            if (!key.empty()) {
                out[key] = val;
                ++n;
            }
        }
        p.SkipWs();
        if (p.Expect(',')) continue;
        p.Expect('}');
        break;
    }
    return n;
}

size_t LoadBundle(const char *path, std::unordered_map<std::string, std::string> &out,
                  std::vector<Rule> &rules) {
    FILE *f = fopen(path, "rb");
    if (!f) return 0;
    std::string text;
    char buf[8192];
    size_t got;
    while ((got = fread(buf, 1, sizeof(buf), f)) > 0) text.append(buf, got);
    fclose(f);
    size_t n = ParseBundle(text, out, rules);
    if (n == 0) {                 // 老格式兜底
        n = ParseJson(text, out);
    }
    return n;
}

}  // namespace dict