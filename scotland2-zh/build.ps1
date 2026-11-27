param(
    [string]$Ndk = $env:ANDROID_NDK_HOME,
    [string]$Api = "29",
    [switch]$Clean
)
$ErrorActionPreference = "Stop"

if (-not $Ndk) {
    Write-Error "找不到 NDK：请传 -Ndk 或设置 ANDROID_NDK_HOME"
}
$toolchain = Join-Path $Ndk "build/cmake/android.toolchain.cmake"
if (-not (Test-Path $toolchain)) {
    Write-Error "NDK 里没有 android.toolchain.cmake：$toolchain"
}

if ($Clean -and (Test-Path build-cmake)) { Remove-Item -Recurse -Force build-cmake }

cmake -S . -B build-cmake `
    -G Ninja `
    -DCMAKE_TOOLCHAIN_FILE="$toolchain" `
    -DANDROID_ABI=arm64-v8a `
    -DANDROID_PLATFORM="android-$Api" `
    -DCMAKE_BUILD_TYPE=Release
if ($LASTEXITCODE -ne 0) { Write-Error "cmake configure 失败" }

cmake --build build-cmake
if ($LASTEXITCODE -ne 0) { Write-Error "编译失败" }

$so = Join-Path (Get-Location) "build/libh3vr2zh.so"
if (-not (Test-Path $so)) { Write-Error "没生成 libh3vr2zh.so" }
Write-Host ("✓ " + $so + "  " + (Get-Item $so).Length + " 字节")
Write-Host "推送到设备：adb push build/libh3vr2zh.so /sdcard/ModData/com.rustltd.h3vr2/Mods/"