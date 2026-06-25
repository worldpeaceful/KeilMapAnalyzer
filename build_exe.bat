@echo off
setlocal
cd /d "%~dp0"

echo [1/3] Installing/updating build dependencies...
python -m pip install -r requirements.txt
if errorlevel 1 goto failed

echo [2/3] Building Windows GUI executable...
python -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --windowed ^
  --onefile ^
  --name KeilMapAnalyzer ^
  keil_map_gui.py
if errorlevel 1 goto failed

echo [3/3] Done.
echo Output: %CD%\dist\KeilMapAnalyzer.exe
goto end

:failed
echo Build failed.
exit /b 1

:end
pause
