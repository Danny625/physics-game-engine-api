@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto installed
where py >nul 2>nul
if errorlevel 1 (
    python -m venv .venv || exit /b 1
) else (
    py -3 -m venv .venv || exit /b 1
)
goto update
:installed
if /i not "%~1"=="update" goto play
:update
".venv\Scripts\python.exe" -m pip install -U -r player.txt || exit /b 1
:play
".venv\Scripts\python.exe" play.py
