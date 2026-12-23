@echo off
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python n'est pas installe ou n'est pas dans le PATH.
  pause
  exit /b 1
)
python "%~dp0outils\arreter.py"
timeout /t 2 >nul
