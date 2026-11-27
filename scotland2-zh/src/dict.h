// 词表 + 规则：两种格式都认
//   1) 扁平对象 {"英文原文": "中文", ...}                      ← 老格式
//   2) {"strings": {…}, "patterns": [{"re": "…", "zh": "…"}]}  ← 现在用的格式
#pragma once
#include <string>
#include <unordered_map>
#include <vector>

namespace dict {

struct Rule {
    std::string re;   // ECMAScript 正则
    std::string zh;   // 模板：$1..$9 捕获组，{t:$1} 查词表
};

// 读文件；返回词条数（0 表示没读到）
size_t LoadBundle(const char *path, std::unordered_map<std::string, std::string> &out,
                  std::vector<Rule> &rules);

// 解析一段 JSON 文本（便于单测）
size_t ParseBundle(const std::string &text, std::unordered_map<std::string, std::string> &out,
                   std::vector<Rule> &rules);

// 老接口：只取词条
size_t LoadJson(const char *path, std::unordered_map<std::string, std::string> &out);
size_t ParseJson(const std::string &text, std::unordered_map<std::string, std::string> &out);

}  // namespace dict