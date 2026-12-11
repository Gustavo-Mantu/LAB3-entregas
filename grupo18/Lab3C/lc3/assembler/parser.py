"""
parser.py - Análisis sintáctico del ensamblador LC-3 (fase 3).

Recibe las LexedLine del lexer y devuelve un Program: una ParsedLine por cada línea
con etiqueta o sentencia. NO asigna direcciones ni codifica.

GRAMÁTICA
---------
  línea     := [etiqueta [":"]] [sentencia]
  sentencia := instrucción | directiva
  instrucción := MNEMÓNICO [operando {[","] operando}]
  directiva   := .ORIG n | .END | .FILL v | .BLKW n | .STRINGZ "s" | .EXTERNAL MOD-ETIQ

Los operandos se separan con comas, con espacios o con ambos; una coma inicial,
final o doble es un error.

ETIQUETAS
---------
Una línea define una etiqueta si su primera palabra NO es una instrucción, un alias
ni una directiva (sin distinguir mayúsculas). Así `LOOP ADD R1, R1, #-1`,
`LOOP: ADD ...` y `LOOP` solo en su línea son equivalentes. La etiqueta distingue
mayúsculas y no puede ser un registro (R0..R7). Un nombre con forma de literal
hexadecimal (xFACE) ya llega como número y se rechaza como etiqueta.

INSTRUCCIONES Y ALIAS
---------------------
Las 15 operaciones de LC-3 (ADD AND NOT BR JMP JSR JSRR LD LDI LDR LEA ST STI STR
TRAP) y RTI. BR admite los sufijos n, z, p en ese orden (BRn, BRzp, BRnzp...); BR
solo equivale a BRnzp. Los alias se resuelven acá a la instrucción real:
RET -> JMP R7, GETC/OUT/PUTS/IN/PUTSP/HALT -> TRAP x20..x25.

RANGOS QUE SE VALIDAN ACÁ (los que no dependen de direcciones)
--------------------------------------------------------------
imm5, offset6, trapvect8, un PCoffset escrito como número, .ORIG (x0000..xFFFF),
.FILL numérico (-32768..65535), .BLKW (1..65536) y los caracteres de .STRINGZ
(códigos 1..255). Los anchos salen de lc3.isa. Nada se trunca en silencio.

TEXTO DESPUÉS DE .END
---------------------
Se ignora, como en LC-3, con una advertencia (una sola por archivo).
"""

import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple, Union

from lc3.assembler.lexer import TokenKind
from lc3.bits import signed_range, unsigned_range
from lc3.errors import Diagnostic, DiagnosticKind, Severity, Stage
from lc3.isa import (
    FORMATS,
    INSTRUCTIONS_BY_MNEMONIC,
    NZP_N,
    NZP_P,
    NZP_Z,
    PSEUDO_INSTRUCTIONS,
    REGISTER_COUNT,
    SIGNED_FIELDS,
    WORD_BITS,
    WORD_MASK,
)
from lc3.object_module import ExternalName

__all__ = [
    "BlkwDirective", "EndDirective", "ExternalDirective", "FillDirective", "Immediate",
    "Instruction", "LabelRef", "OperandKind", "OrigDirective", "ParsedLine", "Program",
    "Register", "SIGNATURES", "StringzDirective", "parse",
]


# ======================================================================
# Representación (inmutable)
# ======================================================================
@dataclass(frozen=True)
class Register:
    number: int


@dataclass(frozen=True)
class Immediate:
    value: int


@dataclass(frozen=True)
class LabelRef:
    name: str


Operand = Union[Register, Immediate, LabelRef, ExternalName]


@dataclass(frozen=True)
class Instruction:
    """Instrucción real (los alias ya resueltos). `nzp` solo en BR."""
    mnemonic: str
    operands: Tuple[Operand, ...]
    nzp: Optional[int] = None
    written: str = ""                     # mnemónico tal como se escribió


