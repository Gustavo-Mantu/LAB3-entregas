"""
__main__.py - Punto de entrada del IDE.

    python3 -m ide [ARCHIVO.asm ...]   abre Lab3C Studio (requiere PySide6), con esos archivos
    python3 -m ide --check             informa el entorno sin abrir ninguna ventana

Este módulo NO importa PySide6 al cargarse: solo comprueba si está instalado. Así,
`--check` y el mensaje de "PySide6 no está instalado" funcionan en cualquier entorno, y
la suite de pruebas no depende de Qt.

CÓDIGOS DE SALIDA
-----------------
  0  la ventana se cerró normalmente, o --check terminó
  2  argumentos inválidos (argparse)
  3  PySide6 no está instalado: no se puede abrir la interfaz gráfica

TESTABILIDAD
------------
main() devuelve el código en lugar de terminar el proceso y acepta los flujos por
parámetro, igual que las CLI del ensamblador y del simulador.
"""

import argparse
import contextlib
import importlib.metadata
import importlib.util
import platform
import sys
from typing import Callable, Optional, Sequence, TextIO

__all__ = ["main", "qt_available"]

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_MISSING_QT = 3

QT_PACKAGE = "PySide6"

_INSTALL_HELP = """\
PySide6 no está instalado: no se puede abrir la interfaz gráfica.

Para instalarlo en un entorno virtual (desde la raíz del proyecto):
  python3 -m venv .venv
  source .venv/bin/activate
  pip install -r requirements-gui.txt

En Linux Mint / Ubuntu puede hacer falta, además:
  sudo apt install python3-venv libxcb-cursor0

El ensamblador y el simulador no necesitan PySide6:
  python3 -m assembler programa.asm
  python3 -m simulator programa.bin
"""


def qt_available() -> bool:
    """True si PySide6 se puede importar (sin importarlo)."""
    return importlib.util.find_spec(QT_PACKAGE) is not None


def _qt_version() -> Optional[str]:
    try:
        return importlib.metadata.version(QT_PACKAGE)
    except importlib.metadata.PackageNotFoundError:
        return None


def _check_report(has_qt: bool) -> str:
    """Resumen del entorno: Python, núcleo del IDE y PySide6."""
    import ide.core  # noqa: F401  (comprueba que el núcleo se importa sin Qt)

    if has_qt:
        version = _qt_version()
        qt_line = f"instalado ({version})" if version else "instalado (versión desconocida)"
    else:
        qt_line = "no instalado (la interfaz gráfica no está disponible)"
    return "\n".join([
        "--- Entorno del IDE ---",
        f"Python:            {platform.python_version()}",
        "Núcleo (ide.core): disponible",
        f"PySide6:           {qt_line}",
    ]) + "\n"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m ide",
        description="Lab3C Studio: IDE para la ISA de Lab 3c (editor, ensamblador y "
                    "simulador).",
        allow_abbrev=False,
    )
    parser.add_argument(
        "archivos", nargs="*", metavar="ARCHIVO",
        help="archivos .asm para abrir al iniciar")
    parser.add_argument(
        "--check", action="store_true",
        help="informa la versión de Python y si PySide6 está instalado, sin abrir la "
             "interfaz gráfica")
    return parser


def main(argv: Optional[Sequence[str]] = None, *, stdout: Optional[TextIO] = None,
         stderr: Optional[TextIO] = None,
         has_qt: Callable[[], bool] = qt_available) -> int:
    """Ejecuta el punto de entrada y devuelve el código de salida.

    has_qt  función que indica si PySide6 está disponible (reemplazable en las pruebas)
    """
    stdout = sys.stdout if stdout is None else stdout
    stderr = sys.stderr if stderr is None else stderr

    try:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            args = _build_parser().parse_args(argv)
    except SystemExit as request:            # --help (0) o error de uso (2)
        return request.code if isinstance(request.code, int) else EXIT_OK

    qt = has_qt()
    if args.check:
        stdout.write(_check_report(qt))
        stdout.flush()
        return EXIT_OK

    if not qt:
        stderr.write(_INSTALL_HELP)
        stderr.flush()
        return EXIT_MISSING_QT

    from ide.ui.app import run_app           # solo aquí se importa PySide6
    return run_app(sys.argv[:1], files=args.archivos)


if __name__ == "__main__":
    raise SystemExit(main())
