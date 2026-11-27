cmake_minimum_required(VERSION 3.22)
project(h3vr2zh CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# 交叉编译到 Quest（arm64-v8a），由 build.ps1 / build.sh 传 -DANDROID_NDK=...
if(NOT ANDROID)
    message(FATAL_ERROR "请用 Android NDK 工具链编译：-DCMAKE_TOOLCHAIN_FILE=$ANDROID_NDK/build/cmake/android.toolchain.cmake")
endif()

# ---- 第三方：flamingo（内联 hook）+ fmt（头文件）+ capstone（ARM64 反汇编）
set(EXTERN_DIR "${CMAKE_SOURCE_DIR}/../third_party/extern" CACHE PATH "fmt/capstone 所在的 extern 目录")
set(FLAMINGO_DIR "${CMAKE_SOURCE_DIR}/third_party/flamingo")
if(NOT EXISTS "${EXTERN_DIR}/libs/libcapstone.a")
    message(FATAL_ERROR "缺少 ${EXTERN_DIR}/libs/libcapstone.a（先按 README 编 capstone）")
endif()

add_library(h3vr2zh SHARED
    src/main.cpp
    src/il2cpp.cpp
    src/dict.cpp
    src/log.cpp
    src/flamingo.cpp
    ${FLAMINGO_DIR}/src/capi.cpp
    ${FLAMINGO_DIR}/src/fixups.cpp
    ${FLAMINGO_DIR}/src/installer.cpp
    ${FLAMINGO_DIR}/src/page-allocator.cpp
)

target_include_directories(h3vr2zh PRIVATE
    ${FLAMINGO_DIR}/shared
    ${EXTERN_DIR}/includes
    ${EXTERN_DIR}/includes/fmt
    ${EXTERN_DIR}/includes/capstone
)

target_compile_options(h3vr2zh PRIVATE
    -fvisibility=hidden
    -fvisibility-inlines-hidden
    -fno-rtti
    -O2
    -Wall
    -Wno-unused-parameter
)

target_compile_definitions(h3vr2zh PRIVATE
    FMT_HEADER_ONLY
    FLAMINGO_HEADER_ONLY
    FLAMINGO_NO_REGISTRATION_CHECKS
)

target_link_libraries(h3vr2zh PRIVATE
    "${EXTERN_DIR}/libs/libcapstone.a"
    log dl android m
)

set_target_properties(h3vr2zh PROPERTIES
    PREFIX "lib"
    OUTPUT_NAME "h3vr2zh"
    LIBRARY_OUTPUT_DIRECTORY "${CMAKE_SOURCE_DIR}/build"
)

# ---- libmain.so 代理：替代原版 libmain（原版改名 libmain_orig.so），
#      负责等 il2cpp 起来后 dlopen 我们的 mod。不需要 Scotland2 本体。
add_library(h3vr2zh_proxy SHARED proxy/proxy.cpp)
target_compile_options(h3vr2zh_proxy PRIVATE
    -fvisibility=hidden
    -fno-exceptions -fno-rtti -fno-threadsafe-statics
    -O2 -Wall
)
# 关键：不要静态链 libc++（会把 __cxa_* 导出到全局，顶掉 il2cpp 的 libc++_shared）
target_link_options(h3vr2zh_proxy PRIVATE -nostdlib++ -Wl,--exclude-libs,ALL)
target_link_libraries(h3vr2zh_proxy PRIVATE log dl android)
set_target_properties(h3vr2zh_proxy PROPERTIES
    PREFIX "lib"
    OUTPUT_NAME "main"
    LIBRARY_OUTPUT_DIRECTORY "${CMAKE_SOURCE_DIR}/build/proxy"
)

# flamingo 由 scotland2 在运行时加载；若你的构建需要显式链接，把下面的路径改成
# scotland2 仓库里编译出来的 libflamingo.so 或 -lflamingo。
# target_link_libraries(h3vr2zh PRIVATE ${FLAMINGO_LIB})