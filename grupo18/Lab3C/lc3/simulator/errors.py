"""
errors.py - Errores de la CPU LC-3 (fase 5).

Se agregan acá, sin modificar lc3/errors.py, los errores que solo produce la CPU.

  Errores del PROGRAMA (derivan de lc3.errors.LC3ExecutionError; el runner los
  convierte en un resultado con StopReason.ERROR):
    PrivilegeViolationError   RTI ejecutada en modo usuario
    UnknownTrapError          vector TRAP sin servicio
    InvalidInputError         carácter de entrada que no cabe en 8 bits
    UnterminatedStringError   PUTS/PUTSP recorrió toda la memoria sin hallar x0000

  Situaciones de CONTROL (derivan de LC3Error, no son fallos del programa):
    InputExhaustedError       GETC/IN sin entrada disponible
    CPUHaltedError            se pidió ejecutar con la CPU ya detenida

Los de lc3/errors.py (IllegalOpcodeError, DeviceAccessError) también pueden
aparecer durante la ejecución.
"""

from lc3.errors import LC3Error, LC3ExecutionError

__all__ = ["CPUHaltedError", "InputExhaustedError", "InvalidInputError",
           "PrivilegeViolationError", "UnknownTrapError", "UnterminatedStringError"]


class PrivilegeViolationError(LC3ExecutionError):
    def __init__(self, address):
        super().__init__(f"RTI en x{address:04X}: instrucción privilegiada en modo usuario",
                         address)


class UnknownTrapError(LC3ExecutionError):
    def __init__(self, vector, address):
        self.vector = vector
        super().__init__(f"TRAP x{vector:02X} en x{address:04X}: vector sin servicio "
                         f"(definidos: x20-x25)", address)


class InvalidInputError(LC3ExecutionError):
    def __init__(self, char, address):
        self.char = char
        super().__init__(f"entrada {char!r} (código {ord(char)}) en x{address:04X}: un "
                         f"carácter LC-3 debe caber en 8 bits", address)


class UnterminatedStringError(LC3ExecutionError):
    def __init__(self, start, address):
        self.start = start
        super().__init__(f"la cadena que empieza en x{start:04X} no tiene terminador x0000 "
                         f"(TRAP en x{address:04X})", address)


class InputExhaustedError(LC3Error):
    """GETC o IN necesitan un carácter y la consola no tiene más entrada."""

    def __init__(self, address):
        self.address = address
        super().__init__(f"el programa pide entrada en x{address:04X} y no hay más")


class CPUHaltedError(LC3Error):
    """Se pidió ejecutar una instrucción con la CPU detenida por HALT."""
