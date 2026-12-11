"""
memory.py - Memoria del modo LC-3 de Lab3C. Fase 2.

Características (LC-3, apéndice A):
  - 65.536 PALABRAS de 16 bits (x0000 a xFFFF), inicializadas en cero.
  - Direccionamiento por PALABRA: cada dirección nombra una palabra completa.
    No hay bytes, ni endianness, ni alineación.
  - Se registra qué direcciones fueron escritas (métrica de memoria usada).

Es independiente de simulator/memory.py: aquella memoria tiene 65.536 BYTES, que
solo alcanzan para 32.768 palabras (x0000..x7FFF), y LC-3 usa todo el espacio de
16 bits (por ejemplo, la pila de usuario bajo xFE00).

Este módulo NO calcula direcciones: el envolvimiento módulo 2^16 de PC + offset o
R + offset lo hace la CPU. Por eso una dirección fuera de x0000..xFFFF es un error
de USO (ValueError), no del programa.

REGIÓN DE DISPOSITIVOS (xFE00..xFFFF)
-------------------------------------
En LC-3 real esa región contiene registros de dispositivo (teclado, pantalla,
MCR). El modo LC-3 no emula dispositivos; la política decide qué pasa al acceder:

  DevicePolicy.ERROR  (por defecto) leer o escribir ahí lanza DeviceAccessError,
                      un error de EJECUCIÓN. Hace visible, por ejemplo, una pila
                      que arrancó con R6 = 0 y cayó en xFFF9..xFFFF.
  DevicePolicy.FLAT   la región se comporta como memoria común.

Representación: array('H') de 65.536 elementos (131.072 bytes en el anfitrión).
"""

from array import array
from enum import Enum

from lc3.errors import DeviceAccessError
from lc3.isa import DEVICE_REGION_END, DEVICE_REGION_START, MEMORY_WORDS, WORD_MASK

__all__ = ["DevicePolicy", "LC3Memory"]


class DevicePolicy(Enum):
    """Qué pasa al acceder a la región de dispositivos (xFE00..xFFFF)."""
    ERROR = "error"
    FLAT = "flat"


def _check_int(name, value):
    # bool es subclase de int en Python; se rechaza explícitamente.
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} debe ser un entero, se recibió {type(value).__name__} "
                        f"({value!r})")


def _check_address(address):
    _check_int("La dirección", address)
    if not 0 <= address <= WORD_MASK:
        raise ValueError(f"dirección {address} fuera de rango (válido: x0000-x{WORD_MASK:04X})")


def _in_device_region(address):
    return DEVICE_REGION_START <= address <= DEVICE_REGION_END


class LC3Memory:
    """Memoria de 65.536 palabras de 16 bits, direccionada por palabra."""

    SIZE = MEMORY_WORDS

    def __init__(self, device_policy=DevicePolicy.ERROR):
        if not isinstance(device_policy, DevicePolicy):
            raise TypeError(f"device_policy debe ser un DevicePolicy, se recibió "
                            f"{device_policy!r}")
        self._device_policy = device_policy
        self._words = array("H", bytes(2 * self.SIZE))     # todas en cero
        self._written = set()

    # ------------------------------------------------------------------
    # Propiedades
    # ------------------------------------------------------------------
    @property
    def size(self):
        """Cantidad total de palabras."""
        return len(self._words)

    @property
    def device_policy(self):
        return self._device_policy

    @property
    def words_written(self):
        """Cantidad de direcciones DISTINTAS que recibieron una escritura (incluida la carga)."""
        return len(self._written)

    @property
    def written_addresses(self):
        """Copia inmutable del conjunto de direcciones escritas."""
        return frozenset(self._written)

    # ------------------------------------------------------------------
    # Acceso del programa (lo usa la CPU)
    # ------------------------------------------------------------------
    def _check_device(self, address, access):
        if self._device_policy is DevicePolicy.ERROR and _in_device_region(address):
            raise DeviceAccessError(address, access)

    def read(self, address):
        """Devuelve la palabra (0..xFFFF) de `address`."""
        _check_address(address)
        self._check_device(address, "lectura")
        return self._words[address]

    def write(self, address, value):
        """Escribe `value` limitado a 16 bits en `address`.

        El valor se enmascara (igual que la memoria nativa), porque la CPU puede
        entregar resultados intermedios sin recortar.
        """
        _check_address(address)
        _check_int("El valor", value)
        self._check_device(address, "escritura")
        self._words[address] = value & WORD_MASK
        self._written.add(address)

    # ------------------------------------------------------------------
    # Carga de un segmento (la usa el runner, no el programa)
    # ------------------------------------------------------------------
    def load(self, origin, words):
        """Copia `words` desde `origin`. Todo se valida ANTES de escribir.

        A diferencia de write(), cada palabra debe estar en 0..xFFFF: un valor fuera
        de rango indica un defecto del ensamblador o del enlazador y no se recorta.
        Un segmento que no entra hasta xFFFF, o que toca la región de dispositivos
        con la política ERROR, es un error de uso (ValueError): no se escribe nada.
        """
        _check_address(origin)
        words = list(words)
        for index, value in enumerate(words):
            _check_int(f"La palabra {index}", value)
            if not 0 <= value <= WORD_MASK:
                raise ValueError(f"la palabra {index} ({value}) no está en x0000-xFFFF")
        end = origin + len(words)              # primera dirección libre
        if end > self.SIZE:
            raise ValueError(f"el segmento ({len(words)} palabras) no cabe desde "
                             f"x{origin:04X}: la memoria termina en x{self.SIZE - 1:04X}")
        if (self._device_policy is DevicePolicy.ERROR and words
                and end - 1 >= DEVICE_REGION_START):
            raise ValueError(f"el segmento x{origin:04X}-x{end - 1:04X} toca la región de "
                             f"dispositivos (xFE00-xFFFF)")
        for offset, value in enumerate(words):
            self._words[origin + offset] = value
            self._written.add(origin + offset)
