@echo off
rem Root launcher. Keep this file pure ASCII: cmd parses .bat in the
rem OEM code page, so UTF-8 Chinese in here turns into garbage commands.
setlocal
cd /d "%~dp0"

if exist "h3vr2zh\start.bat" (
    call "h3vr2zh\start.bat"
    goto end
)

echo.
echo h3vr2zh\start.bat was not found. The archive may not be fully extracted.
echo Please extract the whole zip again and run this file.
echo.
pause

:end
endlocal
