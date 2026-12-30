@echo off
setlocal
for /f "usebackq tokens=*" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSROOT=%%i"
if not defined VSROOT exit /b 1
call "%VSROOT%\VC\Auxiliary\Build\vcvars64.bat" || exit /b 1
cl /nologo /std:c17 /W4 /WX /O2 /MT /guard:cf native\engine.c /Fe:pointdrop\PointDropEngine.exe user32.lib gdi32.lib /link /DYNAMICBASE /NXCOMPAT
if errorlevel 1 exit /b 1
cl /nologo /std:c17 /W4 /WX /O2 /MT tests\test_frames.c /Fe:test_frames.exe user32.lib gdi32.lib psapi.lib || exit /b 1
test_frames.exe
exit /b %errorlevel%
