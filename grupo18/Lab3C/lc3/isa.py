"""
isa.py - Definición única de la ISA LC-3 (modo LC-3 de Lab3C). Fase 2.

Es la fuente de verdad que compartirán el decodificador, la CPU y el futuro
ensamblador del modo LC-3. Contiene SOLO definiciones: no ejecuta nada.

Es independiente de la ISA nativa (simulator/isa.py), que no importa: LC-3 tiene
otra unidad de dirección (la PALABRA), opcodes de 4 bits y otra tabla de
instrucciones. Las utilidades de bits están en lc3/bits.py.

Contenido:
  1. Constantes de arquitectura y mapa de memoria.
  2. Banderas N/Z/P y vectores TRAP.
  3. Perfil de arquitectura (LC-3 de 2.ª edición) y sus diferencias conocidas.
  4. Formatos de instrucción y sus campos de bits.
  5. Tabla de instrucciones y pseudoinstrucciones.

Lo que NO está acá, a propósito:
  - Cómo se ejecuta cada instrucción (CPU, fase 5) ni los servicios TRAP.
  - El valor inicial de R6: es configurable y lo define el runner (fase 5).
  - La sintaxis del ensamblador (sufijos de BR, literales): fase 3.

REFERENCIA: Patt y Patel, "Introduction to Computing Systems", apéndice A
(2.ª y 3.ª edición).
"""

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Mapping, Optional, Tuple

from lc3.bits import BitField

# ----------------------------------------------------------------------
# 1. Constantes de arquitectura y mapa de memoria
# ----------------------------------------------------------------------
WORD_BITS = 16
WORD_MASK = (1 << WORD_BITS) - 1        # 0xFFFF
OPCODE_BITS = 4

REGISTER_COUNT = 8                      # R0..R7
STACK_REGISTER = 6                      # R6: puntero de pila (solo convención)
LINK_REGISTER = 7                       # R7: JSR y JSRR guardan aquí el retorno

MEMORY_WORDS = 1 << WORD_BITS           # 65.536 PALABRAS de 16 bits (x0000..xFFFF)
PC_INCREMENT = 1                        # una instrucción ocupa UNA palabra

# Mapa de memoria de LC-3 (apéndice A). Solo se definen los límites que usa
# el modo LC-3: dónde empiezan los programas de usuario y la región de los
# registros de dispositivo.
USER_SPACE_START = 0x3000               # primera dirección para programas de usuario
USER_SPACE_END = 0xFDFF                 # última dirección para programas de usuario
DEVICE_REGION_START = 0xFE00            # registros de dispositivo: xFE00..xFFFF
DEVICE_REGION_END = 0xFFFF

# ----------------------------------------------------------------------
# 2. Banderas y vectores TRAP
# ----------------------------------------------------------------------
# Máscara NZP de BR (bits 11..9 de la instrucción): bit 2 = n, 1 = z, 0 = p.
# Los valores coinciden con los de la ISA nativa, pero se definen acá para no
# depender de ella.
NZP_N = 0b100
NZP_Z = 0b010
NZP_P = 0b001

TRAP_GETC = 0x20
TRAP_OUT = 0x21
TRAP_PUTS = 0x22
TRAP_IN = 0x23
TRAP_PUTSP = 0x24
TRAP_HALT = 0x25

# Nombre de cada vector estándar (los alias del ensamblador LC-3).
TRAP_NAMES = MappingProxyType({
    TRAP_GETC: "GETC",
    TRAP_OUT: "OUT",
    TRAP_PUTS: "PUTS",
    TRAP_IN: "IN",
    TRAP_PUTSP: "PUTSP",
    TRAP_HALT: "HALT",
})


# ----------------------------------------------------------------------
# 3. Perfil de arquitectura
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class ArchitectureProfile:
    """Reglas de ejecución que NO son iguales en todas las referencias de LC-3.

    Es el único lugar donde se fijan. Si la cátedra usara otra referencia, se
    cambian acá; no hay selector de ediciones (decisión de la fase 3).
    """
    name: str
    lea_sets_cc: bool
    trap_writes_r7: bool


