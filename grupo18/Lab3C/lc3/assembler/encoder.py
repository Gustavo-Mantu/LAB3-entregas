"""
encoder.py - Segunda pasada del ensamblador LC-3 (fase 3).

Recibe el Program (parser) y la SymbolTable (primera pasada) y produce las palabras
del módulo, las relocalizaciones y el mapa de líneas. NO analiza texto ni asigna
direcciones: respeta los desplazamientos de la SymbolTable.

FUENTE ÚNICA
------------
Opcodes, formatos, posición y ancho de cada campo, valores fijos (bits de modo y
campos no usados) y campos con signo salen de lc3.isa. Qué operando va en qué
campo sale de parser.SIGNATURES. Acá no hay constantes de bits.

DESPLAZAMIENTOS PC-RELATIVOS
----------------------------
  PCoffset = desplazamiento(destino) - (desplazamiento(instrucción) + 1)
es decir, desde el PC ya incrementado (la instrucción siguiente). Como destino e
instrucción están en el mismo módulo, el resultado no depende de la base. Un
desplazamiento escrito como número (BR #-3) se usa tal cual.

.FILL
-----
  número           la palabra (los negativos en complemento a dos)
  etiqueta local   assembled_base + desplazamiento, con relocalización LOCAL_ABSOLUTE
  MODULO-ETIQUETA  0, con relocalización EXTERNAL_ABSOLUTE (debe estar declarado)

Errores: etiqueta no declarada, desplazamiento fuera de rango, externo no
declarado. Advertencia: externo declarado y nunca usado.
"""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping, Tuple

from lc3.assembler.parser import (
    BlkwDirective,
    FillDirective,
    Immediate,
    Instruction,
    LabelRef,
    OperandKind,
    Register,
    SIGNATURES,
    StringzDirective,
    field_range,
)
from lc3.assembler.symbols import size_of
from lc3.bits import signed_range, unsigned_range
from lc3.errors import Diagnostic, DiagnosticKind, Severity, Stage
from lc3.isa import (
    FORMATS,
    INSTRUCTIONS_BY_MNEMONIC,
    SIGNED_FIELDS,
    WORD_MASK,
    InstructionFormat,
)
from lc3.object_module import ExternalName, Relocation, RelocationKind, SourceLocation

__all__ = ["EncodedModule", "encode", "pack"]


class _EncodeError(Exception):
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind
        self.message = message


def pack(fmt, opcode, **values):
    """Arma una palabra del formato `fmt` con el opcode y los campos dados.

    Los campos fijos (modo, no usados) se toman de FORMATS[fmt].fixed. Cada valor se
    valida contra el ancho y el signo de su campo: nada se trunca. ValueError si
    falta un campo, sobra uno o un valor no cabe.
    """
    spec = FORMATS[fmt]
    values = {"opcode": opcode, **spec.fixed, **values}
    names = {field.name for field in spec.fields}
    if set(values) != names:
        raise ValueError(f"{fmt.name}: campos esperados {sorted(names)}, "
                         f"recibidos {sorted(values)}")
    word = 0
    for field in spec.fields:
        value = values[field.name]
        signed = field.name in SIGNED_FIELDS
        low, high = signed_range(field.width) if signed else unsigned_range(field.width)
        if not low <= value <= high:
            raise ValueError(f"{field.name} = {value} fuera de rango ({low}..{high})")
        word |= (value & ((1 << field.width) - 1)) << field.low
    return word


@dataclass(frozen=True)
class EncodedModule:
    """Resultado de la segunda pasada (lo consume assembler.py)."""
    words: Tuple[int, ...]
    relocations: Tuple[Relocation, ...]
    line_map: Mapping[int, int]


def _instruction_format(instruction):
    spec = INSTRUCTIONS_BY_MNEMONIC[instruction.mnemonic]
    if spec.formats == (InstructionFormat.OPERATE_REG, InstructionFormat.OPERATE_IMM):
        last = instruction.operands[-1]
        return InstructionFormat.OPERATE_IMM if isinstance(last, Immediate) \
            else InstructionFormat.OPERATE_REG
    return spec.formats[0]


def _pc_offset(operand, field, offset, table):
    if isinstance(operand, Immediate):
        value = operand.value
    else:                                           # LabelRef (el parser rechazó lo demás)
        if operand.name not in table.symbols:
            raise _EncodeError(DiagnosticKind.UNDEFINED_LABEL,
                               f"etiqueta no declarada '{operand.name}'")
        value = table.symbols[operand.name] - (offset + 1)
    low, high = field_range(field)
    if not low <= value <= high:
        target = f"'{operand.name}'" if isinstance(operand, LabelRef) else "el destino"
        raise _EncodeError(DiagnosticKind.OFFSET_RANGE,
                           f"{field}: {target} está a {value} palabras de la instrucción "
                           f"siguiente; el rango es {low}..{high}")
    return value


