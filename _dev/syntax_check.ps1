$ErrorActionPreference = "Continue"
$root = "C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization"
Set-Location $root
$vc = "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat"
$cmd = "`"$vc`" >nul 2>&1 && cd /d `"$root`" && cl /nologo /std:c++20 /EHsc /utf-8 /Zs /I`"$root\_dev\stub_include`" /I`"$root\scotland2-zh\src`" /FI`"$root\_dev\stub_include\mkdir_compat.h`" `"$root\scotland2-zh\src\dict.cpp`" `"$root\scotland2-zh\src\il2cpp.cpp`" `"$root\scotland2-zh\src\log.cpp`" `"$root\scotland2-zh\src\flamingo.cpp`" `"$root\scotland2-zh\src\main.cpp`" 2>&1"
$out = cmd /c $cmd
$out
"EXITCODE=$LASTEXITCODE"
