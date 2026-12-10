@echo off
setlocal EnableExtensions
title FILM 304 - RENDER NODE PREFLIGHT GATE

set "TOOLS_DIR=%~dp0"
if "%TOOLS_DIR:~-1%"=="\" set "TOOLS_DIR=%TOOLS_DIR:~0,-1%"
if not "%MAYA_BIN%"=="" goto have_maya
set "MAYA_BIN=C:\Program Files\Autodesk\Maya2027\bin"
:have_maya
if not "%ARNOLD_BIN%"=="" goto have_arnold
set "ARNOLD_BIN=C:\Program Files\Autodesk\Arnold\Maya2027\bin"
:have_arnold

set "RENDER_EXE=%MAYA_BIN%\Render.exe"
set "OIIOTOOL=%ARNOLD_BIN%\oiiotool.exe"
set "SCENE=%TOOLS_DIR%\license_sanity.ma"
set "OUT_DIR=%TEMP%\film304_preflight"
set "LOG_FILE=%TOOLS_DIR%\..\logs\preflight_last.log"
set "ARNOLD_DEFAULT_DENOISER=0"

echo ============================================================
echo FILM 304 OVERNIGHT RENDER NODE PREFLIGHT
echo ============================================================

if not exist "%RENDER_EXE%" (
  echo [FAIL] Render.exe missing: %RENDER_EXE%
  exit /b 1
)
if not exist "%OIIOTOOL%" (
  echo [FAIL] oiiotool.exe missing: %OIIOTOOL%
  exit /b 1
)
if not exist "%SCENE%" (
  echo [FAIL] license_sanity.ma missing: %SCENE%
  exit /b 1
)

python "%TOOLS_DIR%\render_node_preflight.py" "%TOOLS_DIR%" "%OUT_DIR%" "%LOG_FILE%"
exit /b %ERRORLEVEL%
