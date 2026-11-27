#include "log.h"

#include <android/log.h>
#include <cstdio>

namespace {
const char *g_path = nullptr;

void VWrite(const char *tag, const char *fmt, va_list ap) {
    __android_log_vprint(ANDROID_LOG_INFO, "h3vr2zh", fmt, ap);
    if (!g_path) return;
    FILE *f = fopen(g_path, "a");
    if (!f) return;
    fprintf(f, "[%s] ", tag);
    vfprintf(f, fmt, ap);
    fputc('\n', f);
    fclose(f);
}
}  // namespace

namespace zhlog {

void Init(const char *path) { g_path = path; }

void Info(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    VWrite("I", fmt, ap);
    va_end(ap);
}

void Warn(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    VWrite("W", fmt, ap);
    va_end(ap);
}

}  // namespace zhlog