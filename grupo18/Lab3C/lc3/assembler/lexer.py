"""
lexer.py - Análisis léxico del ensamblador LC-3 (fase 3).

Convierte el texto fuente en una tupla de LexedLine: una por línea física, con sus
tokens. NO interpreta qué significa cada palabra (instrucción, registro o etiqueta):
eso lo decide el parser.

LÍNEAS
------
Se separan por "\\n"; un "\\r" final se descarta (archivos CRLF y LF). Un BOM UTF-8
inicial se ignora. La numeración de líneas empieza en 1.

TOKENS
------
  WORD       identificador: letra o '_' seguida de letras, dígitos o '_'
             (instrucciones, alias, registros y etiquetas)
  QUALIFIED  nombre externo MODULO-ETIQUETA: dos identificadores unidos por un guion
  NUMBER     #decimal (#10, #-5) o hexadecimal x/X sin signo (x3000, XFFFF)
  STRING     cadena entre comillas dobles; escapes \\n \\t \\r \\\\ \\"
  DIRECTIVE  '.' seguido de letras (.ORIG, .FILL...), en mayúsculas
  COMMA      ','
  COLON      ':'

';' inicia un comentario hasta el fin de la línea (salvo dentro de una cadena).

Errores léxicos (uno por línea como máximo; la línea queda sin tokens y el parser
la ignora): carácter inesperado, cadena sin cerrar, escape desconocido, número mal
formado y decimal sin '#'. Un número escrito sin '#' (por ejemplo `5`) se rechaza
para no confundirlo con una etiqueta ni con un decimal de otro ensamblador.
"""

import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple

from lc3.errors import Diagnostic, DiagnosticKind, Severity, Stage

__all__ = ["LexedLine", "Token", "TokenKind", "lex"]


class TokenKind(Enum):
    WORD = "palabra"
    QUALIFIED = "nombre externo"
    NUMBER = "número"
    STRING = "cadena"
    DIRECTIVE = "directiva"
    COMMA = "coma"
    COLON = "dos puntos"


@dataclass(frozen=True)
class Token:
    """Un token. `value` es el entero (NUMBER), el texto ya sin escapes (STRING),
    la directiva en mayúsculas (DIRECTIVE) o el par (módulo, etiqueta) (QUALIFIED)."""
    kind: TokenKind
    text: str
    column: int                 # desde 1
    value: object = None


@dataclass(frozen=True)
class LexedLine:
    """Una línea física. `tokens` está vacío si la línea no tiene código o si hubo
    un error léxico (`error` = True)."""
    number: int
    text: str
    tokens: Tuple[Token, ...] = ()
    error: bool = False


class _LexError(Exception):
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind
        self.message = message


_IDENT = r"[A-Za-z_][A-Za-z0-9_]*"
_WORD_RE = re.compile(_IDENT)
_QUALIFIED_RE = re.compile(rf"({_IDENT})-({_IDENT})")
_HEX_RE = re.compile(r"[xX]([0-9A-Fa-f]+)")
_RUN_RE = re.compile(r"[A-Za-z0-9_\-]+")                 # una "palabra" en sentido amplio
_DECIMAL_RE = re.compile(r"#(-?[0-9]+)")
_DECIMAL_RUN_RE = re.compile(r"#[A-Za-z0-9_\-]*")
_DIRECTIVE_RE = re.compile(r"\.[A-Za-z]+")
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"'}


