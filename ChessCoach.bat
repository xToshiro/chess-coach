@echo off
chcp 65001 >nul
title Chess Coach
cd /d "%~dp0"
set PYTHONUTF8=1

set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>&1 && set "PY=python"
if not defined PY goto semPython

%PY% iniciar.py %*
if errorlevel 1 pause
exit /b

:semPython
echo O Chess Coach precisa do Python 3.9 ou mais novo.
echo Baixe em https://www.python.org/downloads/ , marque "Add python.exe to PATH"
echo durante a instalacao e abra este arquivo de novo.
start "" https://www.python.org/downloads/
pause
