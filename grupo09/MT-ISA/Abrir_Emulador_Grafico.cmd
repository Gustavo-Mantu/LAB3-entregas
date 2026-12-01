@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || goto error_carpeta

if not exist "demo_gui.py" (
    echo Guarda este lanzador junto a demo_gui.py en la carpeta extraida.
    goto error
)

set "EMULADOR_PYTHON=py -3"
py -3 -c "import sys, tkinter; raise SystemExit(sys.version_info < (3, 10))" >nul 2>&1
if errorlevel 1 (
    set "EMULADOR_PYTHON=python"
    python -c "import sys, tkinter; raise SystemExit(sys.version_info < (3, 10))" >nul 2>&1
    if errorlevel 1 (
        echo La interfaz requiere Python 3.10 o superior con Tcl/Tk.
        goto error
    )
)

%EMULADOR_PYTHON% "demo_gui.py" --target lab3c-v2
set "RESULTADO=%ERRORLEVEL%"
if not "%RESULTADO%"=="0" pause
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
