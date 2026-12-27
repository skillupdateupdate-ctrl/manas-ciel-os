@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "PAD_DIR=%~dp0"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; $path=Join-Path ([Environment]::GetFolderPath('Startup')) 'MANAS Voice Pad.lnk'; $s=(New-Object -ComObject WScript.Shell).CreateShortcut($path); $s.TargetPath=Join-Path $env:PAD_DIR 'START_VOICE_LAPTOP.bat'; $s.WorkingDirectory=$env:PAD_DIR; $s.Save()"
if errorlevel 1 goto failed
call "%~dp0START_VOICE_LAPTOP.bat"
exit /b
:failed
echo Startup shortcut could not be created. Check Windows permissions.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "Add-Type -AssemblyName PresentationFramework; [System.Windows.MessageBox]::Show('Windows could not create the shortcut. Check permissions.', 'MANAS Voice Pad')"
exit /b 1
