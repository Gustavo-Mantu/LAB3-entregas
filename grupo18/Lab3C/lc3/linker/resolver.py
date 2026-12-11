"""
resolver.py - Nombres de módulos, alias y grafo de dependencias (linker, fase 4).

NOMBRES CANÓNICOS
-----------------
Los nombres de MÓDULO no distinguen mayúsculas: su forma canónica es el nombre en
minúsculas. Dos módulos con el mismo nombre canónico son un módulo duplicado. Los
nombres de ETIQUETA sí distinguen mayúsculas y nunca se canonicalizan.

RESOLUCIÓN DE UNA REFERENCIA `MODULO-ETIQUETA`
----------------------------------------------
El módulo nombrado en la referencia se busca entre los módulos disponibles:

  1. Por nombre completo, sin distinguir mayúsculas.
     `G27_MAIN_MENU_PROGRESO` -> `g27_main_menu_PROGRESO`
  2. Si no hay ninguno, comparándolo con el nombre de cada módulo SIN su prefijo
     de grupo `gNN_` (g, uno o más dígitos, guion bajo), sin distinguir mayúsculas.
     `CIRCLSH` -> `g27_circlsh`, `SQ9_MATH_HELPERS` -> `g9_sq9_math_helpers`
  3. Más de un candidato en el paso 2: alias ambiguo. Ninguno: módulo inexistente.

El nombre completo siempre gana: si existen `circlsh` y `g27_circlsh`, `CIRCLSH`
resuelve a `circlsh`. La etiqueta se busca después, con coincidencia EXACTA, entre
los símbolos del módulo destino.

GRAFO
-----
Las aristas salen de las relocalizaciones externas (los usos), no de las
declaraciones .EXTERNAL sin usar. Se recorre desde la raíz en anchura; cada módulo
se visita una sola vez, así que los ciclos no causan recorridos infinitos. El orden
de visita es determinista: depende solo del orden de las relocalizaciones.
"""

import re
from collections import defaultdict
from dataclasses import dataclass

from lc3.linker.errors import LinkDiagnosticKind, error
from lc3.object_module import Relocation

__all__ = ["ModuleResolver", "ResolvedReference", "canonical", "strip_group_prefix",
           "walk_dependencies"]

_GROUP_PREFIX = re.compile(r"g[0-9]+_", re.IGNORECASE)


def canonical(name):
    """Forma canónica de un nombre de módulo (sin distinguir mayúsculas)."""
    return name.lower()


def strip_group_prefix(name):
    """`g27_circlsh` -> `circlsh`. Sin prefijo, devuelve el nombre igual."""
    match = _GROUP_PREFIX.match(name)
    return name[match.end():] if match and match.end() < len(name) else name


class _ResolveError(Exception):
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind
        self.message = message


class ModuleResolver:
    """Resuelve el nombre de módulo de una referencia externa (política de alias)."""

    def __init__(self, names):
        names = list(names)
        self._by_canonical = {}
        for name in names:
            key = canonical(name)
            if key in self._by_canonical:
                raise ValueError(f"nombres de módulo duplicados: {self._by_canonical[key]!r} "
                                 f"y {name!r}")
            self._by_canonical[key] = name
        self._by_short = defaultdict(list)
        for name in names:
            short = canonical(strip_group_prefix(name))
            if short != canonical(name):
                self._by_short[short].append(name)

    def find(self, module):
        """Nombre real del módulo `module`. Lanza _ResolveError si no hay uno único."""
        key = canonical(module)
        if key in self._by_canonical:
            return self._by_canonical[key]
        candidates = sorted(self._by_short.get(key, ()), key=canonical)
        if len(candidates) == 1:
            return candidates[0]
        if candidates:
            raise _ResolveError(LinkDiagnosticKind.AMBIGUOUS_MODULE,
                                f"el módulo '{module}' es ambiguo: coincide con "
                                f"{', '.join(candidates)}")
        raise _ResolveError(LinkDiagnosticKind.MODULE_NOT_FOUND,
                            f"no existe el módulo '{module}' (ni con prefijo gNN_)")


@dataclass(frozen=True)
class ResolvedReference:
    """Una relocalización externa con su destino ya resuelto."""
    module: str                     # módulo que contiene la relocalización
    relocation: Relocation
    target_module: str              # nombre real del módulo destino
    label: str                      # etiqueta destino (exacta)


def walk_dependencies(modules, root, resolver):
    """Recorre el grafo desde `root`.

    modules   mapping nombre real -> ObjectModule
    Devuelve (visitados en orden, dependencias, referencias resueltas, diagnósticos):
      visitados     tupla de nombres alcanzables, la raíz primero
      dependencias  nombre -> tupla de destinos distintos, ordenados canónicamente
      referencias   tupla de ResolvedReference (solo las que se pudieron resolver)
    """
    visited, queue = [root], [root]
    seen = {root}
    edges = {}
    references, diagnostics = [], []
    while queue:
        name = queue.pop(0)
        targets = set()
        for relocation in modules[name].pending_references:
            external = relocation.external
            try:
                target = resolver.find(external.module)
            except _ResolveError as problem:
                diagnostics.append(error(problem.kind,
                                         f"{problem.message} (en '{external}')",
                                         name, relocation.location))
                continue
            if external.label not in modules[target].symbols:
                diagnostics.append(error(LinkDiagnosticKind.LABEL_NOT_FOUND,
                                         f"el módulo '{target}' no define la etiqueta "
                                         f"'{external.label}' (en '{external}')",
                                         name, relocation.location))
                continue
            references.append(ResolvedReference(name, relocation, target, external.label))
            targets.add(target)
            if target not in seen:
                seen.add(target)
                visited.append(target)
                queue.append(target)
        edges[name] = tuple(sorted(targets, key=canonical))
    return tuple(visited), edges, tuple(references), tuple(diagnostics)

