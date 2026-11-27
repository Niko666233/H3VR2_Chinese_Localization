#!/usr/bin/env bash
# 用 NDK 交叉编译 libh3vr2zh.so（arm64-v8a）
set -euo pipefail

ROOT="C:/Users/niko6/Desktop/Work/H3VR2_Chinese_Localization"
NDK="C:/Users/niko6/AppData/Local/Android/ndk/android-ndk-r27c"
CMAKE="C:/Program Files/Microsoft Visual Studio/18/Community/Common7/IDE/CommonExtensions/Microsoft/CMake/CMake/bin/cmake.exe"
NINJA="C:/Program Files/Microsoft Visual Studio/18/Community/Common7/IDE/CommonExtensions/Microsoft/CMake/Ninja/ninja.exe"

cd "$ROOT/scotland2-zh"
rm -rf build-cmake

"$CMAKE" -S . -B build-cmake -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a \
  -DANDROID_PLATFORM=android-29 \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_MAKE_PROGRAM="$NINJA"

"$CMAKE" --build build-cmake

ls -l "$ROOT/scotland2-zh/build/libh3vr2zh.so"
"$NDK/toolchains/llvm/prebuilt/windows-x86_64/bin/llvm-readelf" -h "$ROOT/scotland2-zh/build/libh3vr2zh.so" | grep -E "Machine|Class"
"$NDK/toolchains/llvm/prebuilt/windows-x86_64/bin/llvm-nm" -D --defined-only "$ROOT/scotland2-zh/build/libh3vr2zh.so" | grep -E "setup|load" || true