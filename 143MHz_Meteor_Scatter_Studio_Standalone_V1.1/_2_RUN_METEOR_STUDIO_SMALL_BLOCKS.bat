@echo off
rem SPDX-License-Identifier: AGPL-3.0-only
rem Part of the 143MHz Meteor Scatter Studio (engine from RadioScope / 1420MHz Galaxy Studio) - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt.
rem Start 143MHz Meteor Scatter Studio Standalone - the small blocks version (V2.6): the same program, run from
rem Meteor_Scatter_Studio_V1.1_small_blocks.grc.
rem Optional: drag another .grc file onto this file to run that instead.
setlocal
rem RadioScope V6.2: Python UTF-8 mode, so names in any language can be saved in data files
set "PYTHONUTF8=1"
rem RadioScope V9.3: only 143MHz Meteor Scatter Studio's own Python packages are used, not ones installed for your user
rem account in %APPDATA%\Python (they could be other versions)
set "PYTHONNOUSERSITE=1"
cd /d "%~dp0"
set "RT="
if exist "%~dp0ra_runtime.txt" set /p RT=<"%~dp0ra_runtime.txt"
if not defined RT set "RT=%LOCALAPPDATA%\EzRA_GUI\miniforge3"
if not exist "%RT%\python.exe" if exist "%LOCALAPPDATA%\RadioScope\miniforge3\python.exe" set "RT=%LOCALAPPDATA%\RadioScope\miniforge3"
if not exist "%RT%\python.exe" if exist "%LOCALAPPDATA%\RA_Suite\miniforge3\python.exe" set "RT=%LOCALAPPDATA%\RA_Suite\miniforge3"
if not exist "%RT%\python.exe" if exist "%SystemDrive%\RA_Suite_runtime\miniforge3\python.exe" set "RT=%SystemDrive%\RA_Suite_runtime\miniforge3"
if not exist "%RT%\python.exe" (
  echo 143MHz Meteor Scatter Studio is not installed yet. Run _1_INSTALL_METEOR_STUDIO_RUN_AS_ADMINISTRATOR.bat first.
  pause
  exit /b 1
)
call "%RT%\Scripts\activate.bat" "%RT%"
start "143MHz Meteor Scatter Studio small blocks" "%RT%\pythonw.exe" "%~dp0meteor_gui\meteor_studio.py" --small-blocks %*
exit /b 0
