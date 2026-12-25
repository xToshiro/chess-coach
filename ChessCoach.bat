@echo off
chcp 65001 >nul
title Chess Coach
cd /d "%~dp0"
set PYTHONUTF8=1

call :procurar
if defined PY goto abrir

echo O Chess Coach precisa do Python 3.9 ou mais novo, e ele nao foi encontrado.
echo Chess Coach needs Python 3.9 or newer, and it was not found.
where winget >nul 2>&1 || goto semPython
choice /c SYN /m "Instalar o Python oficial agora / Install the official Python now"
if errorlevel 3 goto semPython
winget install --id Python.Python.3.13 --exact --source winget --scope user --accept-package-agreements --accept-source-agreements
call :procurar
if not defined PY goto semPython

:abrir
%PY% iniciar.py %*
if errorlevel 1 pause
exit /b

:semPython
echo Baixe o Python em https://www.python.org/downloads/ , marque
echo "Add python.exe to PATH" durante a instalacao e abra este arquivo de novo.
echo Download Python there, tick that box during setup and open this file again.
start "" https://www.python.org/downloads/
pause
exit /b 1

rem Define PY com o primeiro Python que roda, mesmo que esteja fora do PATH.
:procurar
set "PY="
call :testar py -3
call :testar python
call :testar python3
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do call :testar "%%~D\python.exe"
exit /b

:testar
if defined PY exit /b
%* -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>&1 && set PY=%*
exit /b
