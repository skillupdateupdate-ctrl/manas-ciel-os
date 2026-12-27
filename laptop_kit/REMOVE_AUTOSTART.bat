@echo off
setlocal EnableExtensions DisableDelayedExpansion
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; $path=Join-Path ([Environment]::GetFolderPath('Startup')) 'MANAS Voice Pad.lnk'; if(Test-Path -LiteralPath $path){Remove-Item -LiteralPath $path}"
if errorlevel 1 "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "Add-Type -AssemblyName PresentationFramework; [System.Windows.MessageBox]::Show('Windows could not remove the shortcut. Check permissions.', 'MANAS Voice Pad')"
