// 轻量日志：写文件 + android logcat
#pragma once
#include <cstdarg>

namespace zhlog {

void Init(const char *path);
void Info(const char *fmt, ...);
void Warn(const char *fmt, ...);

}  // namespace zhlog