@dataclass(frozen=True)
class OrigDirective:
    address: int


@dataclass(frozen=True)
class EndDirective:
    pass


@dataclass(frozen=True)
class FillDirective:
    value: Union[Immediate, LabelRef, ExternalName]


@dataclass(frozen=True)
class BlkwDirective:
    count: int


@dataclass(frozen=True)
class StringzDirective:
    text: str


@dataclass(frozen=True)
class ExternalDirective:
    external: ExternalName


Statement = Union[Instruction, OrigDirective, EndDirective, FillDirective, BlkwDirective,
                  StringzDirective, ExternalDirective]


@dataclass(frozen=True)
class ParsedLine:
    """Línea con etiqueta, sentencia o ambas."""
    number: int
    source: str
    label: Optional[str] = None
    statement: Optional[Statement] = None


@dataclass(frozen=True)
class Program:
    """Líneas analizadas. `end_line` es la línea del .END (None si falta)."""
    lines: Tuple[ParsedLine, ...] = ()
    end_line: Optional[int] = None


# ======================================================================
# Firmas de operandos (fuente única para parser y encoder)
# ======================================================================
class OperandKind(Enum):
    REGISTER = "registro"
    REG_OR_IMM5 = "registro o inmediato"       # tercer operando de ADD y AND
    PC_TARGET = "etiqueta o desplazamiento"    # PCoffset9 / PCoffset11
    IMMEDIATE = "inmediato"                    # offset6 y trapvect8


_REG, _TARGET, _IMM = OperandKind.REGISTER, OperandKind.PC_TARGET, OperandKind.IMMEDIATE

# mnemónico -> ((tipo de operando, campo de la ISA), ...). Para REG_OR_IMM5 el campo
# es "sr2" o "imm5" según el operando; el encoder lo resuelve.
SIGNATURES = {
    "ADD":  ((_REG, "dr"), (_REG, "sr1"), (OperandKind.REG_OR_IMM5, None)),
    "AND":  ((_REG, "dr"), (_REG, "sr1"), (OperandKind.REG_OR_IMM5, None)),
    "NOT":  ((_REG, "dr"), (_REG, "sr1")),
    "BR":   ((_TARGET, "pcoffset9"),),
    "JMP":  ((_REG, "base"),),
    "JSR":  ((_TARGET, "pcoffset11"),),
    "JSRR": ((_REG, "base"),),
    "LD":   ((_REG, "reg"), (_TARGET, "pcoffset9")),
    "LDI":  ((_REG, "reg"), (_TARGET, "pcoffset9")),
    "LEA":  ((_REG, "reg"), (_TARGET, "pcoffset9")),
    "ST":   ((_REG, "reg"), (_TARGET, "pcoffset9")),
    "STI":  ((_REG, "reg"), (_TARGET, "pcoffset9")),
    "LDR":  ((_REG, "reg"), (_REG, "base"), (_IMM, "offset6")),
    "STR":  ((_REG, "reg"), (_REG, "base"), (_IMM, "offset6")),
    "TRAP": ((_IMM, "trapvect8"),),
    "RTI":  (),
}
assert set(SIGNATURES) == set(INSTRUCTIONS_BY_MNEMONIC), "SIGNATURES debe cubrir la ISA"

_FIELD_WIDTHS = {field.name: field.width
                 for spec in FORMATS.values() for field in spec.fields}


def field_range(name):
    """(mínimo, máximo) del campo `name` de la ISA, según su ancho y signo."""
    width = _FIELD_WIDTHS[name]
    return signed_range(width) if name in SIGNED_FIELDS else unsigned_range(width)


_BRANCH_RE = re.compile(r"BR(N?)(Z?)(P?)", re.IGNORECASE)
_REGISTER_RE = re.compile(r"R([0-9]+)", re.IGNORECASE)
_FILL_RANGE = (-(1 << (WORD_BITS - 1)), WORD_MASK)          # -32768..65535
_BLKW_RANGE = (1, WORD_MASK + 1)                            # 1..65536
_STRING_CODE_RANGE = (1, 0xFF)
_DIRECTIVES = (".ORIG", ".END", ".FILL", ".BLKW", ".STRINGZ", ".EXTERNAL")


