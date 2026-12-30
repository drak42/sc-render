@echo off
rem Usage: render.cmd MODEL.sc [options]    (render.cmd --help lists them)
rem Windows. On macOS and Linux use ./render. Set BLENDER to use a Blender from somewhere else.
setlocal DisableDelayedExpansion
set "APP=%BLENDER%"
if defined APP set "APP=%APP:"=%"
if defined APP goto run
rem The version this was tested with first, then the newest installed, then the PATH.
set "ROOT=%ProgramFiles%\Blender Foundation"
if exist "%ROOT%\Blender 4.5\blender.exe" set "APP=%ROOT%\Blender 4.5\blender.exe"
if defined APP goto run
for /f "delims=" %%F in ('dir /b /ad /on "%ROOT%\Blender*" 2^>nul') do if exist "%ROOT%\%%F\blender.exe" set "APP=%ROOT%\%%F\blender.exe"
if defined APP goto run
for %%F in (blender.exe) do set "APP=%%~$PATH:F"
if defined APP goto run
echo Blender was not found. Install it from https://www.blender.org/download/ or set BLENDER to the full path of blender.exe. 1>&2
exit /b 1

:run
if "%~1"=="" (
  "%APP%" -q -b --factory-startup --python-exit-code 1 -P "%~dp0sc_render.py" -- --help
) else (
  "%APP%" -q -b --factory-startup --python-exit-code 1 -P "%~dp0sc_render.py" -- %*
)
exit /b %ERRORLEVEL%
