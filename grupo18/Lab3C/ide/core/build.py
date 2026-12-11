"""
build.py - Ensamblado para el IDE, equivalente a `python3 -m assembler`.

QUÉ AGREGA SOBRE assemble()
---------------------------
`assembler.assemble()` devuelve solo el código máquina (`EncodedProgram`). El IDE además
necesita la tabla de símbolos (etiquetas y correspondencia línea -> dirección) para la
depuración, así que llama a las tres etapas públicas que assemble() encadena:

    parse_program -> build_symbol_table -> encode_program

assemble() no hace nada más que eso (ver assembler/assembler.py), y
tests/test_ide_build.py comprueba que el resultado es idéntico al de assemble() para
todos los programas de demostración.

EQUIVALENCIA CON LA TERMINAL
----------------------------
build_file() sigue el mismo orden que la CLI del ensamblador:

    1. la salida no puede ser el propio fuente      (código 2)
    2. leer el fuente: UTF-8 estricto, tolera BOM   (código 3)
    3. ensamblar                                    (código 4)
    4. escribir el binario con write_binary()       (código 5)

BuildResult.exit_code es el código que habría devuelto la terminal y
BuildResult.report() es el texto que habría escrito en stderr. Si el ensamblado falla
no se escribe nada y un binario anterior queda intacto, igual que en la terminal.

Este módulo no importa Qt.
"""

from dataclasses import dataclass
from typing import Mapping, Optional, Tuple

from assembler.encoder import EncodeErrors, EncodedProgram, encode_program
from assembler.parser import ParseErrors, parse_program
from assembler.symbols import SymbolErrors, SymbolTable, build_symbol_table
from assembler.writer import write_binary
from ide.core.files import FileAccessError, default_binary_path, is_same_file, read_source

__all__ = [
    "BuildResult",
    "Diagnostic",
    "PHASE_ENCODING",
    "PHASE_LAYOUT",
    "PHASE_OUTPUT",
    "PHASE_READ",
    "PHASE_SYNTAX",
    "PHASE_WRITE",
    "assemble_text",
    "build_file",
]

# Fases del ensamblador (mismos nombres que usa la CLI en sus mensajes).
PHASE_SYNTAX = "sintaxis"
PHASE_LAYOUT = "mapa de memoria"
PHASE_ENCODING = "codificación"
# Fases propias de trabajar con archivos.
PHASE_OUTPUT = "salida"            # la salida coincide con el fuente
PHASE_READ = "lectura"
PHASE_WRITE = "escritura"

_ASSEMBLY_PHASES = (PHASE_SYNTAX, PHASE_LAYOUT, PHASE_ENCODING)

_PHASE_BY_ERROR = {
    ParseErrors: PHASE_SYNTAX,
    SymbolErrors: PHASE_LAYOUT,
    EncodeErrors: PHASE_ENCODING,
}

# Códigos de salida de `python3 -m assembler` (ver assembler/__main__.py).
EXIT_OK = 0
EXIT_USAGE = 2
EXIT_READ = 3
EXIT_ASSEMBLY = 4
EXIT_WRITE = 5

_EXIT_BY_PHASE = {
    PHASE_OUTPUT: EXIT_USAGE,
    PHASE_READ: EXIT_READ,
    PHASE_SYNTAX: EXIT_ASSEMBLY,
    PHASE_LAYOUT: EXIT_ASSEMBLY,
    PHASE_ENCODING: EXIT_ASSEMBLY,
    PHASE_WRITE: EXIT_WRITE,
}

DEFAULT_SOURCE_NAME = "<editor>"


@dataclass(frozen=True)
class Diagnostic:
    """Un error para mostrar en el panel de problemas.

    phase    una de las constantes PHASE_*
    message  texto del error, sin prefijos
    line     línea del fuente (base 1) o None si el error es global
    source   texto de esa línea tal como está en el fuente, o None
    """
    phase: str
    message: str
    line: Optional[int] = None
    source: Optional[str] = None


@dataclass(frozen=True)
class BuildResult:
    """Resultado de un ensamblado.

    program        código máquina, o None si falló
    symbols        tabla de símbolos, o None si el ensamblado no llegó a calcularla
    diagnostics    errores de la fase que falló (vacío si no hubo errores)
    failed_phase   fase que falló (PHASE_*) o None
    source_path    archivo fuente, o None si se ensambló un texto
    binary_path    archivo binario de destino, o None si se ensambló un texto
    binary_written True si se escribió el binario
    """
    program: Optional[EncodedProgram] = None
    symbols: Optional[SymbolTable] = None
    diagnostics: Tuple[Diagnostic, ...] = ()
    failed_phase: Optional[str] = None
    source_path: Optional[str] = None
    binary_path: Optional[str] = None
    binary_written: bool = False

    @property
    def ok(self):
        return self.failed_phase is None

    @property
    def exit_code(self):
        """Código que habría devuelto `python3 -m assembler` en el mismo caso."""
        return EXIT_OK if self.ok else _EXIT_BY_PHASE[self.failed_phase]

    @property
    def line_addresses(self):
        """Línea -> dirección de las líneas que ocupan memoria (vacío si no hay tabla)."""
        return self.symbols.line_addresses if self.symbols is not None else {}

    def report(self, source_name=None):
        """Texto que la terminal habría escrito en stderr: el resumen o los errores.

        source_name  nombre del fuente en los mensajes; por defecto, source_path
                     (o "<editor>" si se ensambló un texto)
        """
        name = source_name or self.source_path or DEFAULT_SOURCE_NAME
        if self.ok:
            return _summary(name, self.binary_path, self.program)
        if self.failed_phase in _ASSEMBLY_PHASES:
            return _assembly_errors_text(name, self.failed_phase, self.diagnostics)
        return "".join(f"error: {d.message}\n" for d in self.diagnostics)


