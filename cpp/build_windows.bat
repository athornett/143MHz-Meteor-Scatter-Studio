@echo off
rem SPDX-License-Identifier: AGPL-3.0-only
rem 143MHz Meteor Scatter Studio - build meteor_core.dll with Microsoft Visual C++ (Visual Studio 2022 or newer,
rem Build Tools are enough: "Desktop development with C++"). The DLL is copied next to this file and to ..\native.
setlocal
cd /d "%~dp0"
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VSDIR="
if exist "%VSWHERE%" for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
for %%V in ("%ProgramFiles%\Microsoft Visual Studio\18\Community" "%ProgramFiles%\Microsoft Visual Studio\2022\Community" "%ProgramFiles(x86)%\Microsoft Visual Studio\2022\BuildTools" "%ProgramFiles(x86)%\Microsoft Visual Studio\18\BuildTools") do if not defined VSDIR if exist "%%~V\VC\Auxiliary\Build\vcvars64.bat" set "VSDIR=%%~V"
if not defined VSDIR (echo Visual Studio with C++ tools not found - the program still runs, using numpy instead. & exit /b 1)
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
cl /nologo /O2 /fp:fast /EHsc /std:c++17 /LD meteor_core.cpp /Fe:meteor_core.dll /link /NOLOGO || exit /b 1
del meteor_core.obj meteor_core.exp >nul 2>&1
if not exist "..\native" mkdir "..\native"
copy /y meteor_core.dll "..\native\meteor_core.dll" >nul
echo Built meteor_core.dll
endlocal
