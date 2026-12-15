@echo off
rem SPDX-License-Identifier: AGPL-3.0-only
rem 143MHz Meteor Scatter Studio - make an OFFLINE BUNDLE to give to someone else: this whole package plus the
rem Miniforge Python installer, the Python packages for Windows and the 3D library files, so the other computer
rem needs no internet. Needs the program installed (_1_INSTALL_...) and an internet connection now.
rem Usage: _0_MAKE_OFFLINE_BUNDLE.bat [bundle folder] [model output folder] [--torch]
setlocal
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
cd /d "%~dp0"
set "RT="
if exist "%~dp0ra_runtime.txt" set /p RT=<"%~dp0ra_runtime.txt"
if not defined RT set "RT=%LOCALAPPDATA%\EzRA_GUI\miniforge3"
if not exist "%RT%\python.exe" (
  echo Install the program first: _1_INSTALL_METEOR_STUDIO_RUN_AS_ADMINISTRATOR.bat
  pause
  exit /b 1
)
set "DST=%~1"
if not defined DST set "DST=%~dp0..\..\143MHz_Meteor_Scatter_Studio_offline_bundle"
set "MS_ROOT=%~dp0.."
"%RT%\python.exe" "%~dp0..\python\ms_bundle.py" "%DST%" %2 %3
pause
