"""
traps.py - Servicios TRAP del simulador LC-3 (fase 5).

En LC-3 real, TRAP salta a una rutina del sistema operativo cargada en memoria. Acá
no hay sistema operativo en memoria: cada vector estándar se resuelve con una
función del anfitrión, con el mismo efecto visible para el programa.

  vector  servicio  efecto
  x20     GETC      R0 <- un carácter de la entrada (bits 15..8 = 0), sin eco
  x21     OUT       escribe el carácter de R0[7:0]
  x22     PUTS      escribe la cadena que empieza en R0: una PALABRA por carácter
                    (bits 7..0) hasta una palabra x0000
  x23     IN        escribe el mensaje de pedido, lee un carácter, lo escribe (eco)
                    y lo deja en R0
  x24     PUTSP     escribe la cadena empaquetada que empieza en R0: dos caracteres
                    por palabra, primero bits 7..0 y después 15..8, hasta una palabra
                    x0000; un byte en 0 no se escribe (cadena de largo impar)
  x25     HALT      detiene la ejecución

El servicio solo LEE el estado de la CPU y devuelve un TrapOutcome; la CPU aplica
los cambios (salida, R0, R7, detención) recién cuando el servicio terminó bien. La
única acción externa de un servicio es consumir entrada con console.read_char():
eso no se puede deshacer si después algo falla (ver cpu.py, ATOMICIDAD).

DIFERENCIAS DELIBERADAS CON UN LC-3 CON SISTEMA OPERATIVO (documentadas)
  - Cada TRAP cuenta como UNA instrucción del programa; no se ejecutan ni cuentan
    instrucciones de sistema operativo.
  - Los servicios no modifican N/Z/P. En la máquina real los cambiaría la rutina del
    sistema operativo (el benchmark no depende de N/Z/P después de un TRAP).
  - Un vector sin servicio es un error (UnknownTrapError), no un salto a la tabla
    de vectores.
  - Sin entrada disponible, GETC/IN lanzan InputExhaustedError (una máquina real
    esperaría una tecla); opcionalmente `eof_value` devuelve un valor fijo.
  - HALT no escribe ninguna leyenda salvo que se indique `halt_message` (el sistema
    operativo de referencia escribe un aviso de detención).
  - IN lee primero y escribe después el mensaje y el eco: con una consola en
    memoria la salida es la misma, y si no hay entrada no se escribe nada.
"""

from dataclasses import dataclass
from typing import Optional

from lc3.isa import (
    MEMORY_WORDS,
    TRAP_GETC,
    TRAP_HALT,
    TRAP_IN,
    TRAP_OUT,
    TRAP_PUTS,
    TRAP_PUTSP,
    WORD_MASK,
)
from lc3.simulator.console import ConsoleContractError
from lc3.simulator.errors import (
    InputExhaustedError,
    InvalidInputError,
    UnknownTrapError,
    UnterminatedStringError,
)

__all__ = ["DEFAULT_IN_PROMPT", "TrapOutcome", "TrapServices"]

DEFAULT_IN_PROMPT = "\nInput a character> "
_BYTE = 0xFF


@dataclass(frozen=True)
class TrapOutcome:
    """Efecto de un servicio: texto a escribir, nuevo R0 (o None) y si detiene."""
    output: str = ""
    r0: Optional[int] = None
    halt: bool = False


class TrapServices:
    """Resuelve los vectores TRAP estándar usando una consola."""

    def __init__(self, console, in_prompt=DEFAULT_IN_PROMPT, halt_message="",
                 eof_value=None):
        if eof_value is not None and (isinstance(eof_value, bool)
                                      or not isinstance(eof_value, int)
                                      or not 0 <= eof_value <= WORD_MASK):
            raise ValueError(f"eof_value debe ser None o un entero de x0000 a xFFFF, "
                             f"se recibió {eof_value!r}")
        self.console = console
        self.in_prompt = in_prompt
        self.halt_message = halt_message
        self.eof_value = eof_value
        self._services = {
            TRAP_GETC: self._getc, TRAP_OUT: self._out, TRAP_PUTS: self._puts,
            TRAP_IN: self._in, TRAP_PUTSP: self._putsp, TRAP_HALT: self._halt,
        }

    def execute(self, vector, registers, memory, address):
        """Ejecuta el servicio `vector` del TRAP ubicado en `address`. Devuelve TrapOutcome."""
        service = self._services.get(vector)
        if service is None:
            raise UnknownTrapError(vector, address)
        return service(registers, memory, address)

    # --- servicios ----------------------------------------------------------
    def _read(self, address):
        """Lee un carácter validando el contrato de la consola.

        None -> fin de entrada; str de largo 1 -> el carácter; cualquier otra cosa ->
        ConsoleContractError (defecto de la consola, no del programa). Un carácter
        de más de 8 bits es InvalidInputError (dato que el programa no puede recibir).
        """
        char = self.console.read_char()
        if char is None:
            if self.eof_value is None:
                raise InputExhaustedError(address)
            return None, self.eof_value
        if not isinstance(char, str):
            raise ConsoleContractError(
                f"read_char() debe devolver un str de un carácter o None, devolvió "
                f"{type(char).__name__} ({char!r})")
        if len(char) != 1:
            raise ConsoleContractError(
                f"read_char() debe devolver UN carácter, devolvió una cadena de largo "
                f"{len(char)} ({char!r})")
        if ord(char) > _BYTE:
            raise InvalidInputError(char, address)
        return char, ord(char)

    def _getc(self, registers, memory, address):
        _char, code = self._read(address)
        return TrapOutcome(r0=code)

    def _in(self, registers, memory, address):
        char, code = self._read(address)
        return TrapOutcome(output=self.in_prompt + (char or ""), r0=code)

    def _out(self, registers, memory, address):
        return TrapOutcome(output=chr(registers.read(0) & _BYTE))

    def _words_until_zero(self, start, address, memory):
        words, current = [], start
        for _ in range(MEMORY_WORDS):
            word = memory.read(current)
            if word == 0:
                return words
            words.append(word)
            current = (current + 1) & WORD_MASK
        raise UnterminatedStringError(start, address)

    def _puts(self, registers, memory, address):
        words = self._words_until_zero(registers.read(0), address, memory)
        return TrapOutcome(output="".join(chr(w & _BYTE) for w in words))

    def _putsp(self, registers, memory, address):
        chars = []
        for word in self._words_until_zero(registers.read(0), address, memory):
            for byte in (word & _BYTE, word >> 8):
                if byte:
                    chars.append(chr(byte))
        return TrapOutcome(output="".join(chars))

    def _halt(self, registers, memory, address):
        return TrapOutcome(output=self.halt_message, halt=True)
