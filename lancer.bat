@echo off
rem Prepare l'environnement au premier lancement, puis ouvre l'application.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    py -3 -m venv .venv || goto :erreur
)
.venv\Scripts\python.exe -c "import PySide6, mpmath" 2>nul || (
    .venv\Scripts\python.exe -m pip install -r requirements.txt || goto :erreur
)
set PYTHONPATH=%~dp0src
start "" .venv\Scripts\pythonw.exe -m silent_execution %*
exit /b 0
:erreur
echo L'installation a echoue. Verifiez que Python 3.11 ou plus recent est installe.
pause
exit /b 1
