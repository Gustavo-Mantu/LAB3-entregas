"""
bits.py - Utilidades de bits del modo LC-3 de Lab3C.

Funciones genéricas sobre palabras de 16 bits que comparten la ISA, el
decodificador y el ensamblador LC-3. Se implementan acá para que el modo LC-3 no
dependa de la ISA ni del decodificador nativos (política de reutilización,
verificada por tests/test_lc3_structure.py).

Numeración de bits: el bit 15 es el más significativo y el bit 0 el menos
significativo.
"""

from dataclasses import dataclass

__all__ = ["BitField", "get_bits", "sign_extend", "signed_range", "unsigned_range"]

WORD_BITS = 16


@dataclass(frozen=True)
class BitField:
    """Un campo de bits dentro de una palabra de 16 bits.

    `high` y `low` son los índices de bit (ambos incluidos). Ejemplo: el opcode de
    LC-3 es BitField("opcode", 15, 12), de 4 bits.
    """
    name: str
    high: int
    low: int

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name:
            raise TypeError(f"el nombre de un campo debe ser un texto no vacío, "
                            f"se recibió {self.name!r}")
        for label, value in (("high", self.high), ("low", self.low)):
            # bool es subclase de int en Python; se rechaza explícitamente.
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"campo '{self.name}': {label} debe ser un entero, "
                                f"se recibió {value!r}")
        if not 0 <= self.low <= self.high <= WORD_BITS - 1:
            raise ValueError(f"campo '{self.name}': los límites deben cumplir "
                             f"0 <= low <= high <= {WORD_BITS - 1}, "
                             f"se recibió {self.high}..{self.low}")

    @property
    def width(self):
        """Cantidad de bits del campo."""
        return self.high - self.low + 1


def get_bits(word, high, low):
    """Bits `high`..`low` (ambos incluidos) de `word`, sin signo."""
    return (word >> low) & ((1 << (high - low + 1)) - 1)


def sign_extend(value, bits):
    """Interpreta los `bits` bits inferiores de `value` como entero con signo.

    Ejemplos (5 bits): 0b01111 -> 15, 0b10000 -> -16, 0b11111 -> -1.
    """
    value &= (1 << bits) - 1
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def signed_range(bits):
    """(mínimo, máximo) de un campo con signo de `bits` bits. 5 -> (-16, 15)."""
    return -(1 << (bits - 1)), (1 << (bits - 1)) - 1


def unsigned_range(bits):
    """(mínimo, máximo) de un campo sin signo de `bits` bits. 8 -> (0, 255)."""
    return 0, (1 << bits) - 1
