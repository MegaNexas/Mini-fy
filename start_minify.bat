@echo off
setlocal EnableExtensions
cd /d "%~dp0"

rem ---------------------------------------------------------------------------------------------------------------------
rem  Mini-fy launcher
rem
rem    start_minify.bat            run silently (no console window)
rem    start_minify.bat debug      run with a visible console, for troubleshooting
rem    start_minify.bat shortcut   put a Mini-fy shortcut with the logo on the desktop
rem    start_minify.bat --date=2026-12-24T18:30:00    fake date for previewing the Christmas scenes. Every extra
rem                                                   argument is handed to mini_fy.py.
rem ---------------------------------------------------------------------------------------------------------------------

rem Python version that gets downloaded when none is found, and where it is installed. 3.12.10 is the last 3.12 release that
rem python.org ships a Windows installer for. The install goes into the user's own folder, so no admin rights are needed and
rem no other Python on the PC is touched. Only the 64-bit installer is used, PyQt6 has no 32-bit Windows build.
set "PYVER=3.12.10"
set "PYDIR=%LOCALAPPDATA%\Programs\Python\Python312"

rem Python is only needed to BUILD the private environment (.venv) on the first start-up. Once it exists everything below is
rem skipped, which keeps normal launches instant.
if exist ".venv\Scripts\pythonw.exe" goto check_packages

rem First start-up, step 1: look for Python 3.12. Either the "py" launcher knows it, or it sits in the folder this script
rem would install it to (a previous run of this very script). If PYEXE stays empty after a hit, the py launcher is used.
set "PYEXE="
py -3.12 --version >nul 2>&1
if not errorlevel 1 goto make_venv
if exist "%PYDIR%\python.exe" set "PYEXE=%PYDIR%\python.exe"
if defined PYEXE goto make_venv

rem First start-up, step 2: Python 3.12 is missing. Ask before downloading anything. "No" only prints where to get it by hand.
echo.
echo   Mini-fy needs Python 3.12 and it was not found on this PC.
echo.
echo   It can be downloaded from python.org now (about 26 MB) and installed just
echo   for your user account. No admin rights are needed and your other Python
echo   versions, if you have any, are left alone.
echo.
choice /c YN /n /m "  Download and install Python %PYVER% now? [Y/N] "
if errorlevel 2 goto manual_python

rem Download the installer into the temp folder. curl.exe ships with Windows 10 (1803+) and shows a progress bar. If it is
rem missing or fails, PowerShell is the fallback. Both use the same official python.org address.
echo.
echo   Downloading Python %PYVER%...
set "PYFILE=python-%PYVER%-amd64.exe"
set "PYURL=https://www.python.org/ftp/python/%PYVER%/%PYFILE%"
set "PYDL=%TEMP%\%PYFILE%"
if exist "%PYDL%" del "%PYDL%" >nul 2>&1
curl.exe -L --fail --progress-bar -o "%PYDL%" "%PYURL%"
if not errorlevel 1 goto install_python
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing -Uri '%PYURL%' -OutFile '%PYDL%'"
if errorlevel 1 goto download_failed

rem Install it. /passive shows a small progress window without asking anything, "start /wait" makes this script wait until
rem the installer is really done. The options keep the install small and tidy: per-user, no PATH change, no py launcher, no
rem docs, tests, Tcl/Tk or shortcuts. pip stays on, the environment needs it. If python.exe is not where it should be
rem afterwards, the install failed or was cancelled.
:install_python
if not exist "%PYDL%" goto download_failed
echo.
echo   Installing Python %PYVER%, a small progress window will appear...
start /wait "" "%PYDL%" /passive InstallAllUsers=0 PrependPath=0 Include_launcher=0 Include_test=0 Include_doc=0 Include_tcltk=0 Include_pip=1 Shortcuts=0 AssociateFiles=0 TargetDir="%PYDIR%"
del "%PYDL%" >nul 2>&1
if not exist "%PYDIR%\python.exe" goto install_failed
set "PYEXE=%PYDIR%\python.exe"
echo   Python %PYVER% is ready.

rem First start-up, step 3: build the private environment. It lives in .venv next to this script, so deleting the
rem project folder removes everything again.
:make_venv
echo.
echo   Setting up a Python 3.12 environment...
if defined PYEXE ("%PYEXE%" -m venv .venv) else (py -3.12 -m venv .venv)
if not exist ".venv\Scripts\pythonw.exe" goto venv_failed

rem Every start: make sure the packages are importable (fast check). If something is missing, for example after the first
rem start-up or after the requirements changed in an update, install them. A failed install stops here with a pause so the
rem error can be read.
:check_packages
".venv\Scripts\python.exe" -c "import PyQt6, winsdk, requests, pycaw" >nul 2>&1
if not errorlevel 1 goto launch
echo   Installing Mini-fy requirements...
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo   Install failed.
  pause
  exit /b 1
)

rem Launch. "debug" and "shortcut" are handled below. Everything else starts silently through pythonw.exe (no console window)
rem and passes every argument on to mini_fy.py.
:launch
if /i "%~1"=="debug" goto debug
if /i "%~1"=="shortcut" goto shortcut
start "" ".venv\Scripts\pythonw.exe" mini_fy.py %*
exit /b

rem Debug mode: normal python.exe so the console stays open and shows errors. The arguments after "debug" are passed on.
:debug
echo   Running Mini-fy with a visible console. Close this window to quit.
".venv\Scripts\python.exe" mini_fy.py %2 %3 %4
echo.
echo   Exit code: %errorlevel%
pause
exit /b

rem Desktop shortcut that starts the silent pythonw.exe with the Mini-fy logo as its icon.
:shortcut
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Mini-fy.lnk'); $s.TargetPath='%~dp0.venv\Scripts\pythonw.exe'; $s.Arguments='mini_fy.py'; $s.WorkingDirectory='%~dp0'; $s.IconLocation='%~dp0assets\mini-fy.ico'; $s.Save()"
echo   Desktop shortcut created.
pause
exit /b

rem The ways the first start-up can end without a working setup. Each one says what to do next and waits for a key.
:manual_python
echo.
echo   No problem. Install Python 3.12 yourself from
echo   https://www.python.org/downloads/release/python-3120/
echo   and run this file again.
echo.
pause
exit /b 1

:download_failed
echo.
echo   The download failed. Check your internet connection and run this file
echo   again, or install Python 3.12 yourself from
echo   https://www.python.org/downloads/release/python-3120/
echo.
pause
exit /b 1

:install_failed
echo.
echo   Python was not installed (the installer was closed or failed).
echo   Run this file again to retry, or install Python 3.12 yourself from
echo   https://www.python.org/downloads/release/python-3120/
echo.
pause
exit /b 1

:venv_failed
echo.
echo   Could not create the Python environment. Run "start_minify.bat debug"
echo   to see the error.
echo.
pause
exit /b 1
