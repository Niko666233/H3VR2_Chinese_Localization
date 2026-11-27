@echo off
chcp 65001 >nul
rem 根目录启动器：玩家解压后直接双击这个（或同目录的 start.bat）
cd /d "%~dp0"
call "h3vr2zh\启动.bat"