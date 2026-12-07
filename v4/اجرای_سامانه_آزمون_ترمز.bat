@echo off
chcp 65001 >nul
title Brake test automation - Shokouh Pars Azmoon
cd /d "%~dp0"

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo.
  echo  Python 3 was not found on this computer.
  echo  Install it from https://www.python.org  and tick "Add python.exe to PATH" and "py launcher".
  echo.
  pause
  exit /b 1
)

rem Core app needs only the Python standard library. openpyxl is only for the Excel export.
%PY% -c "import openpyxl" >nul 2>nul || (
  echo Installing openpyxl for Excel export ...
  %PY% -m pip install --user openpyxl
)

%PY% -m brake_app
pause
