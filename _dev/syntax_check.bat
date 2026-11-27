@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
cd /d "C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization"
cl /nologo /std:c++20 /EHsc /Zs /I_dev\stub_include /Iscotland2-zh\src /FI_dev\stub_include\mkdir_compat.h scotland2-zh\src\dict.cpp scotland2-zh\src\il2cpp.cpp scotland2-zh\src\log.cpp scotland2-zh\src\main.cpp
echo EXIT=%errorlevel%