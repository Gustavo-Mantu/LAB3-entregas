"""
console.py - Entrada y salida del simulador LC-3 (fase 5).

La CPU nunca usa input() ni print(): habla con un objeto "consola" que cumple este
protocolo (cualquier objeto con estos dos métodos sirve):

  read_char() -> str | None   UN carácter (str de largo 1), o None si no hay más
                              entrada. Cualquier otro valor viola el contrato y
                              produce ConsoleContractError.
  write(text: str) -> None    escribe texto. Si lanza una excepción, la CPU la
                              propaga y la instrucción no se completa.

BufferedConsole es la implementación en memoria: la entrada se inyecta como texto
(y se puede agregar más con feed()) y la salida se acumula en `output`. Es la que
usan las pruebas y el runner. Una consola de terminal o una de interfaz gráfica
podrán implementar el mismo protocolo en fases posteriores.
"""

from collections import deque
from typing import Optional, Protocol

from lc3.errors import LC3Error

__all__ = ["BufferedConsole", "Console", "ConsoleContractError"]


class ConsoleContractError(LC3Error):
    """Una consola devolvió algo que no cumple el protocolo (por ejemplo, read_char()
    devolvió un número, una cadena vacía o varios caracteres).

    Es un defecto de la IMPLEMENTACIÓN de la consola, no del programa LC-3: no deriva
    de LC3ExecutionError, así que run() no lo convierte en StopReason.ERROR sino que
    lo propaga a quien llamó.
    """


class Console(Protocol):
    """Protocolo de E/S de la CPU LC-3."""

    def read_char(self) -> Optional[str]:
        ...

    def write(self, text: str) -> None:
        ...


class BufferedConsole:
    """Consola en memoria: entrada inyectada y salida capturada."""

    def __init__(self, input_text=""):
        self._input = deque()                  # popleft() en O(1)
        self._output = []
        self.feed(input_text)

    def feed(self, text):
        """Agrega `text` al final de la entrada pendiente."""
        if not isinstance(text, str):
            raise TypeError(f"la entrada debe ser texto, se recibió {type(text).__name__}")
        self._input.extend(text)

    def read_char(self):
        return self._input.popleft() if self._input else None

    def write(self, text):
        if not isinstance(text, str):
            raise TypeError(f"la salida debe ser texto, se recibió {type(text).__name__}")
        self._output.append(text)

    @property
    def output(self):
        """Todo lo escrito hasta ahora."""
        return "".join(self._output)

    @property
    def pending_input(self):
        """Entrada que todavía no se leyó."""
        return "".join(self._input)
