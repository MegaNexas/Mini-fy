@echo off
rem Mini-fy launcher.   start_minify.bat            -> run silently
rem                     start_minify.bat debug      -> run with a visible console (for troubleshooting)
rem                     start_minify.bat shortcut   -> put a Mini-fy shortcut with the logo on your desktop
rem                     start_minify.bat --date=2026-12-24T18:30:00   -> preview the Christmas Eve scene (any extra args go to mini_fy.py)
cd /d "%~dp0"

py -3.12 --version >nul 2>&1
if errorlevel 1 (
  echo Python 3.12 was not found.
  echo Install it from https://www.python.org/downloads/release/python-3120/ ^(or run: winget install Python.Python.3.12^)
  echo Then run this file again.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\pythonw.exe" (
  echo Setting up a Python 3.12 environment...
  py -3.12 -m venv .venv
)

".venv\Scripts\python.exe" -c "import PyQt6, winsdk, requests, pycaw" >nul 2>&1
if errorlevel 1 (
  echo Installing Mini-fy requirements...
  ".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 (
    echo Install failed.
    pause
    exit /b 1
  )
)

if /i "%~1"=="debug" goto debug
if /i "%~1"=="shortcut" goto shortcut
start "" ".venv\Scripts\pythonw.exe" mini_fy.py %*
exit /b

:debug
echo Running Mini-fy with a visible console. Close this window to quit.
".venv\Scripts\python.exe" mini_fy.py %2 %3 %4
echo.
echo Exit code: %errorlevel%
pause
exit /b

:shortcut
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Mini-fy.lnk'); $s.TargetPath='%~dp0.venv\Scripts\pythonw.exe'; $s.Arguments='mini_fy.py'; $s.WorkingDirectory='%~dp0'; $s.IconLocation='%~dp0assets\mini-fy.ico'; $s.Save()"
echo Desktop shortcut created.
pause
exit /b
