@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
set PORT=8000

where py >nul 2>nul
if %errorlevel%==0 (
  set "PY=py -3"
) else (
  where python >nul 2>nul
  if %errorlevel%==0 (
    set "PY=python"
  ) else (
    echo No se encontro Python en el PATH.
    echo Instala Python 3 o ejecuta manualmente un servidor estatico en esta carpeta.
    pause
    exit /b 1
  )
)

echo.
echo ==============================================
echo  Peskito y Medio - servidor local
echo ==============================================
echo Carpeta: %CD%
echo Local:   http://localhost:%PORT%/
echo.
echo Desde el movil (misma red Wi-Fi):
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /R /C:"IPv4" /C:"Direcci.*IPv4"') do (
  set "IP=%%a"
  set "IP=!IP: =!"
  if not "!IP!"=="" if not "!IP!"=="127.0.0.1" echo   http://!IP!:%PORT%/
)
echo.
echo Si el movil no conecta, permite Python en el Firewall de Windows
echo para redes privadas cuando aparezca el aviso.
echo Pulsa Ctrl+C para detener el servidor.
echo.

%PY% -m http.server %PORT% --bind 0.0.0.0
if errorlevel 1 (
  echo.
  echo Fallo con --bind. Reintentando sin --bind...
  %PY% -m http.server %PORT%
)
pause
