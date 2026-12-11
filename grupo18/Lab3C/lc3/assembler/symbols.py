"""
symbols.py - Primera pasada del ensamblador LC-3 (fase 3).

Recibe el Program del parser y calcula el mapa del módulo: el desplazamiento de
cada sentencia que ocupa memoria, la tabla de etiquetas, los externos declarados,
el origen y el tamaño. NO codifica.

UNIDADES
--------
El contador trabaja en PALABRAS y empieza en 0: todos los desplazamientos son
relativos al inicio del módulo (ver lc3/object_module.py). No hay relleno ni
alineación: en LC-3 toda dirección es una palabra.

  instrucción   1 palabra
  .FILL         1 palabra
  .BLKW n       n palabras
  .STRINGZ "s"  len(s) + 1 palabras (un carácter por palabra y el 0 final)
  .ORIG .END .EXTERNAL   0 palabras

REGLAS
------
  - .ORIG: como máximo uno, y antes de cualquier etiqueta o sentencia que ocupe
    memoria. Sin .ORIG el módulo es reubicable (origin = None), lo normal en una
    biblioteca. Con .ORIG, origen + tamaño no puede pasar de xFFFF.
  - .END: obligatorio (el parser ya descartó lo que venga después).
  - Etiquetas: no pueden repetirse dentro del módulo. Una etiqueta sola en su
    línea vale el contador en ese punto (la dirección de la próxima sentencia).
  - .EXTERNAL: registra el nombre; repetirlo es inofensivo.

Que una etiqueta usada exista se comprueba en la segunda pasada (encoder), que es
quien sabe en qué operando aparece.
"""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping, Optional, Tuple

from lc3.assembler.parser import (
    BlkwDirective,
    ExternalDirective,
    FillDirective,
    Instruction,
    OrigDirective,
    StringzDirective,
)
from lc3.errors import Diagnostic, DiagnosticKind, Severity, Stage
from lc3.isa import MEMORY_WORDS
from lc3.object_module import ExternalDeclaration, SourceLocation

__all__ = ["SymbolTable", "build_symbol_table", "size_of"]


@dataclass(frozen=True)
class SymbolTable:
    """Mapa del módulo. Todos los desplazamientos son relativos al inicio.

    symbols       etiqueta -> desplazamiento (puede valer `size`: etiqueta al final)
    line_offsets  línea -> desplazamiento, solo líneas que ocupan memoria
    externals     declaraciones .EXTERNAL, en orden y sin repetidos
    origin        dirección del .ORIG o None (reubicable)
    size          palabras del módulo
    """
    symbols: Mapping[str, int]
    line_offsets: Mapping[int, int]
    externals: Tuple[ExternalDeclaration, ...]
    origin: Optional[int]
    size: int

    def __post_init__(self):
        object.__setattr__(self, "symbols", MappingProxyType(dict(self.symbols)))
        object.__setattr__(self, "line_offsets", MappingProxyType(dict(self.line_offsets)))
        object.__setattr__(self, "externals", tuple(self.externals))

    @property
    def declared_externals(self):
        """Conjunto de ExternalName declarados."""
        return frozenset(d.external for d in self.externals)


def size_of(statement):
    """Palabras que ocupa `statement` (0 si no ocupa memoria)."""
    if isinstance(statement, (Instruction, FillDirective)):
        return 1
    if isinstance(statement, BlkwDirective):
        return statement.count
    if isinstance(statement, StringzDirective):
        return len(statement.text) + 1
    return 0


def build_symbol_table(program, filename=None):
    """Primera pasada. Devuelve (SymbolTable o None si hubo errores, diagnósticos)."""
    diagnostics = []

    def error(kind, message, line=None):
        diagnostics.append(Diagnostic(Severity.ERROR, Stage.SYMBOLS, kind, message, filename,
                                      None if line is None else line.number,
                                      None if line is None else line.source))

    symbols, label_lines, line_offsets = {}, {}, {}
    externals, seen_externals = [], set()
    origin, orig_line = None, None
    counter = 0
    started = False                     # ya hubo una etiqueta o algo que ocupa memoria
    for line in program.lines:
        statement = line.statement
        if isinstance(statement, OrigDirective):
            if orig_line is not None:
                error(DiagnosticKind.ORIG, f"más de un .ORIG (el primero está en la línea "
                                           f"{orig_line})", line)
            elif started:
                error(DiagnosticKind.ORIG, ".ORIG debe estar antes de cualquier etiqueta o "
                                           "sentencia que ocupe memoria", line)
            else:
                origin, orig_line = statement.address, line.number
            continue
        if line.label is not None:
            started = True
            if line.label in symbols:
                error(DiagnosticKind.DUPLICATE_LABEL,
                      f"etiqueta '{line.label}' duplicada (ya definida en la línea "
                      f"{label_lines[line.label]})", line)
            else:
                symbols[line.label] = counter
                label_lines[line.label] = line.number
        if isinstance(statement, ExternalDirective):
            if statement.external not in seen_externals:
                seen_externals.add(statement.external)
                externals.append(ExternalDeclaration(statement.external,
                                                     SourceLocation(filename, line.number)))
            continue
        size = size_of(statement)
        if size:
            started = True
            line_offsets[line.number] = counter
            counter += size
    if program.end_line is None:
        error(DiagnosticKind.END, "falta la directiva .END")
    base = origin if origin is not None else 0
    if base + counter > MEMORY_WORDS:
        where = f"desde x{origin:04X}" if origin is not None else "en la memoria"
        error(DiagnosticKind.LAYOUT, f"el módulo ({counter} palabras) no cabe {where}: "
                                     f"la memoria termina en xFFFF")
    if any(d.is_error for d in diagnostics):
        return None, tuple(diagnostics)
    table = SymbolTable(symbols, line_offsets, externals, origin, counter)
    return table, tuple(diagnostics)
