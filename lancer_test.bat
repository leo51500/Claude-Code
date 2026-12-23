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
echo.
echo === TEST REEL France Student IA ===
echo Tout est note dans journal_test.txt
echo Laissez cette fenetre ouverte pendant le test. Fermez-la a la fin.
echo.
python "%~dp0connecteur.py" --observer --journal
echo.
echo Test termine. Vous pouvez fermer cette fenetre.
pause
