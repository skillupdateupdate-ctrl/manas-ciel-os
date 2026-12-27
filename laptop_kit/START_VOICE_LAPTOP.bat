@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || goto failed
set "PAD_PY=%~dp0.venv\Scripts\pythonw.exe"
if exist "%PAD_PY%" goto launch
echo Preparing your private voice pad. No third-party Python packages are required.
py -3 -E -s -c "import sys;sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 goto pylauncher
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" goto pyinstalled
python -E -s -c "import sys;sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 goto pypath
echo Python 3.10 or newer is needed. Opening the Windows package manager.
winget install --exact --id Python.Python.3.12 --source winget --scope user
if errorlevel 1 goto failed
:pyinstalled
"%LOCALAPPDATA%\Programs\Python\Python312\python.exe" -E -s -m venv --without-pip .venv
if errorlevel 1 goto failed
goto launch
:pylauncher
py -3 -E -s -m venv --without-pip .venv
if errorlevel 1 goto failed
goto launch
:pypath
python -E -s -m venv --without-pip .venv
if errorlevel 1 goto failed
:launch
start "" "%PAD_PY%" -E -s "%~dp0laptop_voice_bridge.py"
exit /b 0
:failed
echo Setup did not finish. Extract the entire ZIP into a writable folder.
echo Check Windows App Installer and your internet connection, then try again.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "Add-Type -AssemblyName PresentationFramework; [System.Windows.MessageBox]::Show('Extract the full ZIP into a writable folder. Check Windows App Installer and your internet connection, then try again.', 'MANAS Voice Pad')"
exit /b 1
