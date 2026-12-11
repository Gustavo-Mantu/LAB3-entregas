"""
errors.py - Excepciones del modo LC-3 de Lab3C. Fase 2.

Se distinguen dos familias, igual que en el modo nativo:

  - Errores de USO (un argumento de tipo o rango incorrecto al llamar a la API):
    son TypeError / ValueError de Python. Indican un defecto del código que llama,
    no del programa LC-3, y nunca se convierten en un resultado de ejecución.
  - Errores de EJECUCIÓN: los provoca el PROGRAMA LC-3 que se está simulando.
    Derivan de LC3ExecutionError; el runner (fase 5) los convertirá en un
    resultado con estado ERROR.

  - Errores y advertencias del ENSAMBLADOR (fase 3): cada problema es un
    Diagnostic con archivo, línea, etapa y tipo; el ensamblador los acumula y,
    si hay al menos un error, lanza AssemblyError con todos juntos.

Los errores del enlazador se agregarán en su fase.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional

__all__ = [
    "AssemblyError",
    "DeviceAccessError",
    "Diagnostic",
    "DiagnosticKind",
    "IllegalOpcodeError",
    "LC3Error",
    "LC3ExecutionError",
    "Severity",
    "Stage",
]


class LC3Error(Exception):
    """Base de todos los errores propios del modo LC-3."""


class LC3ExecutionError(LC3Error):
    """Fallo causado por el programa LC-3 durante la ejecución.

    `address` es la dirección (de palabra) involucrada, o None si no aplica.
    """

    def __init__(self, message, address=None):
        self.message = message
        self.address = address
        super().__init__(message)


class IllegalOpcodeError(LC3ExecutionError):
    """La palabra tiene el opcode reservado 1101: no es una instrucción LC-3.

    `word` es la palabra decodificada; `address` lo completa la CPU (fase 5),
    porque el decodificador no sabe de dónde vino la palabra.
    """

    def __init__(self, word, address=None):
        self.word = word
        where = f" en x{address:04X}" if address is not None else ""
        super().__init__(f"opcode ilegal 1101 en la instrucción x{word:04X}{where}", address)


class DeviceAccessError(LC3ExecutionError):
    """Acceso a la región de registros de dispositivo con la política `error`.

    `access` es "lectura" o "escritura".
    """

    def __init__(self, address, access):
        self.access = access
        super().__init__(
            f"{access} en x{address:04X}: la región de dispositivos (xFE00-xFFFF) no está "
            f"habilitada (¿R6 o un puntero mal inicializado?)", address)


# ======================================================================
# Diagnósticos del ensamblador (fase 3)
# ======================================================================
class Severity(Enum):
    ERROR = "error"
    WARNING = "advertencia"


class Stage(Enum):
    """Etapa del ensamblador que detectó el problema."""
    READ = "lectura"
    LEXER = "léxico"
    PARSER = "sintaxis"
    SYMBOLS = "símbolos"
    ENCODER = "codificación"


class DiagnosticKind(Enum):
    """Tipo de problema, para agrupar y para que las pruebas no dependan del texto."""
    # errores
    ENCODING = "codificación del archivo"
    LITERAL = "literal inválido"
    STRING = "cadena mal formada"
    CHARACTER = "carácter inesperado"
    SYNTAX = "sintaxis"
    UNKNOWN_MNEMONIC = "instrucción desconocida"
    UNKNOWN_DIRECTIVE = "directiva desconocida"
    REGISTER = "registro inexistente"
    OPERAND_COUNT = "cantidad de operandos"
    OPERAND_TYPE = "tipo de operando"
    LABEL_NAME = "nombre de etiqueta inválido"
    DUPLICATE_LABEL = "etiqueta duplicada"
    UNDEFINED_LABEL = "etiqueta no declarada"
    IMMEDIATE_RANGE = "inmediato fuera de rango"
    OFFSET_RANGE = "desplazamiento fuera de rango"
    ORIG = "uso de .ORIG"
    END = "uso de .END"
    BLKW = "uso de .BLKW"
    FILL = "uso de .FILL"
    EXTERNAL = "referencia externa"
    LAYOUT = "mapa de memoria"
    # advertencias
    TEXT_AFTER_END = "texto después de .END"
    UNUSED_EXTERNAL = "externo declarado y no usado"


@dataclass(frozen=True)
class Diagnostic:
    """Un error o advertencia del ensamblador.

    filename  nombre del archivo fuente, o None si se ensambló un texto
    line      número de línea (desde 1), o None si el problema es global
    source    texto de la línea, sin el salto de línea
    """
    severity: Severity
    stage: Stage
    kind: DiagnosticKind
    message: str
    filename: Optional[str] = None
    line: Optional[int] = None
    source: Optional[str] = None

    @property
    def is_error(self):
        return self.severity is Severity.ERROR

    def __str__(self):
        where = self.filename or "<fuente>"
        if self.line is not None:
            where += f":{self.line}"
        return f"{where}: {self.severity.value}: {self.message}"


class AssemblyError(LC3Error):
    """El módulo no se pudo ensamblar. Lleva TODOS los diagnósticos acumulados.

    `diagnostics` incluye errores y advertencias, en orden de detección;
    `errors` y `warnings` los separan. Siempre hay al menos un error.
    """

    def __init__(self, diagnostics):
        self.diagnostics = tuple(diagnostics)
        self.errors = tuple(d for d in self.diagnostics if d.is_error)
        self.warnings = tuple(d for d in self.diagnostics if not d.is_error)
        if not self.errors:
            raise ValueError("AssemblyError necesita al menos un error")
        detail = "\n".join(f"  {d}" for d in self.errors)
        super().__init__(f"{len(self.errors)} error(es) de ensamblado:\n{detail}")
