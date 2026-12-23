@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul
if errorlevel 1 (
  echo Python n'est pas installe ou n'est pas dans le PATH.
  echo Installez Python depuis python.org en cochant "Add Python to PATH".
  pause
  exit /b 1
)
python -c "import uiautomation" >nul 2>nul
if errorlevel 1 python -m pip install uiautomation
start "" pythonw "%~dp0lanceur.pyw"
