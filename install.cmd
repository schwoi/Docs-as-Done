@echo off
rem Windows entry point for install.py. Works from cmd.exe and PowerShell:
rem   install.cmd C:\src\my-repo [--ci github^|gitlab^|none] [--agent claude^|agents^|both^|none] [--screenshots] [--no-snippets] [--dry-run]
setlocal
where py >nul 2>nul
if not errorlevel 1 (
  py -3 "%~dp0install.py" %*
  exit /b
)
where python >nul 2>nul
if not errorlevel 1 (
  python "%~dp0install.py" %*
  exit /b
)
echo Python 3.11 or newer is needed: https://www.python.org/downloads/ or "winget install Python.Python.3.12" 1>&2
exit /b 2
