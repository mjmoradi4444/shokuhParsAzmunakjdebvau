@echo off
chcp 65001 >nul
title Brake test - internet access for phones (ngrok)
cd /d "%~dp0"

rem ------------------------------------------------------------------
rem  Opens the brake-test app (port 8765) to the internet through ngrok,
rem  so experts' phones can enter data at the track with mobile data.
rem  The app itself must already be running (اجرای_سامانه_آزمون_ترمز.bat).
rem  Manager page and portal filling stay blocked from the internet.
rem ------------------------------------------------------------------

set "NG="
if exist "%~dp0ngrok.exe" set "NG=%~dp0ngrok.exe"
if not defined NG (
  where ngrok >nul 2>nul && set "NG=ngrok"
)
if not defined NG (
  echo.
  echo  ngrok was not found.
  echo  1. Download ngrok for Windows from https://ngrok.com/download
  echo  2. Put ngrok.exe next to this file.
  echo  3. Run once in this window:  ngrok config add-authtoken YOUR_TOKEN
  echo.
  pause
  exit /b 1
)

set "ADDR="
if exist "%~dp0ngrok_address.cfg" set /p ADDR=<"%~dp0ngrok_address.cfg"
if not defined ADDR (
  echo.
  echo  Enter your fixed ngrok address, e.g.  https://brake-spa.ngrok-free.app
  echo  (ngrok dashboard - Domains). It is saved for next time.
  set /p ADDR=Address:
)
if not defined ADDR (
  echo No address given.
  pause
  exit /b 1
)
> "%~dp0ngrok_address.cfg" echo %ADDR%

echo.
echo  Phones open:  %ADDR%/m
echo  Also put this address in Manager page - Phone access - Internet address.
echo  Keep this window open during the test. Close it to stop internet access.
echo.
"%NG%" http 8765 --url=%ADDR%
pause
