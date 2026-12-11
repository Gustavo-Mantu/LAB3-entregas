"""
assembler.py - Orquestador del ensamblador LC-3 (fase 3).

Ensambla UN archivo (o un texto) y devuelve un lc3.object_module.ObjectModule:

    texto --lex--> líneas --parse--> Program --build_symbol_table--> SymbolTable
          --encode--> palabras + relocalizaciones --> ObjectModule

Solo coordina: cada etapa recibe exactamente lo que produjo la anterior.

DIAGNÓSTICOS
------------
Cada etapa acumula todos sus problemas (uno por línea como máximo). Si una etapa
termina con algún error, las siguientes no se ejecutan y se lanza AssemblyError con
todos los diagnósticos reunidos hasta ese punto (errores y advertencias). Si no hay
errores, las advertencias viajan en ObjectModule.warnings.

Los errores léxicos de líneas posteriores a .END se descartan: esas líneas se
ignoran (el parser deja una advertencia).

NOMBRE DEL MÓDULO
-----------------
assemble_file usa el nombre del archivo sin la extensión (`g18_booth.asm` ->
`g18_booth`), que es lo que nombran las referencias MODULO-ETIQUETA.
"""

import os

from lc3.assembler.encoder import encode
from lc3.assembler.lexer import lex
from lc3.assembler.parser import parse
from lc3.assembler.symbols import build_symbol_table
from lc3.errors import AssemblyError, Diagnostic, DiagnosticKind, Severity, Stage
from lc3.object_module import ObjectModule

__all__ = ["assemble_file", "assemble_source", "module_name_for"]


def module_name_for(path):
    """Nombre de módulo de un archivo: su nombre sin directorio ni extensión."""
    return os.path.splitext(os.path.basename(os.fspath(path)))[0]


def _fail_if_errors(diagnostics):
    if any(d.is_error for d in diagnostics):
        raise AssemblyError(diagnostics)


def assemble_source(source, name, filename=None):
    """Ensambla el texto `source` como el módulo `name`.

    filename  se usa solo en los diagnósticos y en las ubicaciones del resultado.
    Devuelve un ObjectModule; lanza AssemblyError si hay errores y TypeError /
    ValueError si los argumentos no son válidos.
    """
    if not isinstance(name, str) or not name:
        raise ValueError(f"el nombre del módulo debe ser un texto no vacío, se recibió {name!r}")
    lines, diagnostics = lex(source, filename)
    program, parse_diagnostics = parse(lines, filename)
    if program.end_line is not None:                 # lo posterior a .END se ignora
        diagnostics = tuple(d for d in diagnostics if d.line <= program.end_line)
    diagnostics += parse_diagnostics
    _fail_if_errors(diagnostics)

    table, symbol_diagnostics = build_symbol_table(program, filename)
    diagnostics += symbol_diagnostics
    _fail_if_errors(diagnostics)

    encoded, encode_diagnostics = encode(program, table, filename)
    diagnostics += encode_diagnostics
    _fail_if_errors(diagnostics)

    return ObjectModule(
        name=name,
        source=filename,
        origin=table.origin,
        words=encoded.words,
        symbols=table.symbols,
        externals=table.externals,
        relocations=encoded.relocations,
        line_map=encoded.line_map,
        warnings=tuple(d for d in diagnostics if not d.is_error),
    )


def assemble_file(path, name=None):
    """Lee `path` (UTF-8, BOM opcional) y lo ensambla.

    El nombre del módulo es `name` o, si se omite, el del archivo sin extensión.
    Un archivo que no es UTF-8 válido da AssemblyError (etapa de lectura). Los
    OSError (archivo inexistente, permisos...) se propagan tal cual.
    """
    filename = os.fspath(path)
    with open(filename, "rb") as handle:
        raw = handle.read()
    try:
        source = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise AssemblyError([Diagnostic(
            Severity.ERROR, Stage.READ, DiagnosticKind.ENCODING,
            f"el archivo no es UTF-8 válido (byte {error.start})", filename)]) from None
    return assemble_source(source, name or module_name_for(filename), filename)
