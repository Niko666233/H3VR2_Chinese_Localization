@echo off
chcp 65001 >nul
setlocal

set "ADB=.\adb\adb.exe"
set "APK=Hot Dogs, Horseshoes Hand Grenades 2_zh-CN.apk"
set "HDOG_DIR=com.rustltd.h3vr2_zh-CN"
set "PKG=com.rustltd.h3vr2"

if exist "%~dp0%APK%" goto :cd_self
pushd "%~dp0.."
goto :cd_done
:cd_self
pushd "%~dp0"
:cd_done

echo ============================================================
echo   H3VR2 (Hot Dogs, Horseshoes ^& Hand Grenades 2) 简体中文安装脚本
echo ============================================================
echo.

if not exist "%ADB%" goto :err_no_adb
if not exist "%APK%" goto :err_no_apk
if not exist "%HDOG_DIR%\footlong.base.hdog" goto :err_no_hdog
if not exist "%HDOG_DIR%\footlong.preorder_meta.hdog" goto :err_no_pre

echo [1/4] 正在检测 Meta Quest 设备连接状态...
"%ADB%" devices
"%ADB%" get-state >nul 2>&1
if errorlevel 1 goto :err_no_device

echo.
echo [2/4] 正在安装简体中文版 APK (%APK%)...
"%ADB%" install -r "%APK%"
if not errorlevel 1 goto :push_obb

echo.
echo [提示] 检测到签名不一致，正在卸载旧版 APK 后重新安装...
"%ADB%" uninstall %PKG%
"%ADB%" install "%APK%"
if errorlevel 1 goto :err_apk

:push_obb
echo.
echo [3/4] 正在推送汉化版资源包到 /sdcard/Android/obb/%PKG%/ (约 2.59 GB，请耐心等待)...
"%ADB%" shell mkdir -p /sdcard/Android/obb/%PKG%
"%ADB%" push "%HDOG_DIR%\footlong.base.hdog" /sdcard/Android/obb/%PKG%/footlong.base.hdog
if errorlevel 1 goto :err_push_base

"%ADB%" push "%HDOG_DIR%\footlong.preorder_meta.hdog" /sdcard/Android/obb/%PKG%/footlong.preorder_meta.hdog
if errorlevel 1 goto :err_push_pre

echo.
echo [4/4] 安装与汉化资源部署全部完成！现在可以在 Quest 未知来源中启动 H3VR2 体验简体中文版。
goto :end

:err_no_adb
echo [错误] 未找到 ADB 工具: %ADB%
goto :fail

:err_no_apk
echo [错误] 未找到汉化版 APK: %APK%
goto :fail

:err_no_hdog
echo [错误] 未找到汉化版资源包: %HDOG_DIR%\footlong.base.hdog
goto :fail

:err_no_pre
echo [错误] 未找到汉化版资源包: %HDOG_DIR%\footlong.preorder_meta.hdog
goto :fail

:err_no_device
echo.
echo [错误] 未检测到已授权连接的 Quest 头显！请确认已开启开发者模式并在头显内允许 USB 调试。
goto :fail

:err_apk
echo.
echo [错误] APK 安装失败！请检查头显剩余存储空间或 USB 连接状态。
goto :fail

:err_push_base
echo.
echo [错误] footlong.base.hdog 推送失败！请检查头显存储空间(需预留约 3GB)及数据线连接。
goto :fail

:err_push_pre
echo.
echo [错误] footlong.preorder_meta.hdog 推送失败！
goto :fail

:fail
popd
pause
exit /b 1

:end
popd
pause
exit /b 0