# Perfil adoptado: LC-3 de 2.ª edición. Se eligió porque el benchmark de la
# cátedra da por hecho que TRAP pisa R7 (encabezado de g19). Adoptarlo NO
# garantiza compatibilidad con todas las ediciones de LC-3.
#
# Diferencias conocidas con la 3.ª edición (NO emuladas):
#   - LEA no fija N/Z/P.
#   - TRAP no escribe R7: pasa a modo supervisor, apila PC y PSR en la pila del
#     sistema y el servicio vuelve con RTI.
# DECISIÓN PENDIENTE: confirmar qué referencia usa el simulador de la cátedra.
LC3_PROFILE = ArchitectureProfile(
    name="LC-3, 2.ª edición",
    lea_sets_cc=True,
    trap_writes_r7=True,
)


# ----------------------------------------------------------------------
# 4. Formatos de instrucción y campos
# ----------------------------------------------------------------------
class InstructionFormat(Enum):
    """Formatos de LC-3 (de izquierda a derecha, del bit 15 al bit 0)."""
    OPERATE_REG = "OPERATE_REG"    # [OP:4][DR:3][SR1:3][0][00][SR2:3]       ADD AND
    OPERATE_IMM = "OPERATE_IMM"    # [OP:4][DR:3][SR1:3][1][IMM5:5]          ADD AND
    NOT = "NOT"                    # [OP:4][DR:3][SR:3][111111]              NOT
    BRANCH = "BRANCH"              # [OP:4][N][Z][P][PCOFFSET9:9]            BR
    PC_RELATIVE = "PC_RELATIVE"    # [OP:4][REG:3][PCOFFSET9:9]              LD LDI LEA ST STI
    BASE_OFFSET = "BASE_OFFSET"    # [OP:4][REG:3][BASE:3][OFFSET6:6]        LDR STR
    JUMP = "JUMP"                  # [OP:4][000][BASE:3][000000]             JMP (RET)
    JSR = "JSR"                    # [OP:4][1][PCOFFSET11:11]                JSR
    JSRR = "JSRR"                  # [OP:4][0][00][BASE:3][000000]           JSRR
    TRAP = "TRAP"                  # [OP:4][0000][TRAPVECT8:8]               TRAP
    RTI = "RTI"                    # [OP:4][000000000000]                    RTI


# Campos con signo (se extienden con signo al decodificar).
SIGNED_FIELDS = frozenset({"imm5", "offset6", "pcoffset9", "pcoffset11"})

# Prefijo de los campos que el hardware no interpreta. El ensamblador escribe
# en ellos el valor de `fixed`; el decodificador los IGNORA, como el hardware.
UNUSED_PREFIX = "unused"


@dataclass(frozen=True)
class FormatSpec:
    """Campos de un formato y los valores fijos que lo identifican.

    fields  tupla de BitField de mayor a menor bit; cubre exactamente 16 bits
    fixed   nombre de campo -> valor que escribe el ensamblador. Los campos
            `mode` distinguen formatos que comparten opcode (ADD/AND registro o
            inmediato, JSR o JSRR); los `unused*` llevan el valor canónico.
    """
    fields: Tuple[BitField, ...]
    fixed: Mapping[str, int]

    def field(self, name):
        """BitField `name` de este formato. KeyError si no existe."""
        for field in self.fields:
            if field.name == name:
                return field
        raise KeyError(f"el formato no tiene un campo '{name}'")

    @property
    def operand_fields(self):
        """Campos que llevan operandos: ni opcode, ni `mode`, ni `unused*`."""
        return tuple(f for f in self.fields
                     if f.name not in ("opcode", "mode")
                     and not f.name.startswith(UNUSED_PREFIX))


OPCODE_FIELD = BitField("opcode", WORD_BITS - 1, WORD_BITS - OPCODE_BITS)    # 15..12


def _check_layout(owner, fields):
    """Comprueba que `fields` cubra los 16 bits de mayor a menor, sin huecos."""
    names = [field.name for field in fields]
    if len(set(names)) != len(names):
        raise ValueError(f"{owner}: hay nombres de campo repetidos: {names}")
    expected_high = WORD_BITS - 1
    for field in fields:
        if field.high != expected_high:
            raise ValueError(f"{owner}: el campo '{field.name}' ({field.high}..{field.low}) "
                             f"debía empezar en el bit {expected_high}")
        expected_high = field.low - 1
    if expected_high != -1:
        raise ValueError(f"{owner}: los bits {expected_high}..0 no pertenecen a ningún campo")
    if fields[0] != OPCODE_FIELD:
        raise ValueError(f"{owner}: el primer campo debe ser el opcode 15..12")


