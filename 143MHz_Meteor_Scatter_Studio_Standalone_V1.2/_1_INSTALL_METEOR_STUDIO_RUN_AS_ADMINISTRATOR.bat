@echo off
rem SPDX-License-Identifier: AGPL-3.0-only
rem Part of the 143MHz Meteor Scatter Studio (engine from RadioScope / 1420MHz Galaxy Studio) - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt.
rem ======================================================================
rem  143MHz Meteor Scatter Studio - one-time installer (Windows 10/11, 64-bit)
rem  Installs a private Python (Miniforge, conda-forge) with everything the
rem  program needs, including PyTorch (CPU). GNU Radio is NOT
rem  OFFLINE: if the folder ..\offline (from an offline bundle) holds the Miniforge installer
rem  and wheels\, everything is installed from there, with no internet.
rem  needed and is not installed. Nothing is added to your PATH.
rem ======================================================================
setlocal EnableExtensions
rem RadioScope V6.2: Python UTF-8 mode, so names in any language can be saved in data files
set "PYTHONUTF8=1"
rem RadioScope V9.3: only 143MHz Meteor Scatter Studio's own Python packages are used, not ones installed for your user
rem account in %APPDATA%\Python (they could be other versions)
set "PYTHONNOUSERSITE=1"
title 143MHz Meteor Scatter Studio installer
cd /d "%~dp0"

set "RT=%LOCALAPPDATA%\EzRA_GUI\miniforge3"
echo "%RT%" | find " " >nul && set "RT=%SystemDrive%\EzRA_GUI_runtime\miniforge3"
rem Reuse the Python already installed for RA Suite (version 1.x), if present
if not exist "%RT%\python.exe" if exist "%LOCALAPPDATA%\RadioScope\miniforge3\python.exe" set "RT=%LOCALAPPDATA%\RadioScope\miniforge3"
if not exist "%RT%\python.exe" if exist "%LOCALAPPDATA%\RA_Suite\miniforge3\python.exe" set "RT=%LOCALAPPDATA%\RA_Suite\miniforge3"
if not exist "%RT%\python.exe" if exist "%SystemDrive%\RA_Suite_runtime\miniforge3\python.exe" set "RT=%SystemDrive%\RA_Suite_runtime\miniforge3"


echo.
echo  143MHz Meteor Scatter Studio Standalone installer
echo  -------------------------------
echo  I will now install the software for the Standalone version of 143MHz Meteor Scatter Studio:
echo  a private copy of Python (Miniforge3, from conda-forge), the Python packages
echo  143MHz Meteor Scatter Studio uses and PyTorch (CPU). GNU Radio is not needed.
echo.
echo  This is quite a lengthy process. The first time it is done on a computer it
echo  takes several minutes (usually 5-15) and needs an internet connection and about 3 GB of disk space. You only need to do it
echo  once. Please leave this window open until it says "Installation finished".
echo.
echo  Python runtime folder: %RT%

set "OFF=%~dp0..\offline"
if not exist "%OFF%\wheels" set "OFF=%~dp0offline"
if exist "%OFF%\wheels" echo  Offline bundle found: %OFF% - installing from it, no internet needed.
if exist "%RT%\python.exe" goto havepy
if exist "%OFF%\Miniforge3-Windows-x86_64.exe" (
  copy /y "%OFF%\Miniforge3-Windows-x86_64.exe" "%TEMP%\Miniforge3-Windows-x86_64.exe" >nul
  set "MF=%TEMP%\Miniforge3-Windows-x86_64.exe"
  goto mfready
)

rem RadioScope V5.5: a fixed Miniforge release (25.11.0, Python 3.12), so a newer Miniforge with an
rem untested Python is not picked up
set "MF=%TEMP%\Miniforge3-Windows-x86_64.exe"
:mfdownload
echo [1/4] Downloading Miniforge3 (about 90 MB) - this can take a minute or two...
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/conda-forge/miniforge/releases/download/25.11.0-0/Miniforge3-Windows-x86_64.exe' -OutFile '%MF%'"
if not exist "%MF%" curl.exe -L -o "%MF%" "https://github.com/conda-forge/miniforge/releases/download/25.11.0-0/Miniforge3-Windows-x86_64.exe"
if not exist "%MF%" goto dlfail

