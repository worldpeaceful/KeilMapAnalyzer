@echo off
setlocal
cd /d "%~dp0"

echo [1/3] Installing/updating Nuitka...
python -m pip install -r requirements.txt nuitka
if errorlevel 1 goto failed

echo [2/3] Building Windows GUI executable with Nuitka...
python -m nuitka ^
  --standalone ^
  --onefile ^
  --windows-console-mode=disable ^
  --enable-plugin=pyside6 ^
  --assume-yes-for-downloads ^
  --output-dir=dist-nuitka ^
  --output-filename=KeilMapAnalyzer.exe ^
  keil_map_gui.py
if errorlevel 1 goto failed

echo [3/3] Done.
echo Output: %CD%\dist-nuitka\KeilMapAnalyzer.exe
goto end

:failed
echo Build failed.
exit /b 1

:end
pause
