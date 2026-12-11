"""
object_module.py - Módulo objeto LC-3: contrato entre el ensamblador y el linker.

El ensamblador (lc3/assembler, fase 3) traduce UN archivo a un ObjectModule. El
linker (fase 4) combinará varios ObjectModule. Este archivo es todo lo que el
linker necesita conocer: no debe importar nada de lc3/assembler.

CONTRATO
--------
Direcciones. Todo está en PALABRAS y es RELATIVO al inicio del módulo: la palabra
`words[i]` ocupa la dirección `base + i`, donde `base` es la dirección que el linker
elija para el módulo. `symbols[nombre]` es un desplazamiento en ese mismo sentido.

  origin           dirección del .ORIG, o None si el módulo es reubicable (no tiene
                   .ORIG). Es una preferencia: el linker decide si la respeta.
  assembled_base   origin, o 0 si es reubicable. Es la base con la que se calcularon
                   las palabras que contienen direcciones absolutas.

Código independiente de la posición. Los campos PC-relativos (BR, JSR, LD, LDI, LEA,
ST, STI) solo apuntan a etiquetas del MISMO módulo, así que su codificación no
cambia al mover el módulo entero. Lo único que depende de la base son las palabras
listadas en `relocations`:

  LOCAL_ABSOLUTE     `.FILL etiqueta_local`. La palabra vale
                     assembled_base + symbols[symbol]. El linker debe sumarle
                     (base_final - assembled_base), módulo 2^16.
  EXTERNAL_ABSOLUTE  `.FILL MODULO-ETIQUETA`. La palabra vale 0 (no resuelta). El
                     linker debe escribir la dirección absoluta de `external`.

Una referencia externa como operando de una instrucción (LD, BR, JSR...) NO se
admite: el ensamblador la rechaza con un error (habría que relocalizar un campo
PC-relativo con control de rango, y el benchmark no lo necesita).

Externos. `externals` son las declaraciones .EXTERNAL (en orden, sin repetidos);
`pending_references` son los usos que el linker debe resolver. Resolver el módulo
(nombre de archivo, prefijo gNN_, mayúsculas) es tarea del linker: acá solo se
separa el texto en `module` y `label` por el PRIMER guion.

`line_map` asocia cada desplazamiento con una palabra emitida a su línea fuente;
`warnings` son las advertencias del ensamblado. Todo el objeto es inmutable y se
valida al construirlo.
"""

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Mapping, Optional, Tuple

from lc3.errors import Diagnostic
from lc3.isa import MEMORY_WORDS, WORD_MASK

__all__ = [
    "ExternalDeclaration",
    "ExternalName",
    "ObjectModule",
    "Relocation",
    "RelocationKind",
    "SourceLocation",
]


@dataclass(frozen=True)
class SourceLocation:
    """Archivo (o None) y número de línea desde 1."""
    filename: Optional[str]
    line: int


@dataclass(frozen=True)
class ExternalName:
    """Nombre calificado MODULO-ETIQUETA, separado por el primer guion."""
    module: str
    label: str

    @property
    def name(self):
        return f"{self.module}-{self.label}"

    def __str__(self):
        return self.name


@dataclass(frozen=True)
class ExternalDeclaration:
    """Una directiva .EXTERNAL."""
    external: ExternalName
    location: SourceLocation


class RelocationKind(Enum):
    LOCAL_ABSOLUTE = "local-absoluta"
    EXTERNAL_ABSOLUTE = "externa-absoluta"


@dataclass(frozen=True)
class Relocation:
    """Una palabra cuyo valor depende de dónde se ubiquen los módulos.

    offset    desplazamiento de la palabra dentro del módulo
    symbol    etiqueta local (LOCAL_ABSOLUTE) o nombre calificado (EXTERNAL_ABSOLUTE)
    external  el nombre separado, solo en EXTERNAL_ABSOLUTE
    """
    offset: int
    kind: RelocationKind
    symbol: str
    location: SourceLocation
    external: Optional[ExternalName] = None


def _frozen_mapping(value):
    return MappingProxyType(dict(value))


@dataclass(frozen=True)
class ObjectModule:
    """Resultado de ensamblar un archivo LC-3 (ver el contrato del módulo)."""
    name: str
    source: Optional[str]
    origin: Optional[int]
    words: Tuple[int, ...]
    symbols: Mapping[str, int]
    externals: Tuple[ExternalDeclaration, ...]
    relocations: Tuple[Relocation, ...]
    line_map: Mapping[int, int]
    warnings: Tuple[Diagnostic, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "words", tuple(self.words))
        object.__setattr__(self, "symbols", _frozen_mapping(self.symbols))
        object.__setattr__(self, "externals", tuple(self.externals))
        object.__setattr__(self, "relocations", tuple(self.relocations))
        object.__setattr__(self, "line_map", _frozen_mapping(self.line_map))
        object.__setattr__(self, "warnings", tuple(self.warnings))
        self._validate()

    def _validate(self):
        if not isinstance(self.name, str) or not self.name:
            raise ValueError("el módulo necesita un nombre")
        if self.origin is not None and not 0 <= self.origin <= WORD_MASK:
            raise ValueError(f"origin fuera de rango: {self.origin}")
        if self.assembled_base + len(self.words) > MEMORY_WORDS:
            raise ValueError("el módulo no cabe en memoria desde su origen")
        for value in self.words:
            if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= WORD_MASK:
                raise ValueError(f"palabra inválida: {value!r}")
        for name, offset in self.symbols.items():
            if not 0 <= offset <= len(self.words):          # una etiqueta puede marcar el final
                raise ValueError(f"el símbolo {name} cae fuera del módulo")
        declared = {d.external for d in self.externals}
        if len(declared) != len(self.externals):
            raise ValueError("externals no debe tener repetidos")
        for reloc in self.relocations:
            if not 0 <= reloc.offset < len(self.words):
                raise ValueError(f"relocalización fuera del módulo: {reloc}")
            word = self.words[reloc.offset]
            if reloc.kind is RelocationKind.LOCAL_ABSOLUTE:
                if reloc.symbol not in self.symbols or reloc.external is not None:
                    raise ValueError(f"relocalización local inválida: {reloc}")
                if word != self.assembled_base + self.symbols[reloc.symbol]:
                    raise ValueError(f"la palabra {reloc.offset} no coincide con {reloc.symbol}")
            else:
                if reloc.external not in declared or reloc.symbol != reloc.external.name:
                    raise ValueError(f"relocalización externa no declarada: {reloc}")
                if word != 0:
                    raise ValueError(f"la palabra externa {reloc.offset} debe valer 0")

    # ------------------------------------------------------------------
    @property
    def size(self):
        """Cantidad de palabras del módulo."""
        return len(self.words)

    @property
    def is_relocatable(self):
        """True si el módulo no tiene .ORIG."""
        return self.origin is None

    @property
    def assembled_base(self):
        """Base usada para las palabras con direcciones absolutas (origin o 0)."""
        return 0 if self.origin is None else self.origin

    @property
    def pending_references(self):
        """Relocalizaciones externas: lo que el linker debe resolver."""
        return tuple(r for r in self.relocations if r.kind is RelocationKind.EXTERNAL_ABSOLUTE)

    @property
    def local_relocations(self):
        return tuple(r for r in self.relocations if r.kind is RelocationKind.LOCAL_ABSOLUTE)