# ----------------------------------------------------------------------
# Texto de la terminal (mismo formato que assembler/__main__.py)
# ----------------------------------------------------------------------
def _summary(source_name, binary_path, program):
    unit = "byte" if program.size == 1 else "bytes"
    lines = ["--- Resumen del ensamblado ---", f"Fuente:            {source_name}"]
    if binary_path is not None:
        lines.append(f"Binario:           {binary_path}")
    lines += [
        f"Origen:            0x{program.origin:04X}",
        f"Tamaño:            {program.size} {unit}",
        f"Dirección final:   0x{program.end_address:04X} (primera dirección libre)",
    ]
    return "\n".join(lines) + "\n"


def _assembly_errors_text(source_name, phase, diagnostics):
    lines = []
    for diagnostic in diagnostics:
        if diagnostic.line is not None:
            lines.append(f"{source_name}:{diagnostic.line}: error: {diagnostic.message}")
        else:
            lines.append(f"{source_name}: error: {diagnostic.message}")
        if diagnostic.source is not None:
            prefix = f"{diagnostic.line:>5}" if diagnostic.line is not None else "     "
            lines.append(f"  {prefix} | {diagnostic.source.rstrip()}")
    count = len(diagnostics)
    noun = "error" if count == 1 else "errores"
    lines.append(f"ensamblado fallido en la fase de {phase}: {count} {noun}; "
                 f"no se escribió ningún binario")
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------
# Ensamblado
# ----------------------------------------------------------------------
def _diagnostics_from(failure):
    phase = _PHASE_BY_ERROR[type(failure)]
    return phase, tuple(
        Diagnostic(phase, error.message, error.line_number, error.source)
        for error in failure.errors)


def _assemble(text, external_symbols):
    """(program, symbols, phase, diagnostics); las tres etapas en el orden de assemble()."""
    symbols = None
    try:
        parsed = parse_program(text)
        symbols = build_symbol_table(parsed)
        program = encode_program(parsed, symbols, external_symbols=external_symbols)
    except (ParseErrors, SymbolErrors, EncodeErrors) as failure:
        phase, diagnostics = _diagnostics_from(failure)
        return None, symbols, phase, diagnostics
    return program, symbols, None, ()


def assemble_text(text: str,
                  external_symbols: Optional[Mapping[str, int]] = None) -> BuildResult:
    """Ensambla un texto Assembly en memoria, sin leer ni escribir archivos.

    external_symbols  mapping nombre -> dirección para los símbolos .EXTERNAL
    """
    if not isinstance(text, str):
        raise TypeError(f"el fuente debe ser texto, se recibió {type(text).__name__}")
    program, symbols, phase, diagnostics = _assemble(text, dict(external_symbols or {}))
    return BuildResult(program=program, symbols=symbols, diagnostics=diagnostics,
                       failed_phase=phase)


def build_file(source_path: str, output_path: Optional[str] = None,
               external_symbols: Optional[Mapping[str, int]] = None) -> BuildResult:
    """Ensambla `source_path` y escribe el binario, como `python3 -m assembler`.

    output_path       binario de salida; por defecto, el fuente con extensión .bin
    external_symbols  mapping nombre -> dirección para los símbolos .EXTERNAL
    """
    binary_path = output_path if output_path is not None else default_binary_path(source_path)
    common = {"source_path": source_path, "binary_path": binary_path}

    if is_same_file(source_path, binary_path):
        message = (f"la salida {binary_path!r} es el propio archivo fuente; "
                   f"nunca se sobrescribe el fuente (elija otro destino con -o)")
        return BuildResult(diagnostics=(Diagnostic(PHASE_OUTPUT, message),),
                           failed_phase=PHASE_OUTPUT, **common)

    try:
        text = read_source(source_path)
    except FileAccessError as error:
        return BuildResult(diagnostics=(Diagnostic(PHASE_READ, error.message),),
                           failed_phase=PHASE_READ, **common)

    program, symbols, phase, diagnostics = _assemble(text, dict(external_symbols or {}))
    if phase is not None:
        return BuildResult(symbols=symbols, diagnostics=diagnostics, failed_phase=phase,
                           **common)

    try:
        write_binary(program, binary_path)
    except OSError as error:
        message = (f"no se pudo escribir el binario {binary_path!r}: "
                   f"{error.strerror or str(error)}")
        return BuildResult(program=program, symbols=symbols,
                           diagnostics=(Diagnostic(PHASE_WRITE, message),),
                           failed_phase=PHASE_WRITE, **common)

    return BuildResult(program=program, symbols=symbols, binary_written=True, **common)
