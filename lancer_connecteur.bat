@echo off
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python n'est pas installe ou n'est pas dans le PATH.
  echo Installez Python depuis python.org en cochant "Add Python to PATH".
  pause
  exit /b 1
)
python -c "import uiautomation" >nul 2>nul
if errorlevel 1 (
  echo Installation du module d'accessibilite Windows ^(une seule fois^)...
  python -m pip install uiautomation
)
python "%~dp0connecteur.py"
echo.
echo Le connecteur est arrete. Vous pouvez fermer cette fenetre.
pause
