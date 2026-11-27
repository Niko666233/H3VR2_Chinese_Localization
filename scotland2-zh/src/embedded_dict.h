#pragma once
// 编译期嵌进 .so 的词表（tools/embed_dict.py 生成 embedded_dict.cpp）
namespace embedded {
extern const char *const kDictJson;
}