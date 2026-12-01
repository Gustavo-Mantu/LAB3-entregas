@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || goto error_carpeta

if not exist "simulator.py" (
    echo Guarda este lanzador junto a simulator.py en la carpeta extraida.
    goto error
)
if not exist "build\complete\v2.bin" (
    echo Falta el benchmark build\complete\v2.bin. Extrae el ZIP completo.
    goto error
)

set "EMULADOR_PYTHON=py -3"
py -3 -c "import sys; raise SystemExit(sys.version_info < (3, 10))" >nul 2>&1
if errorlevel 1 (
    set "EMULADOR_PYTHON=python"
    python -c "import sys; raise SystemExit(sys.version_info < (3, 10))" >nul 2>&1
    if errorlevel 1 (
        echo Se requiere Python 3.10 o superior en Windows.
        goto error
    )
)

%EMULADOR_PYTHON% "simulator.py" "build\complete\v2.bin" --target lab3c-v2
set "RESULTADO=%ERRORLEVEL%"
echo.
pause
popd
exit /b %RESULTADO%

:error
popd
pause
exit /b 1

:error_carpeta
echo No se pudo abrir la carpeta del lanzador.
pause
exit /b 1