def keyword(word):
    """('instr', mnemónico, nzp) / ('alias', nombre, None) / None, sin distinguir mayúsculas."""
    upper = word.upper()
    if upper in INSTRUCTIONS_BY_MNEMONIC and upper != "BR":
        return "instr", upper, None
    branch = _BRANCH_RE.fullmatch(word)
    if branch:
        n, z, p = (bool(group) for group in branch.groups())
        nzp = (NZP_N if n else 0) | (NZP_Z if z else 0) | (NZP_P if p else 0)
        return "instr", "BR", nzp or (NZP_N | NZP_Z | NZP_P)
    if upper in PSEUDO_INSTRUCTIONS:
        return "alias", upper, None
    return None


def _register_number(word):
    """Número de registro si `word` tiene forma Rn; None si no parece un registro."""
    match = _REGISTER_RE.fullmatch(word)
    return int(match.group(1)) if match else None


# ======================================================================
# Análisis de una línea
# ======================================================================
class _ParseError(Exception):
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind
        self.message = message


def _check_range(value, bounds, what, kind=DiagnosticKind.IMMEDIATE_RANGE):
    low, high = bounds
    if not low <= value <= high:
        raise _ParseError(kind, f"{what} {value} fuera de rango ({low}..{high})")
    return value


def _split_operands(tokens):
    """Separa operandos por comas y/o espacios. Rechaza comas sueltas y ':'."""
    operands, expect_operand = [], True
    for token in tokens:
        if token.kind is TokenKind.COMMA:
            if expect_operand:
                raise _ParseError(DiagnosticKind.SYNTAX, "coma sin operando antes")
            expect_operand = True
        elif token.kind is TokenKind.COLON:
            raise _ParseError(DiagnosticKind.SYNTAX, "':' inesperado entre los operandos")
        else:
            operands.append(token)
            expect_operand = False
    if operands and expect_operand:
        raise _ParseError(DiagnosticKind.SYNTAX, "coma final sin operando")
    return operands


def _operand(token):
    """Operando genérico a partir de un token (sin saber todavía qué se espera)."""
    if token.kind is TokenKind.NUMBER:
        return Immediate(token.value)
    if token.kind is TokenKind.QUALIFIED:
        return ExternalName(*token.value)
    if token.kind is TokenKind.WORD:
        number = _register_number(token.text)
        if number is not None:
            if number >= REGISTER_COUNT:
                raise _ParseError(DiagnosticKind.REGISTER,
                                  f"registro inexistente '{token.text}' (válidos: R0..R7)")
            return Register(number)
        return LabelRef(token.text)
    raise _ParseError(DiagnosticKind.OPERAND_TYPE, f"operando inválido: {token.text}")


def _expect(kind, field, operand, position, mnemonic):
    where = f"{mnemonic}, operando {position}"
    if kind is OperandKind.REGISTER:
        if not isinstance(operand, Register):
            raise _ParseError(DiagnosticKind.OPERAND_TYPE, f"{where}: se esperaba un registro")
    elif kind is OperandKind.REG_OR_IMM5:
        if isinstance(operand, Immediate):
            _check_range(operand.value, field_range("imm5"), f"{where}: imm5")
        elif not isinstance(operand, Register):
            raise _ParseError(DiagnosticKind.OPERAND_TYPE,
                              f"{where}: se esperaba un registro o un inmediato #n")
    elif kind is OperandKind.IMMEDIATE:
        if not isinstance(operand, Immediate):
            raise _ParseError(DiagnosticKind.OPERAND_TYPE, f"{where}: se esperaba un número")
        _check_range(operand.value, field_range(field), f"{where}: {field}")
    else:                                                       # PC_TARGET
        if isinstance(operand, Immediate):
            _check_range(operand.value, field_range(field), f"{where}: {field}",
                         DiagnosticKind.OFFSET_RANGE)
        elif isinstance(operand, ExternalName):
            raise _ParseError(DiagnosticKind.EXTERNAL,
                              f"{where}: la referencia externa '{operand}' solo se admite en "
                              f".FILL (use .FILL {operand} y luego LD + JSRR/JMP)")
        elif not isinstance(operand, LabelRef):
            raise _ParseError(DiagnosticKind.OPERAND_TYPE,
                              f"{where}: se esperaba una etiqueta o un desplazamiento #n")
    return operand