def _encode_instruction(instruction, offset, table):
    fmt = _instruction_format(instruction)
    values = {}
    if instruction.nzp is not None:
        values["nzp"] = instruction.nzp
    for (kind, field), operand in zip(SIGNATURES[instruction.mnemonic], instruction.operands):
        if kind is OperandKind.REG_OR_IMM5:
            field = "imm5" if isinstance(operand, Immediate) else "sr2"
        if kind is OperandKind.PC_TARGET:
            values[field] = _pc_offset(operand, field, offset, table)
        elif isinstance(operand, Register):
            values[field] = operand.number
        else:
            values[field] = operand.value
    try:
        return pack(fmt, INSTRUCTIONS_BY_MNEMONIC[instruction.mnemonic].opcode, **values)
    except ValueError as error:                     # el parser ya validó los rangos
        raise _EncodeError(DiagnosticKind.IMMEDIATE_RANGE, str(error)) from None


def _encode_fill(directive, offset, table, location, relocations):
    value = directive.value
    if isinstance(value, Immediate):
        return value.value & WORD_MASK
    if isinstance(value, ExternalName):
        if value not in table.declared_externals:
            raise _EncodeError(DiagnosticKind.EXTERNAL,
                               f"'{value}' no fue declarado con .EXTERNAL")
        relocations.append(Relocation(offset, RelocationKind.EXTERNAL_ABSOLUTE, value.name,
                                      location, value))
        return 0
    if value.name not in table.symbols:
        raise _EncodeError(DiagnosticKind.UNDEFINED_LABEL,
                           f"etiqueta no declarada '{value.name}'")
    address = (table.origin or 0) + table.symbols[value.name]
    if address > WORD_MASK:
        raise _EncodeError(DiagnosticKind.LAYOUT,
                           f"'{value.name}' vale x{address:X}, fuera de la memoria")
    relocations.append(Relocation(offset, RelocationKind.LOCAL_ABSOLUTE, value.name, location))
    return address


def encode(program, table, filename=None):
    """Segunda pasada. Devuelve (EncodedModule o None si hubo errores, diagnósticos)."""
    words, relocations, line_map, diagnostics = [], [], {}, []
    used_externals = set()
    for line in program.lines:
        statement = line.statement
        if line.number not in table.line_offsets:
            continue
        offset = table.line_offsets[line.number]
        location = SourceLocation(filename, line.number)
        try:
            if isinstance(statement, Instruction):
                emitted = [_encode_instruction(statement, offset, table)]
            elif isinstance(statement, FillDirective):
                if isinstance(statement.value, ExternalName):
                    used_externals.add(statement.value)
                emitted = [_encode_fill(statement, offset, table, location, relocations)]
            elif isinstance(statement, BlkwDirective):
                emitted = [0] * statement.count
            elif isinstance(statement, StringzDirective):
                emitted = [ord(char) for char in statement.text] + [0]
            else:                                   # imposible: line_offsets solo tiene estas
                raise AssertionError(f"sentencia inesperada {statement!r}")
        except _EncodeError as error:
            diagnostics.append(Diagnostic(Severity.ERROR, Stage.ENCODER, error.kind,
                                          error.message, filename, line.number, line.source))
            emitted = [0] * size_of(statement)      # mantiene los desplazamientos alineados
        if offset != len(words):                    # defensa: el mapa debe coincidir
            raise AssertionError(f"línea {line.number}: desplazamiento {offset}, "
                                 f"emitido {len(words)}")
        line_map[offset] = line.number
        words.extend(emitted)
    if len(words) != table.size:
        raise AssertionError(f"se emitieron {len(words)} palabras, se esperaban {table.size}")
    for declaration in table.externals:
        if declaration.external not in used_externals:
            diagnostics.append(Diagnostic(
                Severity.WARNING, Stage.ENCODER, DiagnosticKind.UNUSED_EXTERNAL,
                f"'{declaration.external}' se declaró con .EXTERNAL pero no se usa",
                filename, declaration.location.line))
    if any(d.is_error for d in diagnostics):
        return None, tuple(diagnostics)
    return (EncodedModule(tuple(words), tuple(relocations), MappingProxyType(line_map)),
            tuple(diagnostics))
