"""
registers.py - Banco de registros de la CPU LC-3 (fase 5).

  R0..R7   ocho registros generales de 16 bits. Por convención R6 es el puntero de
           pila (SP) y R7 el registro de enlace (LR): JSR, JSRR y TRAP escriben el
           retorno en R7. Fuera de eso no tienen comportamiento especial.
  PC       dirección (de PALABRA) de la próxima instrucción, 16 bits.
  N/Z/P    códigos de condición: siempre exactamente uno activo.

Todos los valores se guardan como patrones sin signo de 16 bits (0..xFFFF). write()
y el setter de pc recortan a 16 bits: así se obtiene la aritmética modular de
complemento a dos (x7FFF + 1 = x8000). Interpretar con signo es tarea de quien lee
(ver to_signed).

ESTADO INICIAL (al construir): R0..R7 = 0, PC = 0, condición Z. La CPU y el runner
fijan después el PC de entrada y el valor inicial de R6.

Este módulo es del modo LC-3: no usa el banco de registros nativo.
"""

from enum import Enum

from lc3.isa import NZP_N, NZP_P, NZP_Z, REGISTER_COUNT, WORD_MASK

__all__ = ["Condition", "LC3Registers", "to_signed"]

_SIGN_BIT = 0x8000


class Condition(Enum):
    """Código de condición activo. `value` es su bit en la máscara nzp de BR."""
    N = NZP_N
    Z = NZP_Z
    P = NZP_P


def to_signed(value):
    """Patrón de 16 bits interpretado en complemento a dos. xFFFF -> -1."""
    value &= WORD_MASK
    return value - 0x10000 if value & _SIGN_BIT else value


def _check_int(name, value):
    # bool es subclase de int en Python; se rechaza explícitamente.
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} debe ser un entero, se recibió {type(value).__name__} ({value!r})")


class LC3Registers:
    """R0..R7, PC y la condición N/Z/P."""

    def __init__(self):
        self._r = [0] * REGISTER_COUNT
        self._pc = 0
        self._condition = Condition.Z

    # --- registros generales ------------------------------------------
    def read(self, index):
        """Valor (0..xFFFF) del registro `index` (0..7)."""
        self._check_index(index)
        return self._r[index]

    def write(self, index, value):
        """Escribe `value` recortado a 16 bits. No toca la condición."""
        self._check_index(index)
        _check_int("El valor", value)
        self._r[index] = value & WORD_MASK

    def values(self):
        """Tupla (R0, ..., R7)."""
        return tuple(self._r)

    @staticmethod
    def _check_index(index):
        _check_int("El índice de registro", index)
        if not 0 <= index < REGISTER_COUNT:
            raise ValueError(f"registro inexistente R{index} (válidos: R0..R7)")

    # --- PC --------------------------------------------------------------
    @property
    def pc(self):
        return self._pc

    @pc.setter
    def pc(self, value):
        _check_int("El PC", value)
        self._pc = value & WORD_MASK

    # --- condición ---------------------------------------------------------
    @property
    def condition(self):
        """Condition activa (N, Z o P)."""
        return self._condition

    @condition.setter
    def condition(self, value):
        if not isinstance(value, Condition):
            raise TypeError(f"la condición debe ser un Condition, se recibió {value!r}")
        self._condition = value

    @property
    def nzp(self):
        """Máscara de 3 bits de la condición (n=4, z=2, p=1), comparable con la de BR."""
        return self._condition.value

    def set_condition_from(self, value):
        """Fija N, Z o P según el resultado de 16 bits `value` (complemento a dos)."""
        _check_int("El valor", value)
        value &= WORD_MASK
        if value == 0:
            self._condition = Condition.Z
        elif value & _SIGN_BIT:
            self._condition = Condition.N
        else:
            self._condition = Condition.P

    def __repr__(self):
        regs = " ".join(f"R{i}=x{v:04X}" for i, v in enumerate(self._r))
        return f"LC3Registers({regs} PC=x{self._pc:04X} {self._condition.name})"