def _parse_instruction(word_token, rest):
    found = keyword(word_token.text)
    kind, name, nzp = found
    operands = [_operand(t) for t in _split_operands(rest)]
    if kind == "alias":
        if operands:
            raise _ParseError(DiagnosticKind.OPERAND_COUNT, f"{name} no lleva operandos")
        mnemonic, fields = PSEUDO_INSTRUCTIONS[name]
        if mnemonic == "JMP":
            return Instruction("JMP", (Register(fields["base"]),), written=word_token.text)
        return Instruction("TRAP", (Immediate(fields["trapvect8"]),), written=word_token.text)
    signature = SIGNATURES[name]
    if len(operands) != len(signature):
        raise _ParseError(DiagnosticKind.OPERAND_COUNT,
                          f"{name} espera {len(signature)} operando(s), se encontraron "
                          f"{len(operands)}")
    checked = tuple(_expect(kind_, field, operand, position, name)
                    for position, ((kind_, field), operand)
                    in enumerate(zip(signature, operands), start=1))
    return Instruction(name, checked, nzp, word_token.text)


def _single(directive, rest, what):
    operands = _split_operands(rest)
    if len(operands) != 1:
        raise _ParseError(DiagnosticKind.OPERAND_COUNT,
                          f"{directive} espera {what}, se encontraron {len(operands)} operando(s)")
    return operands[0]


def _number(directive, token, bounds, kind):
    if token.kind is not TokenKind.NUMBER:
        raise _ParseError(kind, f"{directive} espera un número (#n o xN), se encontró "
                                f"'{token.text}'")
    return _check_range(token.value, bounds, f"{directive}:", kind)


def _parse_directive(token, rest):
    name = token.value
    if name == ".END":
        if _split_operands(rest):
            raise _ParseError(DiagnosticKind.END, ".END no lleva operandos")
        return EndDirective()
    if name == ".ORIG":
        operand = _single(name, rest, "una dirección")
        return OrigDirective(_number(name, operand, (0, WORD_MASK), DiagnosticKind.ORIG))
    if name == ".BLKW":
        operand = _single(name, rest, "una cantidad de palabras")
        return BlkwDirective(_number(name, operand, _BLKW_RANGE, DiagnosticKind.BLKW))
    if name == ".FILL":
        operand = _single(name, rest, "un valor")
        if operand.kind is TokenKind.NUMBER:
            return FillDirective(Immediate(_check_range(operand.value, _FILL_RANGE, ".FILL:",
                                                        DiagnosticKind.FILL)))
        value = _operand(operand)
        if isinstance(value, Register):
            raise _ParseError(DiagnosticKind.FILL, ".FILL no admite un registro")
        return FillDirective(value)
    if name == ".STRINGZ":
        operand = _single(name, rest, "una cadena entre comillas")
        if operand.kind is not TokenKind.STRING:
            raise _ParseError(DiagnosticKind.STRING, ".STRINGZ espera una cadena entre comillas")
        for char in operand.value:
            if not _STRING_CODE_RANGE[0] <= ord(char) <= _STRING_CODE_RANGE[1]:
                raise _ParseError(DiagnosticKind.STRING,
                                  f".STRINGZ: el carácter {char!r} (código {ord(char)}) no cabe "
                                  f"en un carácter LC-3 (códigos 1..255)")
        return StringzDirective(operand.value)
    if name == ".EXTERNAL":
        operand = _single(name, rest, "un nombre MODULO-ETIQUETA")
        if operand.kind is not TokenKind.QUALIFIED:
            raise _ParseError(DiagnosticKind.EXTERNAL,
                              f".EXTERNAL espera un nombre MODULO-ETIQUETA, se encontró "
                              f"'{operand.text}'")
        return ExternalDirective(ExternalName(*operand.value))
    raise _ParseError(DiagnosticKind.UNKNOWN_DIRECTIVE,
                      f"directiva desconocida {token.text} (válidas: {', '.join(_DIRECTIVES)})")


