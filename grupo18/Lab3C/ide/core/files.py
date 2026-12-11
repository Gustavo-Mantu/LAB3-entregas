"""
files.py - Archivos del IDE con las MISMAS reglas que las CLI.

Las CLI resuelven estos detalles en funciones privadas (`assembler/__main__.py` y
`simulator/__main__.py`). El IDE no importa funciones privadas: replica cada regla y
tests/test_ide_files.py y tests/test_ide_build.py comprueban que el resultado coincide
con el de la terminal.

  Regla                       Origen en la CLI                    Aquí
  Leer el fuente              _read_source (assembler)            read_source,
                                                                  read_source_file
  Binario por defecto         _default_output (assembler)         default_binary_path
  Salida = fuente             _same_file (assembler)              is_same_file
  Leer la entrada de GETC     _read_input (simulator)             read_input_text

Los mensajes de error son los mismos que muestra la terminal, sin el prefijo "error: ".
"""

import codecs
import os
from dataclasses import dataclass

__all__ = [
    "BINARY_EXTENSION",
    "FileAccessError",
    "SourceFile",
    "default_binary_path",
    "is_same_file",
    "read_input_text",
    "read_source",
    "read_source_file",
]

BINARY_EXTENSION = ".bin"


class FileAccessError(Exception):
    """No se pudo leer un archivo. `message` es el texto que mostraría la terminal."""

    def __init__(self, path, message):
        self.path = path
        self.message = message
        super().__init__(message)


def _describe_os_error(error):
    return error.strerror or str(error)


@dataclass(frozen=True)
class SourceFile:
    """Contenido de un archivo fuente, leído con las reglas de la CLI.

    text     texto decodificado (sin el BOM, con los saltos de línea originales)
    has_bom  True si el archivo empezaba con un BOM UTF-8
    raw      bytes exactos del archivo (para detectar cambios externos)
    """
    text: str
    has_bom: bool
    raw: bytes


def read_source_file(path):
    """Lee un fuente como la CLI y devuelve un SourceFile con el texto y sus detalles.

    Lanza FileAccessError si el archivo no se puede leer o no es UTF-8 válido.
    """
    try:
        with open(path, "rb") as source_file:
            raw = source_file.read()
        text = raw.decode("utf-8-sig")
        return SourceFile(text=text, has_bom=raw.startswith(codecs.BOM_UTF8), raw=raw)
    except UnicodeDecodeError as error:
        raise FileAccessError(
            path, f"el fuente {path!r} no es UTF-8 válido "
                  f"(byte {error.start}: {error.reason})") from error
    except OSError as error:
        raise FileAccessError(
            path, f"no se pudo leer el fuente {path!r}: "
                  f"{_describe_os_error(error)}") from error


def read_source(path):
    """Texto Assembly del archivo: UTF-8 estricto, tolera un BOM, no traduce saltos de línea.

    Lanza FileAccessError si el archivo no se puede leer o no es UTF-8 válido.
    """
    return read_source_file(path).text


def default_binary_path(source_path):
    """El fuente con la extensión reemplazada por .bin (o agregada si no tiene)."""
    return os.path.splitext(source_path)[0] + BINARY_EXTENSION


def _canonical(path):
    return os.path.normcase(os.path.realpath(path))


def is_same_file(source_path, output_path):
    """True si `output_path` es el mismo archivo que `source_path`.

    Compara las rutas resueltas (relativas, absolutas, enlaces simbólicos) y, si ambos
    existen, su identidad en disco (enlaces duros).
    """
    if _canonical(source_path) == _canonical(output_path):
        return True
    try:
        return os.path.samefile(source_path, output_path)
    except OSError:                          # alguno no existe: no pueden ser el mismo
        return False


def read_input_text(path):
    """Texto que leerá GETC desde un archivo: UTF-8 estricto, sin traducir saltos de línea.

    A diferencia del fuente, NO se quita un BOM (la CLI del simulador tampoco lo hace).
    Lanza FileAccessError si el archivo no se puede leer o no es UTF-8 válido.
    """
    try:
        with open(path, "rb") as input_file:
            raw = input_file.read()
        return raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise FileAccessError(
            path, f"la entrada {path!r} no es UTF-8 válido "
                  f"(byte {error.start}: {error.reason})") from error
    except OSError as error:
        raise FileAccessError(
            path, f"no se pudo leer la entrada {path!r}: "
                  f"{_describe_os_error(error)}") from error
