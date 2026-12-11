@echo off
setlocal
for %%I in ("%~dp0..") do set "PARENT=%%~fI"
if /i "%~dp0"=="X:\Farm_Staging\" goto mapped
if exist X:\ (
  echo X: is already in use on this machine. Free it with "subst X: /d" or disconnect that drive, then run this again.
  pause
  exit /b 1
)
if "%PARENT:~-1%"=="\" (subst X: %PARENT%) else (subst X: "%PARENT%")
:mapped
if not exist X:\Farm_Staging\converged\workspace.mel (
  echo X:\Farm_Staging\converged was not found. Keep this file inside the Farm_Staging folder.
  pause
  exit /b 1
)
set "MAYA_BIN="
for %%V in (2027 2026 2025) do if not defined MAYA_BIN if exist "C:\Program Files\Autodesk\Maya%%V\bin\Render.exe" if exist "C:\Program Files\Autodesk\Arnold\Maya%%V\bin\oiiotool.exe" (
  set "MAYA_BIN=C:\Program Files\Autodesk\Maya%%V\bin"
  set "ARNOLD_BIN=C:\Program Files\Autodesk\Arnold\Maya%%V\bin"
  set "MAYA_VER=%%V"
)
if not defined MAYA_BIN (
  echo No Maya 2025-2027 with Arnold found under C:\Program Files\Autodesk.
  pause
  exit /b 1
)
echo Project : X:\Farm_Staging\converged
echo Maya    : %MAYA_VER%
if not "%MAYA_VER%"=="2027" echo WARNING : shot files were saved from Maya 2027; test one frame before queueing a shot.
set "PRESET=%~3"
if not defined PRESET set "PRESET=team1080"
if /i "%~1"=="render" goto render
if /i "%~1"=="plan" goto plan
if /i "%~1"=="maya" goto maya
echo.
echo   F304_SCHOOL.bat render SHOT [PRESET]   render a shot on GPU into 23-channel EXRs
echo   F304_SCHOOL.bat plan   SHOT [PRESET]   show what would render, without rendering
echo   F304_SCHOOL.bat maya                   open Maya with this project
echo.
echo   SHOT   : a shot id, a comma list, or a pattern, e.g. R_Scene12_ENR or C_Scene35*
echo   PRESET : team1080 (default), backup720, emergency540
echo   Output : X:\Farm_Staging\converged\images_backup\PRESET\SHOT
echo   One render per GPU at a time. VFX shot order: X:\Farm_Staging\VFX_RENDER_PRIORITIES.md
echo.
pause
exit /b 0
:render
if "%~2"=="" (
  echo Give a shot id, e.g. F304_SCHOOL.bat render R_Scene12_ENR
  exit /b 1
)
"%MAYA_BIN%\mayapy.exe" X:\Farm_Staging\converged\pipeline\backup_fast_render.py --shots "%~2" --preset %PRESET% --execute
exit /b %errorlevel%
:plan
"%MAYA_BIN%\mayapy.exe" X:\Farm_Staging\converged\pipeline\backup_fast_render.py --shots "%~2" --preset %PRESET%
exit /b %errorlevel%
:maya
start "" "%MAYA_BIN%\maya.exe" -proj X:\Farm_Staging\converged
exit /b 0
