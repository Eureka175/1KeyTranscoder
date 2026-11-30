@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem ============================================================
rem  1KeyTranscoder watchfolder launcher (unattended drop folder)
rem
rem  Drop video files into watch_input\ ; the watcher waits until
rem  each file is stable, then encodes it with 1kt.py and moves the
rem  source to watch_processed\ (or watch_failed\ on failure).
rem
rem  ALL settings now live in one external JSON config:
rem      configs\watchfolder.json
rem  (input/output, encoder/preset, mode encode|remux, poll interval,
rem   settle seconds, processed/failed dirs, extra 1kt args, ...)
rem  See docs\watchfolder.md for the schema and defaults.
rem
rem  Relative paths inside the config are resolved against the config
rem  file's own directory (configs\), so '..' means the repo root.
rem
rem  Ctrl+C stops the loop; a running 1kt child is stopped with it and
rem  files that were not finished stay in INPUT for the next run.
rem
rem  You can pass watchfolder.py options through this launcher, e.g.
rem      start.bat --once
rem      start.bat --once --dry-run
rem ============================================================
set "CONFIG=configs\watchfolder.json"

if not exist "%CONFIG%" (
    echo.
    echo [ERROR] watchfolder config not found:
    echo         %~dp0%CONFIG%
    echo.
    echo Create it from documentation in docs\watchfolder.md
    echo Required fields: "input" and "output"; every other field has
    echo a default value.
    echo.
    pause
    exit /b 2
)

rem The sample config points at these two folders (siblings of the
rem config's parent = repo root). They are created if missing; the
rem processed/failed/staging/state/log paths are created on demand.
if not exist "watch_input"  mkdir "watch_input"
if not exist "watch_output" mkdir "watch_output"

echo ============================================================
echo   1KeyTranscoder watchfolder
echo   Config : %CONFIG%
echo   Input  : %~dp0watch_input
echo   Output : %~dp0watch_output
echo   Ctrl+C stops the loop.
echo ============================================================
echo.

python scripts\watchfolder.py --config "%CONFIG%" %*

set "RC=%ERRORLEVEL%"
echo.
echo watchfolder exited (rc=%RC%)
pause
exit /b %RC%
