@echo off
REM Builds "dist\Polyvox.exe" - one self-contained file, no Python
REM needed on the machine that runs it. Double-click this script, or run it
REM from a terminal.
setlocal

echo ==============================================
echo   Building Polyvox.exe
echo ==============================================
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python was not found on PATH.
    echo Install Python 3.9 or newer from https://python.org
    echo and tick "Add python.exe to PATH" during setup.
    echo.
    pause
    exit /b 1
)

echo [1/5] Installing build requirements...
python -m pip install --quiet --upgrade -r requirements.txt pyinstaller pillow
if errorlevel 1 goto failed

echo [2/5] Drawing the app icon...
python assets\make_icon.py
if errorlevel 1 goto failed

echo [3/5] Drawing the rounded widget tiles...
python assets\make_widgets.py
if errorlevel 1 goto failed

echo [4/5] Stamping the version resource...
python assets\make_version.py
if errorlevel 1 goto failed

echo [5/5] Packaging - this takes a couple of minutes...
python -m PyInstaller --noconfirm tts_gui.spec
if errorlevel 1 goto failed

echo.
echo ==============================================
echo   Done.
echo   %CD%\dist\Polyvox.exe
echo ==============================================
echo.
echo Share that single file. It runs on any 64-bit Windows 10/11 machine
echo with no Python and no install - it only needs an internet connection,
echo because the voices are generated online.
echo.
pause
exit /b 0

:failed
echo.
echo Build FAILED - see the messages above.
echo.
pause
exit /b 1
