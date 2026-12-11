"""
image.py - Resultado del linker LC-3: LinkedImage (fase 4).

Una LinkedImage es una imagen de memoria CONTIGUA y completamente resuelta:
`words[i]` va en la dirección `origin + i`. No queda ninguna referencia pendiente.
Es inmutable y se valida al construirse.

Además de las palabras, conserva lo necesario para inspeccionar el enlace: dónde
quedó cada módulo, la tabla global de símbolos (módulo, etiqueta) -> dirección, el
grafo de dependencias resuelto, cada relocalización aplicada (valor anterior y
nuevo) y las advertencias.
"""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping, Optional, Tuple

from lc3.isa import MEMORY_WORDS, WORD_MASK
from lc3.object_module import ObjectModule, RelocationKind, SourceLocation

__all__ = ["AppliedRelocation", "LinkedImage", "PlacedModule"]


@dataclass(frozen=True)
class PlacedModule:
    """Un módulo ubicado en la imagen."""
    name: str
    base: int
    module: ObjectModule

    @property
    def size(self):
        return self.module.size

    @property
    def end(self):
        """Primera dirección después del módulo (exclusiva)."""
        return self.base + self.module.size

    @property
    def orig_ignored(self):
        """True si el módulo tenía .ORIG y quedó en otra dirección."""
        return self.module.origin is not None and self.module.origin != self.base

    def contains(self, address):
        return self.base <= address < self.end


@dataclass(frozen=True)
class AppliedRelocation:
    """Una relocalización ya aplicada.

    address         dirección de la palabra modificada (base + offset)
    target_address  dirección de la etiqueta destino; es el valor final escrito
    before / after  valor de la palabra en el módulo objeto y en la imagen
    """
    module: str
    offset: int
    address: int
    kind: RelocationKind
    symbol: str
    target_module: str
    target_label: str
    target_address: int
    before: int
    after: int
    location: SourceLocation


def _frozen(mapping):
    return MappingProxyType(dict(mapping))


@dataclass(frozen=True)
class LinkedImage:
    """Imagen enlazada (ver el docstring del módulo).

    root          nombre del módulo raíz
    origin        primera dirección de la imagen
    words         palabras finales desde `origin`
    modules       módulos ubicados, en orden de memoria (la raíz primero)
    symbols       (módulo, etiqueta) -> dirección, de todos los módulos enlazados. Una
                  etiqueta al final de su módulo vale su `end` (puede ser x10000).
    dependencies  módulo -> tupla de módulos de los que depende (nombres reales)
    relocations   relocalizaciones aplicadas, en orden de memoria
    unreachable   módulos recibidos que no se enlazaron por no ser alcanzables
    warnings      advertencias del enlace
    """
    root: str
    origin: int
    words: Tuple[int, ...]
    modules: Tuple[PlacedModule, ...]
    symbols: Mapping[Tuple[str, str], int]
    dependencies: Mapping[str, Tuple[str, ...]]
    relocations: Tuple["AppliedRelocation", ...]
    unreachable: Tuple[str, ...] = ()
    warnings: tuple = ()

    def __post_init__(self):
        object.__setattr__(self, "words", tuple(self.words))
        object.__setattr__(self, "modules", tuple(self.modules))
        object.__setattr__(self, "symbols", _frozen(self.symbols))
        object.__setattr__(self, "dependencies",
                           _frozen({k: tuple(v) for k, v in self.dependencies.items()}))
        object.__setattr__(self, "relocations", tuple(self.relocations))
        object.__setattr__(self, "unreachable", tuple(self.unreachable))
        object.__setattr__(self, "warnings", tuple(self.warnings))
        if not 0 <= self.origin <= WORD_MASK or self.end > MEMORY_WORDS:
            raise ValueError("la imagen no entra en la memoria LC-3")
        if any(not 0 <= w <= WORD_MASK for w in self.words):
            raise ValueError("la imagen tiene palabras fuera de 16 bits")
        if not self.modules or self.modules[0].name != self.root:
            raise ValueError("la raíz debe ser el primer módulo de la imagen")
        cursor = self.origin
        for placed in self.modules:
            if placed.base != cursor:
                raise ValueError(f"'{placed.name}' no es contiguo al módulo anterior")
            cursor = placed.end
        if cursor != self.end:
            raise ValueError("los módulos no cubren exactamente la imagen")

    # ------------------------------------------------------------------
    @property
    def size(self):
        return len(self.words)

    @property
    def end(self):
        """Primera dirección después de la imagen (exclusiva; puede ser x10000)."""
        return self.origin + len(self.words)

    @property
    def entry(self):
        """Dirección de inicio de ejecución: el comienzo de la raíz."""
        return self.origin

    @property
    def module_map(self):
        """nombre -> PlacedModule."""
        return MappingProxyType({placed.name: placed for placed in self.modules})

    @property
    def local_relocations(self):
        return tuple(r for r in self.relocations if r.kind is RelocationKind.LOCAL_ABSOLUTE)

    @property
    def external_relocations(self):
        return tuple(r for r in self.relocations if r.kind is RelocationKind.EXTERNAL_ABSOLUTE)

    @property
    def resolved_references(self):
        """Nombre externo tal como se escribió -> (módulo destino, etiqueta, dirección)."""
        return MappingProxyType({r.symbol: (r.target_module, r.target_label, r.target_address)
                                 for r in self.external_relocations})

    def address_of(self, module, label):
        """Dirección final de `label` en `module`. KeyError si no existe."""
        return self.symbols[(module, label)]

    def word_at(self, address):
        """Palabra en `address`. IndexError si está fuera de la imagen."""
        if not self.origin <= address < self.end:
            raise IndexError(f"x{address:04X} está fuera de la imagen "
                             f"(x{self.origin:04X}-x{self.end - 1:04X})")
        return self.words[address - self.origin]

    def module_at(self, address) -> Optional[PlacedModule]:
        """Módulo que contiene `address`, o None."""
        for placed in self.modules:
            if placed.contains(address):
                return placed
        return None

    def source_location(self, address) -> Optional[SourceLocation]:
        """Archivo y línea fuente de la palabra en `address`, si se conoce.

        Para .BLKW y .STRINGZ solo la primera palabra tiene línea registrada.
        """
        placed = self.module_at(address)
        if placed is None:
            return None
        line = placed.module.line_map.get(address - placed.base)
        return None if line is None else SourceLocation(placed.module.source, line)
