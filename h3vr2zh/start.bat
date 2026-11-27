@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title H3VR2 简体中文补丁工具
set "PY="
where py >nul 2>nul
if errorlevel 1 goto trypython
py -3 -c "import sys" >nul 2>nul
if errorlevel 1 goto trypython
set "PY=py -3"
goto run
:trypython
where python >nul 2>nul
if errorlevel 1 goto nopython
python -c "import sys" >nul 2>nul
if errorlevel 1 goto nopython
set "PY=python"
goto run
:run
%PY% -m h3vr2zh.gui
if errorlevel 1 pause
goto end
:nopython
echo.
echo 没有找到 Python 3。
echo 请先安装 Python 3.8 或更高版本（安装时勾选 Add Python to PATH）：
echo   https://www.python.org/downloads/windows/
echo 装好后重新双击本文件即可。
pause
goto end
:end
endlocal