:mfready
rem 143MHz Meteor Scatter Studio V1.1 BETA (audit F21): the installer must be exactly the published Miniforge 25.11.0-0
set "MF_SHA=92df4871de8838c5651aa799aff9cdf2c770e1d0695e4654a5419640802b6b4c"
set "GOT="
for /f "usebackq delims=" %%H in (`powershell -NoProfile -Command "(Get-FileHash -Algorithm SHA256 -LiteralPath '%MF%').Hash.ToLower()"`) do set "GOT=%%H"
if /i not "%GOT%"=="%MF_SHA%" goto hashfail
echo       SHA-256 checked (%GOT:~0,16%...) - this is the published Miniforge3 25.11.0-0.
echo [2/4] Installing Miniforge3 into %RT% (a few minutes; the window may look idle) ...
start /wait "" "%MF%" /InstallationType=JustMe /RegisterPython=0 /AddToPath=0 /S /D=%RT%
if not exist "%RT%\python.exe" goto instfail
del "%MF%" >nul 2>&1

:havepy
call "%RT%\Scripts\activate.bat" "%RT%"
if errorlevel 1 goto instfail

if exist "%OFF%\wheels" goto offpkgs
echo [3/4] Installing Python packages (Qt, numpy, scipy, plotting).
echo       This is the longest step - several minutes, with long pauses between messages.
rem 143MHz Meteor Scatter Studio: Python kept below 3.14, as for the other Standalone programs; an existing 3.10-3.13 is left as it is
call conda install -y -c conda-forge "python>=3.10,<3.14" numpy scipy pyqt pyyaml matplotlib
if errorlevel 1 (
  echo.
  echo  Package installation reported an error. Trying the essential packages only...
  call conda install -y -c conda-forge "python>=3.10,<3.14" numpy scipy pyqt pyyaml matplotlib
  if errorlevel 1 goto pkgfail
)

echo [4/4] Installing PyTorch (CPU version, about 200 MB) for training the neural network...
python -m pip install --no-input torch --index-url https://download.pytorch.org/whl/cpu
if errorlevel 1 echo    (PyTorch could not be installed - a saved .msnn model works without it; training a new network needs it)
goto pkgsdone

:offpkgs
echo [3/4] Installing the Python packages from the offline bundle...
python -m pip install --no-input --no-index --find-links "%OFF%\wheels" numpy scipy PyQt5 pyyaml matplotlib
if errorlevel 1 goto pkgfail
echo [4/4] PyTorch from the offline bundle, if it is there (only needed for training)...
python -m pip install --no-input --no-index --find-links "%OFF%\wheels" torch >nul 2>&1 || echo    (PyTorch not in the bundle - a saved .msnn model works without it)
goto pkgsdone

:pkgsdone
> "%~dp0ra_runtime.txt" echo %RT%
rem V3.2 (audit F21): the exact packages and builds now installed, so this installation can be reproduced
call conda list --explicit --md5 > "%~dp0installed_packages_lock.txt" 2>nul
python -m pip freeze >> "%~dp0installed_packages_lock.txt" 2>nul

echo.
echo  Checking the installation...
python "%~dp0meteor_gui\meteor_studio.py" --selftest
rem RadioScope V5.4: the result of the check decides what is reported
if errorlevel 1 goto testfail
echo.
echo  ===============================================================
echo   Installation finished. Start 143MHz Meteor Scatter Studio with
echo   _2_RUN_METEOR_STUDIO.bat
echo   (you can make a desktop shortcut to it).
echo  ===============================================================
pause
exit /b 0

:hashfail
echo.
echo  The Miniforge3 installer is NOT the published file (its SHA-256 differs):
echo     expected %MF_SHA%
echo     found    %GOT%
echo  It may be damaged or replaced. It has not been run.
del "%MF%" >nul 2>&1
echo  Run this installer again; if this keeps happening, download Miniforge3-Windows-x86_64.exe
echo  (release 25.11.0-0) yourself from https://github.com/conda-forge/miniforge/releases
pause
exit /b 1

:dlfail
echo.
echo  Could not download Miniforge. Check the internet connection, or download
echo  Miniforge3-Windows-x86_64.exe yourself from
echo  https://github.com/conda-forge/miniforge/releases and save it as
echo  %MF%
echo  then run this installer again.
pause
exit /b 1

:instfail
echo.
echo  Miniforge did not install into %RT%.
echo  Delete that folder if it exists, then run
echo  _1_INSTALL_METEOR_STUDIO_RUN_AS_ADMINISTRATOR.bat again.
pause
exit /b 1

:testfail
echo.
echo  ===============================================================
echo   The installation check found a problem (see the lines marked
echo   MISSING or FAILED above). 143MHz Meteor Scatter Studio may not start, or some tabs
echo   may not work. Run _1_INSTALL_METEOR_STUDIO_RUN_AS_ADMINISTRATOR.bat again; if the problem
echo   stays, see "Troubleshooting" in the manual.
echo  ===============================================================
pause
exit /b 1

:pkgfail
echo.
echo  The Python packages could not be installed. See the messages above.
pause
exit /b 1
