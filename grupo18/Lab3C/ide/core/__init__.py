"""
ide.core - Núcleo del IDE, en Python puro y SIN Qt.

Reutiliza las funciones públicas del ensamblador y del simulador; no los modifica ni
reimplementa su lógica. Sus resultados son equivalentes a los de la terminal:

    build.build_file(fuente)       ≡  python3 -m assembler fuente
    run.run_binary_file(binario)   ≡  python3 -m simulator binario

Módulos:
    files   lectura de archivos con las mismas reglas que las CLI
    build   ensamblado (archivo o texto), errores con su línea y tabla de símbolos
    run     ejecución completa y resumen

Ningún módulo de este paquete importa PySide6 (lo verifica tests/test_ide_structure.py).
"""

from ide.core.build import BuildResult, Diagnostic, assemble_text, build_file
from ide.core.files import FileAccessError, default_binary_path, read_input_text, read_source
from ide.core.run import (
    DEFAULT_MAX_STEPS,
    Execution,
    program_from_build,
    run_binary_file,
    run_build,
    run_loaded,
)

__all__ = [
    "BuildResult",
    "DEFAULT_MAX_STEPS",
    "Diagnostic",
    "Execution",
    "FileAccessError",
    "assemble_text",
    "build_file",
    "default_binary_path",
    "program_from_build",
    "read_input_text",
    "read_source",
    "run_binary_file",
    "run_build",
    "run_loaded",
]
