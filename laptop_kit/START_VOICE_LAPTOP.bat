@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Explorer may run just this file from a temporary compressed-folder view.
set "MANAS_START=%~f0"
set "MANAS_DESKTOP=%USERPROFILE%\Desktop\ManasVoiceKit"
if /i "%~dp0"=="%MANAS_DESKTOP%\" goto installed
set "MANAS_PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
"%MANAS_PS%" -NoProfile -NonInteractive -Command "if ([IO.Path]::GetFullPath($env:MANAS_START).StartsWith([IO.Path]::GetTempPath(),[StringComparison]::OrdinalIgnoreCase)) {exit 12} else {exit 0}"
if errorlevel 13 goto failed
if errorlevel 12 goto extract
if errorlevel 1 goto failed
if not exist "%~dp0laptop_voice_bridge.py" goto extract
goto installed
:extract
echo Preparing the complete Windows kit on your desktop...
"%MANAS_PS%" -STA -NoProfile -Command ^
 "$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.IO.Compression.FileSystem; Add-Type -AssemblyName System.Windows.Forms;" ^
 "$out=$env:MANAS_DESKTOP; $source=Split-Path -Parent $env:MANAS_START; $names='START_VOICE_LAPTOP.bat','voice_pad.html','laptop_voice_bridge.py','windows_input.py','documents.py','desktop_agent_profiles.json','autonomous_daemon.py','README.md','INSTALL_AUTOSTART_OPTIONAL.bat','REMOVE_AUTOSTART.bat';" ^
 "$missing=@($names | Where-Object {!(Test-Path -LiteralPath (Join-Path $source $_) -PathType Leaf)}); $zip=$null;" ^
 "if ($missing.Count) {" ^
 "$downloads=(New-Object -ComObject Shell.Application).NameSpace('shell:Downloads').Self.Path;" ^
 "$paths=@(Get-ChildItem -LiteralPath $downloads -File -Filter '*.zip' | Where-Object {$source.IndexOf($_.Name,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and $_.Name -match '^(manas-)?laptop-kit( \([0-9]+\))?\.zip$'});" ^
 "if ($paths.Count -eq 1) {$archive=$paths[0].FullName} else {$picker=New-Object Windows.Forms.OpenFileDialog; $picker.Title='Select the downloaded MANAS laptop kit ZIP'; $picker.Filter='Windows kit (*.zip)|*.zip'; $picker.InitialDirectory=$downloads; if ($picker.ShowDialog() -ne 'OK') {exit 9}; $archive=$picker.FileName};" ^
 "$zip=[IO.Compression.ZipFile]::OpenRead($archive); foreach ($name in $names) {$item=$zip.GetEntry('laptop_kit/'+$name); if (!$item -or $item.Length -gt 512KB) {throw 'Invalid Windows kit'}};" ^
 "$stream=$zip.GetEntry('laptop_kit/START_VOICE_LAPTOP.bat').Open(); try {$same=(Get-FileHash -InputStream $stream).Hash -eq (Get-FileHash -LiteralPath $env:MANAS_START).Hash} finally {$stream.Dispose()}; if (!$same) {throw 'Choose the matching kit version'}};" ^
 "[IO.Directory]::CreateDirectory($out) | Out-Null; try {foreach ($name in $names) {$dest=Join-Path $out $name; if ($zip) {[IO.Compression.ZipFileExtensions]::ExtractToFile($zip.GetEntry('laptop_kit/'+$name),$dest,$true)} else {Copy-Item -LiteralPath (Join-Path $source $name) -Destination $dest -Force}}} finally {if ($zip) {$zip.Dispose()}}"
if errorlevel 10 goto failed
if errorlevel 9 exit /b 0
if errorlevel 1 goto failed
start "" "%MANAS_DESKTOP%\START_VOICE_LAPTOP.bat"
exit /b 0
:installed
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
