"""
project.py - Raíz del proyecto y archivos protegidos.

Los siete programas de demostración y sus binarios forman parte de la entrega y no
deben modificarse desde el IDE: se abren en modo de solo lectura y se trabaja sobre
copias ("Guardar como"). Este módulo decide qué rutas están protegidas; la interfaz
solo consulta is_protected().

Las rutas se comparan ya resueltas (relativas, absolutas, enlaces simbólicos) y, si el
archivo existe, también por identidad en disco (enlaces duros).
"""

import os

__all__ = [
    "DEMO_PROGRAM_NAMES",
    "PROJECT_ROOT",
    "is_protected",
    "protected_paths",
]

# Raíz del proyecto: el directorio que contiene el paquete `ide`.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Los siete programas de demostración (sin extensión). Ver docs/PROGRAMAS.md.
DEMO_PROGRAM_NAMES = (
    "01_aritmetica_logica",
    "02_desplazamientos",
    "03_comparaciones_saltos",
    "04_memoria",
    "05_subrutinas",
    "06_booth",
    "insertion_sort",
)

_PROTECTED_EXTENSIONS = (".asm", ".bin")


def _canonical(path):
    return os.path.normcase(os.path.realpath(path))


def protected_paths(root=PROJECT_ROOT):
    """Rutas absolutas de los .asm y .bin de los programas de demostración."""
    return tuple(os.path.join(root, name + extension)
                 for name in DEMO_PROGRAM_NAMES
                 for extension in _PROTECTED_EXTENSIONS)


def is_protected(path, root=PROJECT_ROOT):
    """True si `path` es (o apunta a) un programa de demostración o su binario."""
    if path is None:
        return False
    target = _canonical(path)
    for protected in protected_paths(root):
        if target == _canonical(protected):
            return True
        try:
            if os.path.samefile(path, protected):
                return True
        except OSError:                      # alguno no existe
            continue
    return False