def _classify_run(text):
    """Clasifica una corrida de letras, dígitos, '_' y '-' (sin '#')."""
    hex_match = _HEX_RE.fullmatch(text)
    if hex_match:
        return TokenKind.NUMBER, int(hex_match.group(1), 16)
    if _WORD_RE.fullmatch(text):
        return TokenKind.WORD, None
    qualified = _QUALIFIED_RE.fullmatch(text)
    if qualified:
        return TokenKind.QUALIFIED, (qualified.group(1), qualified.group(2))
    if text[0].isdigit() and text.replace("-", "").isdigit():
        raise _LexError(DiagnosticKind.LITERAL,
                        f"número '{text}' sin prefijo: use #{text} (decimal) o x{text} (hexadecimal)")
    if text[0] in "xX":
        raise _LexError(DiagnosticKind.LITERAL, f"literal hexadecimal mal formado: '{text}'")
    raise _LexError(DiagnosticKind.LITERAL, f"nombre o literal mal formado: '{text}'")


def _read_string(text, start):
    """Lee la cadena que empieza en text[start] == '"'. Devuelve (valor, fin)."""
    chars = []
    index = start + 1
    while index < len(text):
        char = text[index]
        if char == '"':
            return "".join(chars), index + 1
        if char == "\\":
            if index + 1 >= len(text):
                break
            escape = text[index + 1]
            if escape not in _ESCAPES:
                raise _LexError(DiagnosticKind.STRING,
                                f"escape desconocido '\\{escape}' en la cadena "
                                f"(válidos: \\n \\t \\r \\\\ \\\")")
            chars.append(_ESCAPES[escape])
            index += 2
            continue
        chars.append(char)
        index += 1
    raise _LexError(DiagnosticKind.STRING, "cadena sin comilla de cierre")


def _tokenize(text):
    tokens = []
    index = 0
    while index < len(text):
        char = text[index]
        column = index + 1
        if char in " \t\f\v":
            index += 1
        elif char == ";":
            break
        elif char == ",":
            tokens.append(Token(TokenKind.COMMA, char, column))
            index += 1
        elif char == ":":
            tokens.append(Token(TokenKind.COLON, char, column))
            index += 1
        elif char == '"':
            value, end = _read_string(text, index)
            tokens.append(Token(TokenKind.STRING, text[index:end], column, value))
            index = end
        elif char == "#":
            run = _DECIMAL_RUN_RE.match(text, index).group()
            decimal = _DECIMAL_RE.fullmatch(run)
            if not decimal:
                raise _LexError(DiagnosticKind.LITERAL, f"literal decimal mal formado: '{run}'")
            tokens.append(Token(TokenKind.NUMBER, run, column, int(decimal.group(1))))
            index += len(run)
        elif char == ".":
            match = _DIRECTIVE_RE.match(text, index)
            if not match:
                raise _LexError(DiagnosticKind.SYNTAX, "'.' debe iniciar una directiva (.ORIG, .FILL...)")
            word = match.group()
            tokens.append(Token(TokenKind.DIRECTIVE, word, column, word.upper()))
            index += len(word)
        elif char.isascii() and (char.isalnum() or char in "_-"):
            run = _RUN_RE.match(text, index).group()
            kind, value = _classify_run(run)
            tokens.append(Token(kind, run, column, value))
            index += len(run)
        else:
            raise _LexError(DiagnosticKind.CHARACTER, f"carácter inesperado {char!r}")
    return tuple(tokens)


def lex(source, filename=None):
    """Divide `source` en LexedLine. Devuelve (líneas, diagnósticos).

    Nunca lanza por errores del texto: los devuelve como Diagnostic (etapa LEXER).
    TypeError si `source` no es str.
    """
    if not isinstance(source, str):
        raise TypeError(f"el fuente debe ser texto, se recibió {type(source).__name__}")
    if source.startswith("﻿"):
        source = source[1:]
    lines, diagnostics = [], []
    for number, text in enumerate(source.split("\n"), start=1):
        if text.endswith("\r"):
            text = text[:-1]
        try:
            lines.append(LexedLine(number, text, _tokenize(text)))
        except _LexError as error:
            lines.append(LexedLine(number, text, (), error=True))
            diagnostics.append(Diagnostic(Severity.ERROR, Stage.LEXER, error.kind,
                                          error.message, filename, number, text))
    return tuple(lines), tuple(diagnostics)