def _build_formats(layouts):
    """Construye y VALIDA la tabla formato -> FormatSpec (al importar)."""
    if set(layouts) != set(InstructionFormat):
        raise ValueError("FORMATS debe describir exactamente los formatos de InstructionFormat")
    table = {}
    for fmt, (specs, fixed) in layouts.items():
        fields = tuple(BitField(*spec) for spec in specs)
        _check_layout(fmt.name, fields)
        by_name = {field.name: field for field in fields}
        for name, value in fixed.items():
            if name not in by_name:
                raise ValueError(f"{fmt.name}: valor fijo para un campo inexistente '{name}'")
            if not 0 <= value < (1 << by_name[name].width):
                raise ValueError(f"{fmt.name}: el valor fijo de '{name}' no cabe en el campo")
        for field in fields:
            if (field.name == "mode" or field.name.startswith(UNUSED_PREFIX)) \
                    and field.name not in fixed:
                raise ValueError(f"{fmt.name}: el campo '{field.name}' necesita un valor fijo")
        table[fmt] = FormatSpec(fields, MappingProxyType(dict(fixed)))
    return MappingProxyType(table)


_F = InstructionFormat
_OP = ("opcode", 15, 12)

# Fuente única de la posición de los campos: (nombre, bit alto, bit bajo).
FORMATS = _build_formats({
    _F.OPERATE_REG: ((_OP, ("dr", 11, 9), ("sr1", 8, 6), ("mode", 5, 5),
                      ("unused", 4, 3), ("sr2", 2, 0)),
                     {"mode": 0, "unused": 0}),
    _F.OPERATE_IMM: ((_OP, ("dr", 11, 9), ("sr1", 8, 6), ("mode", 5, 5), ("imm5", 4, 0)),
                     {"mode": 1}),
    _F.NOT:         ((_OP, ("dr", 11, 9), ("sr1", 8, 6), ("unused", 5, 0)),
                     {"unused": 0b111111}),
    _F.BRANCH:      ((_OP, ("nzp", 11, 9), ("pcoffset9", 8, 0)), {}),
    _F.PC_RELATIVE: ((_OP, ("reg", 11, 9), ("pcoffset9", 8, 0)), {}),
    _F.BASE_OFFSET: ((_OP, ("reg", 11, 9), ("base", 8, 6), ("offset6", 5, 0)), {}),
    _F.JUMP:        ((_OP, ("unused_high", 11, 9), ("base", 8, 6), ("unused_low", 5, 0)),
                     {"unused_high": 0, "unused_low": 0}),
    _F.JSR:         ((_OP, ("mode", 11, 11), ("pcoffset11", 10, 0)), {"mode": 1}),
    _F.JSRR:        ((_OP, ("mode", 11, 11), ("unused_high", 10, 9), ("base", 8, 6),
                      ("unused_low", 5, 0)),
                     {"mode": 0, "unused_high": 0, "unused_low": 0}),
    _F.TRAP:        ((_OP, ("unused", 11, 8), ("trapvect8", 7, 0)), {"unused": 0}),
    _F.RTI:         ((_OP, ("unused", 11, 0)), {"unused": 0}),
})


# ----------------------------------------------------------------------
# 5. Instrucciones
# ----------------------------------------------------------------------
class ConditionEffect(Enum):
    """Cómo afecta una instrucción a N/Z/P."""
    NONE = "NONE"                   # no las modifica
    RESULT = "RESULT"               # según el valor escrito en el registro destino
    PROFILE = "PROFILE"             # lo decide LC3_PROFILE (solo LEA)


@dataclass(frozen=True)
class InstructionSpec:
    """Definición única de una instrucción LC-3.

    formats  formatos posibles. ADD y AND tienen dos (registro e inmediato),
             distinguidos por el bit 5 (`mode`). JSR y JSRR comparten opcode y
             se distinguen por el bit 11 (`mode`).
    """
    mnemonic: str
    opcode: int
    formats: Tuple[InstructionFormat, ...]
    condition: ConditionEffect

    def __post_init__(self):
        if not 0 <= self.opcode < (1 << OPCODE_BITS):
            raise ValueError(f"{self.mnemonic}: el opcode {self.opcode} no cabe en "
                             f"{OPCODE_BITS} bits")
        if not self.formats:
            raise ValueError(f"{self.mnemonic}: no tiene formato")


_N, _R, _E = ConditionEffect.NONE, ConditionEffect.RESULT, ConditionEffect.PROFILE
_OPERATE = (_F.OPERATE_REG, _F.OPERATE_IMM)