def _label_problem(token):
    if token.kind is TokenKind.NUMBER:
        return f"'{token.text}' es un literal, no puede ser una etiqueta"
    if token.kind is TokenKind.QUALIFIED:
        return f"'{token.text}' es un nombre externo: no se puede definir en este módulo"
    if token.kind is not TokenKind.WORD:
        return f"se esperaba una etiqueta o una instrucción, se encontró '{token.text}'"
    if _register_number(token.text) is not None:
        return f"'{token.text}' es un nombre de registro, no puede ser una etiqueta"
    return None


def _parse_line(lexed):
    tokens = list(lexed.tokens)
    label = None
    first = tokens[0]
    if not (first.kind is TokenKind.DIRECTIVE
            or (first.kind is TokenKind.WORD and keyword(first.text))):
        problem = _label_problem(first)
        if problem:
            raise _ParseError(DiagnosticKind.LABEL_NAME, problem)
        label = first.text
        tokens = tokens[1:]
        if tokens and tokens[0].kind is TokenKind.COLON:
            tokens = tokens[1:]
    if not tokens:
        return label, None
    head, rest = tokens[0], tokens[1:]
    if head.kind is TokenKind.DIRECTIVE:
        statement = _parse_directive(head, rest)
        if label is not None and isinstance(statement, (OrigDirective, EndDirective,
                                                        ExternalDirective)):
            raise _ParseError(DiagnosticKind.SYNTAX,
                              f"una etiqueta no puede acompañar a {head.value}")
        return label, statement
    if head.kind is TokenKind.WORD and keyword(head.text):
        return label, _parse_instruction(head, rest)
    if head.kind is TokenKind.WORD:
        raise _ParseError(DiagnosticKind.UNKNOWN_MNEMONIC, f"instrucción desconocida '{head.text}'")
    raise _ParseError(DiagnosticKind.SYNTAX, f"se esperaba una instrucción o directiva, se "
                                             f"encontró '{head.text}'")


# ======================================================================
# Programa
# ======================================================================
def parse(lexed_lines, filename=None):
    """Analiza las líneas del lexer. Devuelve (Program, diagnósticos).

    Acumula un error por línea como máximo. Las líneas con error léxico se saltean
    (su error ya lo informó el lexer). Después de .END no se analiza nada.
    """
    parsed, diagnostics = [], []
    ended = False
    end_line = None
    for lexed in lexed_lines:
        if not lexed.tokens and not lexed.error:
            continue
        if ended:
            diagnostics.append(Diagnostic(
                Severity.WARNING, Stage.PARSER, DiagnosticKind.TEXT_AFTER_END,
                "se ignora el texto posterior a .END", filename, lexed.number, lexed.text))
            break
        if lexed.error:
            continue
        try:
            label, statement = _parse_line(lexed)
        except _ParseError as error:
            diagnostics.append(Diagnostic(Severity.ERROR, Stage.PARSER, error.kind,
                                          error.message, filename, lexed.number, lexed.text))
            continue
        parsed.append(ParsedLine(lexed.number, lexed.text, label, statement))
        if isinstance(statement, EndDirective):
            ended = True
            end_line = lexed.number
    return Program(tuple(parsed), end_line), tuple(diagnostics)
