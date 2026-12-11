"""
decoder.py - Decodificador de instrucciones LC-3 (modo LC-3 de Lab3C). Fase 2.

Convierte una palabra de 16 bits en una DecodedInstruction. NO ejecuta nada: no lee
ni escribe registros ni memoria.

La POSICIÓN de cada campo no se escribe acá: sale de lc3.isa.FORMATS. Las
utilidades de bits salen de lc3.bits (no se usa el decodificador nativo).

REGLAS
------
  - Opcode 1101 (reservado): IllegalOpcodeError, un error de ejecución.
  - Los campos `unused*` se IGNORAN, como en el hardware LC-3: por ejemplo, NOT con
    bits 5..0 distintos de 111111 sigue siendo NOT. El ensamblador los escribe con
    su valor canónico (FormatSpec.fixed).
  - El bit `mode` elige el formato de ADD/AND (registro o inmediato) y distingue
    JSR (1) de JSRR (0).
  - RTI se decodifica normalmente: el error de privilegio en modo usuario es
    responsabilidad de la CPU.
  - BR con nzp = 000 es una instrucción válida que nunca salta.
  - Los desplazamientos quedan en PALABRAS, con signo (imm5, offset6, PCoffset9,
    PCoffset11); sumarlos al PC es tarea de la CPU.

Una palabra que no es un entero de 0..xFFFF es un error de USO (TypeError /
ValueError): la CPU siempre lee palabras válidas de la memoria.
"""

from dataclasses import dataclass
from typing import Optional

from lc3.bits import get_bits, sign_extend
from lc3.errors import IllegalOpcodeError
from lc3.isa import (
    FORMATS,
    INSTRUCTIONS_BY_OPCODE,
    OPCODE_FIELD,
    RESERVED_OPCODE,
    SIGNED_FIELDS,
    WORD_MASK,
    InstructionFormat,
    format_of,
)

__all__ = ["DecodedInstruction", "decode"]

# Nombre del campo en la ISA -> atributo de DecodedInstruction.
_ATTRIBUTE = {
    "dr": "dr", "sr1": "sr1", "sr2": "sr2", "reg": "reg", "base": "base",
    "nzp": "nzp", "trapvect8": "vector",
    "imm5": "imm", "offset6": "offset", "pcoffset9": "offset", "pcoffset11": "offset",
}


@dataclass(frozen=True)
class DecodedInstruction:
    """Instrucción LC-3 descompuesta en campos.

    Solo se completan los campos que existen en la instrucción; el resto queda en
    None. Todos los números ya están interpretados:
      - registros: 0..7
      - imm (imm5) y offset (offset6, PCoffset9, PCoffset11): enteros con signo, en
        PALABRAS
      - nzp: 0..7 (ver lc3.isa.NZP_N, NZP_Z, NZP_P)
      - vector: 0..255

    `reg` es el destino en LD, LDI, LDR y LEA, y la fuente en ST, STI y STR.
    """
    word: int                      # instrucción original de 16 bits
    opcode: int                    # 0..15 (nunca 1101)
    mnemonic: str
    fmt: InstructionFormat
    dr: Optional[int] = None       # destino (ADD, AND, NOT)
    sr1: Optional[int] = None      # primer operando (ADD, AND, NOT)
    sr2: Optional[int] = None      # segundo operando en modo registro (ADD, AND)
    imm: Optional[int] = None      # imm5 con signo (ADD, AND inmediato)
    reg: Optional[int] = None      # registro de datos (LD LDI LDR LEA ST STI STR)
    base: Optional[int] = None     # registro base (LDR, STR, JMP, JSRR)
    offset: Optional[int] = None   # desplazamiento con signo, en palabras
    nzp: Optional[int] = None      # máscara de condiciones (BR)
    vector: Optional[int] = None   # trapvect8 (TRAP)


def _check_word(word):
    # bool es subclase de int en Python; se rechaza explícitamente.
    if isinstance(word, bool) or not isinstance(word, int):
        raise TypeError(f"la instrucción debe ser un entero, se recibió "
                        f"{type(word).__name__} ({word!r})")
    if not 0 <= word <= WORD_MASK:
        raise ValueError(f"instrucción fuera del rango de 16 bits: {word} "
                         f"(válido: x0000-xFFFF)")


def decode(word):
    """Decodifica una palabra de 16 bits y devuelve su DecodedInstruction.

    Lanza IllegalOpcodeError con el opcode reservado 1101, y TypeError / ValueError
    si `word` no es un entero de 0..xFFFF.
    """
    _check_word(word)
    opcode = get_bits(word, OPCODE_FIELD.high, OPCODE_FIELD.low)
    if opcode == RESERVED_OPCODE:
        raise IllegalOpcodeError(word)
    for spec in INSTRUCTIONS_BY_OPCODE[opcode]:
        fmt = format_of(spec, word)
        if fmt is not None:
            break
    else:                                       # imposible si la tabla ISA es válida
        raise AssertionError(f"x{word:04X}: ningún formato corresponde al opcode {opcode:04b}")
    values = {}
    for field in FORMATS[fmt].operand_fields:
        raw = get_bits(word, field.high, field.low)
        if field.name in SIGNED_FIELDS:
            raw = sign_extend(raw, field.width)
        values[_ATTRIBUTE[field.name]] = raw
    return DecodedInstruction(word=word, opcode=opcode, mnemonic=spec.mnemonic, fmt=fmt,
                              **values)