INSTRUCTIONS = (
    InstructionSpec("BR",   0b0000, (_F.BRANCH,), _N),
    InstructionSpec("ADD",  0b0001, _OPERATE, _R),
    InstructionSpec("LD",   0b0010, (_F.PC_RELATIVE,), _R),
    InstructionSpec("ST",   0b0011, (_F.PC_RELATIVE,), _N),
    InstructionSpec("JSR",  0b0100, (_F.JSR,), _N),
    InstructionSpec("JSRR", 0b0100, (_F.JSRR,), _N),
    InstructionSpec("AND",  0b0101, _OPERATE, _R),
    InstructionSpec("LDR",  0b0110, (_F.BASE_OFFSET,), _R),
    InstructionSpec("STR",  0b0111, (_F.BASE_OFFSET,), _N),
    InstructionSpec("RTI",  0b1000, (_F.RTI,), _N),
    InstructionSpec("NOT",  0b1001, (_F.NOT,), _R),
    InstructionSpec("LDI",  0b1010, (_F.PC_RELATIVE,), _R),
    InstructionSpec("STI",  0b1011, (_F.PC_RELATIVE,), _N),
    InstructionSpec("JMP",  0b1100, (_F.JUMP,), _N),
    InstructionSpec("LEA",  0b1110, (_F.PC_RELATIVE,), _E),
    InstructionSpec("TRAP", 0b1111, (_F.TRAP,), _N),
)

RESERVED_OPCODE = 0b1101                # sin instrucción: ejecutarlo es un error


def _index_by_mnemonic(specs):
    index = {}
    for spec in specs:
        if spec.mnemonic in index:
            raise ValueError(f"mnemónico repetido en la tabla LC-3: {spec.mnemonic}")
        index[spec.mnemonic] = spec
    return MappingProxyType(index)


def _index_by_opcode(specs):
    """opcode -> tupla de specs (JSR y JSRR comparten 0100)."""
    index = {}
    for spec in specs:
        if spec.opcode == RESERVED_OPCODE:
            raise ValueError(f"{spec.mnemonic} usa el opcode reservado")
        index.setdefault(spec.opcode, []).append(spec)
    missing = set(range(1 << OPCODE_BITS)) - set(index) - {RESERVED_OPCODE}
    if missing:
        raise ValueError(f"opcodes sin instrucción: {sorted(missing)}")
    for opcode, group in index.items():
        if len(group) > 1:
            # Solo se admite compartir opcode si un bit `mode` distingue los formatos.
            modes = [FORMATS[fmt].fixed.get("mode") for spec in group for fmt in spec.formats]
            if None in modes or len(set(modes)) != len(modes):
                raise ValueError(f"el opcode {opcode:04b} se comparte sin un bit de modo distinto")
    return MappingProxyType({opcode: tuple(group) for opcode, group in index.items()})


INSTRUCTIONS_BY_MNEMONIC = _index_by_mnemonic(INSTRUCTIONS)
INSTRUCTIONS_BY_OPCODE = _index_by_opcode(INSTRUCTIONS)


# Pseudoinstrucciones: nombre -> (mnemónico real, valores de campos fijos).
# RET = JMP R7; los alias de TRAP llevan su vector.
PSEUDO_INSTRUCTIONS = MappingProxyType({
    "RET": ("JMP", MappingProxyType({"base": LINK_REGISTER})),
    **{name: ("TRAP", MappingProxyType({"trapvect8": vector}))
       for vector, name in TRAP_NAMES.items()},
})


def sets_condition_codes(mnemonic):
    """True si `mnemonic` actualiza N/Z/P con el perfil LC3_PROFILE.

    Lanza KeyError si el mnemónico no es una instrucción (los alias no lo son).
    """
    effect = INSTRUCTIONS_BY_MNEMONIC[mnemonic].condition
    if effect is ConditionEffect.PROFILE:
        return LC3_PROFILE.lea_sets_cc
    return effect is ConditionEffect.RESULT


def format_of(spec, word) -> Optional[InstructionFormat]:
    """Formato de `word` entre los de `spec`, o None si su bit `mode` no corresponde.

    Un formato sin campo `mode` siempre corresponde. Con campo `mode` (ADD/AND
    registro o inmediato, JSR o JSRR), el bit de la palabra debe valer el fijo.
    """
    for fmt in spec.formats:
        format_spec = FORMATS[fmt]
        if "mode" in format_spec.fixed:
            mode = format_spec.field("mode")
            if (word >> mode.low) & 1 != format_spec.fixed["mode"]:
                continue
        return fmt
    return None
