#pragma once
#define RTLD_LAZY 1
#define RTLD_NOLOAD 4
extern "C" void* dlopen(const char* f, int m);
extern "C" void* dlsym(void* h, const char* s);
#define RTLD_DEFAULT ((void*)0)
